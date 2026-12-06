# Checking Compatibility Before Using the Delayed Message Plugin

A RabbitMQ project looking to retry failed messages after 30 seconds often runs into examples declaring an `x-delayed-message` exchange, setting header `x-delay=30000`, and installing the `rabbitmq_delayed_message_exchange` plugin. The example looks concise: no extra retry queues with varying TTLs, each message carrying its own delay. Yet the far more important question is: **is that plugin actually compatible with the broker, cluster, client, storage model, and fault-tolerance requirements of your running system?**

**Note as of authoring (2026-11-28):** the [rabbitmq-delayed-message-exchange](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange) project **is no longer maintained by the RabbitMQ Team**, and the repository was **archived on 2026-09-24**. The plugin depended on Mnesia, whereas RabbitMQ 4.3 removed Mnesia from the broker. RabbitMQ **4.4** (released 2026-10-20) provides **built-in delayed messages for quorum queues** without a plugin; since RabbitMQ **4.3**, quorum queues have supported **delayed retry**. Therefore, the legacy plugin should be treated as a **version-constrained legacy solution**, not the default choice for new projects. These milestones and conditions are based on the [official plugin README](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange/blob/main/README.md), [RabbitMQ 4.4 Highlights](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release), and [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues).

This lesson belongs to the **Retries and Failed Messages** chapter in the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The module focuses on building asynchronous messaging systems with RabbitMQ, understanding exchanges, queues, bindings, and routing; practicing with Java Client or Spring AMQP; and applying publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations. This content provides a **compatibility-verification and decision process before adopting any delay mechanism**, especially when requirements forbid losing messages across node failures or version upgrades.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **legacy Delayed Message Exchange Plugin**, **quorum delayed retry** (RabbitMQ 4.3+), **quorum delayed messages** (RabbitMQ 4.4+), **TTL + DLX**, and **durable schedulers**.
2. Audit the compatibility matrix across **RabbitMQ server version – plugin release – Erlang/OTP – Mnesia/Khepri – runtime/cluster – Java/Spring AMQP** before deployment.
3. Explain `x-delayed-message`, `x-delayed-type`, `x-delay`, routing timing, and `mandatory` limitations in the legacy plugin.
4. Analyze risks of node-local Mnesia storage, broker restarts, permanent node loss, plugin disabling, and RabbitMQ 4.3+ upgrades.
5. Understand the difference between **publisher-scheduled delay** and **consumer-triggered delayed retry**.
6. Write a Java Client example for the legacy plugin (compatible environments only) and a **native delay** example on RabbitMQ 4.4+.
7. Use legacy Spring AMQP `setDelay`, while recognizing the `setDeliveryTime` API in Spring AMQP 4.2+ and the deprecation of legacy plugin APIs.
8. Build a rollout checklist, fault/rollback drill, observability metrics, and safe selection criteria aligned with business contracts.

## 2. “Delay” Has Three Distinct Meanings

Do not lump every mechanism under “delay” and treat them as interchangeable:

| Mechanism | Who Chooses the Delay? | When? | Where Does the Message Wait? | Version / Conditions |
|---|---|---|---|---|
| **Legacy delayed exchange plugin** | Publisher via `x-delay` header | Before the exchange routes to destination queue | Plugin stores message prior to routing | Plugin compatible with older RabbitMQ releases (up to upstream 4.2.x) |
| **Native delayed message** | Publisher via `x-opt-delivery-time` | At publish time | **Inside the quorum queue**, already routed and replicated | RabbitMQ **4.4+**, quorum queue |
| **Native delayed retry** | Consumer / broker retry policy | After failed delivery processing and message return | **Inside the quorum queue** | RabbitMQ **4.3+**, matching policy/config |
| **TTL + DLX retry queue** | Topology/producer via TTL and wait queue | When message enters retry queue | Retry queue, then dead-letters back to work | Multiple RabbitMQ releases; verify semantics and DLX |
| **Durable job scheduler** | Application | Commits `nextAttemptAt`/deadline to DB | Database/job store until claimed | Application-implemented, plugin-independent |

Key distinctions:

- **Delayed message**: “Do not deliver this message to a consumer before 10:05.”
- **Delayed retry**: “Consumer just failed; do not redeliver this message until cooldown elapses.”
- **TTL + DLX**: “Hold message in a retry queue temporarily, then route back via dead-letter exchange.”
- **Durable scheduler**: “Work has a strict execution horizon requiring lookup/cancellation/rescheduling and post-outage reconciliation.”

A producer scheduling an email 2 hours later and a consumer avoiding hot requeuing after HTTP 503 are **two different problems**. RabbitMQ 4.4 solves the first natively on quorum queues; RabbitMQ 4.3 introduced native delayed retry for the second. See [RabbitMQ 4.4 — Three Kinds of Message Delays](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release).

### Where the Message Lives in the Architecture

```mermaid
flowchart TD
    P["Publisher / Outbox"] --> DECIDE{"Broker capability + business needs"}
    DECIDE -->|"Legacy plugin, compatible release"| X["x-delayed-message exchange"]
    X -->|"Routes only after x-delay"| Q1[("Target queue")]
    DECIDE -->|"RabbitMQ 4.4+ / quorum"| E["Regular exchange"]
    E -->|"Routes/replicates immediately"| Q2[("Quorum queue: delayed until x-opt-delivery-time")]
    Q2 -->|"Due time reached"| C["Consumer"]
    DECIDE -->|"Retry-policy delay / 4.3+ quorum"| QR[("Quorum work queue")]
    QR -->|"Delivery fail / delayed retry"| QR
    DECIDE -->|"Need durable, governed schedule"| DB[("Durable scheduler / nextAttemptAt")]
    DB -->|"When due, publish with confirm"| E
```

This diagram does not imply older RabbitMQ versions support all four options. First verify what your **actual broker cluster** supports, not just whether a client library has a matching method name.

## 3. Compatibility Status as of November 2026

| RabbitMQ | Upstream Delayed Exchange Plugin | Quorum Native Delayed Retry | Quorum Native Delayed Messages | Recommended Path |
| --- | --- | --- | --- | --- |
| **3.13.x** | Plugin releases exist for 3.13 series | Not the 4.3 native feature | No | Keep legacy plugin only if risk-assessed, or use TTL+DLX / scheduler |
| **4.0.x** | Matching 4.0.x plugin releases, Mnesia/Khepri caveats | Not yet | Not yet | Plan upgrade; avoid new plugin dependencies |
| **4.1.x** | 4.1.x plugin releases exist | Not yet | Not yet | Verify exact broker/OTP/plugin builds |
| **4.2.x** | **Final upstream release series (4.2.x)** | No 4.3 native mechanism | Not yet | If already using plugin: plan drain/migration before upgrading |
| **4.3.x** | **Legacy upstream plugin incompatible under Mnesia removal** | **Yes**, quorum queues | No 4.4 OSS native publisher delay | Use native delayed retry, TTL+DLX, or scheduler |
| **4.4.x** | **Do not use legacy upstream plugin** | **Yes**, quorum queues | **Yes**, quorum queues | Prefer native delayed messages/retry or scheduler per contract |

**Source and scope note:** this table describes **open-source RabbitMQ and the archived upstream plugin**. Community forks or commercial products may offer different solutions, but require separate evaluation of provenance, support, security, data safety, and licensing; **never assume a “4.3-compatible” fork shares RabbitMQ core guarantees**. For [VMware Tanzu RabbitMQ](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release), commercial delayed-queue features differ from OSS. Cloud providers/managed RabbitMQ support matrices can also differ from self-hosted clusters.

Reference links: [plugin releases](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange/releases), [repository archive](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange), [RabbitMQ 4.3 Highlights](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release), [RabbitMQ 4.4 Highlights](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release), [release information](https://www.rabbitmq.com/release-information).

### Critical Compatibility Conclusion

**Never pick a plugin simply because sample code still compiles.** A Java library can still attach an `x-delay` header against RabbitMQ 4.4; doing so **creates zero delayed semantics** without the plugin exchange type. Conversely, a Spring AMQP 4.2 app calling `setDeliveryTime` still needs a **RabbitMQ 4.4+ broker and quorum queue** for native delayed delivery to execute.

## 4. How the Legacy Plugin Works

On a broker version with the plugin enabled, applications declare:

```text
exchange:
    name = "orders.delay.legacy"
    type = "x-delayed-message"
    durable = true
    args:
        x-delayed-type = "direct"

publisher:
    exchange = "orders.delay.legacy"
    routingKey = "orders.remind"
    header:
        x-delay = 30000  // milliseconds

binding:
    exchange "orders.delay.legacy" --[orders.remind]--> queue "orders.reminders"
```

**`x-delayed-type` is the underlying exchange type used to route** once the timer fires—typically `direct`, `topic`, or `fanout`. The plugin wraps that exchange and postpones routing decisions into the future. Having the target queue exist at publish time **does not guarantee the queue or binding still exists 30 seconds later**.

### Message Dispatch Lifecycle

```mermaid
sequenceDiagram
    participant P as Java/Spring Publisher
    participant X as x-delayed-message Exchange
    participant S as Plugin Storage / Timer
    participant Q as Target Queue
    participant C as Consumer
    P->>X: basic.publish(x-delay=30000, key=orders.remind)
    X->>S: Persist pending message and start timer
    Note over X,Q: Not routed to destination queue yet
    Note over S: Wait approximately 30 seconds
    S->>X: Timer expires
    X->>Q: Route via x-delayed-type
    Q->>C: basic.deliver (when consumer is ready)
```

**Do not read this diagram as promising callback delivery at exact 30,000 ms.** Timers, schedulers, node restarts, queue backlogs, and consumer availability extend observed times.

### `x-delay` Must Use the Right Type and Unit

- Header `x-delay` is a **numeric millisecond value** (e.g., Java `Integer.valueOf(30000)`), not a string `"30s"`.
- The plugin hits Erlang timer limits technically around `(2^32 - 1)` milliseconds (~49.7 days), **yet the README states practical use cases are seconds, minutes, hours, or at most a day or two**.
- Never treat the arithmetic ceiling as guidance to store millions of month-long jobs.
- Values `x-delay <= 0` do not apply a positive delay.
- On messages delivered through the plugin, `x-delay` may arrive with a **negative value** indicating it was previously delayed; never reuse that negative value to reschedule.

### A Delayed Exchange Is Not a Delay Queue

Prior to due time, the message **is not sitting inside the target queue as a normal ready/unacked item**. Therefore:

1. `orders.reminders` queue depth may read 0 even while the plugin holds thousands of delayed messages.
2. Standard queue management tools do not offer equivalent inspection, purge, or selective removal for items sitting inside the plugin.
3. The target queue can be deleted while waiting, turning the message **unroutable** when due.
4. If you need to cancel by `eventId`, change scheduled times, or list all pending jobs, the legacy plugin offers no scheduler API with those guarantees.

## 5. Storage Risk: Node-Local Mnesia Is Not Quorum Replication

Per the upstream README, delayed messages are stored in a **Mnesia table with a single disk replica on the current node**. Timers reinitialize after an orderly node/plugin restart, so a **normal node restart** differs from **losing the node/disk permanently**.

```mermaid
flowchart LR
    LB["Client / load balancer"] --> N1["RabbitMQ Node A"]
    LB --> N2["RabbitMQ Node B"]
    N1 --> S1[("Mnesia delayed data A / 1 disk copy")]
    N2 --> S2[("Mnesia delayed data B / 1 disk copy")]
    N1 -->|"Routes only after delay"| Q[("Quorum target queue")]
    N2 -->|"Routes only after delay"| Q
    S1 -.->|"Permanent Node A loss or plugin disabled"| LOSS["Delayed messages on A can be lost"]
```

**A quorum queue at the destination cannot save messages still waiting inside the plugin.** Replication only protects the **queued copy** after the delay finishes and the message routes into the target quorum queue. Before that moment, the plugin holds scheduled messages in its own storage.

| Event | What Can Be Expected? | What Cannot Be Claimed |
| --- | --- | --- |
| Clean node restart preserving disk/data and plugin enabled | Plugin can recover delayed table and re-arm timers | Exact millisecond firing; zero delay across restart |
| Temporary node disconnect with disk intact | Can resume once node recovers properly | Another cluster member holds a replicated plugin copy |
| Node/disk holding Mnesia delayed table lost permanently | Node-local delayed messages **can be lost** | Quorum target already protected them before routing |
| Disabling plugin on a node with pending delayed items | **README warns undelivered delayed messages will be lost** | Disabling is a harmless rollback step |
| Switching Mnesia → Khepri while plugin is active | Plugin lifecycle must be handled per release notes | Enabling Khepri leaves everything working seamlessly |
| Upgrading broker from 4.2 to 4.3+ | Legacy Mnesia plugin lacks upstream compatibility | Old `.ez` file auto-loads on newer releases |

**This is a data-safety risk, not merely a performance issue.** When business contracts require scheduled jobs to survive node loss, single-node disk storage does not suffice. Use 4.4+ quorum queues or a suitable durable scheduler, combined with outboxes and deadline checks.

## 6. Mnesia, Khepri, and Plugin Activation Order in RabbitMQ 4.0–4.2

The legacy plugin relies on **Mnesia** even when RabbitMQ's primary metadata store uses **Khepri**. Upstream documents three cases:

1. Cluster uses Mnesia: plugin uses Mnesia as in earlier versions.
2. Cluster uses Khepri **before enabling the plugin**: plugin initializes a separate node-local Mnesia instance for delayed storage.
3. Plugin was enabled on Mnesia and **Khepri was enabled afterward**: requires **disabling/re-enabling the plugin or restarting nodes** per release guidance so the plugin initializes compatible storage.

Because disabling the plugin can lose pending delayed items, case three **must undergo data-impact assessment beforehand**—never blindly disable/re-enable in production. Check exact plugin release, RabbitMQ release, drain plans, and backups.

RabbitMQ 4.3 removed Mnesia from the broker, so legacy setups **cannot simply carry forward to 4.3/4.4** by copying `.ez` files.

### Do Not Confuse “Valid Erlang/OTP” with “Valid Plugin”

A version combination must satisfy all constraints together:

\[
\operatorname{Supported}
=\operatorname{BrokerPluginMatch}
\land\operatorname{BrokerOtpMatch}
\land\operatorname{PluginOtpMatch}
\land\operatorname{ClusterCompatibility}
\land\operatorname{OperationalAcceptance}
\]

The final plugin release for RabbitMQ **4.2.x** was built against RabbitMQ 4.2.0 and Erlang/OTP **26.2.5.15** per release notes. The README states **Erlang 26.2 or later** for the last plugin release, yet the **specific RabbitMQ server's supported OTP range** is an independent constraint. An OTP version too new or unsupported by the broker breaks the combination even if plugin docs say “26.2+”.

Never assume that because the RabbitMQ CLI starts, every third-party plugin built around the same era works. Each plugin release targets **one RabbitMQ release series**, and internal API or database schema changes can break compatibility.

## 7. Pre-Installation Compatibility Checklist

| Item to Verify | Mandatory Question | If FAIL |
| --- | --- | --- |
| **RabbitMQ version** | Is cluster 3.13/4.0/4.1/4.2 or 4.3/4.4? | Do not install unsupported plugin binaries |
| **Plugin version** | Does release tag explicitly match broker series? | Choose another approach or pin matching release |
| **Erlang/OTP** | Is OTP supported by both broker and plugin release? | Fix runtime environment before deploying |
| **Mnesia/Khepri** | Current metadata store; enabled before or after Khepri? | Never restart/disable carelessly with pending data |
| **Cluster nodes** | Does every node accepting publishes have plugin enabled? | Isolate traffic / block partial rollouts |
| **Managed service** | Does provider allow custom `.ez` files / enabling plugins? | Use native features or external scheduler |
| **Exchange type** | Is `x-delayed-message` registered on nodes handling declares/publishes? | Deployment failure or channel closure |
| **Routing contract** | Are `x-delayed-type`, bindings, vhost, and permissions right? | Messages can turn unroutable upon expiry |
| **Durability** | Can losing one node lose pending delayed messages? | Switch to replicated native queue / durable store |
| **Scheduling horizon** | Minutes/hours or months/years? | Long-term scheduler if horizon is long |
| **Backlog volume** | How many delayed messages/bytes will sit on each node? | Avoid architectures unsuited for hundreds of thousands/millions |
| **Publisher semantics** | Are `mandatory` and publisher confirms understood on delayed exchanges? | Never claim future routing is guaranteed |
| **Security/ops** | Are plugin provenance, CVEs, support, and rollback approved? | Block production rollout |
| **Upgrade path** | When moving to 4.3/4.4, how are pending plugin items drained/migrated? | Block upgrade or pick another architecture |

### Checking Node State via CLI

```bash
# Run on every node eligible to accept publishes; verify versions/results.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
rabbitmq-plugins list -e
rabbitmq-plugins directories -s

# Inspect exchange types and topology in target vhost:
rabbitmqctl list_exchanges -p / name type durable arguments
rabbitmqctl list_bindings -p / source_name destination_name routing_key
rabbitmqctl list_queues -p / name type durable messages_ready messages_unacknowledged
```

These CLI commands only **read status**; they download or install nothing. Columns and syntax vary by release, and systems may use aliases or different package layouts. `rabbitmq-plugins list -e` checks enabled plugins; **another cluster node can have different state**, so inspect every node publishers can connect to.

On Kubernetes, Docker, VMs, or managed RabbitMQ, verify **image tags, `.ez` plugin packaging inside immutable images, persistent volumes, account permissions, Erlang/OTP runtime, and rollout order**. Copying an `.ez` file manually into a running pod does not persist across autoscaling replacements.

## 8. Trying the Legacy Plugin on a Compatible Broker: Lab Only

**Prerequisites:** broker belongs to a release series still supported by the upstream plugin (e.g., RabbitMQ 4.2.x with plugin release 4.2.x), account holds plugin management permissions on an authorized node, and **zero production delayed messages are pending**. **Never run enable/disable steps on RabbitMQ 4.3/4.4**, and never treat this as standard guidance for new projects.

Example steps by **authorized operations staff** after verifying the binary:

```bash
# Inspect plugin directory; skip if current broker
# is outside legacy plugin support.
rabbitmq-plugins directories -s

# After installing the verified matching .ez binary:
rabbitmq-plugins enable rabbitmq_delayed_message_exchange

# Confirm enabled on this node:
rabbitmq-plugins list -e
```

These illustrate lifecycle commands; **never download binaries from unverified sources**, never bypass supply-chain security checks, and never run `rabbitmq-plugins disable` to “test” on a node holding important delayed data.

### Java Client: Legacy `x-delayed-message` Example

This program is **solely for labs running a compatible plugin**. It creates unique suffixed exchange/queue names and waits briefly for one synthetic message.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

public final class LegacyDelayedExchangeLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        String suffix = UUID.randomUUID().toString().substring(0, 8);
        String exchange = "legacy.delay." + suffix;
        String queue = "legacy.delay.target." + suffix;
        String key = "remind";

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Succeeds only if plugin registered the exchange type.
            Map<String, Object> exchangeArgs = new HashMap<>();
            exchangeArgs.put("x-delayed-type", "direct");
            channel.exchangeDeclare(
                    exchange, "x-delayed-message",
                    true, false, exchangeArgs);

            channel.queueDeclare(queue, true, false, false, null);
            channel.queueBind(queue, exchange, key);

            Map<String, Object> headers = new HashMap<>();
            headers.put("x-delay", Integer.valueOf(3_000));
            String eventId = "evt-legacy-" + suffix;
            byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                    .getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .contentType("application/json")
                            .deliveryMode(2)
                            .headers(headers)
                            .build();

            channel.confirmSelect();
            long started = System.nanoTime();

            // Legacy plugin DOES NOT support mandatory in the sense of
            // guaranteeing the binding still exists at future delivery time.
            channel.basicPublish(exchange, key, false, props, body);
            channel.waitForConfirmsOrDie(5_000L);

            GetResponse received = null;
            for (int n = 0; n < 50; n++) {
                received = channel.basicGet(queue, false);
                if (received != null) {
                    break;
                }
                Thread.sleep(200L);
            }

            if (received == null) {
                System.err.println(
                        "Not observed: inspect plugin, bindings, node, logs");
                // Do NOT delete exchange/queue here: item may still be waiting!
                return;
            }

            long elapsedMs =
                    (System.nanoTime() - started) / 1_000_000L;
            System.out.println("Received " + eventId
                    + " after " + elapsedMs + " ms");
            System.out.println("x-delay header="
                    + received.getProps().getHeaders().get("x-delay"));

            channel.basicAck(
                    received.getEnvelope().getDeliveryTag(), false);
            // Clean up lab artifacts only after handling synthetic message.
            channel.queueDelete(queue);
            channel.exchangeDelete(exchange);
        }
    }
}
```

**Interpreting results accurately:**

1. `basicPublish` with `x-delay=3000` does not prove the receiver will execute at **exact 3,000 ms**. Actual elapsed time includes timer scheduling, routing, queueing, and polling.
2. `waitForConfirmsOrDie` is not proof the destination queue will exist **3 seconds later**. The plugin routes once in the future and **does not support `mandatory` like normal exchanges** for future routing.
3. If exchange type `x-delayed-message` is unregistered, declaration closes the channel with a broker error. Never hot-retry creating the same exchange name.
4. If an exception aborts mid-run, inspect leftover lab topology carefully; blind cleanup can delete waiting delayed data.
5. This example does not replace transactional outboxes, idempotent event IDs, access controls, or multi-node compatibility testing.

### Testing “Route Changes While Waiting”

In a lab vhost with a longer-delayed message (say 15 seconds), publish the message and then **unbind the test queue** before the delay ends. Observe:

- Does the message route to the target anyway?
- Does the original publisher receive a `basic.return` when future routing fails?
- Does the plugin retain any mechanism to retry future routing automatically?

Per the legacy README, the plugin tries routing once when the delay expires and **lacks `mandatory` semantics equivalent to immediate routing**. You therefore need a replayable business event source to detect and recover from such losses.

## 9. Semantics Making the Legacy Plugin Hard to Compare with Normal Exchanges

| Case | Standard Exchange | Legacy Delayed Exchange |
| --- | --- | --- |
| Routing time | Immediately on publish | After `x-delay` if positive |
| Target queue existence at publish | Detectable via `mandatory` and return | No certainty queue exists after delay |
| `mandatory` | Meaningful for immediate routing | **Not supported by plugin as a future-routing guarantee** |
| Publisher confirm | Confirms publish per broker/queue semantics | Cannot prove future target stored message |
| Storage while waiting | Routed queue can be durable/replicated | Plugin stores **node-local Mnesia** before routing |
| Node failure protection | Depends on queue type (quorum replicates) | Zero cross-node replication for pending delayed items |
| Delayed backlog capacity | Bounded by explicit queue depth/byte limits | Legacy plugin unsuited to hundreds of thousands/millions |
| Inspecting/purging pending items | Queue management APIs per queue type | No queue-equivalent operational controls |
| Disabling plugin | Irrelevant to core exchanges | **Undelivered delayed messages can be lost** |
| Upgrading to 4.3/4.4 | Core broker keeps supporting standard exchanges | No upstream compatibility for legacy plugin |

A legacy exchange can **accept publishes and send confirms right now**, yet future delivery still hinges on **bindings/topology and the plugin node** when the timer fires. That is why an initial confirm ACK must never mark a business status as `DELIVERED_TO_CONSUMER`.

## 10. Legacy Spring AMQP: `setDelayed(true)` and `setDelay(...)`

Older Spring AMQP versions prior to native support provide APIs targeting the delayed-message plugin:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LegacySpringDelayTopology {

    @Bean
    DirectExchange legacyDelayExchange() {
        DirectExchange exchange =
                new DirectExchange("legacy.spring.delay", true, false);
        exchange.setDelayed(true);
        // RabbitAdmin declares x-delayed-message
        // with x-delayed-type=direct (when plugin is installed).
        return exchange;
    }

    @Bean
    Queue legacyDelayQueue() {
        return new Queue("legacy.spring.target", true);
    }

    @Bean
    Binding legacyDelayBinding(
            DirectExchange legacyDelayExchange,
            Queue legacyDelayQueue) {
        return BindingBuilder.bind(legacyDelayQueue)
                .to(legacyDelayExchange)
                .with("remind");
    }
}
```

Sending a delayed message:

```java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class LegacySpringDelayPublisher {
    private final RabbitTemplate rabbitTemplate;

    public LegacySpringDelayPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void scheduleReminder(String eventId) {
        byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                .getBytes(StandardCharsets.UTF_8);

        rabbitTemplate.convertAndSend(
                "legacy.spring.delay", "remind", body, message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setContentType(
                            "application/json");
                    message.getMessageProperties().setDelay(15_000);
                    return message;
                });
    }
}
```

**Limits:** this relies on the legacy plugin on a compatible broker. `setDelayed(true)` does not install the plugin. `setDelay(15000)` sets **`x-delay` (relative delay)**, not `x-opt-delivery-time`. Starting with Spring AMQP **4.2.0**, the legacy plugin APIs are **deprecated for removal** per the [2026-11-19 release announcement](https://spring.io/blog/2026/11/19/spring-amqp-4-2-0-available/). Do not choose them as a long-term pattern for new Spring projects.

Multiple Spring `RabbitTemplate` and `RabbitAdmin` instances may boot concurrently; if the broker lacks the delayed exchange type, startup topology declaration can fail. Guard with environment-specific feature flags, verify plugin availability **before deploying**, and never let pods disagree on exchange types.

## 11. RabbitMQ 4.4+: Native Delayed Messages on Quorum Queues

Starting in RabbitMQ **4.4**, publishers can set header **`x-opt-delivery-time`** to an **absolute Unix timestamp in milliseconds**. Messages are **routed and replicated into the quorum queue immediately at publish time**, yet **become available to consumers only at or after the deadline**. This is a major architectural shift:

```mermaid
sequenceDiagram
    participant P as Producer
    participant E as Direct Exchange
    participant Q as Quorum Queue (RabbitMQ 4.4+)
    participant C as Consumer
    P->>E: Publish header x-opt-delivery-time=T
    E->>Q: Route immediately
    Q->>Q: Replicate and hold in delayed state
    Q-->>P: Publisher confirm once safely replicated
    Note over Q,C: Before T: unavailable to consumers
    Note over Q: At T, message becomes eligible
    Q->>C: Deliver subject to consumer credit/scheduling
```

**No future plugin republish step is involved.** Because bindings evaluate at publish time and the quorum queue confirms after replication, this architecture offers clearer data safety and fewer future-topology pitfalls than legacy delayed exchanges. However:

- Producers still need publisher confirms/returns and retries for **UNKNOWN** states.
- Messages **can arrive after T**, never guaranteeing exact execution at T.
- If the target queue is deleted/purged, consumers mis-ACK, or the app ignores deadlines, native delay cannot save the workflow.
- **Delayed messages count toward queue length limits** and can show up under the Delayed column in Management UI.
- Native delay is a **quorum queue capability**; classic targets do not automatically provide equivalent delay behavior.
- When an exchange fans out to multiple queues, **verify every target queue's type** and subscriber contract. Never assume another classic queue delays like the quorum queue.

### Java Client AMQP 0-9-1: Native `x-opt-delivery-time`

Example targeting **RabbitMQ 4.4+**, requiring zero `rabbitmq_delayed_message_exchange` plugin:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class NativeQuorumDelayLab {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        String id = UUID.randomUUID().toString().substring(0, 8);
        String exchange = "native.delay.exchange." + id;
        String queue = "native.delay.quorum." + id;
        String key = "remind";

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    exchange, BuiltinExchangeType.DIRECT, true);
            Map<String, Object> queueArgs = new HashMap<>();
            queueArgs.put("x-queue-type", "quorum");
            channel.queueDeclare(
                    queue, true, false, false, queueArgs);
            channel.queueBind(queue, exchange, key);

            long deliverAt = Instant.now()
                    .plusSeconds(5).toEpochMilli();
            Map<String, Object> headers = new HashMap<>();
            // AMQP 0-9-1 field-table long: Java Long (not String).
            headers.put("x-opt-delivery-time", Long.valueOf(deliverAt));

            String eventId = "evt-native-" + id;
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .contentType("application/json")
                            .headers(headers)
                            .build();

            byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                    .getBytes(StandardCharsets.UTF_8);
            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(
                    (replyCode, replyText, ex, routingKey,
                     p, bytes) -> returned.set(true));
            channel.confirmSelect();

            channel.basicPublish(
                    exchange, key, true, props, body);
            channel.waitForConfirmsOrDie(10_000L);
            if (returned.get()) {
                throw new IllegalStateException(
                        "Unroutable at initial publish");
            }

            System.out.println(
                    "Broker confirmed; delivery deadline=" + deliverAt);

            // Poll without forcing premature message delivery.
            GetResponse delivered = null;
            for (int i = 0; i < 80; i++) {
                delivered = channel.basicGet(queue, false);
                if (delivered != null) {
                    break;
                }
                Thread.sleep(250L);
            }

            if (delivered == null) {
                System.err.println(
                        "No delivery observed: inspect 4.4+, quorum, logs");
                // Never delete queues with uninvestigated events!
                return;
            }

            System.out.println(
                    "Delivered at " + Instant.now()
                    + ", messageId=" + delivered.getProps().getMessageId());
            channel.basicAck(
                    delivered.getEnvelope().getDeliveryTag(), false);

            // Clean up synthetic topology only after ACK.
            channel.queueDelete(queue);
            channel.exchangeDelete(exchange);
        }
    }
}
```

**Comparison against legacy code:**

| Legacy Plugin | Native Quorum 4.4+ |
| --- | --- |
| Exchange type `x-delayed-message` | Standard `direct` exchange |
| **Relative** header `x-delay=5000` | **Absolute** header `x-opt-delivery-time=epochMillis` |
| Pending copy stored in Mnesia on plugin node | Pending copy stored inside quorum queue |
| Routed after timer expires | Routed immediately; only **delivery** is delayed |
| `mandatory` gives no promise for future route | `mandatory`/returns meaningfully validate initial routing |
| Disabling plugin can lose pending items | Zero plugin to disable |
| No quorum replication for pending items | Quorum replication protects confirmed items |

### Absolute Timestamps Require Clock Discipline

With `x-opt-delivery-time`, values are Unix epoch milliseconds. Publishers, brokers, and consumers need disciplined clock synchronization; if a publisher clock drifts by 10 minutes, messages delay by the wrong 10 minutes. Separate **business deadline** (`expiresAt`) from **earliest delivery time** (`deliverAt`): a message arriving late after its business deadline must still be verified by the app before acting.

If the goal is “remind customer after 15 minutes unless order is paid,” scheduling delivery cannot auto-cancel work on its own. Consumers must still read order status and skip invalid work.

## 12. Spring AMQP 4.2+: `setDeliveryTime(Instant)` for Native Delays

Spring AMQP **4.2.0** (2026-11-19) introduced `MessageProperties.setDeliveryTime(Instant)` and `setDeliveryTime(long)`, emitting `x-opt-delivery-time` for RabbitMQ 4.4+ quorum queues. You do **not** call `DirectExchange.setDelayed(true)` for native delayed messages.

Spring publisher example for a standard exchange already provisioned and routed **strictly to eligible quorum queues**:

```java
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.temporal.ChronoUnit;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public final class NativeSpringReminderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public NativeSpringReminderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishReminder(String eventId) {
        Instant readyAt = Instant.now().plus(15, ChronoUnit.MINUTES);
        byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                .getBytes(StandardCharsets.UTF_8);

        rabbitTemplate.convertAndSend(
                "orders.events", "orders.remind", body, message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties()
                            .setContentType("application/json");
                    message.getMessageProperties()
                            .setDeliveryTime(readyAt);
                    return message;
                });
    }
}
```

**Combined requirement:** new Spring AMQP 4.2+ API **and** a RabbitMQ 4.4+ quorum destination. In Spring AMQP 4.1 or earlier, `setDeliveryTime` may not exist; RabbitMQ 4.2/4.3 lacks equivalent native delayed messages. Compile and test against real project dependencies rather than copying method calls without checking versions.

High-reliability systems must also add `RabbitTemplate` correlated publisher confirms/returns, transactional outboxes, event ID/idempotency, retention, and monitoring. Returning from `convertAndSend` **does not prove a business event will be processed by a consumer**.

### Native Exchange/Queue Setup in Spring

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class NativeReminderTopology {

    @Bean
    DirectExchange nativeReminderExchange() {
        // Do NOT call setDelayed(true): use a standard exchange.
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue nativeReminderQueue() {
        return QueueBuilder.durable("orders.reminders")
                .quorum()
                .build();
    }

    @Bean
    Binding nativeReminderBinding(
            @Qualifier("nativeReminderExchange") DirectExchange exchange,
            @Qualifier("nativeReminderQueue") Queue queue) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("orders.remind");
    }
}
```

These beans illustrate **a lab vhost or fresh topology**. If `orders.events` already exists as a topic exchange, redeclaring it as direct triggers `PRECONDITION_FAILED`; match the actual exchange type or pick a separate exchange name. If `orders.reminders` already exists as classic, adding `.quorum()` in code **does not convert the existing queue**; perform proper data migration and policy updates.

## 13. RabbitMQ 4.3+: Native Delayed Retry Is a Different Feature

Starting in RabbitMQ **4.3**, quorum queues support **delayed retry** to curb hot requeue loops when consumers fail. It is **not** an external plugin and requires no `x-delayed-message` exchange.

With delayed retry enabled, the broker holds returned messages in a delayed state before redelivery per policy. Default backoff is **linear**:

\[
\operatorname{delay} =
\min(\operatorname{minDelay}\times \operatorname{deliveryCount},
\operatorname{maxDelay})
\]

For instance, with `minDelay=1000 ms` and `maxDelay=30000 ms`, returns that appropriately increment `delivery-count` wait 1 s, 2 s, 3 s… capped at 30 s. **Do not call this exponential backoff.** See [Quorum Queues — Delayed Retry](https://www.rabbitmq.com/docs/quorum-queues#delayed-retry).

### Choosing Retry Type Is Part of Compatibility

| `delayed-retry-type` | Meaning | Notes |
| --- | --- | --- |
| `disabled` | Delayed retry disabled | Default |
| `all` | Delay all returned messages | Useful for curbing general hot loops |
| `failed` | Delay only returns that increment `delivery-count` | Tied to explicit failures, e.g., reject/failure |
| `returned` | Delay only returns that do not increment `delivery-count` | Can cover explicit nacks in 4.3+ |

Policy keys: `delayed-retry-type`, `delayed-retry-min`, `delayed-retry-max`. Corresponding queue-declaration arguments take the `x-` prefix: `x-delayed-retry-type`, `x-delayed-retry-min`, `x-delayed-retry-max`.

Example policy **for a lab quorum queue** on RabbitMQ 4.3+:

```bash
rabbitmqctl set_policy -p / lab_native_retry \
  '^native\.retry\.work$' \
  '{"delayed-retry-type":"all","delayed-retry-min":1000,"delayed-retry-max":30000}' \
  --priority 10 \
  --apply-to quorum_queues
```

This is a **policy**—it creates no queues, does not convert classic queues to quorum, and does not replace business retry budgets. Declare the quorum source queue in the lab vhost first and verify the policy actually takes effect.

### Key Upgrade Nuance from 4.2 → 4.3: `basic.nack`

RabbitMQ 4.3 changed how quorum queues count unsuccessful deliveries:

- Prior to 4.3, requeuing via `basic.nack` could increment the counter checked by `delivery-limit`.
- Starting in 4.3, explicit `basic.nack` no longer increments `delivery-count` under the new semantics; `basic.reject` denotes failure and increments delivery count.
- Consequently, applications **relying on `delivery-limit` to dead-letter after N calls to `basic.nack(requeue=true)`** may stop behaving as expected, redelivering far longer or indefinitely.
- `delayed-retry-type=all` adds waits to returns, yet **does not create a max business-attempt limit**. You still need error classification and quarantine.

See [Poison Message Handling in Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues#poison-message-handling). This illustrates how **compatibility spans broker runtime semantics on upgrades, not just whether client code compiles**.

### How 4.3 Delayed Retry Differs from 4.4 Delayed Messages

```text
RabbitMQ 4.3 / delayed retry:
    Consumer receives event -> processing fails -> returns delivery
    Quorum queue holds and delays redelivery per retry policy.

RabbitMQ 4.4 / delayed message:
    Producer publishes new message with x-opt-delivery-time.
    Quorum queue accepts and replicates immediately, yet exposes it
    to consumers only once the future timestamp arrives.
```

Never swap **publisher delayed message** `x-opt-delivery-time` directly for **consumer retry outcomes**; their lifecycles and contracts differ. In RabbitMQ 4.4, **AMQP 1.0** consumers can even supply an explicit delivery time when settling with `modified`; that requires matching protocol/library support, not Java Client AMQP 0-9-1.

## 14. TTL + DLX Remains an Alternative, Though Not Strictly Equivalent

TTL + dead-lettering is a long-standing pattern:

```mermaid
flowchart LR
    P["Publisher"] --> W[("Work queue")]
    W -->|"Transient failure -> dead-letter"| RE["Retry exchange"]
    RE --> R[("Retry queue / TTL=30s")]
    R -->|"Expired -> DLX route"| W
    W -->|"Budget exhausted"| D[("Quarantine / DLQ")]
```

For a 30-second delay, a retry queue with `x-message-ttl=30000` holds messages until expiration and dead-letters them back to work. No `x-delayed-message` plugin is needed, and the retry queue can be made durable/replicated. Still:

- Default dead-lettering carries **data-loss risk** if the target fails to confirm republishing.
- With a quorum source queue, assess `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, and target health per your RabbitMQ release.
- TTL expiration/sweeps can **run late**; mixing multiple per-message TTLs in one queue triggers head-of-line effects.
- Every DLX hop requires exact bindings/routing; fixing a binding after a message was discarded will not bring it back.
- A retry cycle can spin endlessly without an **attempt budget**.
- Retried V2 can arrive after V3; if strict per-key ordering matters, enforce version gates or pause/reconcile.

**Advantages over legacy plugin:** wait queues offer standard queue management, metrics, retention policies, and stronger replication depending on queue type instead of a node-local Mnesia table. **Disadvantages:** added topology and dead-letter hops requiring careful ordering and reliability evaluation in both directions.

## 15. Durable Schedulers When Schedules Are Critical Business Data

For schedules spanning **days, weeks, or months**, needing cancellation/rescheduling by order ID, or strict audit contracts, a durable DB scheduler fits better than the legacy plugin.

Illustrative schema:

```sql
CREATE TABLE scheduled_jobs (
    job_id           VARCHAR(100) PRIMARY KEY,
    event_id         VARCHAR(100) NOT NULL,
    aggregate_id     VARCHAR(100) NOT NULL,
    execute_after    TIMESTAMP NOT NULL,
    business_deadline TIMESTAMP NULL,
    status           VARCHAR(30) NOT NULL,
    attempt_count    INTEGER NOT NULL DEFAULT 0,
    next_attempt_at  TIMESTAMP NULL,
    locked_until     TIMESTAMP NULL,
    updated_at       TIMESTAMP NOT NULL
);

CREATE UNIQUE INDEX scheduled_jobs_event_unique
    ON scheduled_jobs (event_id);
```

Database/scheduler flow:

```text
Business transaction:
  COMMIT business state + scheduled_jobs(eventId, executeAfter)

Scheduler worker:
  claim jobs where executeAfter <= now AND status=READY
  with lease/fencing preventing two workers owning the same job
  verify businessDeadline, cancellation, latest business state
  publish with publisher confirms/returns
  set state CONFIRMED / RETRY_WAIT / UNKNOWN accordingly

Consumer:
  process idempotently using (subscriber, eventId)
  ACK only after business commit
```

**This is an architectural sample, not a full SQL transaction.** Design proper DB locks, unique constraints, lease expiry, UTC timestamps, cleanup rules, and atomic persistence of events/jobs in the same transaction. After an UNKNOWN publisher confirm, the scheduler can retry the same event ID → a **valid duplicate delivery**, requiring consumer idempotency.

A durable scheduler adds operational components, yet provides far clearer **job search, cancel/reschedule, replay, and reporting** than a node-local delayed plugin—often outweighing saving a couple of queues or lines of code.

## 16. Practical Decision Matrix

| Contract / Constraint | Legacy `x-delayed-message` | Native Quorum 4.4+ | Native Retry 4.3+ | TTL + DLX | Durable Scheduler |
| --- | --- | --- | --- | --- | --- |
| Producer schedules minutes/hours ahead | Works on older compatible brokers | **Suitable** | Not its primary purpose | Possible, adds extra hops | Yes |
| Consumer failure needs cooldown | Works if republished by design | Can mint new attempts, not a retry policy | **Suitable** | Suitable if properly engineered | Suitable |
| Survives loss of one node while pending | **Not guaranteed** | Quorum replication | Quorum replication | Depends on queue type/DLX strategy | Depends on DB HA |
| Compatible with RabbitMQ 4.4 OSS | **No** with old upstream plugin | **Yes** | **Yes** | Yes | Yes |
| No third-party plugin required | No | Yes | Yes | Yes | Yes |
| Cancel/reschedule by business ID | Lacks suitable scheduler API | Needs extra design | Not this use case | Hard to govern | **Suitable** |
| Months/years horizon | Discouraged | Check retention/limits; not a multi-year store by default | No | Strongly discouraged | **Suitable** |
| Visibility into pending/delayed state | Limited | Delayed column on quorum queues | Native monitoring | Dedicated queues & `x-death` | Queryable job table |
| Multi-tenant fairness/quotas | DIY | DIY | DIY | DIY | Enforceable in scheduler |
| Dependent on `x-delay` client header | Yes | No | No | No | No |

**Starting rules of thumb:**

1. **RabbitMQ 4.4+, quorum queue, producer-scheduled delay:** prefer **native `x-opt-delivery-time`**.
2. **RabbitMQ 4.3+, quorum queue, consumer failures:** evaluate **native delayed retry** first.
3. **Older brokers or separate queue retries needed:** TTL + DLX with reliability review, or scheduler.
4. **Long retention, cancellation, rescheduling, or reconciliation required:** use a durable scheduler even if the broker offers native delays.
5. **Legacy systems still using the plugin:** treat it as technical debt with a migration plan; never install the old plugin on 4.3/4.4 clusters.

No single mechanism fits every workload. A game or cache invalidation may tolerate losing a few delayed alerts, whereas payment reservation timeouts or legal notices may **forbid loss**. Write SLOs covering **data loss tolerance, no-early delivery, acceptable lateness, and duplicate handling** before picking any plugin.

## 17. Plugin Rollout: When Maintaining Legacy Is Unavoidable

If forced to maintain RabbitMQ 4.2.x without immediate upgrade paths, follow this minimum deployment checklist:

1. **Pin exact broker image tags, Erlang/OTP, and plugin releases** across all environments.
2. Fetch binaries only from upstream releases verified by checksum/signature and security approval; never install untrusted builds.
3. Use a **staging environment matching cluster type and metadata store** to verify plugin activation, exchange declaration, and Java/Spring apps.
4. Enable on **every node eligible for publishing**, verifying enabled state and startup logs before shifting traffic.
5. Ensure two service versions never declare the **same exchange with conflicting type/arguments**.
6. Send synthetic `x-delay` publishes to each node; verify delivery timing, routing, and consumer idempotency.
7. Test TCP drops, graceful restarts, **permanent node disk loss**, and future binding failures in the lab.
8. Verify no Khepri/Mnesia lifecycle changes wipe pending plugin tables.
9. Enforce message/byte caps, horizon limits, and event-age tracking in **application code**, since the plugin lacks equivalent queue governance.
10. Maintain an upgrade/cutover roadmap to 4.4 native features or a scheduler; **never leave this dependency open-ended**.

### Why You Cannot Enable the Plugin on One Node Behind a Load Balancer

If a service publishes through a node supporting `x-delayed-message` while another node **lacks the plugin**, outcomes diverge or the broker rejects declarations/publishes. The system may appear healthy for minutes until the load balancer routes a connection to another node. TCP port 5672 health checks are **insufficient** to guarantee uniform plugin capability.

## 18. Safe Migration from Legacy Plugin to Native Delayed Messages

Migrating is more than renaming a header:

```text
Legacy:
  Producer -> x-delayed-message exchange
    -> node-local Mnesia pending store
    -> routes to target queue only after delay

Native RabbitMQ 4.4+:
  Producer -> standard exchange
    -> routes and replicates immediately to quorum queue
    -> becomes available to consumers at delivery time
```

Because storage, routing timing, and semantics differ, **never swap a plugin exchange to a standard exchange with the same name via rolling restart**. Incompatible exchange type/arguments trigger `PRECONDITION_FAILED` on declaration, and pending delayed items will not migrate automatically.

### Cutover Plan Using a Short Freeze Window

1. **Inventory event types** still using `x-delay`, horizons, retention, business deadlines, and outbox/replay sources.
2. **Add durable event IDs / schedule IDs** on producers if absent; assign ownership for unreconciled events.
3. **Provision new topology:** standard exchange + RabbitMQ 4.4+ target quorum queue with matching keys, permissions, and compatible publishers/consumers.
4. **Halt new delayed publishes into the legacy plugin** at a defined cutover timestamp; record watermark and buffer new work in an outbox/scheduler during the freeze.
5. **Drain old delayed messages** from the legacy plugin on the old broker. Wait at least the maximum scheduling horizon plus margin for restarts/backlogs, while knowing **waiting on time alone is insufficient**: reconcile scheduled event IDs against business outcomes.
6. **Reconcile every expected job** into the consumer DB/quarantine, resolving duplicates or UNKNOWNs. The plugin has no full queue-inspection API to list and selectively purge pending items.
7. **Enable new publishers sending `x-opt-delivery-time`** strictly routed to quorum queues. Never route the same event through both legacy and native paths without deduplication.
8. **Monitor delayed counts, publisher confirms, latency, and business completion** during gradual ramp-up.
9. **Disable/remove the plugin only with proof zero critical pending items remain.** If unprovable, establish a backup/replay plan and obtain data-owner sign-off.
10. **Never blindly roll back major broker versions** once metadata/data were written under the newer release. Follow official upgrade/restore procedures.

If a business holds millions of multi-day jobs without a reconciliation ledger/outbox, **upgrading carries schedule-loss risk**—never assume “wait a few minutes” suffices. Build a **migration ledger** and pre-cutover reconciliation checks.

### Migrating Spring Code

| Before | After |
| --- | --- |
| `DirectExchange.setDelayed(true)` | Standard direct/topic exchange, delayed off |
| `MessageProperties.setDelay(15000)` | `setDeliveryTime(Instant)` on Spring AMQP 4.2+ |
| Header `x-delay=15000` | `x-opt-delivery-time=Unix milliseconds` |
| Routed to queue after delay | Routed immediately to quorum queue |
| Plugin file in broker image | Zero plugin required |
| No native delayed queue visibility | Management delayed count on quorum queue |

When sending via AMQP 0-9-1 Java Client, pass a Java `Long` in field-table header `x-opt-delivery-time`; on AMQP 1.0, use the matching **message annotation**. Run integration tests against the **exact RabbitMQ release**, as client methods/annotations may exist without older broker support.

## 19. Rollbacks and Dangerous Operations

| Action | Possible Consequence | Safe Rule |
| --- | --- | --- |
| `rabbitmq-plugins disable` with pending items | **Undelivered legacy delayed messages lost** | Never disable before draining & reconciling |
| Deleting legacy exchange while timers wait | Future routing breaks; message loss risk | Delete only after verified migration |
| Rolling 4.2 → 4.3 upgrade without migration | Legacy Mnesia plugin incompatible | Block upgrade; drain/migrate to native/TTL/scheduler |
| Losing node/disk holding pending items | Node-local Mnesia loses data | Pick replicated storage or durable source |
| Converting classic → quorum by redeclare | Channel closes with `406 PRECONDITION_FAILED` | Provision new queue and migrate safely |
| Calling `setDeliveryTime` targeting classic queue | Lacks equivalent native delayed delivery | Verify target queue type |
| Calling `setDelay` on 4.4 with no plugin | Header creates zero delay | Switch to native API explicitly |
| Both old and new publishers sending same event | Duplicates or out-of-order effects | Stable event IDs, fencing/feature flags, idempotency |
| Stopping node with pending items in prod to test HA | Permanent unrecoverable loss | Inject faults only in lab clusters |

A safe “rollback” is never just disabling a plugin to get a broker booting. If delayed messages represent **business obligations**, verify final outcomes or preserve replay capability before wiping old storage.

## 20. Monitoring: Measure Scheduled Obligations, Not Just Queue Depth

| Metric / Signal | Source | Meaning |
|---|---|---|
| `scheduled_jobs_pending` | App / scheduler | Waiting business obligations |
| `scheduled_job_oldest_age_seconds` | App | Overdue or stuck jobs |
| `scheduled_delivery_lag_seconds` | Subscriber | `actualDeliveryAt - deliverAt`; track p50/p95/p99 |
| `scheduled_publish_confirm_seconds` | Publisher | Publisher confirm latency |
| `scheduled_unknown_attempts_total` | Outbox | Publishes with uncertain outcome |
| `scheduled_business_completion_total` | Subscriber DB | Obligations genuinely completed |
| `scheduled_duplicate_effect_total` | Subscriber DB | Must be 0 with working idempotency |
| Quorum queue delayed count | RabbitMQ 4.4+ / Management UI | Messages awaiting native delivery time |
| Delayed retry count | RabbitMQ 4.3+ / Management UI | Messages cooling down after return |
| `legacy_plugin_pending_estimate` | App registry / custom metric | No complete queue-like pending listing exists |
| Node plugin enabled / health | RabbitMQ | Capability divergence across nodes |
| Disk/memory alarms, queue limits | RabbitMQ | Backlog/delay resource impact |

Metrics prefixed `scheduled_` or `legacy_` are **application instrumentation suggestions**, not built-in RabbitMQ exporter series. With the legacy plugin, `messages_ready=0` on the target queue is **not** proof zero delayed messages remain—they sit inside plugin storage pre-routing.

A key SLI is delivery lateness:

\[
\operatorname{deliveryLateness} =
\max(0,\operatorname{observedAt}-\operatorname{requestedDeliveryAt})
\]

For each cohort of scheduled event IDs, track **business completion rate**:

\[
\operatorname{completionRate} =
\frac{\#\text{IDs validly processed/resolved}}
{\#\text{IDs past due needing resolution}}
\]

Never equate **scheduled delivery** with **business completion**: the broker can deliver right on time while the target service fails for minutes. Without an event registry / processed-events DB to compute completion, zero queue depth never proves zero loss.

### Conditions Worth Alerting On

- A node accepting publisher connections has the plugin disabled/missing.
- Broker upgraded to 4.3+ while deployments still declare `x-delayed-message`.
- A node/disk holding legacy pending items crashes or restarts unexpectedly.
- Events past `deliverAt` lack a business outcome beyond the SLO threshold.
- Rising publisher confirm NACKs/UNKNOWNs or exchange declaration errors.
- Target bindings/queues mutated while legacy delayed items wait.
- Quorum delayed counts approaching queue limits or straining broker resources.
- Different Spring pods emitting `x-delay` vs. `x-opt-delivery-time` for the same event type.

Use low-cardinality metric labels such as `service`, `queue_class`, `routing_version`, `broker_release`, and `status`. Never put `eventId`, emails, or customer data into Prometheus labels due to cardinality and sensitivity.

## 21. Runbook: Delayed/Missing Messages or Rejected Exchange

### A. `x-delayed-message` Unrecognized by Broker

1. Check running **RabbitMQ release** and Erlang/OTP version.
2. On 4.3/4.4, **never copy a 4.2 upstream plugin onto the newer broker**. Switch to native delay/retry, TTL+DLX, or a scheduler.
3. On legacy 4.0–4.2 brokers, inspect plugin release match, enabled status **on every node**, and startup logs.
4. Check Mnesia/Khepri state and plugin activation order; never disable/re-enable with unreconciled pending items.
5. Verify actual exchange type and arguments; redeclaring with another type causes `PRECONDITION_FAILED` and closes the channel.
6. Validate fixes in staging before restoring production traffic.

### B. Publisher Received Confirm, Yet Message Missing After Delay

1. Record `eventId`, connected publisher node, send timestamp, and `x-delay` or `deliverAt`.
2. For **legacy plugin**: check whether plugin routing time arrived, whether bindings existed at that instant, and whether the node holding Mnesia data stayed healthy.
3. For **native 4.4**: check quorum queue type, `x-opt-delivery-time` value/type, clock sync, and delayed count.
4. Verify consumers didn't ACK quickly leaving queue depth at 0.
5. Inspect the business DB / processed-event marker rather than trusting queue depth.
6. Classify evidence-backed status: `NOT_DUE`, `IN_QUEUE_DELAYED`, `PROCESSED`, `UNKNOWN`, `REPLAYABLE`, `UNRECOVERABLE`.
7. On replay, keep **the original event ID with a new attempt ID** and an idempotent consumer.

### C. Native Delayed Retry 4.3+ Still Spinning in a Hot Loop

1. Is the queue genuinely `quorum` on RabbitMQ 4.3+?
2. Is `delayed-retry-type` set to `disabled` or overridden/unmatched by policy?
3. Are `delayed-retry-min`/`max` specified in **milliseconds**?
4. Distinguish `basic.nack` from `basic.reject` against `all`/`failed`/`returned`.
5. Remember the 4.3 `delivery-count` shift: `basic.nack` does not increment count as before.
6. Check whether Spring retries happen **inside the listener** rather than cycling through the broker.
7. Enforce bounded attempts, business deadlines, circuit breakers, and quarantine; delays never heal poison payloads.

## 22. Security and Binary Provenance of Plugins

A plugin executes **inside the RabbitMQ BEAM/Erlang process** alongside the broker, demanding strict security and supply-chain discipline:

| Risk | Mitigation |
| --- | --- |
| `.ez` binary from unverified source | Pin releases, check checksums/provenance, use approved artifact registries |
| Archived / unmaintained plugin | Never assume ongoing security patches; plan replacement |
| Broker / Erlang / OTP mismatch | Check release matrices, validate startup in staging |
| Cluster nodes running mismatched plugins | Use immutable container/VM images; verify every node before rollout |
| Overbroad plugin permissions | Restrict operational roles, manage secrets, require change approvals |
| Long-lived delayed payloads holding PII | Minimize data, apply encryption and retention limits |
| Inability to inspect/purge selectively | Use a business registry/scheduler when cancellation/editing is needed |
| Disabling plugin with pending items | Can lose undelivered items; block in runbooks |

Never embed real credentials in sample code. In critical systems, audit vhost/exchange/queue permissions, TLS, at-rest data access policies, and post-incident reconciliation.

## 23. Mandatory Pre-Production Verification Matrix

| Test | Legacy Plugin 4.2 | Native Quorum 4.4 | Native Retry 4.3+ | Proof Required |
|---|---|---|---|---|
| Broker / OTP / client versions | Mandatory | Mandatory | Mandatory | Exact supported combination |
| Exchange declaration | `x-delayed-message` | Standard direct/topic | Standard direct/topic | Zero `PRECONDITION_FAILED` |
| 5s delay | `x-delay=5000` | `x-opt-delivery-time` | Return + retry policy | No premature delivery |
| Wrong header type | Fail / zero-delay check | Validate Java `Long` epoch ms | Publisher delay header unused | No silent misscheduling |
| Binding edited while waiting | **Future-routing loss risk** | Target queue routed up front | No future exchange routing | Reconcile outcomes |
| Node restart preserving disk | Mnesia recovery tested | Quorum replication/recovery | Quorum recovery | Scheduled state recoverable |
| Disk/node loss holding pending | **Loss possible** | Quorum majority dependent | Quorum majority dependent | Documented data-safety boundary |
| Disabling plugin with pending | **Data loss possible** | N/A | N/A | Prohibited in production |
| 10,000–100,000 delayed jobs | Not designed for huge backlogs by default | Benchmark queue/limits | Benchmark limits | Zero OOM; p99 meets SLO |
| Large payloads | Node-local Mnesia storage | Queue byte limits | Queue byte limits | Enforced byte/size budget |
| Consumer crash / lost ACK | Idempotency required | Idempotency required | Idempotency required | Zero duplicate business effects |
| Multiple publisher pods/nodes | Uniform plugin enabled | Consistent headers/clients/config | Consistent policy | Identical behavior per node |
| Major upgrade rollback | Drain beforehand | Follow broker upgrade guide | Follow broker upgrade guide | No orphaned scheduled IDs |

**Business PASS criteria:** every due event ID reaches a terminal or cleanly recoverable state, zero side effects occur prior to `deliverAt`, completion rate and p99 lateness meet SLOs, and zero duplicate business effects occur. Never stop at checking `basic.publish` exit codes or plugin activation output.

## 24. Hands-On Labs

### Lab A — Building a Real Compatibility Matrix

Record the RabbitMQ server release, Erlang/OTP version, metadata store, plugin release, Java Client, Spring AMQP, queue type, and managed-provider limits of **a lab environment**. Cross-check release notes and decide: legacy plugin, native, TTL+DLX, or durable scheduler.

### Lab B — Unregistered Exchange Type

On a legacy-compatible lab broker without the plugin enabled yet, try declaring `x-delayed-message` and observe the channel exception. Next, **strictly in the lab**, enable the exact matching plugin release and retry. Explain why this step does not apply on RabbitMQ 4.4.

### Lab C — 3-Second Legacy Delay

Run `LegacyDelayedExchangeLab`, recording `sentAt`/`receivedAt`, `x-delay`, exchange type, and target queue depth before/after the wait. Verify why the target reads empty while the plugin still holds the delayed message.

### Lab D — Removing Binding Before Delay Expires

In a lab vhost, publish a 15-second delayed message and unbind the target queue before expiry. Observe results, logs, `mandatory`, and replayability. Prove that target routing **had not occurred yet** at legacy publish time.

### Lab E — Node Restart vs. Volume Loss

In a cluster lab, compare a graceful restart preserving storage against permanently destroying the volume holding synthetic legacy delayed data. Document how **one node-local copy** differs from quorum replication. Never run in production.

### Lab F — 5-Second Native Delayed Message

Run `NativeQuorumDelayLab` on RabbitMQ 4.4+, verifying Java `Long` header `x-opt-delivery-time`, quorum queue type, publisher confirms, and Management delayed count—without enabling the legacy plugin.

### Lab G — Two Queue Types Subscribed Together

In a lab vhost, bind one classic queue and one quorum queue to the same exchange and publish with `x-opt-delivery-time`. Observe each destination's behavior and explain why you can never assume all subscribers delay alike.

### Lab H — Native Delayed Retry

On RabbitMQ 4.3+, declare a quorum queue with `delayed-retry-type=all`, min 1s, max 10s. Have a consumer return messages, measure redelivery intervals, and compare against `disabled`.

### Lab I — `basic.reject` vs. `basic.nack` After 4.3 Upgrade

Test on a lab quorum queue observing `x-delivery-count`/`x-acquired-count` and `delivery-limit`. Show why older code using `basic.nack` to advance delivery counts must be audited.

### Lab J — Spring API Versions

Compile the `setDelay` snippet against a plugin-supporting Spring AMQP release; observe deprecation on Spring 4.2+. Compile `setDeliveryTime(Instant)` on Spring 4.2+ and verify execution against RabbitMQ 4.4 quorum queues.

### Lab K — TTL + DLX Alternative

Construct `work → retry.30s → work` with bindings, manual acknowledgements, and a retry budget. Contrast throughput, observability, and dead-letter transfer risk against native quorum delayed retry.

### Lab L — Delayed Backlog / Capacity

Publish batches of 100, 1,000, and 10,000 synthetic messages; measure memory/disk, publish confirms, queue delayed counts, and p99 lateness. Never push a shared lab broker into disk/memory alarms.

### Lab M — Cutover by Event ID

Use 100 scheduled event IDs across separate legacy and native topologies. Freeze legacy, drain and reconcile, flip routing version; confirm at most one business effect per ID with zero valid events dropped.

### Lab N — Cancelling a Business Schedule

Design a reminder 2 days out when the order pays after 1 hour. Compare cancellation, querying, and auditing across legacy plugin, native delayed queue, and durable scheduler. Ensure consumers check business state before side effects.

### Lab O — Downstream Outage

Simulate Billing HTTP 503 and compare immediate requeue, TTL+DLX, and 4.3 native delayed retry. Measure actual downstream calls, circuit breakers, duplicates, and completion rate. Prove delays alone never fix poison payloads.

## 25. Self-Check Questions

1. Which exchange type and delay header does the traditional delayed plugin use?
2. How do the roles of `x-delayed-type` and `x-delay` differ?
3. When the legacy plugin receives a positive delay, does the exchange route at publish time or when the delay expires?
4. Since when has the upstream repository been unmaintained?
5. Why shouldn't a 4.2 upstream plugin be installed into RabbitMQ 4.3/4.4?
6. What does it mean that each plugin release targets one RabbitMQ release series?
7. Does an Erlang/OTP version meeting plugin requirements guarantee it meets RabbitMQ server requirements?
8. Why doesn't enabling Khepri convert node-local Mnesia delayed messages into quorum-replicated data?
9. How does a graceful node restart differ from permanent loss of the disk holding pending messages?
10. What can happen if you disable the plugin while undelivered delayed messages remain?
11. Why is the legacy plugin unsuited for millions of scheduled messages or multi-month horizons?
12. Does `mandatory=true` guarantee a binding still exists at future routing time?
13. What does a publisher confirm ACK prove, and what does it leave unproven?
14. Which queue type supports native delayed messages in RabbitMQ 4.4?
15. Is `x-opt-delivery-time` relative milliseconds or an absolute Unix timestamp?
16. Which Java type does AMQP 0-9-1 Java Client require for the native delay header?
17. When does RabbitMQ 4.4 route and replicate a native delayed message into a quorum queue?
18. If an exchange routes to both classic and quorum queues, do all destinations delay identically?
19. Which Spring AMQP version introduced `setDeliveryTime(Instant)`?
20. Why aren't legacy `setDelay` and native `setDeliveryTime` just two names for the same header?
21. How does 4.3 delayed retry differ from 4.4 publisher-scheduled delay in terms of who decides and when?
22. Is 4.3 native delayed retry backoff linear or exponential?
23. Does `delayed-retry-type=all` enforce a business `maxAttempts` cap on its own?
24. How did `basic.nack` and `delivery-count` semantics change in quorum queues starting in 4.3?
25. Which legacy-plugin flaws does TTL+DLX solve, and which new risks does it introduce?
26. Which approach should be preferred for jobs needing rescheduling/cancellation by `orderId`?
27. Why can redeclaring an `x-delayed-message` exchange as `direct` with the same name fail?
28. Before disabling the plugin during an upgrade, what evidence is needed beyond target queue depth reading 0?
29. When legacy and native publishers coexist, why are event IDs and idempotency vital?
30. How does clock skew affect `x-opt-delivery-time`?
31. Once the deadline passes while consumers are busy, does native delay force callbacks to run within exact milliseconds?
32. Which SLI proves scheduled business events completed rather than merely confirming at the broker?

## 26. Official References (Verified November 2026)

- [RabbitMQ Delayed Message Exchange Plugin — README (archived)](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange/blob/main/README.md): maintenance status, Mnesia storage, routing, `mandatory`, timers, and limitations.
- [RabbitMQ Delayed Message Exchange Plugin — Releases](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange/releases): plugin builds scoped per release series.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): 4.4+ native delayed messages, 4.3+ delayed retry, delivery counts, and quorum replication.
- [RabbitMQ 4.4 Highlights (2026-10-20)](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release): distinguishing delayed messages, delayed retry, and deferred messages.
- [RabbitMQ 4.3 Highlights (2026-04-23)](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release): quorum improvements and legacy plugin status.
- [RabbitMQ — Release Information](https://www.rabbitmq.com/release-information): releases, patches, and support timelines.
- [RabbitMQ — Plugins](https://www.rabbitmq.com/docs/plugins): installing/checking plugins and cluster management.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): TTL+DLX, routing, and at-most-once/at-least-once transfers.
- [RabbitMQ — Time-to-Live](https://www.rabbitmq.com/docs/ttl): expiration and delayed-retry queue caveats.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): recovery, confirms, and redelivery/duplicates.
- [Spring AMQP 4.2.0 Released (2026-11-19)](https://spring.io/blog/2026/11/19/spring-amqp-4-2-0-available/): native `setDeliveryTime` and deprecation of plugin APIs.
- [Spring AMQP — What's New](https://docs.spring.io/spring-amqp/reference/whats-new.html): native delayed-message APIs.
- [Spring AMQP — Delayed Message Exchange (legacy)](https://docs.spring.io/spring-amqp/reference/4.2/amqp/delayed-message-exchange.html): `setDelayed`, `setDelay`, and `getReceivedDelay`.

## 27. Takeaway

**Seeing an `x-delayed-message` example does not mean the plugin is suitable for production.** You must verify RabbitMQ release, plugin binary, Erlang/OTP, Mnesia/Khepri, cluster nodes, queue types, failure semantics, and upgrade paths. The `rabbitmq_delayed_message_exchange` plugin was **archived and retired from maintenance in 2026**; upstream stores delayed messages in **node-local Mnesia** without quorum replication, so losing a node or disabling the plugin while items are pending can lose scheduled messages.

**On RabbitMQ 4.4+**, producer-scheduled delays should prefer **native `x-opt-delivery-time` on quorum queues**: messages route and replicate immediately, exposing to consumers only when due. **On RabbitMQ 4.3+**, consumer failures can use **native delayed retry**, keeping the `basic.nack`/`delivery-count` shift in mind. Legacy systems or specialized workflows can use TTL+DLX or a durable scheduler after evaluating durability and timing realism; for long-term schedules needing cancellation or editing, a durable scheduler with an explicit source of truth is usually superior.

Ultimately, **delay never implies reliability**. Producers still need publisher confirms/returns, outboxes, and UNKNOWN handling; consumers still need ACKs after commit, event-ID idempotency, retry budgets, and business deadlines. A migration is safe only when **every scheduled obligation is completed or cleanly resolved per contract**, never merely when the old plugin is switched off or queues look empty.
