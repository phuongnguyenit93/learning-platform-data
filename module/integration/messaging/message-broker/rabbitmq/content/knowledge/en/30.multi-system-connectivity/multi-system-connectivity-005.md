# Shovel and Message Forwarding Between Endpoints

## Lesson Objectives

After this lesson, you will be able to:

1. Explain that RabbitMQ **Shovel** is a **unidirectional** message-forwarding worker that consumes from a source and republishes to a destination, not intra-cluster replication.
2. Distinguish **dynamic Shovel**, **static Shovel**, queue-to-queue, queue-to-exchange, and Shovel vs. Federation.
3. Properly configure `src-uri`, `dest-uri`, vhost, protocol, `src-queue`/`src-exchange`, `dest-queue`/`dest-exchange`, routing keys, and predeclared topology.
4. Compare `ack-mode=on-confirm`, `on-publish`, and `no-ack`; explain the duplicate window even when publisher confirms are enabled.
5. Create a dynamic Shovel forwarding events between two RabbitMQ brokers using `rabbitmqctl`/Management API and Java Client/Spring AMQP.
6. Design accounts, TLS, and monitoring on both source and destination; handle reconnects, one-shot migrations, at-least-once delivery, and unroutable destinations.
7. Write an integration test matrix proving messages arrive at the destination queue, survive network failures, and remain idempotent under redelivery.

This lesson belongs to the **Multi-System Connectivity** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The module focuses on building asynchronous messaging systems with RabbitMQ using exchanges, queues, bindings, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations. Shovel is especially useful when **two systems do not share a RabbitMQ cluster** or need to forward messages across different vhosts and AMQP endpoints.

> **Scope:** References RabbitMQ 4.x as of November 2026, where dynamic Shovel is the recommended model. RabbitMQ **4.2+** also supports `local` sources when data resides in the same cluster hosting the Shovel. Primary examples use **AMQP 0-9-1** between two brokers so learners can apply them directly with RabbitMQ Java Client and Spring AMQP.

## 1. How Does Shovel Forward Messages?

A Shovel worker runs this cycle:

1. Connects to source and destination using the declared endpoints and protocols.
2. Consumes messages from a **source queue**. If configured with a source exchange, Shovel can automatically create an **exclusive queue** and binding to subscribe.
3. Republishes messages to a destination queue or exchange.
4. Depending on `ack-mode`, ACKs the source message immediately upon receipt, after publish, or after **destination confirm**.
5. On disconnect, waits `reconnect-delay` and attempts to reconnect; under an appropriate ack mode, unACKed messages can be redelivered.

~~~mermaid
flowchart LR
    P["Producer A"] --> X{"source.orders.x"}
    X -->|"order.created"| Q[("source.orders.transfer.q")]
    Q -->|"consume"| SH["Shovel worker<br/>unidirectional A → B"]
    SH -->|"republish"| DX{"destination.orders.x"}
    DX -->|"order.created"| DQ[("destination.orders.q")]
    DQ --> C["Consumer B"]
    DX -. "publisher confirm" .-> SH
    SH -. "source ACK after confirm" .-> Q
~~~

Shovel does **not** transform JSON structures, validate business rules, call REST endpoints, or write to databases by default. If you need PII redaction, digital signing, or schema transformation, build a separately tested **integration service** instead of expecting Shovel to do it.

### Move vs. Copy/Fan-out

With a source queue and `on-confirm`, Shovel **ACKs the source queue** after the destination confirms: the message is considered consumed from the source queue. If Shovel and an application consumer **both read from the same queue**, they become **competing consumers**; each message does not automatically go to both.

When an application on broker A also needs to process the event, create **two queues** with matching bindings:

~~~mermaid
flowchart TD
    X{"source.orders.x"} -->|"order.created"| QA[("orders.local-processing.q")]
    X -->|"order.created"| QB[("orders.bridge-transfer.q")]
    QA --> LA["App A"]
    QB --> SH["Shovel to broker B"]
    SH --> DB[("orders.inbound.q")]
    DB --> LB["App B"]
~~~

**Rule:** to ensure Shovel receives **every event**, use a **dedicated durable source queue** bound to the source exchange, never sharing a queue with another app consumer.

## 2. When to Choose Shovel, Federation, Cluster, or Integration Code?

| Need | Typically Suitable Tool | Reason |
| --- | --- | --- |
| Move backlog from cluster A to cluster B | **Shovel** | Controlled consume and republish, supports one-shot |
| Continuously forward events between two vhosts | **Shovel** | Separate source/destination URIs |
| Connect brokers across different network zones | **Shovel** or Federation | Does not require a WAN-stretched cluster |
| Pull only when upstream has no local consumers | **Queue Federation** | Conditional pull semantics, unlike unconditional Shovel |
| Deliver events to multiple independent consumers at each site | Exchange Federation or dedicated source queues + Shovels | Choose by routing/fan-out and ownership model |
| Replicate queue with majority inside one cluster | **Quorum queue/stream replication** | Data replication, not consume/republish |
| Replay history by offset for multiple readers | **Stream** | Queue Shovels do not create replayable logs |
| Transform payloads, call DB/HTTP, complex business logic | **Integration service** | Needs code/transactions/validation |
| Bidirectional sync between A and B | Custom business design with dedup/loop prevention | Two opposing Shovels can loop |

**Shovel moves messages unconditionally in one direction.** Queue Federation works differently: per RabbitMQ docs, Queue Federation pulls from upstream only when upstream lacks local consumers per its semantics. Shovel simply watches the source queue and consumes whenever messages exist. Do not design symmetric bidirectional Shovels if the destination routes back to the source.

~~~mermaid
flowchart LR
    A[("Queue A")] --> S1["Shovel A → B"]
    S1 --> B[("Queue B")]
    B -. "If Shovel B → A routes back" .-> S2["Shovel B → A"]
    S2 -. "Continuous loop" .-> A
~~~

## 3. Three Source Acknowledgement Modes Determine Risk

| `ack-mode` | When Is Source ACKed? | Consequence |
| --- | --- | --- |
| **`on-confirm`** *(default)* | After destination broker **publisher-confirm ACKs** publish | Safest of the three for at-least-once; duplicates possible |
| `on-publish` | After Shovel **sends publish** to destination, before confirm | Has a data-loss window if network/destination fails |
| `no-ack` | Upon receiving source delivery via automatic ACK | Faster, but can lose messages immediately if Shovel crashes |

### The `on-confirm` Flow

~~~mermaid
sequenceDiagram
    participant A as Source queue
    participant S as Shovel
    participant B as Destination broker
    A->>S: Deliver evt-1001 (unacked)
    S->>B: Publish evt-1001
    B-->>S: Publisher confirm ACK
    S-->>A: Source ACK
    Note over A,B: Destination confirm precedes source ACK
~~~

`on-confirm` reduces message loss across supported network/broker errors, **without creating a distributed transaction** between source ACK and destination publish. There is a window after broker B accepts the event where the ACK back to broker A is lost:

~~~mermaid
sequenceDiagram
    participant A as Source A
    participant S as Shovel
    participant B as Destination B
    A->>S: Deliver eventId=evt-1001
    S->>B: Publish evt-1001
    B-->>S: Confirm ACK
    Note over S: Source connection drops before ACK
    S-xA: Source ACK lost
    A->>S: Redeliver evt-1001
    S->>B: Publish evt-1001 again
    Note over B: Possible duplicate with same eventId
~~~

**At-least-once is not exactly-once.** Producers must preserve a stable `eventId` on retry; Shovel transfers messages without guaranteeing single delivery; destination consumers need an idempotency table/unique constraint and must ACK only after the business transaction commits.

### Publisher Confirm Differs from Routing and Consumer ACK

When Shovel publishes to a **destination exchange**, the broker can confirm ACK even when **no queue binding receives the message**. `ack-mode=on-confirm` then proves only that the destination broker handled the publish at the protocol level, **not that the message reached a queue**.

Therefore, verify exchanges/routing keys/bindings against a real broker, or target an existing `dest-queue` when forwarding directly to a fixed queue. Neither proves the business consumer has committed its database.

## 4. Dynamic vs. Static Shovels

| Characteristic | **Dynamic Shovel** | Static Shovel |
| --- | --- | --- |
| Definition | Runtime parameter, named and scoped to a vhost | Broker's `advanced.config` file |
| Create/edit/delete | No RabbitMQ node restart needed | Updating config/restart as required |
| Tooling | `rabbitmqctl set_parameter`, `rabbitmqadmin`, HTTP API, UI | Config-file management tools |
| Exportable in definitions | Yes, stored as metadata in schema database | Not part of runtime parameter export mechanism |
| Best suited for | Long-running bridges and one-shot migrations | Infrastructures managed strictly via static config files |

RabbitMQ recommends preferring **dynamic Shovel** in most cases. On a hosting cluster, a dynamic Shovel's runtime definition exists across relevant nodes, yet **only one Shovel instance runs** at a time. If the node hosting the worker fails, it can be restarted on another node **that has the plugin enabled and valid network/auth access**.

### Enabling the Plugin

~~~bash
# Administrative operation on the hosting broker/cluster.
rabbitmq-plugins enable rabbitmq_shovel

# Also needed to manage/monitor Shovels in the Management UI.
rabbitmq-plugins enable rabbitmq_shovel_management

rabbitmq-plugins list -E
~~~

`rabbitmq_shovel` performs the transfers. `rabbitmq_shovel_management` adds UI/API monitoring and management. Enabling plugins **creates no workers** until a Shovel configuration exists.

### Source and Destination Protocols

| Type | Configuration | Notes |
| --- | --- | --- |
| AMQP 0-9-1 | `src-protocol=amqp091`, `dest-protocol=amqp091` | Uses `src-queue`, `dest-queue`, exchange/key, AMQP vhost URI |
| AMQP 1.0 | `src-protocol=amqp10`, `dest-protocol=amqp10` | Uses `src-address`/`dest-address`, different URI rules from 0-9-1 |
| Local, from RabbitMQ 4.2 | `src-protocol=local` or endpoint-specific local type | Uses internal APIs within the **same hosting cluster** instead of client connections on the local end |

Shovel can bridge AMQP 0-9-1 and AMQP 1.0 with **different protocols on each side**. However, you cannot just swap the protocol name and keep old keys: AMQP 1.0 uses link addresses and different URI rules, requiring testing on the exact broker/version.

## 5. Choosing Source and Destination by Topology

### `src-queue`: Durable Backlog Support

~~~json
{"src-protocol":"amqp091","src-queue":"orders.bridge.q"}
~~~

The source is a fixed-name queue. If the destination goes offline, unACKed messages remain in the source queue for forwarding upon reconnect. This is why a **dedicated durable queue** is usually the safest choice for critical bridges.

**Caution:** if Shovel auto-declares a missing source queue, it can default to creating a **durable classic queue**. If you want a quorum queue, pre-provision it with `x-queue-type=quorum` and set `src-predeclared=true`, or configure `src-queue-args` appropriately. Do not let Shovel create a classic queue first and trigger `PRECONDITION_FAILED` when deploying quorum.

### `src-exchange`: Subscribing via a Temporary Queue

~~~json
{
  "src-protocol": "amqp091",
  "src-exchange": "orders.events.x",
  "src-exchange-key": "order.*"
}
~~~

Shovel creates an **exclusive queue** bound to the source exchange. This works when you only want **new publishes while Shovel is online**, not backlog migration: when the temporary queue does not yet exist or disappears while offline, events published during that gap are not retained for Shovel.

**To avoid losing backlog while Shovel is offline:** explicitly create a durable source queue, bind the exchange to it, and configure `src-queue`.

### `dest-queue`: Directly to a Target Queue

~~~json
{"dest-protocol":"amqp091","dest-queue":"orders.inbound.q"}
~~~

Shovel publishes via the **default exchange** using the destination queue name as the routing key. If the queue does not exist and predeclared is not set, Shovel can declare a durable classic queue. The destination user needs **write on `amq.default`** to publish, plus `configure` if Shovel declares the queue itself.

### `dest-exchange`: Letting the Destination Broker Route

~~~json
{
  "dest-protocol": "amqp091",
  "dest-exchange": "orders.events.x",
  "dest-exchange-key": "order.created"
}
~~~

The destination exchange **must already exist**; Shovel does not auto-declare an exchange simply because `dest-exchange` is set. Omitting `dest-exchange-key` preserves the original routing key. The destination account needs **write on this exchange**, and proper bindings must lead to business queues.

| Source | Destination | Meaning |
| --- | --- | --- |
| `src-queue` | `dest-queue` | Queue-to-queue; good for backlog/migration |
| `src-queue` | `dest-exchange` | Feeds destination event bus; routing/fan-out via bindings |
| `src-exchange` | `dest-queue` | Subscribes via temporary queue; no durable backlog by default |
| `src-exchange` | `dest-exchange` | Forwards live publishes; must prevent message loops |

## 6. Key Configuration Fields

| Option | Purpose | Remember |
| --- | --- | --- |
| `src-uri` / `dest-uri` | Source and destination connection URIs | Can be a string or a list of endpoint URIs |
| `src-protocol` / `dest-protocol` | Protocol per side | AMQP 0-9-1, AMQP 1.0, and local depending on version |
| `src-queue` / `src-exchange` | Where messages are read | Do not set both simultaneously |
| `dest-queue` / `dest-exchange` | Where messages are republished | Do not set both simultaneously |
| `src-predeclared` / `dest-predeclared` | Expect existing queues; do not auto-declare | Useful for least privilege and quorum/stream queue types |
| `ack-mode` | Source ACK ordering | Prefer `on-confirm` |
| `src-prefetch-count` | Unacked source in-flight count | Default 1000; cap based on RAM/WAN latency |
| `reconnect-delay` | Seconds to wait before reconnect | Default 1 second |
| `src-delete-after` | Delete Shovel after N messages or `queue-length` | For one-shot migrations |
| `src-delete-after-duration` | Delete Shovel after a number of seconds | Not a message TTL |
| `dest-exchange-key` | Override destination routing key | Requires matching destination binding |
| `dest-add-forward-headers` | Add `x-shovelled` metadata | Helps trace transfers |
| `dest-publish-properties` | Override selected properties | Does not support arbitrary custom headers this way |

**Note:** `reconnect-delay` and `src-delete-after-duration` are measured in **seconds**, unlike `x-message-ttl` in milliseconds. Configuring prefetch or message counts does not provide exact per-second rate limiting.

## 7. Two-Broker Lab Architecture

Example with broker A holding Orders events and broker B processing Inventory:

~~~mermaid
flowchart LR
    PA["Orders Publisher"] --> XA{"Broker A: source.orders.x"}
    XA -->|"order.created"| QA[("Broker A: source.orders.transfer.q")]
    QA --> SH["Dynamic Shovel A → B<br/>on-confirm"]
    SH --> QB[("Broker B: destination.orders.inbound.q")]
    QB --> CB["Inventory Consumer"]
~~~

| Parameter | Source A | Destination B |
| --- | --- | --- |
| Example internal host | `rabbit-a.internal` | `rabbit-b.internal` |
| Vhost | `bridge-src` | `bridge-dst` |
| Exchange | `source.orders.x` (direct) | Uses default exchange when targeting a queue directly |
| Queue | `source.orders.transfer.q` | `destination.orders.inbound.q` |
| Shovel user | `shovel_src` | `shovel_dst` |
| Minimal data-plane permissions | `read` on source queue | `write` on `amq.default` |
| Broker storage | Durable source queue | Durable destination queue |

These hostnames are **hypothetical lab names**; replace them with actual container network/DNS addresses. If Shovel runs inside container A, `localhost` refers to A, not container B.

### 7.1. Permissions on Both Ends

After creating both vhosts and both users with admin tools, run:

~~~bash
# Run on RabbitMQ A, after creating shovel_src.
rabbitmqctl set_permissions -p bridge-src shovel_src \
  '^$' '^$' '^source\.orders\.transfer\.q$'

# Run on RabbitMQ B, after creating shovel_dst.
rabbitmqctl set_permissions -p bridge-dst shovel_dst \
  '^$' '^amq\.default$' '^$'
~~~

The three regexes follow **configure, write, read** order. These are permissions for the two users **Shovel uses to open AMQP connections**. The operator creating the Shovel via Management API separately needs the `policymaker` tag or appropriate admin rights in the hosting vhost.

Because source and destination queues are pre-provisioned, we set `src-predeclared=true` and `dest-predeclared=true` so Shovel needs no `configure` permission. **Never grant `.* .* .*`** or administrator tags to runtime users to hide topology declaration errors.

### 7.2. Dynamic Shovel Definition

~~~json
{
  "src-protocol": "amqp091",
  "src-uri": "amqps://shovel_src:URL_ENCODED_SRC_SECRET@rabbit-a.internal:5671/bridge-src",
  "src-queue": "source.orders.transfer.q",
  "src-predeclared": true,
  "src-prefetch-count": 100,
  "dest-protocol": "amqp091",
  "dest-uri": "amqps://shovel_dst:URL_ENCODED_DST_SECRET@rabbit-b.internal:5671/bridge-dst",
  "dest-queue": "destination.orders.inbound.q",
  "dest-predeclared": true,
  "ack-mode": "on-confirm",
  "reconnect-delay": 5,
  "dest-add-forward-headers": true
}
~~~

This sample has **secret placeholders**, not a ready-to-run command. In production, substitute placeholders via a secure secrets process, percent-encode URI components, configure TLS CA/server certificate verification, and restrict access to viewing/exporting definitions. **Never put real passwords in Git, CI logs, shell history, or tickets.**

A dynamic Shovel has a name and a **hosting** vhost. For vhost `bridge-src`:

~~~text
rabbitmqctl set_parameter -p bridge-src shovel orders-a-to-b '<SHOVEL_JSON>'
~~~

This is template syntax: `<SHOVEL_JSON>` must be replaced with valid single-line JSON. **Do not execute the command with the placeholder**. The Shovel is named `orders-a-to-b`; its destination can still reside in vhost `bridge-dst` of another cluster.

### 7.3. Loopback Lab CLI Example on a Single Node

If you only have one local RabbitMQ node with queues `source-queue` and `target-queue` in default vhost `/`:

~~~bash
rabbitmqctl set_parameter -p / shovel local-move \
  '{"src-protocol":"amqp091","src-uri":"amqp://","src-queue":"source-queue","dest-protocol":"amqp091","dest-uri":"amqp://","dest-queue":"target-queue","ack-mode":"on-confirm"}'
~~~

This command follows RabbitMQ Dynamic Shovel syntax; source/destination queues must exist or be validly created by Shovel under its permissions. URIs omitting userinfo in this **loopback lab** use the default `guest` account; never use `guest` from remote hosts or in production.

### 7.4. Management HTTP API

~~~http
PUT /api/parameters/shovel/bridge-src/orders-a-to-b
Content-Type: application/json

{
  "value": {
    "src-protocol": "amqp091",
    "src-uri": "amqps://shovel_src:SRC_SECRET@rabbit-a.internal:5671/bridge-src",
    "src-queue": "source.orders.transfer.q",
    "src-predeclared": true,
    "dest-protocol": "amqp091",
    "dest-uri": "amqps://shovel_dst:DST_SECRET@rabbit-b.internal:5671/bridge-dst",
    "dest-queue": "destination.orders.inbound.q",
    "dest-predeclared": true,
    "ack-mode": "on-confirm"
  }
}
~~~

This is an **illustrative request body**, not runnable until placeholders are replaced. The API caller needs runtime parameter admin permissions (e.g., `policymaker` tag). Management UI can provide **Admin → Shovel Management → Add a new shovel** when the corresponding plugin is enabled.

## 8. Complete Java Example to Verify Message Transfer

Shovel is a broker-side worker, so **the Java application does not write its own consume-A-then-publish-B loop**. The following snippets provision topology and verify end-to-end delivery.

### 8.1. Provisioner Declaring Resources Before Enabling Shovel

Create `BridgeTopologyProvisioner.java`; requires dependency `com.rabbitmq:amqp-client`. Each side uses **provisioning credentials** (with configure rights on exact resources), separate from the read/write-only Shovel users.

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class BridgeTopologyProvisioner {
    static final String SOURCE_EXCHANGE = "source.orders.x";
    static final String SOURCE_QUEUE = "source.orders.transfer.q";
    static final String DEST_QUEUE = "destination.orders.inbound.q";

    static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "Missing environment variable: " + key);
        }
        return value;
    }

    static ConnectionFactory factory(
            String host, String vhost,
            String user, String password) {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(required(host));
        factory.setVirtualHost(required(vhost));
        factory.setUsername(required(user));
        factory.setPassword(required(password));
        return factory;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory source = factory(
            "SOURCE_HOST", "SOURCE_VHOST",
            "SOURCE_PROVISION_USER", "SOURCE_PROVISION_PASSWORD");
        ConnectionFactory destination = factory(
            "DEST_HOST", "DEST_VHOST",
            "DEST_PROVISION_USER", "DEST_PROVISION_PASSWORD");

        try (Connection connection =
                 source.newConnection("source-topology-provision");
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                SOURCE_EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                SOURCE_QUEUE, true, false, false, null);
            channel.queueBind(
                SOURCE_QUEUE, SOURCE_EXCHANGE, "order.created");
        }

        try (Connection connection =
                 destination.newConnection("dest-topology-provision");
             Channel channel = connection.createChannel()) {
            channel.queueDeclare(
                DEST_QUEUE, true, false, false, null);
        }
        System.out.println("Source and destination topology ready");
    }
}
~~~

To make the destination a **quorum queue**, pass `Map.of("x-queue-type","quorum")` when declaring and ensure broker B is a cluster with appropriate replica count. A quorum queue on a single-node broker does not prove high availability.

**Security note:** this example configures only host, vhost, and credentials for clarity; in TLS environments, configure `ConnectionFactory` for `amqps`/TLS, CA, and hostname verification. Never use admin accounts for runtime publishers/consumers. If a queue already exists with mismatched type/durability/arguments, RabbitMQ may return `PRECONDITION_FAILED`; perform a proper migration rather than deleting data-bearing queues just to make the exercise run.

### 8.2. Publisher on A Preserving `eventId` and Using Publisher Confirms

Create `BridgeSourcePublisher.java`:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;

public final class BridgeSourcePublisher {
    public static void main(String[] args) throws Exception {
        // When retrying the same event due to UNKNOWN outcome, reuse eventId.
        String eventId = args.length == 1
            ? args[0] : UUID.randomUUID().toString();

        ConnectionFactory factory = BridgeTopologyProvisioner.factory(
            "SOURCE_HOST", "SOURCE_VHOST",
            "SOURCE_PUBLISH_USER", "SOURCE_PUBLISH_PASSWORD");

        try (Connection connection =
                 factory.newConnection("orders-source-publisher");
             Channel channel = connection.createChannel()) {
            channel.confirmSelect();
            AtomicReference<String> returned = new AtomicReference<>();
            channel.addReturnListener(result ->
                returned.set(result.getReplyText()));

            // Lab: ID generated by app only. Production should use
            // a serializer and schema validation instead of JSON string concatenation.
            String body = "{\"eventId\":\"" + eventId
                + "\",\"orderId\":\"ORD-42\",\"schemaVersion\":1}";

            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("application/json")
                    .deliveryMode(2)
                    .headers(Map.of("eventType", "OrderCreated"))
                    .build();

            channel.basicPublish(
                "source.orders.x", "order.created",
                true, // mandatory: ask for return if unroutable
                properties,
                body.getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(10_000);
            if (returned.get() != null) {
                throw new IllegalStateException(
                    "Source publish was returned: " + returned.get());
            }
            System.out.println("Source confirmed " + eventId);
        }
    }
}
~~~

**Publisher confirm** and **mandatory return** do not replace each other. An unroutable publish with no matching binding can trigger a RETURN while still receiving a publisher ACK. The class above only verifies producer → broker A; it **does not** prove Shovel completed forwarding to broker B.

**If no confirm is received:** broker A may have persisted the message while the callback/connection dropped. Before retrying, reuse **the same business `eventId`** and make the destination consumer idempotent. Never generate a fresh UUID and assume the retry is safe.

### 8.3. Consumer on B: ACK After Processing

Create `BridgeDestinationConsumer.java`:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;

public final class BridgeDestinationConsumer {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = BridgeTopologyProvisioner.factory(
            "DEST_HOST", "DEST_VHOST",
            "DEST_CONSUME_USER", "DEST_CONSUME_PASSWORD");

        try (Connection connection =
                 factory.newConnection("inventory-destination-reader");
             Channel channel = connection.createChannel()) {
            GetResponse message = channel.basicGet(
                "destination.orders.inbound.q", false);

            if (message == null) {
                System.out.println(
                    "Not transferred yet; inspect Shovel and retry");
                return;
            }

            String eventId = message.getProps().getMessageId();
            String body = new String(
                message.getBody(), StandardCharsets.UTF_8);
            System.out.println("Received " + eventId + ": " + body);

            // Production: parse/validate, then commit idempotent
            // business transaction based on eventId BEFORE ACK.
            channel.basicAck(
                message.getEnvelope().getDeliveryTag(), false);
        }
    }
}
~~~

This snippet intentionally reads **one message** as a smoke test, not a continuous production consumer. If Shovel is still transferring, `basicGet` returns `null`; inspect status and retry. In CI, use Awaitility/`CountDownLatch` or bounded-timeout polling; **never use a fixed `Thread.sleep` as an oracle**.

**True idempotency** requires storing `eventId` in a database or state store with a unique constraint/transaction, not merely printing `eventId` and ACKing. Shovel `on-confirm` can redeliver the same `eventId` if the source ACK is lost.

### 8.4. Integrating with Spring AMQP

In the Orders app, `RabbitTemplate` sends to broker A's exchange:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersBridgePublisher {
    private final RabbitTemplate template;

    public OrdersBridgePublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String jsonEvent) {
        template.convertAndSend(
            "source.orders.x", "order.created", jsonEvent);
    }
}
~~~

The Inventory app receives from broker B:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryBridgeConsumer {
    @RabbitListener(queues = "destination.orders.inbound.q")
    public void onOrder(String jsonEvent) {
        // Parse, validate, commit idempotent transaction, then return.
        System.out.println("Inventory event: " + jsonEvent);
    }
}
~~~

The two services connect to **two different brokers/vhosts**; neither invokes Shovel directly. On Spring Boot 3.x/4.0–4.1, RabbitMQ AMQP 0-9-1 uses `spring-boot-starter-amqp`; from Boot 4.2 onward, use `spring-boot-starter-rabbitmq`. If runtime accounts only have write/read, prevent `RabbitAdmin` from trying to auto-declare out-of-scope topology; pre-provision everything and verify startup.

**Note:** the Spring snippets use `String` to keep focus on the network bridge. For real JSON records, configure an appropriate converter for your Spring AMQP version, validate content type/schema, and manage `messageId`/`eventId`; sending a `String` does not define a proper JSON contract by itself.

## 9. Monitoring, Restarting, and Removing a Dynamic Shovel

### 9.1. A Runtime Parameter Is Not Running State

`rabbitmqctl set_parameter` succeeding means the broker accepted the definition; it does not prove source and destination connected. You must check:

~~~bash
# Supported when the rabbitmq_shovel plugin is enabled.
rabbitmqctl shovel_status --formatter=pretty_table

# Read only in a secure admin environment:
# Runtime parameters can contain URIs/credentials.
rabbitmqctl list_parameters -p bridge-src
~~~

| Status | Interpretation | What to Investigate |
| --- | --- | --- |
| `starting` | Worker starting up or connecting | DNS, hostname, URI/vhost, TLS, source/dest status |
| `running` | Connected and processing message stream | Queue backlog, unacked, message age, destination receipt |
| `terminated` | Stopped or hit an exception | Permission/TLS/network errors, config, broker logs |

In the Management UI: **Admin → Shovel Status** when `rabbitmq_shovel_management` is enabled. The HTTP API `GET /api/shovels/vhost/{vhost}/{name}` requires **percent-encoding** vhost/name; expose the Management API only within approved networks and identities.

### 9.2. Restarting

~~~bash
rabbitmqctl restart_shovel orders-a-to-b
~~~

Restarting forces Shovel to reconnect both ends. With `on-confirm`, messages that were in flight without source ACK may be requeued/redelivered after reconnect. If the destination already received a message before the source was ACKed, **duplicate events** can occur.

### 9.3. Stopping a Shovel by Clearing Its Runtime Parameter

~~~bash
# Run only in a lab vhost with administrative authorization.
rabbitmqctl clear_parameter -p bridge-src shovel orders-a-to-b
~~~

Deleting a Shovel definition **does not delete source or destination queues or roll back already-transferred messages**. Before deleting in production, pause producers or establish a cutover boundary, inspect ready/unacked counts, reconcile event IDs, and have a rollback plan.

### 9.4. Does a Shovel Run on One Node or All Nodes?

In a hosting cluster, a dynamic Shovel's definition is stored in cluster metadata, yet **one active instance runs on one chosen node**. If the hosting node fails, RabbitMQ can restart the Shovel on another node **that has the plugin enabled** and proper network/TLS/secrets access. It is not three independent workers simultaneously consuming the same queue.

When testing failover:

- Verify plugin enablement and versions across all nodes.
- Verify the new node can reach **both source and destination**.
- Verify authentication files and certificate paths match across nodes.
- Use `messageId` to detect duplicates when source deliveries are redelivered.
- Measure actual interruption time; never promise **zero downtime**.

## 10. Securing Shovel Endpoints

Shovel acts as a **client** on both ends, so each end needs its own username/secret and scoped permissions.

| Identity | Minimum Data Permissions | Do Not Grant |
| --- | --- | --- |
| `shovel_src` | `read` source queue, plus `configure` only if auto-declaring | Write to arbitrary exchanges, administrator |
| `shovel_dst` | `write` destination exchange or `amq.default` with `dest-queue` | Read across destination queues |
| Topology provisioner | Configure exchanges/queues, bind permissions as needed | Unnecessary reuse for runtime Shovel |
| Parameter manager | `policymaker` tag / Management API access in hosting vhost | Reuse as data-plane credentials |
| Orders Producer / Inventory Consumer | Write source exchange / read destination queue | Unneeded cross-cluster rights |

### TLS and Sensitive Information

- Over WANs or untrusted networks, use `amqps://`, verify **CA/server hostname**, and provide trust stores and client certificates/keys when required.
- Since Erlang 26, peer TLS verification is enabled by default on many Shovel client paths; missing certs or valid CAs can block Shovel connections. **Never use `verify_none` as a production workaround.**
- URIs with usernames/passwords can appear in runtime parameters, definition exports, backups, and admin tools. Protect those surfaces as secrets.
- Never paste real secrets into shell commands that end up in history, tickets, CI stdout, or chat. For automation, use a secret manager, restricted APIs, and minimized logging.
- Passwords/vhosts containing reserved characters (such as `@`, `:`, `/`, `%`) must be **percent-encoded** per the AMQP URI specification.
- For the default vhost `/`, the URI path must encode it properly, e.g., `/%2F` when written explicitly.
- By default, `guest` can connect only over loopback; never open remote `guest` access for a bridge.
- Restrict egress from Shovel-hosting nodes to only approved source/destination hosts and ports. Do not allow unrestricted connections to all brokers.

### AMQP 1.0 Differs from AMQP 0-9-1

An AMQP 1.0 Shovel example uses link addresses:

~~~json
{
  "src-protocol": "amqp10",
  "src-uri": "amqps://source-broker:5671",
  "src-address": "/queues/source-queue",
  "dest-protocol": "amqp10",
  "dest-uri": "amqps://dest-broker:5671",
  "dest-address": "/queues/destination-queue",
  "ack-mode": "on-confirm"
}
~~~

This is a **structural illustration**; SASL/TLS/credentials must be added per backend. AMQP 1.0 uses `src-address`/`dest-address` rather than AMQP 0-9-1's `src-queue`/`dest-queue`; specifying vhosts in RabbitMQ AMQP 1.0 URIs also differs. Never swap protocols mechanically.

## 11. Throughput, Reconnects, and Reliability

### When the Destination Stops Operating

With a durable source queue and `on-confirm`:

1. Shovel receives no destination confirms.
2. Unprocessed messages remain `ready`; messages already delivered to Shovel without ACK remain `unacked` at the source.
3. When the connection drops, unACKed messages can be requeued.
4. When the destination recovers, Shovel reconnects and fetches/republishes again, potentially creating duplicates.

**Do not confuse shrinking source backlog with business success**: messages may have been dropped via TTL, competing consumers, overflow, or `no-ack` without reaching the destination. Reconcile both brokers by event ID.

### Prefetch and In-Flight Message Counts

`src-prefetch-count` defaults to **1000**. With large payloads or high WAN latency, holding 1000 messages in flight can cause memory pressure and burst redeliveries on reconnect. Start testing at `100` or `200`, then benchmark against message size, disk/CPU, confirm latency, and queue depth.

`reconnect-delay` is in **seconds**, default 1. Avoid setting it too low during prolonged destination outages across many nodes, which creates connection storms. Do not use `reconnect-delay` as a per-business-event retry scheduler; it is **connection** retry, not business retry.

### Supporting Multiple Endpoint URIs

`src-uri` and `dest-uri` can accept a list of connectable endpoint URIs:

~~~json
{
  "src-uri": [
    "amqps://src-user:SRC_SECRET@rabbit-a1.internal:5671/bridge-src",
    "amqps://src-user:SRC_SECRET@rabbit-a2.internal:5671/bridge-src"
  ],
  "dest-uri": [
    "amqps://dst-user:DST_SECRET@rabbit-b1.internal:5671/bridge-dst",
    "amqps://dst-user:DST_SECRET@rabbit-b2.internal:5671/bridge-dst"
  ]
}
~~~

This is a **partial snippet**, not a complete Shovel JSON definition. Every endpoint must belong to **the same approved cluster**, with matching TLS and vhost permissions. A URI list improves endpoint reachability, **not guaranteed round-robin load balancing**.

### Destination Exchanges Can Confirm Without Routing

With `dest-exchange` and a routing key matching no binding, publisher confirm ACK **does not guarantee** queue receipt. Protect critical paths by:

- Predeclaring and testing all destination routing keys/bindings.
- Preferring a fixed `dest-queue` if the contract targets a single queue.
- Collecting end-to-end delivery metrics and `eventId` reconciliation.
- Never relying solely on `shovel_status=running` or declining source queue counts.
- Enabling mandatory returns and confirms if building a custom bridge that must detect unroutables. Shovel does not replace verifying destination consumer business commits.

## 12. One-Shot Migration with `src-delete-after`

Shovel can move a frozen backlog from an old broker to a new broker.

| Setting | Meaning |
| --- | --- |
| `src-delete-after=1000` | Terminates after transferring the configured message count |
| `src-delete-after=queue-length` | Snapshots source queue length at startup and terminates after that count |
| `src-delete-after-duration=300` | Self-terminates after a duration in **seconds**, regardless of message count |
| `src-delete-after=never` | Default; Shovel keeps running |

**Do not use `src-delete-after` with `ack-mode=no-ack`.** A source queue still receiving new messages during migration can end up with a different total than the startup count; `queue-length` does not automatically handle late-arriving messages.

### Reconciled Migration Procedure

1. Define a **cutover boundary**: pause producers or isolate the batch of event IDs/time range to move.
2. Snapshot queue depths and publisher/consumer states; inspect queue types and DLX/TTL/retention.
3. Predeclare destination queues/exchanges/bindings and verify permissions on both ends.
4. Enable Shovel with `on-confirm`, `src-predeclared`, and `dest-predeclared`; optionally set `src-delete-after` once the source is frozen.
5. Watch source `ready/unacked`, destination queue, event IDs, Shovel status, and reconnect errors.
6. Ensure destination consumer idempotency so duplicates cause no extra business effects.
7. Once all event IDs are verified, stop/remove Shovel; retain the old queue per retention/rollback policy rather than deleting immediately.

Do not expect Shovel to "auto-upgrade schemas": it does not convert JSON v1 into v2. If destination consumers require a new schema, build a compatibility contract or a tested transformation integration service.

### One-Shot Shovel Sample

~~~json
{
  "src-protocol": "amqp091",
  "src-uri": "amqps://source-user:SECRET@old-rmq.internal:5671/old-vhost",
  "src-queue": "orders.migration.q",
  "src-predeclared": true,
  "src-delete-after": "queue-length",
  "src-prefetch-count": 100,
  "dest-protocol": "amqp091",
  "dest-uri": "amqps://dest-user:SECRET@new-rmq.internal:5671/new-vhost",
  "dest-queue": "orders.migration.q",
  "dest-predeclared": true,
  "ack-mode": "on-confirm"
}
~~~

This is only a configuration sample with placeholders for review. Do not run in practice without supplying secrets, TLS, ACLs, and properly predeclaring queue types.

## 13. Test Matrix on Real Brokers

| Case | Setup | Expectation and Evidence |
| --- | --- | --- |
| S01 – happy path | Both brokers healthy, topology/bindings valid | `eventId` from source appears in destination queue |
| S02 – destination offline | Stop **lab** broker B while messages are published | Source keeps backlog; once B recovers, messages transfer |
| S03 – source ACK lost | Drop source connection after dest confirm in lab | Duplicate may occur at dest; consumer is idempotent |
| S04 – wrong `dest-exchange` key | Publish key matching no binding | Detected via consumer/destination queue assertion; `running` status is not enough |
| S05 – source lacks `read` | Restrict permissions in **lab** vhost | Shovel reports read/authorization error, does not transfer |
| S06 – destination lacks `write` | Remove `amq.default` write on lab broker B | Shovel fails to publish, requiring permission fix |
| S07 – wrong TLS CA/hostname | Point to test endpoint with untrusted cert | Shovel refuses to connect; never enable `verify_none` to bypass |
| S08 – plugin host failover | Stop hosting node in a multi-node cluster | Shovel moves to another node with plugin/secrets/network, with brief interruption |
| S09 – `src-exchange` while offline | Publish while Shovel's exclusive queue is absent | Events may be lost; switch to dedicated source queue |
| S10 – Shovel creates classic instead of quorum | Leave destination undeclared without `predeclared` | Detect wrong queue type; do not redeclare same name with different type |
| S11 – duplicate `eventId` | Send two deliveries with same eventId | One business effect; both deliveries properly ACKed |
| S12 – one-shot migration | Freeze N event IDs then transfer | Destination receives all IDs, source reconciled; no missed events from early stop |

**Asynchronous testing:** use bounded waits via Awaitility, `CountDownLatch`, or consumer polling; avoid fixed `Thread.sleep(3000)`. Ensure no competing consumer reads the same test queue, or a transferred message may be consumed before your assertion checks it.

**Do not call two separate Docker containers a RabbitMQ cluster:** Shovel does not require them to share a cluster; two independent brokers are the right setup for cross-cluster transfer tests. However, to test **Shovel-host node failover**, you must build a real multi-member hosting cluster, not two unrelated containers.

### Testing Counts and Duplicates

Comparing `messages_ready` alone between source and destination can mislead because:

- Destination consumers may ACK before the test counts.
- Source messages may sit in `unacknowledged`.
- Multiple events may share an ID from producer retries.
- TTL/overflow/DLX or another consumer may alter the backlog.

Measure by **sets of event IDs**, message age, and business processing outcomes; never conclude exactly-once simply because one test run counted one message.

## 14. Observability and Operational Boundaries

| Metric / Signal | Assessment |
| --- | --- |
| `shovel_status` and last state transition | Stuck in `starting`, `terminated`, frequent reconnects |
| `source.messages_ready` | Backlog growing faster than transfer throughput |
| `source.messages_unacknowledged` | High in-flight count or destination slow to confirm |
| `destination.messages_ready` | Destination receiving, yet consumer lagging |
| End-to-end event latency | From source publish to destination consumer by event timestamp |
| Destination route failures | Wrong exchange/binding/key causing returns/drops |
| Source/destination disk alarms | Backlog risking disk exhaustion/flow control |
| Duplicate `eventId` / idempotency hits | Spikes after reconnects/failovers |
| Connection/TLS/auth failures | Expired secrets, wrong permissions, certificate changes |

**Do not treat an empty source queue as a healthy Shovel.** A queue can empty due to competing consumers, TTL expiration, or `no-ack` Shovels losing messages on error. Always verify **source + worker + destination + business outcome**.

### Operational Checklist

1. Shovel plugin enabled on broker and monitoring active.
2. Standby nodes have matching certificates/keys, DNS, network policies, and plugin versions.
3. Source and destination secrets/permissions managed independently.
4. `ack-mode=on-confirm` for critical messages; destination consumers idempotent.
5. Dedicated durable source queue with no unintended competing consumers.
6. Destination queues/exchanges/bindings pre-provisioned and verified on live brokers.
7. Alerts on Shovel `terminated`/`starting`, queue lag, disk alarms, and duplicate spikes.
8. Runbooks for restart, delete, replay, rollback, schema migration, and event ID reconciliation.
9. All changes tested in a lab vhost/cluster before production rollout.

## 15. Common Errors and Remedies

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Shovel configured but stuck in `starting` | Wrong URI/port/vhost/DNS, TLS error, missing source queue | `shovel_status`, broker logs, test both endpoints |
| `ACCESS_REFUSED` at source | Shovel source user lacks `read` on queue | `list_user_permissions` on source vhost |
| `ACCESS_REFUSED` at destination | Lacks `write` on `amq.default` for `dest-queue`, or target exchange | Verify destination type and permissions |
| Shovel rejected declaring queue | Missing `configure`, `predeclared` not enabled | Pre-provision topology, set `src-predeclared`/`dest-predeclared` |
| Destination queue created as classic instead of quorum | Shovel auto-declared by default | Pre-create quorum queue, test type, avoid mismatched redeclaration |
| Source backlog drops, destination empty | Competing consumer, bad binding, TTL/overflow, Shovel using `on-publish`/`no-ack` | Check end-to-end event IDs and both queue states |
| Duplicate events in broker B | Destination confirmed before lost source ACK | Idempotent consumer; normal failure window |
| Two brokers loop messages endlessly | Bidirectional Shovels routing back to source | Unidirectional design/separate namespaces; audit routes |
| Source is exchange and events missed while Shovel offline | Exclusive queue absent when offline | Switch to dedicated durable source queue |
| Shovel running, yet destination routing drops | `dest-exchange` has no matching binding | Test destination routing and real queue receipt |
| `guest` fails to connect remotely | `guest` restricted to loopback | Create dedicated Shovel users and tight ACLs |
| TLS connection fails | Mismatched CA/hostname/cert/key/verify settings | Fix TLS trust; never disable peer verification |
| Hosting node dies and Shovel doesn't fail over | Plugin missing on other nodes or endpoints unreachable from them | Verify plugin, TLS/secrets/network across all nodes |
| One-shot Shovel stops with messages left at source | `queue-length` snapshot taken while producer kept sending | Freeze source, verify cutover and reconcile |
| Switched to AMQP 1.0 while keeping `src-queue` | AMQP 1.0 uses link addresses | Switch to `src-address`/`dest-address` per docs |

## 16. Hands-On Labs

### Lab A — Transferring a Message Between Two Brokers

1. Prepare brokers A/B or two separate vhosts; provision source exchange/queue and destination queue.
2. Create `shovel_src` (`read` source queue) and `shovel_dst` (`write` `amq.default`), plus management rights for the Shovel admin.
3. Create `orders-a-to-b` with `ack-mode=on-confirm`, both `predeclared=true` options, and `src-prefetch-count=100`.
4. Verify `rabbitmqctl shovel_status` returns `running`.
5. Run `BridgeSourcePublisher`, record `eventId`; run `BridgeDestinationConsumer` and verify `eventId` at destination.
6. Inspect source `messages_ready`/`unacknowledged` and explain why source is ACKed only after destination confirms.

### Lab B — Destination Outage and Duplicates

1. Stop **lab** broker B while A keeps accepting messages.
2. Record source backlog, status, and reconnect attempts.
3. Bring B back up and wait for messages to transfer using a bounded timeout.
4. Inject a fault in the destination-confirmed/source-ACK-lost window if supported by your test harness.
5. Implement an idempotent consumer keyed by `eventId` so only one business effect occurs despite duplicate deliveries.

### Lab C — Destination Exchange and Bindings

1. Use a destination exchange on a fresh topology, binding the destination queue to `order.created`.
2. Send an event with a matching routing key and then a non-matching key; observe queues and routing.
3. Explain why `ack-mode=on-confirm` alone does not prove a destination queue received the message when an exchange publish is unroutable.
4. Sketch a bidirectional configuration prone to loops and propose namespace/path separation to prevent them.

### Lab D — One-Shot Migration

1. Freeze N event IDs in the lab source queue by stopping producers or marking a cutover.
2. Configure `src-delete-after=queue-length` with `on-confirm`.
3. Watch until Shovel terminates; reconcile IDs at destination and remaining messages at source.
4. Do not delete the source queue until full migration verification and rollback readiness are confirmed.
5. Write a procedure for handling incompatible destination consumer schemas.

### Self-Check Questions

1. How does Shovel differ from cluster replication?
2. Why don't a Shovel and another consumer reading the same queue produce fan-out?
3. When should you choose `src-queue` instead of `src-exchange`?
4. Under `on-confirm`, what is the order of destination publisher confirm and source ACK?
5. Why can `on-confirm` still forward an event twice?
6. When using `dest-queue`, which exchange requires `write` permission?
7. With `dest-exchange`, does a publisher confirm prove the message entered a destination queue?
8. Does `src-delete-after=queue-length` process new messages arriving after Shovel starts?
9. Why are TLS connections and separate accounts needed on both ends?
10. When is Federation or an integration service more appropriate than Shovel?

**Completion criteria:** design and verify a **queue A → Shovel → queue B** path using real `eventId` values, `on-confirm`, valid topology, proper TLS/ACLs, status monitoring, and readiness to handle timeouts, duplicates, missing bindings, and migration rollbacks.

## 17. Official References

- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel): overview, message-pump role, differences from Federation, cluster failover, TLS, and monitoring.
- [RabbitMQ — Configuring Dynamic Shovels](https://www.rabbitmq.com/docs/shovel-dynamic): `set_parameter`, predeclared topology, source/destination, `ack-mode`, `src-delete-after`, restart, and status.
- [RabbitMQ — Configuring Static Shovels](https://www.rabbitmq.com/docs/shovel-static): file-based config and differences from dynamic Shovels.
- [RabbitMQ — Federation Plugin](https://www.rabbitmq.com/docs/federation): multi-cluster message transfer model with policies/upstreams.
- [RabbitMQ — Distributed RabbitMQ](https://www.rabbitmq.com/docs/distributed): choosing clustering, federation, and shovel based on topology/failure domains.
- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): vhosts, user tags, and `read/write/configure` permissions at each endpoint.
- [RabbitMQ — TLS](https://www.rabbitmq.com/docs/ssl): CA/hostname verification and connection security.
- [RabbitMQ — AMQP URI Specification](https://www.rabbitmq.com/docs/uri-spec): password, vhost, and URI path encoding.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinction between publish confirm and consumer ACK, redelivery.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network failures, unknown outcomes, duplicate deliveries.
- [RabbitMQ — Management HTTP API](https://www.rabbitmq.com/docs/http-api-reference): managing runtime parameters and status.
- [RabbitMQ Java Client — API Guide](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): declaring queues/exchanges/bindings, mandatory returns, publisher confirms, and ACKs.

> **Remember:** **Shovel = consume source + republish destination + ACK per `ack-mode`**. It is not replication, does not auto-transform schemas, and **does not guarantee exactly-once**. Dedicate a source queue if every event must be retained; prefer `on-confirm`, verify destination routing, enforce TLS/ACLs on both sides, and make **destination consumers idempotent** before going to production.
