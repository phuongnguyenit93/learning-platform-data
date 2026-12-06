# Fanout Exchange and Delivering Copies to Bound Queues

> **Chapter:** Exchange  
> **Topic:** Fanout exchange and delivering copies to bound queues  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — building asynchronous messaging systems with RabbitMQ, understanding exchanges, queues, bindings, routing, and sending/receiving via Java or Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

## 1. Learning Objectives

After completing this lesson, the learner will be able to:

1. Explain the fanout exchange in the AMQP 0-9-1 model and why fanout **does not inspect the routing key** to select queues.
2. Create a fanout exchange, declare multiple queues, and use bindings so a single publish reaches each queue.
3. Distinguish **one copy per queue** from **each consumer receiving a copy**, avoiding confusion between pub/sub and competing consumers.
4. Practice sending an event with RabbitMQ Java Client or Spring AMQP, and verify the payload and message count in each queue.
5. Predict behavior when no queues are bound yet, when a queue has no consumers, or when bindings are added/removed.
6. Design controlled fanout regarding durability, publisher confirms, consumer acknowledgements, idempotency, retries/dead-lettering, and load limiting.

## 2. What Is a Fanout Exchange?

In RabbitMQ, an **exchange** receives messages from publishers and routes them to queues according to the exchange type and binding configuration. A **fanout exchange** applies a very simple rule:

> Each time a publisher sends a message to a fanout exchange, RabbitMQ routes **one copy of the message to each queue validly bound to that exchange**, without using the routing key for filtering.

Fanout is therefore suitable when **multiple distinct functional groups all need to know about an event**: cache invalidation, audit logging, search index updates, or broadcasting notifications to independent services.

For example, the Catalog service emits a `catalog.product.updated` event when product information changes. Two services both need the event:

- **Cache Service** invalidates cached product data.
- **Search Index Service** updates the search index record.

The two services have their own queues. Fanout lets the same publish reach both queues, after which each group processes independently.

```mermaid
flowchart LR
    P["Catalog Publisher"] -->|"basic.publish(exchange='lab.catalog.broadcast')"| X{"Fanout Exchange\nlab.catalog.broadcast"}
    X -->|"Binding 1"| QA[("lab.fanout.cache.q")]
    X -->|"Binding 2"| QB[("lab.fanout.search.q")]
    QA --> CA["Cache Consumer"]
    QB --> CB["Search Consumer"]
```

**Key point:** messages are not sent directly from the publisher to each consumer. The exchange routes to queues; consumers receive from queues. If a consumer temporarily stops while the queue still exists and is configured with appropriate storage, messages can wait in that queue.

### 2.1 Fanout Compared with Other Exchange Types

| Exchange Type | Routing Condition | Suitable For |
|---|---|---|
| `direct` | Routing key must **exactly match** the binding key. | Sending tasks or events to queues with specific keys. |
| `topic` | Routing key matches a binding key pattern with `*` and `#`. | Selecting a group of event types by topic. |
| **`fanout`** | **Ignores the routing key**; routes to all bound queues. | Broadcasting an event to independent subscriber groups. |
| `headers` | Checks message headers against binding arguments. | Routing by multi-attribute metadata. |

Fanout **does not understand `orders.*` or `orders.#` syntax**: those are **topic exchange** wildcards. Putting the string `orders.*` into a fanout binding does not create a filter. If only some queues need order events and not other events, consider a **topic exchange** instead of broadcasting every event to all queues.

### 2.2 What Roles Do Publish, Binding, Queue, and Consumer Play?

| Concept | Role in Fanout |
|---|---|
| **Publisher** | Sends one message to the exchange; does not have to call publish separately for each queue. |
| **Fanout exchange** | Reads bindings and routes to all destination queues. |
| **Binding** | Creates a link between the exchange and a queue. The binding key can be an empty string because fanout ignores the key. |
| **Queue** | Holds the routed copy of the message for the corresponding processing group. |
| **Consumer** | Receives and processes deliveries from one queue. Multiple consumers on the same queue typically share the work. |
| **Routing key** | The publisher can still pass a string in `basic.publish`, but fanout ignores that value when routing. |

**An exchange is not a queue.** A fanout exchange itself is not a place that accumulates messages waiting for consumers; backlogs belong to the queues that messages were routed to.

## 3. What Does "Delivering Copies" Mean Precisely?

Suppose the following three queues are bound to `broadcast.events`:

```text
Publisher
  │ publish: message M, routingKey="anything"
  ▼
Fanout exchange: broadcast.events
  ├── queue A  ← copy of M for A
  ├── queue B  ← copy of M for B
  └── queue C  ← copy of M for C
```

The publisher only sends **once**. RabbitMQ routes to **three queues**. Each queue receives an independent message at the queue level, so:

- A consumer on queue A ACKing the message **does not delete** the message in queue B or C.
- If queue B processes slowly, B's waiting message count can grow even though A and C have finished consuming.
- Retry/dead-lettering for one queue is governed by the mechanisms and policies applied to that queue, without automatically controlling the other queues.
- Each queue can have multiple consumers to share load. **Not every consumer on the same queue receives the same message.**

### 3.1 Do Two Consumers on the Same Queue Both Receive a Message?

**No, in the standard competing consumers pattern.** For example:

```mermaid
flowchart LR
    P["Publisher"] --> X{"Fanout"}
    X --> QA[("audit.q")]
    X --> QB[("cache.q")]
    QA -->|"Each delivery to one consumer"| A1["Audit Worker 1"]
    QA -.->|"Other deliveries"| A2["Audit Worker 2"]
    QB --> C["Cache Worker"]
```

If 2 workers subscribe to `audit.q`, RabbitMQ distributes messages among the workers according to readiness and prefetch limits; **one copy for the Audit queue** is delivered to one worker at a time. When a worker fails before ACKing, the message may be redelivered, sometimes to the other worker. That is **redelivery**, not fanout creating an extra copy for each worker.

If both **Audit** and **Cache** need *every* event, create **two queues**, one per group. Then, if Audit needs to scale processing, you can increase the number of workers on `audit.q` itself.

### 3.2 Does Binding One Queue Multiple Times Give Multiple Copies?

Normally **one publish creates at most one copy per destination queue**, even if multiple bindings lead to that queue. Fanout ignores binding keys; registering two duplicate or differently keyed bindings **does not** turn one queue into two independent subscriptions.

To let each processing group receive its own copy: **create a separate queue for each group**, rather than multiplying bindings on the same queue.

### 3.3 When Does a Queue Receive Messages?

RabbitMQ applies topology **at publish time**:

- Queue exists and is already bound → considered a routing destination.
- Queue exists but is not yet bound → does not receive the message from that publish.
- Queue created/bound **after** the message was published → does not get "history replayed" by fanout.
- No queues bound and no alternate routing mechanism → the message is not held in the fanout exchange waiting for a queue to appear later.

Fanout is not an event log capable of automatic replay. If history or replay for late-joining subscribers is needed, appropriate storage/stream/replay must be designed separately.

## 4. Designing a Practical Topology

For hands-on practice, use a dedicated topology:

| Resource | Name | Demo Properties | Meaning |
|---|---|---|---|
| Exchange | `lab.catalog.broadcast` | `fanout`, `durable=true` | Entry point for all product events. |
| Queue 1 | `lab.fanout.cache.q` | `durable=true`, non-exclusive | Receives copies for Cache Service. |
| Queue 2 | `lab.fanout.search.q` | `durable=true`, non-exclusive | Receives copies for Search Index Service. |
| Binding 1 | Exchange → Cache queue | Binding key `""` | Connects the cache queue. |
| Binding 2 | Exchange → Search queue | Binding key `""` | Connects the search queue. |

Sample payload:

```json
{
  "eventId": "a835a49e-a067-4e89-aef9-41ae7872b274",
  "eventType": "catalog.product.updated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T04:00:00Z",
  "productId": "sku-1001"
}
```

**Separating message contract and routing:** RabbitMQ fanout does not read the `eventType` field in JSON to filter; it routes by exchange type and bindings. The JSON content is the business contract so consumers know how to process it.

**Protecting stability:** to keep queues and exchanges across broker restarts, declare `durable=true`; send persistent messages (`deliveryMode=2`) and use publisher confirms to verify the broker accepted the publish. These are important components of reliability, though they do not automatically turn a single classic queue into a replicated queue across nodes.

### 4.1 Topology Declaration Sequence

```mermaid
sequenceDiagram
    participant A as Lab Setup
    participant R as RabbitMQ
    participant P as Publisher
    A->>R: exchange.declare(fanout, durable=true)
    A->>R: queue.declare(cache.q, durable=true)
    A->>R: queue.declare(search.q, durable=true)
    A->>R: queue.bind(cache.q, exchange, "")
    A->>R: queue.bind(search.q, exchange, "")
    P->>R: basic.publish(exchange, "", M)
    Note over R: Routes M to both queues
```

To verify copy delivery, create both queues and bindings **before publishing**. If an application auto-declares topology, declaration attributes must be compatible with existing resources; changing the type of an existing exchange with the same name or incompatible queue attributes can cause `PRECONDITION_FAILED` and close the channel.

## 5. Quick Hands-On Practice Using the Management UI

Prerequisites: RabbitMQ is running, the Management Plugin is enabled, and you have an account with permissions to create exchanges/queues/bindings in the lab vhost. By default the UI is accessible at `http://127.0.0.1:15672`. Exact button labels may vary slightly by UI version.

### Step 1 — Create the Fanout Exchange

1. Go to **Exchanges** → **Add a new exchange**.
2. Select the vhost (e.g., `/`).
3. Name it `lab.catalog.broadcast`; select **Type: fanout**.
4. Set **Durable: true**, **Auto delete: false**.
5. Create the exchange and open its details page to confirm the type is `fanout`.

Do not use the default exchange `""` for this exercise: the default exchange is `direct` and has different routing rules.

### Step 2 — Create Two Separate Queues

In **Queues and Streams** (or **Queues**), create:

- `lab.fanout.cache.q`
- `lab.fanout.search.q`

Place them in the same vhost as the exchange, choose classic queue for a simple lab, durable, non-auto-delete. If a queue with the same name already has data from a previous lab session, **do not automatically purge or delete it**; use new lab names and update all steps consistently.

### Step 3 — Bind Each Queue to the Fanout Exchange

From the exchange details page, find **Bindings** → **Add binding** (or bind from the queue page):

- **To queue:** `lab.fanout.cache.q`, leave the routing/binding key empty.
- **To queue:** `lab.fanout.search.q`, leave the routing/binding key empty.

Check that the bindings list shows **two distinct destination queues**.

### Step 4 — Publish Exactly One Message

On the exchange page, under **Publish message**:

| Field | Value |
|---|---|
| Exchange | `lab.catalog.broadcast` |
| Routing key | Empty or any string (fanout ignores it) |
| Payload | The `catalog.product.updated` JSON from Section 4 |
| Content type | `application/json` if the UI allows setting properties |
| Delivery mode | Persistent if an option is available |
| Number of Publish clicks | **1** |

Ensure no consumers are running on either queue. After publishing and waiting for stats to update, expected counts:

| Queue | Ready | Unacked | Total |
|---|---:|---:|---:|
| `lab.fanout.cache.q` | 1 | 0 | 1 |
| `lab.fanout.search.q` | 1 | 0 | 1 |

Across both queues there are **2 waiting messages** from **1 publish**. These are two copies in two queues; the exchange did not need separate sends to each queue.

### Step 5 — Fetch the Message from Each Queue

On the `lab.fanout.cache.q` details page, use **Get messages** to fetch one message with **ACK** mode. Observe the payload and see the cache queue count drop to `0`, while the search queue still has `Ready=1`.

Next, fetch the message from `lab.fanout.search.q` and ACK it. Both queues return to `0` (assuming no other messages).

**Experimental conclusion:** ACKing in the Cache queue does not affect data waiting in the Search queue.

> The Management UI is suitable for labs and diagnostics. For continuous consumption in real systems, use RabbitMQ Java Client `basicConsume` or Spring AMQP `@RabbitListener` rather than the Get messages button or polling the HTTP API.

## 6. Java Client Example: Publish Once, Two Queues Receive Copies

Using RabbitMQ Java Client (`com.rabbitmq:amqp-client`) with Java 17+. The example below runs via Maven in a lab environment and defaults to `127.0.0.1:5672`, vhost `/`.

### 6.1 Minimal Maven Project

Create a Maven project with two Java classes at `src/main/java/demo/FanoutPublisher.java` and `src/main/java/demo/FanoutConsumer.java`. Contents of `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>rabbitmq-fanout-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The example uses RabbitMQ Java Client 5.x and compiles with JDK 17; Maven 3.9+ is a suitable choice. In real projects, use centrally managed dependency/plugin versions and verify broker compatibility.

### 6.2 Publisher: Declare Topology and Emit One Event

Save as `src/main/java/demo/FanoutPublisher.java`:

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public class FanoutPublisher {
    private static final String EXCHANGE = "lab.catalog.broadcast";
    private static final String CACHE_QUEUE = "lab.fanout.cache.q";
    private static final String SEARCH_QUEUE = "lab.fanout.search.q";

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Same configuration on every resource declaration.
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.FANOUT, true);

            channel.queueDeclare(CACHE_QUEUE, true, false, false, null);
            channel.queueDeclare(SEARCH_QUEUE, true, false, false, null);

            // Fanout does not inspect binding keys.
            channel.queueBind(CACHE_QUEUE, EXCHANGE, "");
            channel.queueBind(SEARCH_QUEUE, EXCHANGE, "");

            String eventId = UUID.randomUUID().toString();
            String json = """
                    {
                      "eventId": "%s",
                      "eventType": "catalog.product.updated",
                      "schemaVersion": 1,
                      "occurredAt": "%s",
                      "productId": "sku-1001"
                    }
                    """.formatted(eventId, Instant.now());

            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2) // persistent message
                            .messageId(eventId)
                            .type("catalog.product.updated")
                            .build();

            // Confirm indicates broker processed publish; return reports unroutable.
            channel.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(message -> {
                returned.set(true);
                System.err.println("Unroutable: "
                        + message.getReplyText());
            });

            channel.basicPublish(
                    EXCHANGE,
                    "",      // Fanout ignores routing key.
                    true,    // mandatory: return if unroutable.
                    properties,
                    json.getBytes(StandardCharsets.UTF_8)
            );

            channel.waitForConfirmsOrDie(5_000);

            if (returned.get()) {
                throw new IllegalStateException(
                        "Publish confirmed but no destination queue accepted it");
            }

            System.out.println("Published one eventId=" + eventId);
            System.out.println("Exchange=" + EXCHANGE);
            System.out.println("Bound queues: "
                    + CACHE_QUEUE + ", " + SEARCH_QUEUE);
        }
    }
}
```

**How to run:** set `RABBITMQ_HOST`, `RABBITMQ_USER`, `RABBITMQ_PASS` if not using a default broker on loopback. With Maven and `exec-maven-plugin`, run:

```bash
mvn compile exec:java -Dexec.mainClass=demo.FanoutPublisher
```

In PowerShell, wrap Maven arguments in double quotes:

```powershell
mvn compile exec:java "-Dexec.mainClass=demo.FanoutPublisher"
```

If using a lab Docker image with a custom user, use that exact username/password. Do not use `guest/guest` over remote connections; the `guest` account is usually restricted to loopback. Use proper secrets/TLS in real deployments.

**Why configure topology before publishing?** Both queues must already be bound so the current publish creates copies in both queues. In production systems, topology creation is often managed centrally, and the publisher only needs to know the exchange and contract.

**Why use `mandatory=true` and publisher confirms?** If no queues remain bound (and there is no alternate exchange), RabbitMQ can return the message via `basic.return`. A publisher confirm ACK can still be sent after processing an unroutable publish; therefore track **both returns and confirms**. This illustrative callback fits a single sequential publish; high-throughput publishers should track outcomes by sequence number and correlation rather than a shared boolean flag.

### 6.3 Consumer: Each Processing Group Reads Its Own Queue

Save as `src/main/java/demo/FanoutConsumer.java`:

```java
package demo;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public class FanoutConsumer {
    private static final String CACHE_QUEUE = "lab.fanout.cache.q";
    private static final String SEARCH_QUEUE = "lab.fanout.search.q";

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1
                || (!CACHE_QUEUE.equals(args[0])
                && !SEARCH_QUEUE.equals(args[0]))) {
            System.err.println(
                    "Usage: FanoutConsumer lab.fanout.cache.q"
                            + " | lab.fanout.search.q");
            return;
        }

        String queue = args[0];
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Prevent too many unACKed deliveries at one consumer.
            channel.basicQos(10);

            channel.basicConsume(
                    queue,
                    false, // manual ACK
                    (consumerTag, delivery) -> {
                        long tag = delivery.getEnvelope().getDeliveryTag();
                        String body = new String(
                                delivery.getBody(), StandardCharsets.UTF_8);

                        try {
                            // Demo: print JSON. Production: validate schema,
                            // idempotency by eventId, and business commit.
                            System.out.println(
                                    "[" + queue + "] Received: " + body);
                            channel.basicAck(tag, false);
                        } catch (Exception processingError) {
                            System.err.println(processingError.getMessage());
                            // Do not requeue failing messages infinitely.
                            // Without a DLX, this reject may drop the message.
                            channel.basicNack(tag, false, false);
                        }
                    },
                    consumerTag -> System.out.println(
                            "[" + queue + "] Consumer cancelled: "
                                    + consumerTag)
            );

            System.out.println("Consuming " + queue
                    + ". Press Enter to stop.");
            System.in.read();
        }
    }
}
```

Open two terminals to run the consumers:

**Cache Terminal:**

```bash
mvn compile exec:java -Dexec.mainClass=demo.FanoutConsumer -Dexec.args=lab.fanout.cache.q
```

**Search Terminal:**

```bash
mvn compile exec:java -Dexec.mainClass=demo.FanoutConsumer -Dexec.args=lab.fanout.search.q
```

In PowerShell:

```powershell
mvn compile exec:java "-Dexec.mainClass=demo.FanoutConsumer" "-Dexec.args=lab.fanout.cache.q"
```

```powershell
mvn compile exec:java "-Dexec.mainClass=demo.FanoutConsumer" "-Dexec.args=lab.fanout.search.q"
```

Now publish **one** more event using `FanoutPublisher`. Both the Cache and Search terminals receive JSON with the **same `eventId`** for that publish. The two consumers ACK on two different queues; an ACK on one side does not delete the copy on the other side.

**Note:** `FanoutPublisher` generates a new `eventId` on each run, so two separate runs create **two different events**. To demonstrate one publish reaching two queues, compare the same `eventId` appearing in both terminals after **a single publisher run**.

## 7. Verifying Queues via CLI and HTTP API

The Management UI typically displays **Ready**, **Unacked**, and **Total** fields. When there are no consumers and you publish once into two empty queues, each queue should show `Ready=1`. If consumers are running, messages may move very quickly from Ready → Unacked → ACK, so the total may drop back to `0` before the UI refreshes.

### 7.1 Broker CLI

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

If RabbitMQ runs in a container named `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Example when both queues have one message and no consumers:

```text
name                   messages_ready  messages_unacknowledged  messages  consumers
lab.fanout.cache.q     1               0                        1         0
lab.fanout.search.q    1               0                        1         0
```

If a Cache consumer has received the message with manual acknowledgement but hasn't ACKed yet, you may see Cache `Ready=0, Unacked=1` while Search has `Ready=1, Unacked=0`. This proves the two queues maintain independent delivery states.

### 7.2 HTTP API

With the Management Plugin and an account having read permissions in vhost `/`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.fanout.cache.q"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.fanout.search.q"
```

`%2F` is the URL encoding of vhost `/`. Replace `lab-admin` with the account created for your lab. Key fields in the JSON response are `messages_ready`, `messages_unacknowledged`, and `messages`; these are message counts for **each queue**, not for the exchange.

**Do not confuse backlog counts with rates:** publish rate or delivery rate may show `0/s` shortly after a message was sent, while `messages_ready=1` remains true if there is no consumer.

## 8. Topology Change Scenarios

### 8.1 One Queue Is Not Bound Yet

Suppose the Cache queue is bound, the Search queue is not yet bound, and the publisher sends event M:

| Queue | Bound Before Publish? | Receives M? |
|---|---|---|
| Cache queue | Yes | Yes |
| Search queue | No | No |

Binding Search after publishing will only affect **subsequent publishes**. Fanout does not save M to push it to Search later.

### 8.2 Three Queues and One Has No Consumer

If queues A, B, and C are bound, the exchange still sends a copy to all three queues. Queue C having no consumer does not make RabbitMQ skip C. If C is a durable queue and messages are marked persistent, the copy can wait to be processed later according to queue storage mechanisms and policies.

Do not confuse "service offline" with "queue deleted": an existing queue holds the backlog; a non-existent/unbound queue has nowhere to store that copy.

### 8.3 Removing a Binding Before the Next Publish

If you remove the binding from the exchange to the Search queue, publishes **after** the unbind operation are no longer routed to Search. Messages already sitting in Search before the unbind **are not deleted** just because the binding was removed. Deleting or purging a queue is a separate operation with direct impact on data.

### 8.4 Exchange Has No Destination Queue

No matching bindings, no alternate exchange:

- When `mandatory=false`, the message may be dropped by the broker as an unroutable publish.
- When `mandatory=true`, the broker returns the message with `basic.return` so the publisher knows no queue received it.
- The publisher may still receive a **confirm ACK** for the unroutable publish; the confirm states the broker handled the publish, not that a consumer received it.

RabbitMQ supports **alternate exchanges** to further route messages that have no matching queue when configured. With an alternate exchange, the return outcome also depends on whether a final routing destination exists.

### 8.5 Multiple Copies and Multiple Sends

| Scenario | Normal Outcome |
|---|---|
| One publish, two different queues bound | Both queues receive one copy each. |
| Two publishes with identical payload and `eventId`, two queues bound | Each queue can receive **two deliveries**; fanout does not automatically deduplicate separate publishes. |
| One publish, two bindings both pointing to **one queue** | That queue does not receive two independent copies from a single publish because of this. |
| One publish, two consumers subscribed to **one queue** | Normally only one consumer gets the delivery; redelivery can occur on error before ACK. |
| One publish when queue was unbound, bound afterwards | The queue does not receive messages published before the binding existed. |

## 9. Spring AMQP: Creating a Fanout Exchange and Bindings

In a Spring Boot application using `spring-boot-starter-amqp`, topology can be declared with beans and JSON can be sent to a fanout exchange using `RabbitTemplate`.

### 9.1 Topology Configuration Beans

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FanoutTopologyConfig {

    @Bean
    public FanoutExchange catalogBroadcastExchange() {
        return new FanoutExchange("lab.catalog.broadcast", true, false);
    }

    @Bean("cacheQueue")
    public Queue cacheQueue() {
        return QueueBuilder.durable("lab.fanout.cache.q").build();
    }

    @Bean("searchQueue")
    public Queue searchQueue() {
        return QueueBuilder.durable("lab.fanout.search.q").build();
    }

    @Bean
    public Binding cacheBinding(
            @Qualifier("cacheQueue") Queue queue,
            FanoutExchange catalogBroadcastExchange) {
        return BindingBuilder.bind(queue).to(catalogBroadcastExchange);
    }

    @Bean
    public Binding searchBinding(
            @Qualifier("searchQueue") Queue queue,
            FanoutExchange catalogBroadcastExchange) {
        return BindingBuilder.bind(queue).to(catalogBroadcastExchange);
    }
}
```

A properly configured `RabbitAdmin` can declare these topology beans when the application connects to the broker. In multi-service systems, clarify **who owns topology declarations**; avoid letting multiple services modify the same exchange/queue configuration inconsistently.

### 9.2 Publisher Sending JSON

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

// rabbitTemplate is a Spring-managed bean.
String json = """
        {"eventId":"evt-3001","eventType":"catalog.product.updated",
         "schemaVersion":1,"productId":"sku-1001"}
        """;

MessageProperties props = new MessageProperties();
props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
props.setContentEncoding("UTF-8");
props.setDeliveryMode(
        org.springframework.amqp.core.MessageDeliveryMode.PERSISTENT);
props.setMessageId("evt-3001");

rabbitTemplate.send(
        "lab.catalog.broadcast",
        "", // Fanout ignores routing key.
        new Message(json.getBytes(StandardCharsets.UTF_8), props)
);
```

This snippet illustrates the method body inside a Spring bean. In a real application, generate `eventId` per event, validate the JSON contract, and configure publisher confirms and returns as required. Never assume `RabbitTemplate.send` returning successfully means consumers have processed the message.

### 9.3 Two Independent Listeners

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Service;

@Service
public class CatalogSubscribers {

    @RabbitListener(queues = "lab.fanout.cache.q")
    public void invalidateCache(Message message) {
        String json = new String(
                message.getBody(), StandardCharsets.UTF_8);
        System.out.println("[CACHE] " + json);
        // Parse/validate event, invalidate cache, idempotency if needed.
    }

    @RabbitListener(queues = "lab.fanout.search.q")
    public void updateSearchIndex(Message message) {
        String json = new String(
                message.getBody(), StandardCharsets.UTF_8);
        System.out.println("[SEARCH] " + json);
        // Parse/validate event and update search index.
    }
}
```

The Spring listener container manages delivery/ack according to the configured `acknowledge-mode` and error handler. By default, `AUTO` mode usually ACKs once the callback completes successfully; if the callback throws, requeue/reject behavior depends on container/retry/error-handler configuration. In production, avoid ACKing before business logic genuinely succeeds and control poison messages.

**Two listeners in the same demo app** still demonstrate two queues receiving the same event. In microservices architectures, Cache and Search are usually **two separate applications** with separate queues; each application manages its own lifecycle and load limits.

## 10. Reliability, Duplication, and Fanout Operations

Fanout is very convenient for broadcasting, but one publish can cause data to be stored and processed across **multiple queues**. Designs must account for total copy count, message retention time, and the impact of a slow consumer.

### 10.1 Durable Exchange, Durable Queue, and Persistent Message

- **Durable exchange:** exchange definition survives broker restarts; the exchange is not where backlogs are stored.
- **Durable queue:** queue name/definition survives restarts per the corresponding queue mechanism.
- **Persistent message:** asks the broker to persist the message per queue/transport semantics.
- **Publisher confirm:** the publisher knows the broker accepted responsibility for the publish; does not guarantee any specific consumer has finished processing.
- **Consumer manual acknowledgement:** each consumer group ACKs the copy in **its own queue**, typically after business commit.

Even with all of the above configured, network failures can leave a publisher unsure whether a publish reached the broker; retries can send **duplicate events**. Consumers should process idempotently by `eventId`. If business events must persist atomically with the publisher's DB transaction, consider the transactional outbox pattern.

### 10.2 Failure in One Queue Does Not Automatically Roll Back Another Queue

When Cache has ACKed but Search fails processing:

- The Cache copy has been processed and left the Cache queue.
- The Search copy remains in the Search queue's processing lifecycle: it can be retried, requeued, or sent to a DLX per Search's configuration.
- RabbitMQ does not automatically "undo" the cache operation or require both consumers to succeed for a publish to count as valid.

If business logic demands strict consistency across two services, design an appropriate orchestration, reconciliation, or saga mechanism; fanout is strictly a message distribution mechanism.

### 10.3 Per-Queue Retries and Dead-Lettering

With manual ack, a consumer can call `basicNack(deliveryTag, false, false)` to reject a message without requeuing. If the queue has a matching DLX, the failed copy is dead-lettered; otherwise the message may be discarded.

Principles:

1. Distinguish transient errors (requiring retry with backoff) from permanent errors (invalid schema, unsupported event type).
2. Set a retry limit and monitor the DLQ; do not create infinite immediate requeue loops.
3. Use **per-queue retry/DLX policies**; do not assume all subscriber groups share the same SLA or processing time.
4. Handle **redelivery** idempotently, because messages can be redelivered if a connection/channel closes before ACK.

### 10.4 Quorum Queues and Clusters

Fanout can route to classic queues or quorum queues if the topology is validly configured. Quorum queues use Raft-based replication to improve node fault tolerance, usually with different storage/latency costs compared to classic queues.

**Do not infer:** a three-node cluster or a durable exchange does not automatically make every queue a replicated queue. Durability and HA must be evaluated **per queue**, considering actual topology, replica count, quorum, and node health. An unavailable queue can affect publisher confirms or processing flows depending on queue type and failure conditions.

### 10.5 Amplification Cost and Load Limiting

If a fanout exchange has \(N\) destination queues, one publish can generate \(N\) copies stored and consumed by queues. With \(R\) messages/s and an average payload of \(S\) bytes, payload ingress into queues can grow roughly as \(R \times N \times S\), before accounting for metadata, replication, network, and internal overhead.

For example, with 100 messages/s, 20 queues, and a 10 KiB payload, payload volume entering queues is roughly **20,000 KiB/s** before overhead and replication. This is an amplification estimate for capacity planning, not an exact network/disk byte count in a specific RabbitMQ version.

Solutions:

- Only bind queues for groups that **genuinely** need every event.
- If filtering by event type is needed, use topic/direct exchanges or design layered exchanges.
- Limit consumer prefetch and concurrency; monitor `messages_ready`, `messages_unacknowledged`, consumer count, and processing latency per queue.
- Set policies for queue length, TTL, dead-lettering, and retention as needed; understand drop/dead-letter behavior when limits are exceeded.
- Watch memory/disk alarms, publisher blocked notifications, and confirm rates as load grows.

### 10.6 Security

Publishers need `write` permission on the exchange; components creating bindings/topology need appropriate exchange/queue permissions; consumers need `read` permission on queues in the vhost. Grant least-privilege permissions per service, use TLS for remote connections, and avoid giving every service permission to create/delete exchanges or queues system-wide.

Fanout sends data to **every bound queue**. Therefore, before broadcasting payloads with sensitive information, verify the exact recipient groups, authorization policies, DLQ/log/retention controls, and data minimization principles.

## 11. Common Issues and Troubleshooting

| Symptom | Possible Cause | How to Check and Resolve |
|---|---|---|
| Publish succeeds but only one queue receives it | Other queue not bound, wrong vhost, binding created after publish, or consumer processed it very fast. | Check exchange/queue/binding in same vhost, Ready/Unacked/Total, and consumer activity. |
| Changing routing key does not change which queues receive | This is the **expected** behavior of fanout. | If routing key filtering is needed, switch to direct/topic exchange and design bindings accordingly. |
| Two consumers on the same queue do not both see an event | Competing consumers split queue deliveries. | Create separate queues if both groups must receive every event. |
| Fanout has 2 bindings to the same queue, yet queue only has 1 message | Bindings do not create two independent copies for a single destination queue. | Use separate queues when independent subscriptions are needed. |
| Queue B has no consumers so Ready grows | Queue still receives copies, but nothing is consuming them. | Check consumer B, health, processing speed, and TTL/retention. |
| Queue A drops to 0, Queue B still has messages | ACKs are per-queue and independent. | Monitor SLA and business errors of each subscriber group. |
| No queues bound, confirm ACK received, but message missing | Publish may have been handled by broker as unroutable. | Enable `mandatory=true` and `basic.return` callback; check alternate exchange if configured. |
| Declaring `fanout` on an existing `topic` exchange fails | Same-name exchange with different type/attributes → channel-level precondition failure. | Rename or migrate topology deliberately; do not retry on a closed channel. |
| Event processed twice after network error | Publish was retried or consumer received redelivery before ACK. | Enforce idempotency by eventId; manage confirms, retries, and transactions. |
| Broadcast rapidly increases broker RAM/disk | Many bound queues, one or more slow consumers, overly long retention. | Measure per-queue backlog, trim unnecessary bindings, manage prefetch/limits/DLX. |
| Consumer receives JSON it does not understand | Fanout does not filter `eventType` or `schemaVersion`. | Only use fanout where all subscribers understand the stream; validate schema or split event types. |

## 12. Applied Exercises and Acceptance Checklist

### Exercise A — Prove Each Queue Receives One Copy

1. Create fanout exchange `lab.catalog.broadcast` and the Cache and Search queues per Section 4.
2. Ensure both queues are empty and no consumers are running.
3. Publish one JSON payload with a unique `eventId`.
4. Capture `Ready=1` on each queue.
5. ACK the Cache message; verify Search still holds the copy with the same `eventId`.
6. ACK the Search message; verify both queues drop back to `0`.

**Acceptance result:** one publish, two independent queues holding the same event; ACKing one queue does not remove the other queue's copy.

### Exercise B — Verify Fanout Ignores Routing Keys

1. Set up the same topology as Exercise A.
2. Publish three messages with different `eventId` values and routing keys `""`, `catalog.updated`, and `completely.unrelated`.
3. Keep consumers stopped while publishing.
4. Observe **each queue gains three messages** compared to before the test (unless TTL/limits intervene).

Explain why `catalog.updated` is not prioritized and `completely.unrelated` is still routed. Which exchange type is needed if you want to distinguish by key?

### Exercise C — Two Competing Workers on One Queue

1. Run two instances of `FanoutConsumer` both reading `lab.fanout.cache.q`.
2. Run one instance reading `lab.fanout.search.q`.
3. Publish several events consecutively with different `eventId` values.
4. Observe that the total events processed across both Cache workers equals the number published into the Cache queue (barring redelivery), while Search also receives every event once in its own queue.

Explain why you should not expect both Cache workers to receive every event.

### Exercise D — One Subscriber Temporarily Paused

1. Stop the Search consumer while keeping the Search queue and binding intact.
2. Keep the Cache consumer running.
3. Publish a few events.
4. Verify Cache keeps processing while Search `Ready` increases.
5. Start the Search consumer to drain the backlog; observe the count return to 0 after ACKs.

Explain how to design retention/monitoring so one slow subscriber does not create an unbounded backlog.

### Report Template

```text
Date executed:
RabbitMQ node / vhost:
Exchange and type:
Cache Queue:
Search Queue:
Valid binding count:
Publisher eventId:
Publish count:
Before publish:
  Cache Ready / Unacked / Total:
  Search Ready / Unacked / Total:
After publish, before consume:
  Cache Ready / Unacked / Total:
  Search Ready / Unacked / Total:
After Cache ACK:
  Cache Ready / Unacked / Total:
  Search Ready / Unacked / Total:
After Search ACK:
  Cache Ready / Unacked / Total:
  Search Ready / Unacked / Total:
Conclusion PASS / FAIL:
Issues and resolution:
```

**Acceptance criteria:** accurately describe one publish reaching multiple bound queues; provide metrics from UI/CLI; distinguish queues from consumers; explain that fanout ignores routing keys and does not replay history; and mention publisher confirms/consumer ACKs when discussing reliability.

## 13. Self-Assessment Questions

1. Does a fanout exchange decide destination queues by routing key or by binding list?
2. A publisher sends one message to a fanout exchange with 4 destination queues. How many copies are routed at the queue level?
3. If 3 consumers subscribe to the same queue, do all 3 receive the same message?
4. A queue is unbound at publish time and bound afterward: will it retroactively receive the old message?
5. How does changing the routing key from `""` to `orders.created` affect fanout?
6. If Cache has ACKed while Search hasn't processed yet, does the message in Search disappear?
7. Does a publisher receiving a confirm ACK prove all consumers succeeded?
8. If a fanout exchange has no receiving queues, which flag must be enabled for the publisher to be notified of unroutable messages?
9. Does creating two bindings with different keys to the same queue cause that queue to receive two copies per publish?
10. Why is fanout suboptimal if each subscriber only wants a small subset of event types?
11. Can an existing, bound queue without consumers still hold a backlog?
12. When a publisher retries after a connection loss, why must consumers be idempotent?
13. Do quorum queues, manual ACKs, and DLXs change fanout's binding-based routing rule?
14. Which metrics should be monitored to detect a slow subscriber causing backlog growth?

**Suggested answers:** (1) Bindings. (2) Four queues receive one copy each. (3) No, consumers normally compete for deliveries. (4) No. (5) Does not change the set of receiving queues. (6) No, ACKs are independent. (7) No. (8) `mandatory=true` with a return callback. (9) No. (10) Forces consumer-side filtering/discarding and wastes load; use topic/direct. (11) Yes, depending on durability/TTL/limits. (12) Retries/redelivery can cause duplicate processing. (13) No, though they alter retention/ACK/retry semantics. (14) Ready, Unacked, consumer count, publish/deliver/ack rates, processing latency, memory/disk alarms.

## 14. References

- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts) — fanout, exchanges, bindings, queues, routing.
- [RabbitMQ Java Tutorial — Publish/Subscribe](https://www.rabbitmq.com/tutorials/tutorial-three-java) — broadcasting with fanout and independent queues.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — connections, channels, publishing, consuming, and listeners.
- [RabbitMQ Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — consumer ACKs and publisher confirms.
- [RabbitMQ Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — handling copies not successfully processed by consumers.
- [RabbitMQ Queues](https://www.rabbitmq.com/docs/queues) — queue lifecycle, durability, consumers, and limits.
- [RabbitMQ Monitoring](https://www.rabbitmq.com/docs/monitoring) — backlog metrics, alarms, and operations.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `FanoutExchange`, `BindingBuilder`, `RabbitTemplate`, and `@RabbitListener`.

> **Key takeaway:** fanout is a mechanism for **distributing one publish to all bound queues**, not directly sending a copy to every consumer. Each queue owns its own backlog, ACKs, retries, and processing policies. Understanding this boundary enables building RabbitMQ asynchronous messaging systems that are scalable, observable, and reliable to operate.