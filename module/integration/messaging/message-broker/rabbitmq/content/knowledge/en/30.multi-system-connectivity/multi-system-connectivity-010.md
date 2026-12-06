# MQTT, STOMP, and Protocol Plugin Boundaries in RabbitMQ

## Lesson Objectives

RabbitMQ is best known for AMQP 0-9-1, where Java Client and Spring AMQP publish messages to **exchanges**, use **routing keys/bindings** to route messages into **queues**, and consumers process them alongside publisher confirms and acknowledgements. In practice, systems must also connect IoT devices, browser apps, lightweight utilities, or services that only have MQTT/STOMP libraries. RabbitMQ offers protocol plugins letting those clients share the same broker and underlying routing model.

This lesson belongs to the **Multi-System Connectivity** chapter. The focus is **when to use MQTT/STOMP, how plugins map onto RabbitMQ, and where compatibility boundaries require additional application design**.

Upon completion, you should be able to:

1. Distinguish **MQTT**, **STOMP**, **AMQP 0-9-1**, **WebSocket transports**, and their corresponding plugins.
2. Install, configure listeners, vhosts, and TLS, and inspect plugins across RabbitMQ nodes.
3. Explain how MQTT topics and STOMP destinations map onto AMQP **exchanges, queues, bindings, and routing keys**.
4. Identify limitations: **MQTT QoS 2 is unsupported**, no MQTT shared subscriptions, node-local retained messages; STOMP has different queue/topic and ACK semantics from AMQP.
5. Design interoperability tests for **MQTT ↔ Java/Spring AMQP** and **STOMP ↔ Java/Spring AMQP**, protecting credentials and monitoring reliability.

> **Version scope:** Content references RabbitMQ **4.4** documentation at the time of writing. Several limits, defaults, and config fields changed between RabbitMQ 3.x and 4.x; verify against your exact version before going to production. All domain names, vhosts, accounts, and addresses are examples.

## 1. What Do Protocol Plugins Change in the Architecture?

A protocol plugin provides a listener and wire-protocol handler, yet **does not create an independent cluster, automatically replicate all data, or automatically guarantee exactly-once**.

```text
MQTT IoT Device ──── MQTT TCP/TLS ──── rabbitmq_mqtt (1883/8883) ────┐
                                                                     │
STOMP Application ── STOMP TCP/TLS ─── rabbitmq_stomp (61613/61614) ─┤
                                                                     v
Browser MQTT ─────── WebSocket ─────── rabbitmq_web_mqtt (15675) ──> RabbitMQ
                                                                     |
Browser STOMP ────── WebSocket ─────── rabbitmq_web_stomp (15674) ─> Exchange
                                                                     |
Java/Spring AMQP ─── AMQP 0-9-1 ────── (5672/5671) ────────────────> Queue
                                                                     |
                                                               Java Consumer
```

The arrows show the capability to bring messages into a shared system; **in practice, matching vhosts, exchanges, bindings, permissions, and payload contracts are still required** for messages to arrive where intended.

| Component | Primary Role | Typical Use | What Not to Assume |
| --- | --- | --- | --- |
| **`rabbitmq_mqtt`** | MQTT 3.1/3.1.1/5.0 publish/subscribe | IoT devices, gateways, telemetry pipelines | No QoS 2; does not become a full-featured dedicated MQTT broker |
| **`rabbitmq_stomp`** | STOMP 1.0–1.2 text-frame messaging | Simple STOMP clients or STOMP-standardized tools | STOMP destinations do not blindly equal raw AMQP queue names |
| **`rabbitmq_web_mqtt`** | MQTT over WebSocket | Browser MQTT clients | Does not replace MQTT semantics or create a new broker |
| **`rabbitmq_web_stomp`** | STOMP over WebSocket | Web apps using STOMP clients | Browser does not open raw TCP 61613; uses `/ws` endpoint |
| **AMQP 0-9-1** | Full routing/queue/confirm/ack API | Java/Spring AMQP backends | Not the MQTT or STOMP protocol |
| **RabbitMQ Stream Protocol** | Append/offset log with stream retention | High throughput, replay, stream-oriented workloads | Different semantics from MQTT QoS or STOMP destinations |

**Never confuse protocol plugins with Federation or Shovel.** MQTT/STOMP plugins let **clients speaking other protocols connect to the same broker**. Federation/Shovel **move messages between brokers/clusters** and require their own config, reliability design, and monitoring.

## 2. When to Choose MQTT, STOMP, or AMQP?

| Problem | Prefer | Why | When to Reconsider |
| --- | --- | --- | --- |
| Sensors sending telemetry; devices use MQTT libraries | **MQTT QoS 0/1** | Hierarchical topics, lightweight clients, MQTT sessions/Will | Need QoS 2, MQTT-standard shared subscriptions, or cluster-wide retained HA |
| Devices receiving control commands by topic | **MQTT** | Topic filters and per-client-ID subscribers | Need business transactions or strict multi-stream ordering |
| Existing STOMP clients sending/receiving text frames | **STOMP** | Simple `SEND`/`SUBSCRIBE`/`ACK` model | Java backend already uses full AMQP or needs custom publisher confirms |
| Java/Spring backend handling orders, retries, DLX, quorum queues | **AMQP 0-9-1** | Explicit control of exchanges, bindings, queues, confirms, acks, throttling | Client is protocol-constrained or workload is truly a stream |
| Web app needing direct notifications | **Web STOMP/Web MQTT** or backend gateway | Carries protocol over WebSocket | Embedding long-lived credentials, broad permissions, or exposing broker publicly |
| Multiple RabbitMQ clusters exchanging events over WAN | **Federation/Shovel**, optionally paired with protocol plugins | Needs broker-to-broker bridges | Enabling MQTT/STOMP plugins alone never connects separate clusters |

**Decide by semantics, not just ports:** one system can run MQTT for edge devices, STOMP for a legacy client, and AMQP for core business services, all sharing a RabbitMQ broker—**provided each client accepts the semantics of its protocol**.

## 3. Enabling Plugins and Opening the Right Listeners

The MQTT/STOMP and WebSocket plugins ship with RabbitMQ. You must **enable** them, verify active listeners, and configure networking on **every node clients or load balancers may hit**.

### 3.1. Enabling Plugins

```bash
# On RabbitMQ nodes with plugin admin rights
rabbitmq-plugins enable rabbitmq_mqtt
rabbitmq-plugins enable rabbitmq_stomp

# Enable WebSocket plugins only if browser clients are needed
rabbitmq-plugins enable rabbitmq_web_mqtt
rabbitmq-plugins enable rabbitmq_web_stomp

# Verify enabled plugins, listeners, and active ports
rabbitmq-plugins list -e
rabbitmq-diagnostics listeners
```

In a three-node cluster, enabling a plugin on node A **is not enough** if the load balancer sends MQTT clients to nodes B or C. Manage `enabled_plugins` and listener config via automation/manifests across all relevant nodes.

### 3.2. Default Ports

| Protocol / Listener | Without TLS | With TLS / WSS | Notes |
| --- | --- | --- | --- |
| AMQP 0-9-1 | 5672 | 5671 | Java/Spring backends |
| Native MQTT | 1883 | 8883 | Provided by `rabbitmq_mqtt`; SSL listener needs config |
| Native STOMP | 61613 | 61614 | Provided by `rabbitmq_stomp`; SSL listener needs config |
| MQTT over WebSocket | 15675 over `ws://` | WSS configured separately; example port 15676 | Endpoint typically `/ws` |
| STOMP over WebSocket | 15674 over `ws://` | WSS configured separately; example port 15673 | Endpoint typically `/ws` |
| RabbitMQ Management | 15672 | 15671 | Only when Management plugin enabled; not MQTT/STOMP ports |
| Erlang distribution | Typically 25672 | Separate inter-node TLS config | For clustering, not client protocols |

Listed WSS ports are **configuration examples**; WebSocket plugins do not automatically open WSS ports until a TLS listener is configured. Always verify live values with `rabbitmq-diagnostics listeners` and your deployment config.

### 3.3. Lab `rabbitmq.conf` Example

Assume devices/apps use vhost `iot` with pre-granted permissions:

```ini
# Run plaintext only in a lab/private subnet if enabled at all
mqtt.listeners.tcp.default = 1883
mqtt.allow_anonymous = false
mqtt.vhost = iot
mqtt.exchange = amq.topic
mqtt.prefetch = 10
mqtt.max_session_expiry_interval_seconds = 3600

stomp.listeners.tcp.1 = 61613
stomp.default_vhost = iot
stomp.default_topic_exchange = amq.topic
```

Meaning:

- `mqtt.exchange = amq.topic` uses the built-in **topic** exchange in the vhost, enabling MQTT to interoperate with AMQP/STOMP.
- `mqtt.vhost` sets the default vhost for MQTT, since MQTT lacks a standard vhost header like STOMP.
- `mqtt.max_session_expiry_interval_seconds` caps how long sessions survive after client disconnects, limiting queue buildup.
- `stomp.default_vhost` applies when clients omit the `host` header in STOMP `CONNECT`; when supplied, the header selects the vhost per STOMP adapter rules.

**Never carry plaintext settings into untrusted networks.** Production must use TLS with client certificate/hostname verification, restricting or disabling plaintext ports.

### 3.4. Example Enabling TLS Listeners for MQTT/STOMP

```ini
# RabbitMQ node certificate/key files
ssl_options.cacertfile = /etc/rabbitmq/tls/ca.pem
ssl_options.certfile   = /etc/rabbitmq/tls/server-fullchain.pem
ssl_options.keyfile    = /etc/rabbitmq/tls/server-key.pem

# Server-authenticated TLS example; client certificate not required.
# For mTLS, switch to verify_peer and configure client certs.
ssl_options.verify = verify_none
ssl_options.fail_if_no_peer_cert = false

mqtt.listeners.ssl.default = 8883
stomp.listeners.ssl.1 = 61614
```

This is an **illustrative add-on snippet** and does not ensure plaintext listeners were disabled. Verify and enforce TLS-only or firewall/network policies per security standards. `verify_none` tells RabbitMQ **not to verify client certificates**; MQTT/STOMP clients must still verify the server's CA chain and hostname. For mTLS, both sides need matching trust stores and certificates.

## 4. MQTT: How Topics and QoS Map onto RabbitMQ

### 4.1. From MQTT Topics to AMQP Exchanges

An MQTT client has no direct awareness of RabbitMQ exchanges and queues. It only:

- `PUBLISH`es messages to a **topic** like `devices/rack7/temperature`.
- `SUBSCRIBE`s to a **topic filter** like `devices/+/temperature` or `devices/#`.
- Requests a delivery quality (`QoS 0` or `QoS 1`) and session persistence.

Inside RabbitMQ, the MQTT plugin uses a **topic exchange** (default `amq.topic`), creating bindings and queues to back subscriptions.

```mermaid
flowchart LR
    D["Device MQTT PUBLISH<br/>devices/rack7/temperature"] --> MP["rabbitmq_mqtt"]
    MP --> E["Topic exchange amq.topic"]
    E -->|"routing key devices.rack7.temperature"| Q["AMQP queue iot.telemetry.q"]
    Q --> J["Spring AMQP @RabbitListener"]
    E -->|"MQTT subscription queue"| M["MQTT subscriber"]
```

Because MQTT uses `/` as a level separator while AMQP topic exchanges use `.`, the plugin translates:

| MQTT | AMQP Topic Exchange | Meaning |
| --- | --- | --- |
| `devices/rack7/temperature` | `devices.rack7.temperature` | Exact topic/routing key |
| `devices/+/temperature` | `devices.*.temperature` | Any single level |
| `devices/#` | `devices.#` | Zero or more levels |
| `+` | `*` | Single-level wildcard |
| `#` | `#` | Multi-level wildcard |

**Critical boundary:** avoid **literal dots in MQTT topics** or **literal slashes in AMQP routing keys** on interoperable flows, as `/` ↔ `.` translation can produce unexpected keys. Standardize topic naming upfront.

### 4.2. QoS 0, QoS 1, and the QoS 2 Limitation

| Requested QoS | MQTT Semantics | RabbitMQ MQTT Plugin | Application Impact |
| --- | --- | --- | --- |
| **QoS 0** | At most once per leg, no PUBACK | **Supported** | Messages can drop on flaky sockets or slow subscribers; never use for must-keep data |
| **QoS 1** | At least once per leg, with `PUBACK` | **Supported** | Duplicates possible on retry/reconnect; use `eventId` + idempotency |
| **QoS 2** | Exactly-once delivery per MQTT spec | **Unsupported** | Do not choose this plugin if contract mandates MQTT QoS 2 |

In RabbitMQ's MQTT plugin:
- An MQTT 3.1/3.1.1 client **publishing QoS 2** is **downgraded to QoS 1**.
- An MQTT 5.0 client **publishing QoS 2** is **disconnected** with reason code **155 — QoS not supported**.

Therefore, never say "RabbitMQ supports MQTT 5.0, so it supports QoS 0/1/2." Furthermore, **QoS 1 is not exactly-once business processing**: devices can resend events, AMQP consumers can receive redeliveries after reconnects, and business handlers must be idempotent.

### 4.3. Sessions and Underlying Queues

The plugin creates queues backing each MQTT client's subscriptions. A single session can have:

- **0 queues** if it only publishes and never subscribes.
- **1 queue** if it subscribes at only one QoS level.
- **2 queues** if the same session holds both QoS 0 and QoS 1 subscriptions.

With RabbitMQ's plugin, queues typically look like:

```text
mqtt-subscription-<client-id>qos0
mqtt-subscription-<client-id>qos1
```

MQTT clients **must not access or manipulate these queues with AMQP commands**. They are internal implementation details managed by the plugin.

**Session expiry** determines whether a session outlives a TCP disconnect:

- In MQTT 3.1.1, `CleanSession = true` ends the session on disconnect; `CleanSession = false` requests persistent session state.
- In MQTT 5.0, `Session Expiry Interval > 0` lets the session survive network drops, capped by server limits.
- Long-lived sessions/queues retain messages and consume RAM/disk; `mqtt.max_session_expiry_interval_seconds` defaults to **86400 seconds (one day)** in the referenced version.

Never configure infinite expiry for large fleets of churning devices without a lifecycle/cleanup plan.

### 4.4. When Does the Plugin Use Quorum Queues for MQTT Sessions?

By default, the plugin uses **classic queues** for many MQTT subscribers. You can configure:

```ini
# Consider ONLY on fresh clusters before durable MQTT subscriptions exist
mqtt.durable_queue_type = quorum
```

This applies to **QoS 1** subscriptions whose sessions outlive network connections (MQTT 5.0 with Session Expiry Interval > 0 or MQTT 3.1.1 `CleanSession = false`).

**Never flip this casually on a cluster with existing durable subscriptions**: queue type is immutable once declared, so changing it causes `queue type mismatch` errors on client reconnect. Quorum queues also add declaration/replication overhead, unsuitable for hundreds of thousands of high-churn subscribers.

For **QoS 0 sessions scoped strictly to the live connection**, the plugin uses a virtual **MQTT QoS 0 queue** (no separate queue process or disk storage). This optimizes fan-out, yet drops QoS 0 messages if the connection mailbox overflows; bounded via `mqtt.mailbox_soft_limit` (default **200**). That is why high-value messages must not rely on QoS 0.

### 4.5. Retained Messages: Limited Support

MQTT retained messages let new subscribers receive the latest stored value on a topic in dedicated MQTT brokers. RabbitMQ's plugin **supports retained messages**, with key caveats:

1. The retained store defaults to **DETS** (configurable to ETS), and both are **node-local**.
2. Retained messages **are not automatically replicated to other nodes in a cluster**; publishing retained on node A and subscribing on node B may not deliver the retained message.
3. In the documented implementation, subscribers using **wildcard filters** like `devices/#` or `devices/+/temperature` **do not receive retained messages**.
4. Do not rely on retained messages as a "cluster-wide durable device state store"; if HA snapshots/state are needed, build a dedicated state store or service.

Other MQTT 5.0 features (Message Expiry Interval, Will/Will Delay, Topic Alias, Subscription Options) are supported subject to documented conditions and limits. **MQTT shared subscriptions** and `AUTH` packets for re-authentication **are not supported** in this plugin.

## 5. STOMP: Text Frames, Destinations, and RabbitMQ Queue Semantics

STOMP is a **text-frame** messaging protocol popular with clients wanting simple `CONNECT`, `SEND`, `SUBSCRIBE`, `MESSAGE`, `ACK`, and `NACK` commands. RabbitMQ's adapter supports STOMP **1.0–1.2** and maps frames onto internal AMQP operations.

### 5.1. What Does a STOMP Frame Look Like?

```text
CONNECT
accept-version:1.2
host:iot
login:stomp_worker
passcode:<lab-password>

<NUL>
```

`<NUL>` in the example denotes the **0x00 terminator byte** ending the frame, not the literal five-character text `<NUL>`. The blank line separating headers from body is also required; in production, use a STOMP client library rather than assembling socket frames by hand.

After a successful `CONNECT`, the server replies `CONNECTED`. STOMP 1.1/1.2 uses the `host` header to pick the vhost; RabbitMQ's STOMP plugin lets clients omit it, falling back to `stomp.default_vhost` (default `/`).

### 5.2. STOMP Destinations Are Not Arbitrary Queue Names

RabbitMQ's STOMP adapter supports several destination prefixes with distinct semantics:

| Destination | What `SEND` Does | What `SUBSCRIBE` Does | Fit |
| --- | --- | --- | --- |
| `/queue/orders.jobs` | Publishes to **default exchange** with queue name as routing key; may create STOMP-managed queue | Subscribes to shared queue; queue may be declared by adapter | Simple STOMP work queues |
| `/amq/queue/orders.jobs` | Publishes directly to an **existing** queue via default exchange | Subscribes to **existing queue**; errors if queue doesn't exist | Interoperating with queues declared by Java/Spring AMQP |
| `/exchange/orders.events/orders.created` | Publishes to exchange `orders.events`, routing key `orders.created` | Subscribing creates an **exclusive, auto-delete queue** and binds it | Exchange/routing-key events |
| `/topic/sensors.rack7.temperature` | Publishes to `amq.topic` with that routing key | Creates temporary subscription queue and binds topic pattern | Topic fan-out |
| `/temp-queue/<alias>` | Used in **`reply-to`** to create a temporary reply queue | Session-managed by adapter; do not SEND/SUBSCRIBE directly using that alias | In-session request/reply |

**Key decision point:** `SUBSCRIBE` on `/exchange/...` typically **creates a brand-new queue**; it **does not read from an existing business queue**. When a STOMP worker must consume a queue created by Spring AMQP (with DLX/retry/quorum), use **`/amq/queue/<name>`**.

### 5.3. STOMP Topics May Not Persist Across Disconnects

`/topic/<name>` defaults to creating a **non-durable, auto-delete** subscription queue. If no active subscriber is connected at publish time, messages are dropped because no queue exists to catch them.

RabbitMQ STOMP also supports **durable topic subscriptions** via headers:

```text
SUBSCRIBE
id:orders-dashboard
destination:/topic/orders.created
durable:true
auto-delete:false
ack:client-individual

<NUL>
```

Durable subscriptions carry strict requirements on **ID, destination, and matching attributes on resubscribe/unsubscribe**. A durable topic subscription does not make messaging an exactly-once transaction; publisher/consumer reliability and subscription lifecycles still matter.

### 5.4. STOMP ACK/NACK and Backpressure

`SUBSCRIBE` supports these modes:

| Header | Meaning | When to Use |
| --- | --- | --- |
| `ack:auto` | Broker treats delivery as automatically acknowledged | Notifications where failure handling is unnecessary |
| `ack:client` | Client ACKs **cumulatively** (can acknowledge multiple deliveries) | Intentional batch processing |
| `ack:client-individual` | ACKs **each individual message** | Business flows needing per-message control |

Example client subscribing to an existing business queue:

```text
SUBSCRIBE
id:reading-worker
destination:/amq/queue/iot.readings.worker
ack:client-individual
prefetch-count:10

<NUL>
```

When RabbitMQ sends `MESSAGE`, a STOMP 1.2 client puts the **`MESSAGE`'s `ack` header value** into `ACK`'s `id` header:

```text
ACK
id:<ack-token-from-MESSAGE>

<NUL>
```

On processing failure, STOMP supports `NACK` with an optional `requeue` header; it defaults to `true`, returning the message to the queue. For DLX/retries, combine **queue policies, dead-letter exchanges, and application idempotency**.

In RabbitMQ's STOMP plugin, **prefetch is unlimited by default**; for business workers, set `prefetch-count` to avoid buffering excessive unacked messages or triggering redelivery storms.

### 5.5. `SEND`, `receipt`, and `persistent` Are Not Business Acknowledgements

A STOMP client can `SEND` to `/exchange/orders.events/orders.created`:

```text
SEND
destination:/exchange/orders.events/orders.created
content-type:application/json
persistent:true
receipt:send-1001

{"eventId":"evt-1001","orderId":"order-1001"}
<NUL>
```

Important notes:

- `persistent:true` marks the message persistent; it **does not** turn a non-durable queue into a durable one.
- On a persistent `SEND` requesting a `receipt`, RabbitMQ awaits publisher confirm before sending the receipt. The receipt confirms **broker acceptance under supported semantics**, not that a consumer committed business state.
- If the socket drops before receiving the receipt, the outcome is uncertain; clients must retry idempotently.
- The `destination` header is a **RabbitMQ STOMP adapter convention**, not a REST path or HTTP URL.

## 6. WebSocket Plugins: When Browsers Need MQTT/STOMP

Standard web browsers **cannot open raw TCP sockets** to ports 1883 or 61613. For direct JavaScript clients, RabbitMQ provides:

- `rabbitmq_web_mqtt`: MQTT tunneled over WebSocket; default endpoint `ws://<host>:15675/ws`.
- `rabbitmq_web_stomp`: STOMP tunneled over WebSocket; default endpoint `ws://<host>:15674/ws`.

```text
Browser JavaScript
    | MQTT.js / Paho or STOMP JS
    v
wss://gateway.example.internal/mqtt/ws
    | HTTPS reverse proxy / TLS termination
    v
RabbitMQ Web MQTT 15675/ws
    |
rabbitmq_mqtt -> topic exchange -> queue -> Spring service
```

For `wss://`, browsers verify server certificates/hostnames, requiring either a direct TLS listener or a controlled HTTPS reverse proxy covering **every hop** from proxy to RabbitMQ. **Enabling `rabbitmq_web_mqtt` does not automatically open a `wss://` listener.**

If browsers connect directly to the broker, grant **extremely narrow** per-session permissions/credentials. Never ship broad RabbitMQ accounts or long-lived passwords inside public JavaScript bundles; consider a backend gateway, short-lived tokens, topic permissions, network controls, and reverse-proxy CORS/Origin rules.

Do not assume `rabbitmq_web_stomp` is a spontaneous native WebSocket feature of plain STOMP: Web STOMP is a separate bridge plugin that must be enabled explicitly and does not share STOMP TCP port `61613`.

## 7. Lab: MQTT Device → Java/Spring AMQP Consumer

Goal: an MQTT device publishes `devices/rack7/temperature` at QoS 1; a Java/Spring consumer receives the data from RabbitMQ queue `iot.telemetry.q`.

### 7.1. Target Topology

```text
Device MQTT PUBLISH "devices/rack7/temperature" (QoS 1)
                         |
                 rabbitmq_mqtt
                         |
            exchange amq.topic (vhost iot)
                         |
 routing key "devices.rack7.temperature"
                         |
                 matching binding
                         |
             queue iot.telemetry.q
                         |
              Spring AMQP consumer
              manual ack + idempotency
```

Ensure **the same vhost** and matching publish/subscribe/declare permissions. `mqtt.vhost = iot` is configured; Java must connect with `virtual-host: iot`. If Java accidentally connects to vhost `/`, it will never see exchanges/bindings/queues in `iot`.

### 7.2. Declaring Topology in Java/Spring AMQP

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class IoTTopology {
    // "amq.topic" is pre-created by RabbitMQ.
    @Bean
    Queue telemetryQueue() {
        return QueueBuilder.durable("iot.telemetry.q").build();
    }

    @Bean
    Binding telemetryBinding(Queue telemetryQueue) {
        // Declare only the Binding; do not redeclare built-in amq.topic.
        return new Binding(
            telemetryQueue.getName(), Binding.DestinationType.QUEUE,
            "amq.topic", "devices.rack7.temperature", null);
    }
}
```

**Technical point:** `amq.topic` is a built-in system exchange. The Spring example declares **the queue and binding** referencing the existing exchange name without creating a redundant exchange bean. The Java Client equivalent is:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory cf = new ConnectionFactory();
cf.setHost("rmq.internal");
cf.setVirtualHost("iot");
cf.setUsername("iot_worker");
cf.setPassword(System.getenv("RABBITMQ_PASSWORD"));

try (Connection connection = cf.newConnection();
     Channel channel = connection.createChannel()) {
    channel.queueDeclare("iot.telemetry.q", true, false, false, null);
    channel.queueBind(
        "iot.telemetry.q",
        "amq.topic",
        "devices.rack7.temperature"
    );
}
```

Both snippets illustrate **the same topology**; pick **one** declaration approach in deployment to avoid conflicts with queue arguments/policies. In production, configure TLS and hostname verification instead of defaulting to plaintext.

### 7.3. Simulated MQTT Device Publish

If `mosquitto-clients` is installed on your test host, use a lab terminal authorized to reach RabbitMQ:

```bash
# Localhost lab only; replace <lab-password> with lab secret.
mosquitto_pub -h 127.0.0.1 -p 1883 \
  -u iot_device -P '<lab-password>' \
  -t 'devices/rack7/temperature' -q 1 \
  -m '{"eventId":"temp-1001","celsius":27.5}'
```

With TLS, switch to port `8883`, configure CA/hostname verification in the MQTT client, and keep secrets out of command lines, shell history, and process lists. `mosquitto_pub` is only a test CLI, not production device firmware.

### 7.4. Observing with a Java/Spring Consumer

A Spring AMQP listener receiving JSON:

```java
@RabbitListener(queues = "iot.telemetry.q")
public void onTelemetry(Message message, Channel channel)
        throws java.io.IOException {

    // Must parse JSON body, extract eventId from payload, and commit
    // business logic + idempotency marker in one transaction.
    // Do not assume MQTT payloads always carry AMQP messageId property.
    telemetryService.processOnceFromJsonPayload(message.getBody());

    channel.basicAck(
        message.getMessageProperties().getDeliveryTag(), false);
}
```

This is an **illustrative handler snippet** assuming `Message`, `Channel`, `@RabbitListener`, and `telemetryService` are wired; `processOnceFromJsonPayload` is a placeholder business method that parses `eventId` from JSON, validates schema, and executes transaction/idempotency logic. With the MQTT payload above, `eventId` lives in the **JSON body**; do not rely on AMQP's `messageId` property. ACK only after the business transaction commits.

**Interoperability takeaway:** MQTT QoS 1 confirms only that the MQTT handshake accepted the publish; **the Spring consumer can still fail downstream**, requiring retries/DLQs and processing-layer idempotency.

## 8. Lab: STOMP ↔ Existing AMQP Queue

### 8.1. Using `/amq/queue` to Read a Spring-Managed Queue

Suppose Java/Spring AMQP created durable queue `orders.status.q` in vhost `orders-prod`. A STOMP subscriber wants messages from that exact queue:

```text
CONNECT
accept-version:1.2
host:orders-prod
login:stomp_worker
passcode:<lab-password>

<NUL>

SUBSCRIBE
id:status-worker-1
destination:/amq/queue/orders.status.q
ack:client-individual
prefetch-count:20

<NUL>
```

These are **two separate STOMP frames**, sent sequentially after awaiting `CONNECTED` before `SUBSCRIBE`. `/amq/queue` does not declare new queues. If the queue does not exist yet, `SUBSCRIBE` fails; predeclare topology from Java/Spring or admin tools.

### 8.2. AMQP Publisher Sending to the Same Queue

To send directly to `orders.status.q`, Java publishes to the default exchange (`""`) with the queue name as routing key:

```java
channel.confirmSelect();

channel.basicPublish(
    "",                        // RabbitMQ default exchange
    "orders.status.q",         // routing key = queue name
    com.rabbitmq.client.MessageProperties.PERSISTENT_TEXT_PLAIN,
    "{\"eventId\":\"evt-1002\",\"status\":\"READY\"}".getBytes(
        java.nio.charset.StandardCharsets.UTF_8)
);

channel.waitForConfirmsOrDie(10_000);
```

When the STOMP consumer receives `MESSAGE`, it processes the business logic and sends `ACK`. **Never equate receiving a publisher confirm with consumer completion.**

### 8.3. Sending to `/topic` or `/exchange`

STOMP `SEND`:

```text
SEND
destination:/topic/devices.rack7.temperature
persistent:true

{"eventId":"temp-1002","celsius":28.1}
<NUL>
```

The message passes through `amq.topic` with routing key `devices.rack7.temperature`. An MQTT subscriber listening to `devices/rack7/temperature` can receive it thanks to `/` ↔ `.` translation.

However, if a STOMP client `SUBSCRIBE`s to `/topic/devices.rack7.temperature`, the adapter creates a temporary queue; it **does not read from Java's durable `iot.telemetry.q` queue**. Destination prefix choice governs routing and retention semantics.

## 9. Security: Protocol Plugins Expand the Access Surface

### 9.1. Authentication and Per-Vhost Authorization

MQTT/STOMP connections are still checked against RabbitMQ **users and permissions** like any other client. Accounts receive regex-based `configure`, `write`, and `read` permissions on exchanges/queues.

- **MQTT** has no protocol-native vhost concept; RabbitMQ uses `mqtt.vhost` by default or mapping rules (e.g., port-to-vhost, certificates) for multi-tenancy.
- **STOMP** uses the `host` header in `CONNECT` to pick a vhost, or `stomp.default_vhost` if omitted.
- Vhosts are isolated namespaces. MQTT topic `devices/rack7/temperature` in vhost `iot` never crosses into a same-named queue in `orders-prod`.
- **Topic permissions do not replace queue permissions.** The MQTT plugin creates per-client subscription queues; clients need permissions on those queues alongside topic restrictions.

Design explicit scoped permissions instead of granting `.*` everywhere:

```text
iot_device_17:
    publish (write) to topic "devices/rack7/temperature"
    subscribe (read) only permitted topics
    access MQTT session queues matching its client_id/username

iot_worker:
    consume from queue "iot.telemetry.q"
    no vhost-admin or all-exchange permissions

stomp_worker:
    read from queue "orders.status.q"
    cannot create/delete critical queues
```

In some cases, plugins need `configure` when creating subscription queues automatically. Check permissions against **actual resources created** on your RabbitMQ version. Never allow remote `guest` access; RabbitMQ restricts `guest` to localhost by default.

### 9.2. TLS, Tokens, and Browsers

- MQTT TLS on **8883** and STOMP TLS on **61614** encrypt traffic once listeners, certificates, and client verification are properly configured.
- Clients must verify **CA chains and hostnames/SANs**; switching ports alone does not stop broker impersonation.
- MQTT 5.0 in RabbitMQ **does not support `AUTH` packets for re-authentication**; if an OAuth2 token expires, the MQTT connection may drop. Design proactive token refresh/reconnects.
- For browser clients connecting via `wss://`, never embed long-lived credentials or privileged accounts in front-end bundles; prefer a backend gateway.
- New plugins open new ports/listeners; update firewalls, network policies, reverse proxies, connection limits, and access logs.

## 10. Operations: Limits, Monitoring, and Troubleshooting

### 10.1. Plugin Blast Radius

When MQTT/STOMP plugins run on RabbitMQ, their messages, queues, connections, and disk usage share broker resources with AMQP applications. Thousands of IoT clients creating subscription queues can trigger CPU/RAM/disk exhaustion and resource alarms affecting Spring AMQP order processing in the same cluster.

**Vhosts separate metadata and permissions, not CPU/RAM.** Plan capacity and enforce limits across nodes, vhosts, users, queues, and plugins.

Inspection commands:

```bash
rabbitmq-plugins list -e
rabbitmq-diagnostics listeners
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms

# In vhost iot
rabbitmqctl -p iot list_exchanges name type
rabbitmqctl -p iot list_queues name type durable consumers messages_ready
rabbitmqctl -p iot list_bindings
rabbitmqctl -p iot list_permissions
```

Management UI, HTTP API, and Prometheus metrics help break down connections by protocol and watch message rates, queue counts, disconnected clients, publish/deliver rates, and resource alarms. For MQTT QoS 0, specifically monitor dropped messages when mailboxes overflow.

### 10.2. Common Errors Table

| Symptom | Possible Cause | Diagnosis |
| --- | --- | --- |
| Cannot connect on 1883/61613 | Plugin disabled, listener closed, firewall/LB port mismatch | `rabbitmq-plugins list -e`, `rabbitmq-diagnostics listeners`, test TCP |
| MQTT connects, AMQP consumer gets nothing | Wrong vhost, exchange, binding, or `/` ↔ `.` mapping | Inspect `mqtt.vhost`, `mqtt.exchange`, queue bindings in same vhost |
| MQTT QoS 2 fails | Plugin only supports QoS 0/1 | Lower app requirement to QoS 1 or pick a QoS 2 broker |
| MQTT retained works only when hitting node A | Retained store is **node-local** | Check which node received PUBLISH vs. SUBSCRIBE |
| MQTT wildcard subscribe gets no retained replay | Retained limitation on wildcard filters | Subscribe to exact topic or build dedicated snapshot/state store |
| MQTT shared subscriptions don't work | Unsupported | Use AMQP competing consumers/queues or a dedicated MQTT broker |
| MQTT QoS 0 drops with slow subscriber | QoS 0 virtual queue mailbox overflow | Check `mqtt.mailbox_soft_limit`, client speed; use QoS 1 for must-keep |
| STOMP `SUBSCRIBE /amq/queue/x` fails | Queue `x` missing or insufficient permissions | Predeclare queue, verify permissions |
| STOMP `SUBSCRIBE /topic/x` loses offline messages | Default subscription is transient, auto-delete | Use durable subscription or durable AMQP queue |
| STOMP `ACK` errors or redeliveries | Wrong `ack` token, wrong mode, disconnect, or nack/requeue | Check `ack:client-individual`, delivery flow, and idempotency |
| Browser cannot connect `ws://.../ws` | Web plugin disabled, wrong proxy path/port, HTTPS blocking mixed content | Check WebSocket listener, WSS, and reverse proxy |
| TLS handshake fails | Invalid cert/hostname or missing mTLS setup | Check CA, SAN, TLS versions, client certificates |
| Plugins healthy, broker slow | Rising connections/queues, resource alarms, high prefetch/backlog | Inspect metrics, quotas, node RAM/disk, and routing |

### 10.3. Multi-Protocol Diagnostic Flow

```mermaid
flowchart TD
    A["MQTT/STOMP client cannot send or receive"] --> B{"Plugin listener on right protocol/port?"}
    B -- "No" --> B1["Enable plugin, check listeners/firewall"]
    B -- "Yes" --> C{"TLS + authentication + vhost valid?"}
    C -- "No" --> C1["Verify CA, user, permissions, host/vhost"]
    C -- "Yes" --> D{"Exchange and binding match?"}
    D -- "No" --> D1["Verify MQTT / to AMQP . mapping and STOMP destination"]
    D -- "Yes" --> E{"Queue/subscription exists and consumer active?"}
    E -- "No" --> E1["Check queue semantics, session expiry, STOMP durable settings"]
    E -- "Yes" --> F["Check QoS, ACK, retained, retries, resource alarms"]
```

Never tweak parameters blindly before isolating which layer failed. For example, if ports are open yet Java receives nothing because the binding used `devices/rack7/temperature` instead of `devices.rack7.temperature`, raising retries will never fix routing.

## 11. Repeatable Interoperability Test Scenarios

In a staging environment with RabbitMQ, `rabbitmq_mqtt` and `rabbitmq_stomp` enabled, and proper vhosts/users/permissions:

| Test | Steps | Expected Outcome |
| --- | --- | --- |
| **MQTT → AMQP** | MQTT PUBLISH `devices/rack7/temperature` QoS 1; Java queue binds `devices.rack7.temperature` | Java receives payload in vhost `iot` queue |
| **AMQP → MQTT** | Java publishes to `amq.topic` with key `devices.rack7.temperature`; MQTT SUBSCRIBEs `devices/rack7/temperature` | MQTT client receives payload per subscription QoS |
| **STOMP → AMQP** | STOMP SEND to `/topic/devices.rack7.temperature`; AMQP queue binds matching routing key | AMQP consumer receives message |
| **AMQP → STOMP** | AMQP publishes to `orders.status.q`; STOMP SUBSCRIBEs `/amq/queue/orders.status.q` | STOMP receives `MESSAGE`, processes, and sends `ACK` with matching token |
| **MQTT QoS 2 negative** | Attempt MQTT 5.0 PUBLISH with QoS 2 | Plugin rejects QoS 2 with reason code 155; never assume exactly-once |
| **Multi-node retained** | Retained publish on node A, subscribe on node B | Do not assume B sees A's retained message due to node-local store |
| **STOMP transient topic** | Disconnect subscriber before publishing to `/topic/x` | Message may be lost without an active subscription queue |
| **Connection recovery** | Briefly disconnect client after uncertain PUBLISH/ACK | Idempotent retry produces zero duplicate business side effects |

When testing across protocols, keep **the same vhost, JSON payload, and event ID** to separate routing bugs from schema bugs. Verify outcomes by message ID/business records and logs rather than just a client showing "connected."

## 12. Self-Check Questions

1. **Does the MQTT plugin supporting MQTT 5.0 mean QoS 2 is supported?** No. RabbitMQ's MQTT plugin supports QoS 0/1; QoS 2 is unsupported.
2. **If an MQTT client PUBLISHes to `sensors/r1/humidity`, what binding key does an AMQP queue need?** `sensors.r1.humidity` on MQTT's default exchange `amq.topic`.
3. **Which vhost does an MQTT client use by default when `mqtt.vhost = iot`?** `iot`, unless an explicit mapping/override is configured.
4. **Which STOMP destination reads an `orders.jobs` queue precreated by Spring?** `/amq/queue/orders.jobs`.
5. **Does `/topic/news` in STOMP preserve messages while subscribers are offline?** Not by default; regular subscriptions are transient. Use a durable subscription or a dedicated queue.
6. **Can a web browser use raw TCP port 1883 to speak MQTT to RabbitMQ?** Standard browsers use the WebSocket API; you need `rabbitmq_web_mqtt` and a WS/WSS endpoint or a backend gateway.
7. **Should you expect a retained PUBLISH on node A to be delivered to a subscriber on node B?** No; RabbitMQ's retained store is node-local by default.
8. **Is STOMP `ack:auto` equivalent to AMQP manual `basicAck`?** No; `ack:auto` does not wait for the application to finish business processing.
9. **If MQTT-standard shared subscriptions or mandatory MQTT QoS 2 are required, should you default to RabbitMQ's MQTT plugin?** No; evaluate another broker/gateway that supports the full contract.
10. **Within one RabbitMQ cluster, does enabling MQTT/STOMP plugins automatically forward messages between separate RabbitMQ clusters?** No. You still need Federation, Shovel, or an independent integration bridge.

## References

- [RabbitMQ — MQTT Plugin](https://www.rabbitmq.com/docs/mqtt): versions, QoS, topic mapping, sessions, retained messages, permissions, TLS, and limits.
- [RabbitMQ — STOMP Plugin](https://www.rabbitmq.com/docs/stomp): STOMP destinations, ACK/NACK, durable subscriptions, policies, TLS, and AMQP mapping.
- [RabbitMQ — Protocols](https://www.rabbitmq.com/docs/protocols): roles of AMQP, MQTT, STOMP, WebSocket, and HTTP API.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): TCP/TLS ports and listener scopes.
- [RabbitMQ — Web MQTT Plugin](https://www.rabbitmq.com/docs/web-mqtt): MQTT over WebSocket, `/ws` endpoint, WSS.
- [RabbitMQ — Web STOMP Plugin](https://www.rabbitmq.com/docs/web-stomp): STOMP over WebSocket, `/ws` endpoint, WSS.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): MQTT QoS, STOMP, connection, and resource limits.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): guarantee boundaries between publisher, broker, and consumer.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): TTL, dead-letter, queue length, and policy matching rules.

**Key takeaway:** MQTT/STOMP plugins give RabbitMQ **additional client connection protocols**, while **RabbitMQ exchanges, queues, bindings, vhosts, and limits** still govern where messages go and how they are kept. Pick by actual required semantics: MQTT suits devices and QoS 0/1 topics; STOMP suits simple text-based clients; AMQP 0-9-1 suits backends needing strict queue, confirm, ack, and retry control. Across protocol boundaries, test routing, durability, and duplicate handling explicitly.
