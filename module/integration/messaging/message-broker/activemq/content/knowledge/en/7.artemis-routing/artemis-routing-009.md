# Diverts, transformers, and message stream splitting

> **Chapter:** Artemis Routing  
> **Focus:** Configuring `divert` in Apache ActiveMQ Artemis to redirect or copy messages between addresses, using filters to select messages and transformers to modify forwarded copies. Examples use Java/Jakarta Messaging, an Artemis broker, and methods to verify message paths.

## 1. Use case: one send, multiple intentional processing paths

An e-commerce system receives payment events. For `OrderPaid` messages in region `APAC`, the Audit team wants **a separate copy** for compliance logging while normal order processing still receives the message as usual. On another stream, transactions with `riskLevel = 'HIGH'` must go to fraud-review consumers **instead of** regular payment consumers.

We want to keep producers simple: producers only know the business target address, without writing code to "also send to Audit" or "choose the Fraud Review queue". Artemis can apply **diverts** inside the broker to route based on message attributes published by the producer.

```mermaid
flowchart LR
    O["Order producer"] --> OI["orders.in"]
    OI -->|"Normal routing"| OM["Queue orders.in<br/>Order processing"]
    OI -. "Non-exclusive divert<br/>OrderPaid AND APAC" .-> OA["audit.orders<br/>Audit queue"]
    P["Payment producer"] --> PI["payments.in"]
    PI -->|"Does not match risk HIGH"| PM["Queue payments.in<br/>Normal payment"]
    PI == "Exclusive divert<br/>riskLevel HIGH" ==> PR["review.payments<br/>Fraud review queue"]
```

These two requirements have different semantics:

- **Non-exclusive divert**: when the filter matches, the message continues to the original address **and** is forwarded to the forwarding address. Fits auditing, monitoring, and copying an event branch.
- **Exclusive divert**: when the filter matches, the message is forwarded to the forwarding address **instead of** normal routing on the source address. Fits priority isolation, moderation, and business triage.

Because diverts run inside the broker, they do not require a Java consumer pulling messages and re-sending via a second producer. Even so, the broker only performs **routing**—it does not guarantee business processing succeeded, nor replace acks/transactions/idempotency.

## 2. Diverts operate at the address, before messages reach queues

In Artemis, producers send messages to an **address**. An address can have queues with routing type `ANYCAST` or `MULTICAST`. A divert attaches to a **source address** and can apply a **filter** to messages passing through that address.

Key configuration elements:

| Divert attribute | Meaning | Example |
|---|---|---|
| `name` | Broker-unique name of the divert, used for management | `copy-paid-apac-to-audit` |
| `address` | Source address where the divert watches messages | `orders.in` |
| `forwarding-address` | Address receiving diverted messages | `audit.orders` |
| `exclusive` | `false`: forward an extra branch; `true`: matching messages skip normal routing at source | `false` / `true` |
| `filter string` | Expression selecting messages by properties/headers supported by core filters | `eventType = 'OrderPaid' AND region = 'APAC'` |
| `transformer` | Broker-side class modifying the diverted message before delivery to forwarding address | `lab.routing.AuditStampTransformer` |

**Exact position of a divert:** the filter is evaluated on the message at the source address; if it matches, the broker forwards to the configured address where destination queues receive according to the target's routing. A divert does not identify a specific consumer, does not create a consumer, and is not equivalent to calling `MessageConsumer`.

### 2.1. Exclusive vs. non-exclusive per message

Suppose source address `events.in` has normal queue `events.in` and forwarding address `events.archive`, with a divert filtering `type = 'IMPORTANT'`:

| Message arriving at source | `exclusive=false` | `exclusive=true` |
|---|---|---|
| `type='IMPORTANT'`, filter matches | Routed at source **and** forwarded to archive | Forwarded only to archive; skipped from normal source routing by this divert |
| `type='NORMAL'`, filter does not match | Routed only at source | Routed only at source |
| No filter configured | Applies to every message passing through the configured address | Applies to every message passing through the configured address |

This describes **a single divert and standard source routing**. When configuring **multiple overlapping diverts**, multiple forwarding addresses, multiple queues, or adding bridges/clusters, verify actual route totals and message copies empirically; never assume a simplified table covers all combinations.

### 2.2. A divert is neither a queue filter nor an application router

| Mechanism | Scope of effect | Notable difference |
|---|---|---|
| **Divert** | Routes from one **address** to **another address** on the same broker | Supports non-exclusive/exclusive, filters, transformers; senders need not know extra routes |
| **Queue filter** | Decides which messages enter a **specific queue** | Does not forward copies to a different address |
| **Consumer selector (JMS)** | Filters which messages a consumer pulls from a destination | Belongs to consumer/session; does not replace broker provisioning/routing |
| **Bridge** | Transfers messages across queues/brokers per bridge config | Built for inter-broker/transport links, unlike local diverts |
| **Producer-side routing** | Producer decides which destination to send to | Couples business code to broker topology; can fit when routing logic is app-owned |

Diverts fit when a routing rule should be **centrally managed in the broker**. If routing requires complex business math, database queries, machine-learning scoring, or external service calls, compute routing properties upstream in a dedicated app/service and pass them as message properties; never turn a synchronous broker transformer into a business service.

## 3. Lab A — Copying APAC OrderPaid events for Audit

Goal: producers send only to `orders.in`. Artemis puts messages into the regular work queue `orders.in`; if both `eventType='OrderPaid'` and `region='APAC'`, it **also places a copy** into queue `audit.orders`.

### 3.1. Address and divert configuration

Insert the following elements into **the corresponding `<core>` section in `broker.xml`** of your Artemis instance. This snippet shows **contents inside** `<core>`, not a standalone complete XML file. If `<addresses>` or `<diverts>` already exist, append nodes into **the existing blocks**; do not create duplicate blocks in the wrong place.

```xml
<addresses>
    <address name="orders.in">
        <anycast>
            <queue name="orders.in"/>
        </anycast>
    </address>
    <address name="audit.orders">
        <anycast>
            <queue name="audit.orders"/>
        </anycast>
    </address>
</addresses>

<diverts>
    <divert name="copy-paid-apac-to-audit">
        <address>orders.in</address>
        <forwarding-address>audit.orders</forwarding-address>
        <filter string="eventType = 'OrderPaid' AND region = 'APAC'"/>
        <exclusive>false</exclusive>
    </divert>
</diverts>
```

Here each queue shares **the same name as its address** to simplify using `context.createQueue("orders.in")` and `context.createQueue("audit.orders")`. In real projects, queues may be named differently from addresses; Artemis clients may then need a **fully qualified queue name (FQQN)** `address::queue` to consume the exact queue.

Points to verify:

1. `orders.in` is the **source address** with an anycast queue for business consumers.
2. `audit.orders` is the **forwarding address** with its own queue; it does **not** magically appear just from `<forwarding-address>` if auto-create is off and unprovisioned.
3. The filter inspects **message properties**, and does not automatically parse JSON fields `eventType` or `region` in the body.
4. `exclusive=false` keeps the order-processing path intact when the filter matches.
5. Pre-configuring both queues keeps test outcomes stable without relying on broker auto-create.

### 3.2. Expected results

| Message sent to `orders.in` | Queue `orders.in` | Queue `audit.orders` | Why |
|---|---|---|---|
| `OrderPaid`, `APAC` | +1 | +1 | Matches both conditions; non-exclusive divert |
| `OrderPaid`, `EU` | +1 | +0 | Region condition does not match |
| `OrderCancelled`, `APAC` | +1 | +0 | Event type condition does not match |
| `OrderPaid`, missing `region` property | +1 | +0 | Filter does not match missing property |

If Audit should receive *all* `OrderPaid` events, filter simply on `eventType = 'OrderPaid'`. To copy every message from the source, omit the filter. Still, evaluate storage/throughput cost and security before copying sensitive payloads for another consumer.

## 4. Lab B — Exclusive divert for high-risk transactions

Goal: producers always send transactions to `payments.in`. Messages with `riskLevel='HIGH'` must be **diverted to** queue `review.payments`. Remaining messages continue into queue `payments.in` for regular consumers.

Add the addresses and divert below into the **existing** `<addresses>` and `<diverts>` blocks in `broker.xml` (separate from Lab A; do not duplicate wrapper tags):

```xml
<!-- Add to existing <addresses> -->
<address name="payments.in">
    <anycast>
        <queue name="payments.in"/>
    </anycast>
</address>
<address name="review.payments">
    <anycast>
        <queue name="review.payments"/>
    </anycast>
</address>

<!-- Add to existing <diverts> -->
<divert name="route-high-risk-to-review">
    <address>payments.in</address>
    <forwarding-address>review.payments</forwarding-address>
    <filter string="riskLevel = 'HIGH'"/>
    <exclusive>true</exclusive>
</divert>
```

With this configuration:

| Message sent to `payments.in` | Queue `payments.in` | Queue `review.payments` |
|---|---|---|
| `riskLevel='HIGH'` | +0 | +1 |
| `riskLevel='LOW'` | +1 | +0 |
| Missing `riskLevel` | +1 | +0 |

Because this is an **exclusive divert**, if `review.payments` is uncreated, has the wrong routing type, lacks a matching queue, or lacks proper permissions/config, matching messages may **fail to reach their expected destination**. Never deploy an exclusive divert on critical business flows without thoroughly testing the target path and monitoring.

**Distinguishing from two consumers reading one queue:** simply attaching a regular consumer and a fraud consumer to `payments.in` makes them **compete** for messages, with no guarantee the fraud consumer receives every high-risk transaction. An exclusive divert routes inside the **broker** before consumers compete.

## 5. Java producer: setting properties for divert routing

The example uses **Jakarta Messaging** `jakarta.jms` and the **Artemis Jakarta client**; the producer talks to a suitable Artemis broker (typically via Artemis Core over TCP). The program sends only to source addresses and **never sends directly** to Audit or Review.

### 5.1. Maven dependency

At minimum, a Java 17 project uses the dependency below; set `artemis.version` to **a chosen Artemis version compatible with your broker/JDK** (e.g., the matching client line tested in the lab). Do not mix `javax.jms` artifacts with `jakarta.jms` imports.

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <artemis.version>2.38.0</artemis.version>
</properties>
<dependencies>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>${artemis.version}</version>
    </dependency>
</dependencies>
```

### 5.2. Standalone runnable program

Name the file `DivertRoutingProbe.java`:

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSConsumer;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;

public class DivertRoutingProbe {
    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            throw new IllegalArgumentException(
                "Usage: send paid-apac|paid-eu|cancel-apac|risk-high|risk-low "
                + "OR receive orders.in|audit.orders|payments.in|review.payments");
        }

        String user = env("BROKER_USER", "lab");
        String password = System.getenv("BROKER_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Set BROKER_PASSWORD");
        }
        String brokerUrl = env("BROKER_URL", "tcp://localhost:61616");

        ConnectionFactory factory = new ActiveMQConnectionFactory(brokerUrl);
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            if ("send".equals(args[0])) {
                switch (args[1]) {
                    case "paid-apac":
                        send(context, "orders.in", "OrderPaid", "APAC", "LOW");
                        break;
                    case "paid-eu":
                        send(context, "orders.in", "OrderPaid", "EU", "LOW");
                        break;
                    case "cancel-apac":
                        send(context, "orders.in", "OrderCancelled", "APAC", "LOW");
                        break;
                    case "risk-high":
                        send(context, "payments.in", "PaymentSubmitted", "APAC",
                             "HIGH");
                        break;
                    case "risk-low":
                        send(context, "payments.in", "PaymentSubmitted", "APAC",
                             "LOW");
                        break;
                    default:
                        throw new IllegalArgumentException("Unknown case: " + args[1]);
                }
            } else if ("receive".equals(args[0])) {
                receiveOne(context, args[1]);
            } else {
                throw new IllegalArgumentException("Unknown action: " + args[0]);
            }
        }
    }

    private static void send(JMSContext context, String address,
                             String eventType, String region, String riskLevel) {
        String traceId = UUID.randomUUID().toString();
        Queue target = context.createQueue(address);
        TextMessage message = context.createTextMessage(
                "traceId=" + traceId + ";type=" + eventType);

        // CORE FILTER inspects message properties, does NOT parse JSON body.
        message.setStringProperty("traceId", traceId);
        message.setStringProperty("eventType", eventType);
        message.setStringProperty("region", region);
        message.setStringProperty("riskLevel", riskLevel);

        context.createProducer()
               .setDeliveryMode(DeliveryMode.PERSISTENT)
               .send(target, message);
        context.commit(); // Send transaction boundary.
        System.out.printf("SENT to=%s type=%s region=%s risk=%s traceId=%s%n",
                address, eventType, region, riskLevel, traceId);
    }

    private static void receiveOne(JMSContext context, String queueName)
            throws Exception {
        Queue queue = context.createQueue(queueName);
        try (JMSConsumer consumer = context.createConsumer(queue)) {
            Message message = consumer.receive(2000L);
            if (message == null) {
                System.out.println("NO_MESSAGE in=" + queueName);
                return;
            }
            try {
                String payload = message instanceof TextMessage
                        ? ((TextMessage) message).getText()
                        : "<non-text-message>";
                System.out.printf(
                    "RECEIVED from=%s traceId=%s type=%s region=%s risk=%s "
                    + "redelivered=%s payload=%s%n",
                    queueName,
                    message.getStringProperty("traceId"),
                    message.getStringProperty("eventType"),
                    message.getStringProperty("region"),
                    message.getStringProperty("riskLevel"),
                    message.getJMSRedelivered(), payload);
                context.commit(); // Intentionally consume and ACK in lab.
            } catch (Exception e) {
                context.rollback();
                throw e;
            }
        }
    }
}
```

In `receive` mode, the program **actually consumes and commits**, reducing the pending count in the queue. To inspect routing prior to consumption, prefer the broker management console or management API; do not run a consumer just to "peek" and expect the queue to stay unchanged.

Run the exercise once the broker has loaded the config and queues are empty:

```text
# Step 1: send 5 messages to 2 source addresses.
send paid-apac
send paid-eu
send cancel-apac
send risk-high
send risk-low

# Step 2: check PENDING message counts across queues (with no consumer running):
orders.in        = 3
audit.orders     = 1
payments.in      = 1
review.payments  = 1

# Step 3: receive from each queue and match traceId before committing.
receive audit.orders       # Receives exact traceId of paid-apac.
receive review.payments    # Receives exact traceId of risk-high.
receive payments.in        # Receives traceId of risk-low.
receive orders.in          # Receives one of the three source events; repeat 3 times to drain all.
```

You can run via Maven `exec:java` or an IDE. Example assuming the project has `exec-maven-plugin` and source under `src/main/java`:

```bash
export BROKER_URL='tcp://localhost:61616'
export BROKER_USER='lab'
export BROKER_PASSWORD='set-your-local-secret'

mvn -q compile exec:java -Dexec.mainClass=DivertRoutingProbe -Dexec.args="send paid-apac"
mvn -q compile exec:java -Dexec.mainClass=DivertRoutingProbe -Dexec.args="send paid-eu"
mvn -q compile exec:java -Dexec.mainClass=DivertRoutingProbe -Dexec.args="send cancel-apac"
mvn -q compile exec:java -Dexec.mainClass=DivertRoutingProbe -Dexec.args="send risk-high"
mvn -q compile exec:java -Dexec.mainClass=DivertRoutingProbe -Dexec.args="send risk-low"
mvn -q compile exec:java -Dexec.mainClass=DivertRoutingProbe -Dexec.args="receive audit.orders"
```

If the Maven project lacks the exec plugin, add `org.codehaus.mojo:exec-maven-plugin` under build plugins or run the class from your IDE. The client connects to the port the broker listens on; port number is merely an endpoint and does not decide divert policies. In production, use TLS and proper secret management.

**Key result:** message `paid-apac` appears in both `orders.in` and `audit.orders` with **the same `traceId` property value** set by the producer; message `risk-high` appears in `review.payments` and **does not** appear in original queue `payments.in` due to the exclusive divert. Do not use `JMSMessageID` as sole proof of the same event across copies/transforms/protocol mappings; use an application-managed `traceId` or business event ID.

## 6. Transformers: modifying diverted copies inside the broker

Often a divert only needs a filter and a forwarding address. When Audit wants to know which rule forwarded a message, you can attach a **transformer** to the divert to add `auditRoute` and a forward timestamp. Transformers execute inside the **broker** process, unlike a `MessageConverter` running in Java clients.

### 6.1. When are transformers appropriate?

Reasonable uses:

- Adding trace properties: `auditRoute=copy-paid-apac-to-audit`.
- Normalizing simple metadata required downstream, such as a stream classification flag.
- Stamping when the message traversed the route to observe latency.

**Inappropriate uses:** synchronous HTTP/database calls, decrypting/logging secrets, heavy CPU work, or making business decisions via external services. Transformers sit directly on the broker's message-processing path, so their latency and exceptions directly degrade throughput and stability.

### 6.2. Artemis Java transformer class

Example using the Artemis 2.x API; compile against **exact broker-matching dependencies/version**, not merely the JMS client version:

```java
package lab.routing;

import org.apache.activemq.artemis.api.core.Message;
import org.apache.activemq.artemis.api.core.SimpleString;
import org.apache.activemq.artemis.core.server.transformer.Transformer;

public final class AuditStampTransformer implements Transformer {
    @Override
    public Message transform(Message message) {
        // Annotate the forwarded message; do not alter business payload.
        message.putStringProperty(
                SimpleString.of("auditRoute"),
                SimpleString.of("copy-paid-apac-to-audit"));
        message.putLongProperty(
                SimpleString.of("auditForwardedAtEpochMs"),
                System.currentTimeMillis());
        return message;
    }
}
```

This class belongs to the **broker-side Artemis API**, not `jakarta.jms.Message` or producer-side APIs. If another Artemis release uses a different `SimpleString` factory method or `Message` signature, compile against that server version's API; never drop a JAR containing only the JMS client into the broker expecting `Transformer` to work.

Build dependency (pin `artemis.version` to your target broker server version and use scope `provided` to avoid bundling duplicate server libraries):

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>artemis-server</artifactId>
    <version>${artemis.version}</version>
    <scope>provided</scope>
</dependency>
```

Update Lab A's divert to invoke the class:

```xml
<divert name="copy-paid-apac-to-audit">
    <address>orders.in</address>
    <forwarding-address>audit.orders</forwarding-address>
    <filter string="eventType = 'OrderPaid' AND region = 'APAC'"/>
    <transformer>
        <class-name>lab.routing.AuditStampTransformer</class-name>
    </transformer>
    <exclusive>false</exclusive>
</divert>
```

Some older Artemis configurations/versions use `<transformer-class-name>...`; this example uses the `<transformer>`/`<class-name>` structure supported by Artemis 2.x. **Do not declare both transformer syntaxes simultaneously** on the same divert.

### 6.3. Deploying and testing the transformer

1. Compile `AuditStampTransformer` into a JAR. Ensure the class implements `org.apache.activemq.artemis.core.server.transformer.Transformer` for the **server version**, without shading a second copy of the Artemis server API into the JAR.
2. Place the JAR on the **broker runtime classpath** according to how your instance is packaged. Standalone instances can use the instance's extra-libs mechanism; Docker deployments must mount/copy the JAR where the image's classloader loads it and persist it across container recreations. **Verify the exact classpath rules of your distribution/image**; dropping a JAR into an arbitrary folder does not guarantee the broker loads it.
3. Declare `<transformer>` in the divert and restart/reload configuration per your broker version. Inspect startup logs for XML parse errors, `ClassNotFoundException`, or `NoClassDefFoundError`.
4. Send `paid-apac` and inspect `audit.orders`; the audit consumer should read `auditRoute` and `auditForwardedAtEpochMs`.
5. Inspect **the copy in `orders.in`** to verify its payload and properties remain intact for business processing. In particular, test behavior if a transformer modifies the body or replaces headers: do not assume all extensions share identical copy semantics across every version and protocol.

In the client example from Section 5, you can extend `receiveOne` to print the metadata:

```java
String auditRoute = message.getStringProperty("auditRoute");
long auditTime = message.propertyExists("auditForwardedAtEpochMs")
        ? message.getLongProperty("auditForwardedAtEpochMs")
        : -1L;
System.out.printf("auditRoute=%s forwardedAt=%d%n",
        auditRoute, auditTime);
```

**Safety point:** write transformers so that if a message is redelivered or re-sent in a test, stamping properties causes no external side effects. Never bill charges, send emails, or create real orders inside a transformer; those belong in consumers with explicit retries and idempotency.

## 7. Evaluation order of filters, transformers, and queue policies

For a typical divert, trace this flow:

```mermaid
flowchart TD
    A["Message enters source address"] --> B{"Divert filter matches?"}
    B -->|"No"| N["Normal routing at source"]
    B -->|"Yes"| C["Optional transformer"]
    C --> D["Forward to forwarding address"]
    D --> E["Routing at destination address<br/>ANYCAST / MULTICAST, queue bindings"]
    C --> F{"exclusive?"}
    F -->|"false"| N
    F -->|"true"| X["Skip normal routing at source for matched message"]
```

The diagram depicts **a single divert** and its logical branches; it does not capture every interaction among multiple diverts.

Common mistakes:

**1. Filtering on a JSON body without setting properties.**

```java
// Body has "region":"APAC", yet broker filters do not auto-parse JSON:
TextMessage message = context.createTextMessage(
        "{\"eventType\":\"OrderPaid\",\"region\":\"APAC\"}");

// Must add typed message properties to use core filters:
message.setStringProperty("eventType", "OrderPaid");
message.setStringProperty("region", "APAC");
```

**2. Sending numbers as strings and comparing numerically.** If you need threshold `riskScore >= 80`, producers should set numeric properties like `setIntProperty("riskScore", 95)`, and filters must use numeric semantics `riskScore >= 80`. Do not assume string `"95"` and integer `95` behave identically in filters.

**3. Forgetting filters belong to the divert, not automatically to the target queue.** If another producer sends directly to `audit.orders`, messages can enter the audit queue bypassing the `orders.in` divert. Combine `send` permissions, routing conventions, and queue filters where needed to restrict sources.

**4. Leaving the forwarding address without matching bindings.** A matching divert does not guarantee message retention if the target lacks a valid queue. With `exclusive=true`, the risk of leaving no copy at the source makes target testing vital.

**5. Creating forwarding loops.** Avoid diverting `A → B` while also configuring `B → A` or chaining addresses back to the origin. Routing loops create unpredictable load and distribution risks; design an **acyclic** address graph for your lab.

## 8. Multi-branch stream splitting: which design to choose?

Suppose the Payment service wants to split into Normal, Manual Review, and Audit:

| Requirement | Recommended configuration | Effect |
|---|---|---|
| All payments stay in normal, yet APAC payments get audited | Non-exclusive divert with matching filter | Normal copy retained; audit gets a matching copy |
| High-risk payments **must not run automatically** | Exclusive divert `riskLevel='HIGH'` to `review.payments` | Matching messages leave the original route |
| Fraud and Accounting both need all events independently | Multicast address/subscription queues or explicit diverts | Each consumer group gets its own backlog |
| Only specific consumers in one queue need different slices | Consider queue filters or separate broker queues | Avoid confusing message selectors with event copying |
| Sending messages between two brokers | Consider bridge/cluster/federation per version and topology | Local diverts on one broker do not replace inter-broker links |
| Simple audit tagging | Broker-side transformer | Do not embed business side effects or slow I/O |

### 8.1. Two diverts on the same source can surprise you

Suppose address `payments.in` has both a **non-exclusive audit divert** and an **exclusive high-risk divert**. A `HIGH` message may match **both rules**. Do not assume "exclusive means no audit copy": exclusive suppresses normal source routing for the messages it handles, while other divert rules may still evaluate per broker semantics/config. To be certain, write integration tests covering **all property combinations**:

| eventType | riskLevel | Output to verify |
|---|---|---|
| `PaymentSubmitted` | `LOW` | Normal, and audit if audit rule matches |
| `PaymentSubmitted` | `HIGH` | Review, and audit if intended; **must never enter automated normal processing** |
| `PaymentCancelled` | `HIGH` | Only queues defined by rules; check whether cancellations need review |
| Missing property | Unknown | Is there a safe fallback; where should unmatched messages go |

In real payment systems, establish **an approved routing matrix** and integration tests before deploying multiple overlapping diverts. When complex mutually exclusive prioritization is needed, compute a `routeClass` field upstream in an app/router service or use explicit intermediate addresses rather than relying on unverified evaluation ordering.

### 8.2. Recommended pattern for sensitive data

Audit often wants fewer fields than the primary processing path. However, **adding a transformer does not automatically make data safe**: if the message body still contains sensitive fields, copying the whole body to the audit queue expands sensitive data exposure. To minimize data exposure, consider **publishing a separate audit event** containing only permitted fields, or thoroughly testing a transformer's handling of body, encoding, integrity, headers, and policies before production. Audit consumer permissions, TLS, retention, and DLQ must be configured independently for the audit queue.

## 9. Preserving delivery, transactions, and error handling on target branches

Diverts decide **routing**, not **processing success**. For persistent messages, the broker persists per configuration; if a producer sends inside a JMS transaction, divert routing follows the broker's transaction handling. When Audit or Fraud consumers receive messages, each queue manages its own acknowledgments and backlog.

For example, a `paid-apac` message reaches both:

```text
orders.in        -> Order consumer: commits successfully
audit.orders     -> Audit consumer: rolls back due to database error
```

Outcome: the order-processing queue copy is ACKed, while the audit copy can **redeliver** and eventually move to **DLQ** per policy. Never use an empty `orders.in` queue to conclude Audit also succeeded.

Checkpoints to verify:

- **Delivery mode:** producers use `PERSISTENT` when messages must survive broker restarts per store capabilities; never rely on `NON_PERSISTENT` for durability.
- **Ack/transactions:** commit/rollback happens per consumer/session; JMS transactions do not automatically wrap external databases.
- **Redelivery & DLQ:** policies can differ across original, audit, and review queues; a poison message in Audit must not block the primary order pipeline.
- **TTL/expiry:** an expired message may not reach consumers even after a successful divert; check expiry addresses and policies.
- **Duplicate processing:** on retries or crashes near commit time, consumers must use `traceId`/business event IDs for idempotency. Both audit and business branches must guard against duplicate effects.
- **Backpressure:** adding copy branches increases stored message counts; a slow Audit consumer can grow backlog and broker disk/memory usage, impacting the whole instance.

Do not assume "one send means both consumers process atomically". Diverts guarantee broker-level routing, while each consumer has its own processing, ack, and failure lifecycle.

## 10. Deployment, monitoring, and troubleshooting

### 10.1. Steps to roll out configuration changes

1. **Snapshot active config:** identify the exact Artemis instance, loaded `broker.xml`, source addresses, target queues, and existing diverts. Keep rollback backups of config and old transformer JARs.
2. **Provision destinations:** pre-create addresses and queues and verify routing types. In production, avoid accidentally relying on auto-create.
3. **Apply diverts:** use consistent names, filter on typed properties, and enable `exclusive=true` only after proving the target path has consumers and error handling.
4. **Deploy transformers if any:** server-version-matched JAR on broker classpath; test signatures and classloading in a production-like staging environment.
5. **Activate changes:** reload/restart per your broker version's capabilities and check startup logs to rule out XML/classloading errors; do not assume every `broker.xml` change hot-reloads.
6. **Run negative and positive tests:** send matching, non-matching, missing-property, and mistyped-property messages, verifying counts across **all involved queues** with consumers paused.
7. **Enable ongoing observability:** messages added, ready/delivering counts, consumer counts, redeliveries, expiry/DLQ, disk/paging, memory, and transformer errors.
8. **Maintain a rollback path:** if misrouted, restore old divert config; inspect backlog created on new branches before deleting queues. Changing config does not move already-diverted messages back to the source.

### 10.2. Practical troubleshooting matrix

| Symptom | Possible cause | How to verify |
|---|---|---|
| Audit queue stays at 0 | Wrong filter name/type; producer omitted property; divert not loaded; target has no queue; audit consumer drains too fast | Inspect actual properties, broker logs, loaded config, queue bindings, and consumer count |
| HIGH messages still enter normal | `exclusive` set to `false`; filter mismatch; sent to wrong source; missing/wrong property | Test a tracked HIGH message by traceId, check source and filter |
| HIGH messages vanish from normal yet review is empty | Exclusive route matched yet target lacks valid queue, expired/DLQ'd, or review consumer already ACKed | Inspect address/queue bindings, logs, delivering, DLQ, expiry, audit trail |
| Audit sees two copies of one event | Producer retried/duplicated; two diverts matched; client replayed; overlapping routes added | Reconcile business `traceId`, idempotency policy, and all diverts on the address |
| Broker fails to initialize transformer | JAR not on classpath; wrong class name; API version mismatch | Check `ClassNotFoundException`/`NoClassDefFoundError`, version, and build artifact |
| Routing works yet review queue grows endlessly | Review consumer offline/slow, transaction rollbacks, unconfigured DLQ | Check consumer count, delivering/ready, redelivery delay, and capacity |
| Routing behaves differently after restart | Edited wrong config file/instance; swapped image; auto-create or XML not applied | Identify exact broker instance and `broker.xml`, read startup log, re-run test matrix |

### 10.3. Minimum evidence to record

For each route, record:

```text
Route: copy-paid-apac-to-audit
Source address: orders.in
Forwarding address: audit.orders
Rule: eventType = 'OrderPaid' AND region = 'APAC'
Exclusive: false
Message traceId: <actual ID>
Queue orders.in: <ready/delivering before/after>
Queue audit.orders: <ready/delivering before/after>
DLQ/expiry: <result>
Transformer loaded: <class name / server version>
Expected: 1 normal + 1 audit
Observed: <measured values>
```

Specifically, compare **before/after metrics with consumers paused** or use non-acking browse tools so fast consumers draining queues to 0 do not mislead you into thinking a divert failed to fire.

## 11. Verifiable practice exercises

**Exercise 1 — Conditional copying.** Starting with Lab A, publish `OrderPaid/APAC`, `OrderPaid/EU`, and `OrderCancelled/APAC`. Build a `traceId → queues observed` table. Explain why only one event was forwarded to Audit while all three entered the original queue.

**Exercise 2 — Exclusive redirection.** Enable Lab B. Publish `PaymentSubmitted` with `riskLevel=HIGH`, `LOW`, and missing `riskLevel`. Prove only the HIGH event reaches `review.payments`, while the other two enter `payments.in`. Test with zero active consumers too.

**Exercise 3 — Numeric filtering.** Add Java property `message.setIntProperty("riskScore", 91)`; change the rule to `riskScore >= 80`. Send scores 79, 80, and 91 to verify boundary values. Send one message with `riskScore` as a `String` property to demonstrate why exact types matter.

**Exercise 4 — Transformers.** Package `AuditStampTransformer` into the broker and enable it on Lab A. Inspect `auditRoute` and `auditForwardedAtEpochMs` on the audit queue, then compare against the normal-processing copy sharing the same `traceId`. Explain why you must not call a payment gateway inside a transformer.

**Exercise 5 — Independent failure handling.** On a non-exclusively diverted message, have the Order consumer commit while the Audit consumer rolls back. Observe redelivery, DLQ, and verify Audit's failure does not re-trigger Order business side effects.

**Exercise 6 — Overlapping route matrix.** Add a non-exclusive audit divert on `payments.in`, then send HIGH/LOW. Record **expected outcomes** beforehand, compare against broker behavior, and adjust the design if requirements state HIGH must reach only Review and never Audit. Do not rely on divert declaration order without verified proof on your running version.

## 12. Technical summary

The core of **diverts, transformers, and stream splitting** lies in explicitly defining:

- Which **source address** triggers the divert, which **filter** matches properly typed properties, and whether the **forwarding address** has valid queue bindings.
- **Non-exclusive** to preserve the original path and add a branch; **exclusive** to divert matching messages away from the original path. Non-matching messages continue along normal routing.
- **Transformers** run **inside the broker** on the divert path; keep them lightweight, testable, free of business I/O, and matched to the server API.
- Application **`traceId`** lets you correlate copies across queues; acks, redelivery, DLQ, and idempotency must be handled independently on each consumer branch.
- **Test the full routing matrix and observe live behavior** before deployment, especially with exclusive diverts or multiple overlapping rules.

Used properly, diverts let Artemis split message streams centrally in the broker while producers publish only to their primary business destination. The prerequisite for reliability is exact source–filter–destination configuration, disciplined transformers, and thorough testing of both matching and non-matching cases.
