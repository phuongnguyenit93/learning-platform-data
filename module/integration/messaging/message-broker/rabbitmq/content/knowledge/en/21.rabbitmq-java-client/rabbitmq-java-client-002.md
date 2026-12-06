# Declaring Exchanges, Queues, and Bindings with the RabbitMQ Java Client

In an asynchronous messaging system using RabbitMQ, the application sending events typically does not know in advance which applications will process them. Instead of hard-coding a list of consumers in the producer, we declare an **exchange** to receive messages, **queues** to store messages, and **bindings** that define the routing paths from the exchange to the queues. In Java, you can create this entire structure using the API of the `com.rabbitmq:amqp-client` library.

This lesson focuses on the **RabbitMQ Java Client for AMQP 0-9-1** (`com.rabbitmq.client.ConnectionFactory`, `Connection`, `Channel`). These are APIs for declaring topology directly over a RabbitMQ connection, which differ from the RabbitMQ Stream Java Client and from configuration via Spring AMQP.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the roles of exchange, queue, binding, and routing key in a RabbitMQ topology.
- Connect to RabbitMQ from Java and use `Channel` to declare exchanges, queues, and bindings.
- Choose the right exchange type and `durable`, `exclusive`, `autoDelete`, and `arguments` attributes for your use case.
- Build a runnable example: order events distributed to two independent processing groups.
- Inspect the declared topology and handle common errors such as `PRECONDITION_FAILED`, non-existent resources, or unrouted messages.
- Know when to use temporary queues, quorum queues, passive declarations, and policies.

## 2. The Exchange → Binding → Queue Model

Consider an e-commerce system emitting three events: `orders.created`, `orders.paid`, `orders.cancelled`.

- `order-service` is the **producer**, sending events to the `orders.events` exchange.
- `billing-service` receives `orders.created` and `orders.paid` events via the `billing.orders` queue.
- `analytics-service` receives all events starting with `orders.` via the `analytics.orders` queue.

```mermaid
flowchart LR
    P["order-service<br/>Producer"] -->|"basicPublish<br/>routingKey=orders.created"| X{{"orders.events<br/>topic exchange"}}
    X -->|"orders.created<br/>orders.paid"| B["billing.orders<br/>quorum queue"]
    X -->|"orders.#"| A["analytics.orders<br/>quorum queue"]
    B --> BC["billing-service<br/>Consumer"]
    A --> AC["analytics-service<br/>Consumer"]
```

| Component | Responsibility | Java API |
| --- | --- | --- |
| **Exchange** | Receives messages published by producers and decides routing based on exchange type and bindings | `channel.exchangeDeclare(...)` |
| **Queue** | Holds messages for consumers to read and acknowledge processing | `channel.queueDeclare(...)` |
| **Binding** | Creates a routing relationship from an exchange to a queue | `channel.queueBind(...)` |
| **Routing key** | String sent alongside the message by the producer; meaning depends on the exchange type | Parameter of `channel.basicPublish(...)` |

**Key distinction:** An exchange is not a queue. Successfully declaring an exchange does not mean messages already have a place to be stored. Without a matching binding, messages may not reach any queue; with standard publishing, unroutable messages are dropped (unless other configurations/mechanisms are in place).

## 3. Project and Connection Setup

Basic requirements:

1. A running RabbitMQ Server, for example at `localhost:5672` (AMQP 0-9-1 port).
2. A Java project with the Maven dependency `com.rabbitmq:amqp-client`, choosing a Java Client version compatible with your runtime environment.
3. An account with **configure** permissions on the exchanges/queues to declare, appropriate permissions to create bindings, and **write/read** permissions when sending or receiving messages.
4. Identify the correct **virtual host (vhost)**: resources with the same name in two different vhosts are distinct resources.

Commonly used objects:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("localhost");
factory.setPort(5672);
factory.setVirtualHost("/");
factory.setUsername("guest");
factory.setPassword("guest");

try (Connection connection = factory.newConnection();
     Channel channel = connection.createChannel()) {
    // Declare exchanges, queues, and bindings here.
}
```

`guest/guest` is only suitable for local testing environments; by default the `guest` account is restricted to loopback connections. In real deployments, retrieve connection details from environment variables or a secret management system and grant least-privilege permissions to the application.

A **Connection** is a TCP/AMQP connection to the broker, typically long-lived and able to serve multiple channels. A **Channel** is a logical channel used to perform declarations, publishing, and consuming. Avoid creating a new connection for every message. The example above automatically closes both resources upon exiting `try`; **durable** exchanges and queues already created do not disappear simply because the client closes its connection.

## 4. Declaring Exchanges with `exchangeDeclare`

Common signatures:

```java
channel.exchangeDeclare(String exchange,
                        BuiltinExchangeType type,
                        boolean durable);

channel.exchangeDeclare(String exchange,
                        BuiltinExchangeType type,
                        boolean durable,
                        boolean autoDelete,
                        Map<String, Object> arguments);
```

Example declaring an exchange for order events:

```java
import com.rabbitmq.client.BuiltinExchangeType;

channel.exchangeDeclare("orders.events", BuiltinExchangeType.TOPIC, true);
```

In the call above:

- `orders.events` is the exchange name in the connected vhost.
- `TOPIC` enables routing using patterns such as `orders.*` or `orders.#`.
- `true` means **durable**: the exchange definition is preserved across broker restarts.
- Using the three-parameter overload makes the exchange **non-auto-deleting** (`autoDelete=false`).

Exchange types to know:

| Type | Routing Rule | Suitable Example |
| --- | --- | --- |
| `DIRECT` | Routing key must **match exactly** with the binding key | `payment.success` goes only to queues bound with `payment.success` |
| `TOPIC` | Matches dot-separated (`.`) word sequences using `*` and `#` | `orders.*`, `orders.#` |
| `FANOUT` | Delivers to all bound queues; ignores routing key | Broadcasting notifications to multiple consumers |
| `HEADERS` | Matches on header attributes and binding arguments; routing key does not determine routing | Routing by `region`, `format`, `source` |

### Meaning of `durable` and `autoDelete`

`durable=true` ensures the exchange definition survives broker restarts. It **does not by itself guarantee message safety**; protecting messages also requires durable queues, persistent message delivery mode, and publisher confirms.

`autoDelete=true` allows the exchange to be deleted when the last binding is removed, after the exchange has had at least one binding. For long-lived exchanges shared across services, `durable=true` and `autoDelete=false` are typically chosen.

> When an exchange with the same name already exists, redeclaring it with the same attributes is an idempotent operation. If the type or broker-checked attributes differ, RabbitMQ rejects the operation with a channel error rather than converting the existing exchange.

## 5. Declaring Queues with `queueDeclare`

Commonly used queue declaration API:

```java
channel.queueDeclare(String queue,
                     boolean durable,
                     boolean exclusive,
                     boolean autoDelete,
                     Map<String, Object> arguments);
```

Meaning of each parameter:

| Parameter | Meaning | Typical Value for Business Queues |
| --- | --- | --- |
| `queue` | Queue name, e.g. `billing.orders` | Clear, stable name |
| `durable` | Queue survives broker restarts | `true` |
| `exclusive` | Only the declaring connection can use it; deleted when that connection closes | `false` |
| `autoDelete` | Queue is deleted when the last consumer leaves, after having had at least one consumer | `false` |
| `arguments` | Extended attributes, such as queue type | As required; can be `null` or a map |

### Queues for Long-Lived Workloads

```java
channel.queueDeclare("billing.orders", true, false, false, null);
```

This creates a durable, non-exclusive, non-auto-deleting queue. When `arguments=null`, the specific queue type depends on the **default queue type** and vhost/server settings; do not assume every environment creates the exact same queue type.

### Declaring a Quorum Queue

If the system wants to use a **quorum queue** for critical business data, specify the type at creation time:

```java
import java.util.Map;

Map<String, Object> args = Map.of("x-queue-type", "quorum");
channel.queueDeclare("billing.orders", true, false, false, args);
```

A quorum queue must be durable, does not support `exclusive`, and is not intended as a per-connection temporary queue. The `x-queue-type` attribute is chosen **at declaration time**; you cannot convert an existing `classic` queue to `quorum` by calling `queueDeclare` again with the same name and a new map. A deliberate migration plan is needed if you want to change queue types.

Other `arguments` such as TTL or dead-letter settings can be configured at creation time, but RabbitMQ recommends preferring **policies** for operational parameters that may need to change later. For example, hardcoding `x-message-ttl` in source code may require modifying the application to change it later and cause conflicts on redeclaration. However, `x-queue-type` cannot be set via a policy.

### Server-Named Temporary Queues

When an application only needs to receive notifications while connected, you can create a temporary queue:

```java
String temporaryQueue = channel.queueDeclare().getQueue();
System.out.println("Temporary queue: " + temporaryQueue);
```

The no-argument `queueDeclare()` creates a **non-durable, exclusive, auto-delete** queue with a broker-generated name (e.g., `amq.gen-...`). This is an appropriate choice for a private notification session, not for work that must survive restarts. Avoid assigning fixed names to exclusive queues unnecessarily, as race conditions can easily occur during reconnects.

## 6. Creating Bindings with `queueBind`

After declaring the exchange and queue, create the routing relationship:

```java
channel.queueBind(String queue,
                  String exchange,
                  String routingKey);
```

**Important parameter order:** `queue` comes first, `exchange` comes second. For example:

```java
channel.queueBind("billing.orders", "orders.events", "orders.created");
channel.queueBind("billing.orders", "orders.events", "orders.paid");
channel.queueBind("analytics.orders", "orders.events", "orders.#");
```

With a `TOPIC` exchange, each routing key is split into words by dots:

- `*` matches **exactly one** word: `orders.*` matches `orders.created`, but not `orders.eu.created`.
- `#` matches **zero or more** words: `orders.#` matches `orders`, `orders.created`, `orders.eu.created`.
- A pattern without wildcards, such as `orders.paid`, matches that exact routing key.

Routing results from the three bindings above:

| Published Routing Key | `billing.orders` | `analytics.orders` | Explanation |
| --- | :---: | :---: | --- |
| `orders.created` | Yes | Yes | Exact match for `orders.created` and pattern `orders.#` |
| `orders.paid` | Yes | Yes | Exact match for `orders.paid` and pattern `orders.#` |
| `orders.cancelled` | No | Yes | Matches only `orders.#` |
| `inventory.updated` | No | No | Matches no bindings |

A message can be routed to **multiple queues**; each queue maintains independent consumption progress and acknowledgements. Within a single queue with multiple competing consumers, messages are distributed according to the queue consumer model rather than automatically duplicating a copy for each consumer.

With `FANOUT`, `channel.queueBind(queueName, fanoutExchange, "")` is commonly used: the routing key argument is passed but ignored. With `HEADERS`, the Java Client has an overload accepting `Map<String, Object> arguments` to express header matching conditions such as `x-match=all` or `x-match=any`.

> A binding applies to messages **published after** the binding exists. If an exchange previously received messages that were not routed to any queue, adding a binding later will not retroactively recover missed messages.

### Default Exchange: Special Case Requiring No Explicit Binding

RabbitMQ always has a **default exchange** named with the empty string (`""`) of type `direct`. When a queue is created, the broker automatically binds it to the default exchange with a routing key equal to the **queue name**:

```java
channel.queueDeclare("demo.tasks", true, false, false, null);

// Publish via the default exchange, with routing key equal to the queue name.
channel.basicPublish("", "demo.tasks", null,
        "hello".getBytes(java.nio.charset.StandardCharsets.UTF_8));
```

This is a convenient approach for a simple task queue. Do not call `exchangeDeclare("", ...)` to create the default exchange, and do not manually `queueBind` to it. When multiple routing rules across services are needed, declare a dedicated named exchange such as `orders.events`.

## 7. Complete Example: Deploying an Order Topology

The following `OrderTopologyBootstrap.java` file can be run in a Java project with the RabbitMQ Java Client added. The program creates **one topic exchange**, **two quorum queues**, and **three bindings**.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.Map;

public class OrderTopologyBootstrap {
    private static final String EXCHANGE = "orders.events";
    private static final String BILLING_QUEUE = "billing.orders";
    private static final String ANALYTICS_QUEUE = "analytics.orders";

    public static void main(String[] args) throws Exception {
        String uri = System.getenv().getOrDefault(
                "RABBITMQ_URI",
                "amqp://guest:guest@localhost:5672/%2F"); // vhost "/"

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // 1) Producers will send events to this topic exchange.
            channel.exchangeDeclare(EXCHANGE, BuiltinExchangeType.TOPIC, true);

            // 2) Create two durable queues with quorum type from the start.
            Map<String, Object> queueArgs = Map.of("x-queue-type", "quorum");
            channel.queueDeclare(BILLING_QUEUE, true, false, false, queueArgs);
            channel.queueDeclare(ANALYTICS_QUEUE, true, false, false, queueArgs);

            // 3) Billing receives two event types needed to create/update invoices.
            channel.queueBind(BILLING_QUEUE, EXCHANGE, "orders.created");
            channel.queueBind(BILLING_QUEUE, EXCHANGE, "orders.paid");

            // 4) Analytics receives all events in the orders domain.
            channel.queueBind(ANALYTICS_QUEUE, EXCHANGE, "orders.#");

            System.out.println("Created/verified exchange: " + EXCHANGE);
            System.out.println("Created/verified queues: "
                    + BILLING_QUEUE + ", " + ANALYTICS_QUEUE);
            System.out.println("Created/verified 3 bindings");
        }
    }
}
```

**How to run:** Start RabbitMQ, install the `com.rabbitmq:amqp-client` dependency, and compile/run the class with your project's build tool. The `RABBITMQ_URI` variable allows specifying the actual host, credentials, and vhost, for example `amqps://user:password@rabbitmq.example:5671/my-vhost` when TLS is appropriately configured. The default URI in the example is local and uses vhost `/`, encoded as `%2F`.

After the program finishes, closing the connection **does not delete** the two quorum queues or the durable exchange. Running the same code again against the same vhost verifies the structure if the attributes match the existing resources.

**Note when using an existing environment:** If `billing.orders` or `analytics.orders` was already created as `classic`, the bootstrap code will not silently convert them to `quorum`; RabbitMQ may return `PRECONDITION_FAILED`. When practicing, use a dedicated vhost or dedicated resource names prepared in advance to avoid accidentally affecting queues serving business workloads.

## 8. Test Publishing and Inspecting Message Routing

After the bootstrap completes, a producer can send an event with routing key `orders.created`:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;

byte[] payload = "{\"orderId\":\"O-1001\",\"event\":\"created\"}"
        .getBytes(StandardCharsets.UTF_8);

AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
        .contentType("application/json")
        .deliveryMode(2) // persistent
        .build();

// `channel` is an open channel connected to the same vhost where topology was declared.
channel.confirmSelect();
channel.basicPublish(
        "orders.events",
        "orders.created",
        properties,
        payload);
channel.waitForConfirmsOrDie(5_000);
```

With the topology from section 7, **both `billing.orders` and `analytics.orders` receive a copy of the message**. If published with routing key `orders.cancelled`, only `analytics.orders` receives it.

In the example, `deliveryMode(2)` marks the message as persistent, `contentType("application/json")` describes the JSON payload, and `confirmSelect()`/`waitForConfirmsOrDie(...)` uses publisher confirms to verify that the broker processed the publish. This is a minimal check; real systems must also handle connection failures, retries with idempotency, and unroutable messages. **A publisher confirm alone does not prove the message reached the intended queue**; you must observe routing or use `mandatory=true` with a mechanism to handle returned messages when no route exists.

To inspect via the RabbitMQ Management UI:

1. Open **Exchanges** and find `orders.events`; verify `type=topic`, `durable=true`.
2. Open **Queues and Streams**; verify `billing.orders` and `analytics.orders` have type **quorum** and are durable.
3. Open the `orders.events` exchange and check the **Bindings** section: `orders.created`, `orders.paid`, and `orders.#` point to the correct queues.
4. Publish a test message; observe `Ready` / total message counts in each queue when no consumer is active. If a consumer is running, the message may be picked up immediately, so `Ready` may not increase.

You can list resources using `rabbitmqctl list_exchanges`, `rabbitmqctl list_queues`, and `rabbitmqctl list_bindings` on a machine with broker administration privileges. With multiple vhosts, always specify the correct vhost when inspecting.

## 9. Passive Declaration: Check Existence Without Creating

When a service is only allowed to **use existing topology** and should not modify topology itself, it can perform a passive check:

```java
channel.exchangeDeclarePassive("orders.events");
channel.queueDeclarePassive("billing.orders");
```

`exchangeDeclarePassive` and `queueDeclarePassive` **do not create** missing resources. If a resource does not exist, the broker returns `404 NOT_FOUND` and **closes the channel**. After this error, you must open a new channel for subsequent operations; do not continue using the closed channel.

Passive commands are useful for catching deployment errors early, but they primarily verify **existence** and do not replace full verification of all exchange, queue, and binding attributes. If you need to inspect permissions, queue types, bindings, or effective configuration, combine them with the Management API / appropriate administrative tools.

## 10. Common Issues During Redeclaration

### 10.1. `406 PRECONDITION_FAILED`: Same Name, Different Attributes

For example, the existing queue is quorum/durable, while another piece of code runs:

```java
// Illustrating an incorrect case: definition does not match the existing queue.
channel.queueDeclare("billing.orders", false, false, false, null);
```

RabbitMQ compares mandatory attributes and various immutable queue arguments. If incompatible, the broker closes the channel with `PRECONDITION_FAILED`. **Do not automatically delete the queue** to "fix" this error: deletion can lose messages and disrupt consumers. First determine the correct configuration, topology owner, data impact, and migration plan if needed.

### 10.2. `404 NOT_FOUND`: Exchange or Queue Does Not Exist

Binding requires both the source exchange and target queue to exist. Publishing to a non-existent exchange also causes a channel error. Verify the bootstrap order (exchange, queue, then binding), vhost, and resource names. If the error closes the channel, create a **new channel** after resolving the root cause.

### 10.3. `403 ACCESS_REFUSED`: Missing Permissions

Declaring exchanges/queues and creating bindings require appropriate permissions on the resources and vhost. An account allowed only to publish is not necessarily allowed to declare new resources. Check `configure`, `write`, and `read` permissions for each operation; in production, topology creation permissions can be separated from message send/receive permissions.

### 10.4. Publish Succeeds but Queue Does Not Receive the Message

Common causes: wrong exchange; routing key does not match bindings; operating in the wrong vhost; queue not bound; or a consumer picked up the message too quickly to be seen in `Ready` metrics. Check from exchange name → binding key → queue → consumer, then use a test message with a unique ID to trace it.

If a message is **unrouted**, by default the broker may drop it and the producer will not know which queue was missing. For applications that must not silently drop events, consider `mandatory=true` with a return listener callback or configuring an **alternate exchange**. Do not confuse publisher confirm with confirmation that the message was routed.

### 10.5. Connected Successfully but Topology Is Not Visible

A common cause is using the wrong vhost. The `orders.events` exchange in vhost `/` is independent of an exchange with the same name in vhost `orders-dev`. Check `RABBITMQ_URI`, login credentials, and the vhost filter in the Management UI before concluding that the declaration failed.

## 11. Key Decisions When Designing Topology

| Requirement | Choice | Reason |
| --- | --- | --- |
| Each event type has its own consumers | `TOPIC` + pattern-based bindings | Producers do not need to know target queue names |
| Broadcast notifications to all receiving groups | `FANOUT` + one queue per group | Each group has its own consumption stream |
| Route by exact value | `DIRECT` | Concise, easy-to-control rules |
| Critical tasks must survive restarts | Durable exchange + durable queue, consider quorum | Reduces risk of losing topology / data when properly configured |
| Queue needed only during the connection session | Server-named `queueDeclare()` | No manual name or lifecycle management needed |
| Need to change TTL or DLX during operations | RabbitMQ policy | Reduces conflicts between dynamic config and deployed code |
| Multiple microservices starting concurrently | Define a consistent topology contract | Prevents naming conflicts and mismatched attribute declarations |

### Who Owns the Topology?

There are two common approaches:

**Applications declare at startup.** Suitable for small, clear topologies and resources owned by the application. With consistent attributes, declarations are idempotent across restarts. In return, each application needs declaration permissions and must keep names, exchange types, queue types, and `arguments` consistent.

**Deployment/admin tools pre-declare topology.** Suitable for multiple development teams, strict permission boundaries, or controlled topology migrations. Consumers can verify existence via passive declaration and only hold permissions needed to work with messages.

In both cases, store topology definitions in source code or version-controlled configuration, with clear documentation of exchanges, queues, binding keys, queue types, and owners. Do not treat a successful `queueDeclare` as proof that the system has validated the entire business flow.

### Topology Recovery After Connection Loss

The RabbitMQ Java Client has **automatic connection recovery** and **topology recovery** enabled by default in modern versions. For long-lived, open connections, the client can recover exchanges, queues, and bindings declared over that connection after a network outage.

However, topology recovery **does not replace bootstrap or migration**: a newly created connection does not know about resources declared by other programs; an incompatible declaration causing a channel error is not something connection recovery fixes automatically. If you close the connection right after bootstrap as in section 7's example, there is also no live connection remaining to perform recovery.

## 12. Guided Practice

**Context:** Newly created orders must be processed by both billing and analytics; cancelled orders only need to be recorded by analytics. The operations team wants a durable and easily verifiable structure.

1. Create a dedicated test vhost (if permitted), configure `RABBITMQ_URI`, and run `OrderTopologyBootstrap` from section 7. Inspect the two queues and three bindings.
2. Re-run the bootstrap without changing attributes. Observe that existing resources are re-verified and no duplicate queues appear.
3. Send `orders.created`, `orders.paid`, and `orders.cancelled` sequentially; verify which queues receive them against the table in section 6.
4. Send `inventory.updated` to `orders.events` and explain why no queue receives it, even though the exchange exists.
5. Create a temporary queue using `channel.queueDeclare().getQueue()`, bind it to a test fanout exchange, and then close the connection to observe the queue lifecycle.
6. In the test vhost, intentionally redeclare an existing queue with a different `durable` attribute; observe `406 PRECONDITION_FAILED` and the channel closing. **Do not perform this step on production queues.**
7. Modify the code to run `queueDeclarePassive` on a non-existent queue; observe `404 NOT_FOUND`, then open a new channel when continuing.

**Completion criteria:** You can point out in the Management UI where exchanges, queues, and bindings are declared; accurately predict which messages go to which queues; and explain the errors that occur when `queueDeclare` is incompatible with an existing resource.

## 13. Self-Check Questions

1. Does changing the routing key when publishing cause RabbitMQ to automatically create a new binding? Why or why not?
2. Why can a topic exchange with two different bindings send the same message into two queues?
3. How do `orders.*` and `orders.#` differ when a message has routing key `orders.eu.created`?
4. Does closing the connection after declaring a `durable=true` queue delete the queue? Under what circumstances can a queue be deleted when closing a connection?
5. Why can't a `classic` queue become a `quorum` queue by redeclaring it with the same name?
6. When `queueDeclarePassive` reports that a queue does not exist, should you continue using that same channel?
7. If `basicPublish` receives a publisher confirm, can you conclude with certainty that the message arrived in `billing.orders`? What else must be checked?
8. When managing TTL/DLX for many queues, why is a policy usually more flexible than hardcoding `x-arguments` in Java?

## References

- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): creating connections/channels, declaring topology, and connection/topology recovery.
- [RabbitMQ Java Client `Channel` Javadoc](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): signatures for `exchangeDeclare`, `queueDeclare`, `queueBind`, and passive declarations.
- [RabbitMQ Tutorials — Publish/Subscribe (Java)](https://www.rabbitmq.com/tutorials/tutorial-three-java): exchanges, temporary queues, bindings, and the default exchange.
- [RabbitMQ Docs — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange types, routing, bindings, durability, and default exchange.
- [RabbitMQ Docs — Queues](https://www.rabbitmq.com/docs/queues): queue attributes, redeclaration, and `PRECONDITION_FAILED` errors.
- [RabbitMQ Docs — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): using `x-queue-type=quorum` and supported attributes.
- [RabbitMQ Docs — Policies](https://www.rabbitmq.com/docs/policies): managing dynamically changeable queue/exchange configurations.

**Key takeaway:** Exchanges define *how routing works*, queues define *where messages are held*, and bindings define *the connections between them*. Declaring the right topology from the start helps decouple producer and consumer responsibilities, simplifies scaling, and prevents errors during redeployments.
