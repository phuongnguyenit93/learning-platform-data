# Building a Java Application to Send, Receive, and Observe the Full Message Lifecycle

> **Chapter:** Comprehensive Hands-On Practice  
> **Scope:** RabbitMQ 4.4, AMQP 0-9-1, RabbitMQ Java Client, Maven, Docker Compose, Management UI/HTTP API, and Java/Spring AMQP integration mindset.  
> **Primary Objective:** Build a **runnable lab Java application** that both publishes and consumes messages; trace a message from the moment the publisher sends it through exchange routing, queue storage, consumer delivery, and ACK or NACK, then observe the DLQ and failure states.

**Safety Note:** All examples are intended strictly for local Docker/lab environments with sample credentials. Do not use these passwords, non-TLS configurations, `docker compose down -v`, queue purge/delete operations, or Management UI message retrieval on production or shared brokers. At-least-once guarantees, publisher confirms, quorum behavior, and dead-lettering must be evaluated against a real cluster and queue type; a **single-node lab is not an HA system**.

## 1. Final Deliverable: What Will We Build?

A Java application with four commands:

- `setup`: Declares the topic exchange, work queue, dead-letter exchange, dead-letter queue, and bindings.
- `publish <mode> [eventId]`: Publishes an event with an ID and metadata, enabling mandatory returns and publisher confirms.
- `worker`: Receives messages using manual acknowledgements, logs states, and ACKs on success or NACKs without requeue on simulated failure.
- `status`: Quickly checks the Ready message count and consumer count via AMQP passive queue declare.

Modes to test:

| Mode | Routing key | What does the worker do? | Expected state |
| --- | --- | --- | --- |
| `ok` | `orders.created` | Simulates successful processing | Consumer ACK, main queue decreases |
| `slow` | `orders.created` | Waits 12 seconds then processes successfully | Unacked can be observed while waiting, followed by ACK |
| `fail` | `orders.created` | Simulates a permanent business failure | NACK `requeue=false`, broker dead-letters to DLQ |
| `unroutable` | `orders.unknown` | No matching binding | Broker `basic.return` if `mandatory=true`; publisher may still receive confirm ACK |
| `ok` with duplicate `eventId` | `orders.created` | Simulates duplicate receipt with in-memory inbox | Logs duplicate and ACKs without re-applying the simulated side effect |

**Key takeaway:** A `basicPublish` call returning successfully is **not enough** to prove that a message reached a queue. Publisher confirm reports that the broker handled the publish, mandatory return reports unroutable cases, consumer ACK confirms that the delivery was processed, while **business success** must be measured in the application/DB.

### 1.1. Architecture Diagram

```mermaid
flowchart LR
    PUB["Java Publisher"] -->|"basic.publish mandatory + confirms"| EX{{"lab.orders.events (topic)"}}
    EX -->|"binding: orders.created"| WORK[("lab.orders.work (quorum)")]
    EX -. "unroutable: basic.return" .-> PUB
    WORK -->|"basic.deliver autoAck=false"| CON["Java Worker"]
    CON -->|"basic.ack after success"| WORK
    CON -->|"basic.nack requeue=false on fail"| WORK
    WORK -->|"dead letter"| DLX{{"lab.orders.dlx (direct)"}}
    DLX -->|"orders.failed"| DLQ[("lab.orders.failed (quorum)")]
    MGMT["Management UI / HTTP API"] -. "Ready, Unacked, ACK, DLQ" .-> WORK
    MGMT -. "Failed queue depth" .-> DLQ
```

The entire topology runs in **vhost `/` of a single lab RabbitMQ node**. A single-node quorum queue still exhibits quorum queue semantics but **provides no node-level fault tolerance**; evaluating replicated quorum behavior requires building a cluster of three or more nodes in a separate extended exercise.

### 1.2. Observation Checkpoints

| Checkpoint | Where to observe | Evidence |
| --- | --- | --- |
| Publisher prepares event | Java stdout | `eventId`, `kind`, routing key, timestamp |
| Publish to exchange | Java stdout / RabbitMQ exchange stats | Publish attempt and `messageId` |
| Exchange routing | Bindings in Management UI | `orders.created` matches work queue |
| Message in Ready queue | Management UI/API | `messages_ready` increases when worker is not running |
| Worker receives delivery | Java stdout / queue Deliver rate | Delivery tag, redelivered flag, event ID |
| Worker processing | Management UI/API | `messages_unacknowledged` may increase |
| Worker ACK | Java stdout / ACK rate | Ready/Unacked decrease after processing |
| Worker NACK | Java stdout / redelivery/DLX stats | Main queue decreases and DLQ increases |
| Unroutable publish | Return callback + confirm | `basic.return` present, even with confirm ACK |
| Consumer interrupted | Connection/queue state | Unacked messages not yet ACKed are requeued and may be redelivered |

## 2. Minimum Knowledge to Recall Before Coding

RabbitMQ is a message broker. Producers send messages **to an exchange**, and the exchange uses bindings and routing keys to decide **which queue(s)** receive them. Consumers subscribe to a queue and receive deliveries over a channel.

```mermaid
sequenceDiagram
    participant P as Java Publisher
    participant E as Exchange
    participant Q as Work queue
    participant C as Java Consumer
    participant DLX as Dead-letter exchange
    participant D as Dead-letter queue
    P->>E: basic.publish(order.created, messageId)
    E->>Q: Route by binding
    Q-->>P: Publisher confirm ACK (via broker)
    Q->>C: basic.deliver(tag, autoAck=false)
    alt Business success
        C->>C: Commit business state
        C->>Q: basic.ack(tag, false)
    else Permanent failure
        C->>Q: basic.nack(tag, false, false)
        Q->>DLX: Republish dead-letter
        DLX->>D: Route orders.failed
    end
```

**Commonly confused concepts:**

| Term | Meaning | Do NOT infer |
| --- | --- | --- |
| `durable queue` | Queue declaration persists across broker restarts | Messages are always safe if the client has not received confirm |
| `persistent message` | Message has delivery mode 2 | Message has been processed by consumer |
| `publisher confirm ACK` | Broker confirms the publish per route/queue type | Message was definitely routed if mandatory return is not checked |
| `basic.return` | Message has mandatory flag and could not be routed to any queue | Broker is NACKing the publish |
| `messages_ready` | Messages waiting for delivery | Total unfinished messages |
| `messages_unacknowledged` | Deliveries sent, awaiting consumer ACK | Consumer is definitely actively running on CPU |
| `consumer basic.ack` | Consumer acknowledges a delivery | DB transaction automatically committed |
| `basic.nack(requeue=false)` | Do not return delivery to source queue | DLQ definitely received it when DLX is misconfigured/missing |
| `redelivered=true` | Delivery shows signs of having been delivered previously | Unique message ID caused the business effect twice |

A production system must combine publisher confirms, manual consumer ACK, idempotent business processing, bounded retries, and DLQs to achieve the required level of reliability. **End-to-end exactly-once does not emerge automatically** when using RabbitMQ.

## 3. Environment Prerequisites and Pinned Versions

This lab uses illustrative versions verified in the current ecosystem as of **November 28, 2026**:

| Component | Version/Range | Purpose |
| --- | --- | --- |
| Java | JDK 17 or higher | Compile and run code |
| Apache Maven | Maven 3.9+ (or Java 17 compatible) | Dependencies/build |
| Docker Engine + Compose | Version supporting `docker compose` | Run RabbitMQ locally |
| RabbitMQ Server | `rabbitmq:4.4.1-management` | AMQP, Management UI, and CLI inside container |
| RabbitMQ Java Client | `com.rabbitmq:amqp-client:5.38.0` | `Connection`, `Channel`, publish/consume/ACK |
| SLF4J Simple | `org.slf4j:slf4j-simple:2.0.17` | Display logging for Java client |
| Browser/curl | Any suitable HTTP client | Observe Management UI / HTTP API |

Versions are **pinned in the lab for reproducibility**, not as a recommendation to pick the latest version for every production setup. When applying in enterprise environments, check Java Client security updates, RabbitMQ/Erlang compatibility, plugins, and Docker image digests according to your change policy.

### 3.1. What to Know When Your Environment Differs

- If Docker runs on a remote host, `127.0.0.1` in Compose is the loopback **of the host running Docker**, not your local machine. Use a controlled SSH tunnel/VPN instead of exposing lab passwords to the Internet.
- If RabbitMQ is already running locally, ports `5672` and `15672` may be occupied; change the **host port mapping** or stop the appropriate lab container.
- If using Windows PowerShell, commands with `\` line continuations in the Bash sections may need to be written on a single line; Maven/Java itself does not depend on Bash.
- If the environment only allows CI with Podman/Kubernetes, the AMQP model still applies, but you must provision dedicated endpoints/credentials separately.
- Do not run fault-injection exercises on shared internal clusters.

## 4. Create Project Structure

Create a **dedicated directory** on your lab machine; in this documentation task, the snippets below are documentation content, **not auto-generated project files**.

```text
rabbitmq-lifecycle-lab/
├── compose.yaml
├── pom.xml
└── src/
    └── main/
        └── java/
            └── edu/
                └── lab/
                    └── rabbitmq/
                        └── LifecycleLab.java
```

Initialization example using Bash:

```bash
mkdir -p rabbitmq-lifecycle-lab/src/main/java/edu/lab/rabbitmq
cd rabbitmq-lifecycle-lab
```

On Windows PowerShell, you can use `New-Item -ItemType Directory -Force` and create the files in your IDE; WSL is not required to run Java/Docker Desktop.

## 5. Run RabbitMQ with Docker Compose

Create `compose.yaml`:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4.4.1-management
    container_name: rabbitmq-lifecycle-lab
    hostname: rabbitmq-lifecycle-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
      - "127.0.0.1:15692:15692"
    environment:
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: labpass
      RABBITMQ_DEFAULT_VHOST: "/"
    volumes:
      - rabbitmq_lab_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 12

volumes:
  rabbitmq_lab_data:
```

**Why this configuration?**

- Port 5672 is non-TLS AMQP **strictly for the loopback lab**.
- Port 15672 is RabbitMQ Management UI/HTTP API; 15692 is for the Prometheus plugin when enabled in the extension section.
- The `lab/labpass` credentials are for lab use only; **never put production credentials in Docker Compose/Git**.
- A named volume demonstrates container restarts without deleting the queue/message store.
- The `ping` healthcheck confirms the Erlang node responds to probes; it does **not** prove individual queues/consumers or business SLOs are healthy.

### 5.1. Start and Verify

```bash
docker compose up -d
docker compose ps
docker exec rabbitmq-lifecycle-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-lifecycle-lab rabbitmqctl status
```

Open Management UI at `http://127.0.0.1:15672` and log in with the lab credentials. The **Queues and Streams**, **Exchanges**, and **Connections** tabs will be used in the following steps.

If the broker is not yet `healthy`, inspect:

```bash
docker compose logs --tail=120 rabbitmq
docker compose ps
```

Do not proceed with topology deployment if the container is crashing or restarting continuously.

### 5.2. Ensure Namespace and Permissions

The lab uses the default vhost `/`. In RabbitMQ, a **vhost is not a Kubernetes namespace** and is not a queue-name prefix. The `lab` user is created for that vhost by the Docker image. When moving to another environment, the app should be granted least-privilege `configure/write/read` permissions, or an admin/operator should manage topology separately.

### 5.3. Clean Preconditions Before Each Run

A quorum queue's type and optional arguments attached at declaration time cannot be altered in place. If you manually modified `lab.orders.work` in the lab, running `setup` again may trigger `PRECONDITION_FAILED` due to mismatched properties. Do not delete a shared queue to "fix" it without asking its owner; in a disposable lab, see the cleanup section at the end.

## 6. Configure Maven to Package an Executable `java -jar` Application

Create `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>edu.lab.rabbitmq</groupId>
  <artifactId>rabbitmq-lifecycle-lab</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>com.rabbitmq</groupId>
      <artifactId>amqp-client</artifactId>
      <version>5.38.0</version>
    </dependency>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-simple</artifactId>
      <version>2.0.17</version>
      <scope>runtime</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-shade-plugin</artifactId>
        <version>3.6.1</version>
        <executions>
          <execution>
            <phase>package</phase>
            <goals>
              <goal>shade</goal>
            </goals>
            <configuration>
              <transformers>
                <transformer implementation=
                    "org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                  <mainClass>edu.lab.rabbitmq.LifecycleLab</mainClass>
                </transformer>
              </transformers>
            </configuration>
          </execution>
        </executions>
      </plugin>
    </plugins>
  </build>
</project>
```

`maven-shade-plugin` builds an executable JAR bundling dependencies so it can be run with `java -jar`. If your organization manages dependencies via a BOM/Maven Enforcer, use versions vetted and secured in that environment.

**Note:** This configuration targets Java 17. The RabbitMQ Java Client works with other JDKs depending on version, but the example uses Java 17 `switch` expressions and standard APIs for lab consistency. Spring Boot is not needed for this foundational lab; the final section describes how to transition to Spring AMQP.

## 7. Write the Complete Java Application

Create `src/main/java/edu/lab/rabbitmq/LifecycleLab.java` with the following full contents. The goal is **a single executable JAR** running multiple commands across multiple terminals without needing a framework or specialized IDE.

```java
package edu.lab.rabbitmq;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.CancelCallback;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class LifecycleLab {
    private static final String EVENTS_EXCHANGE = "lab.orders.events";
    private static final String WORK_QUEUE = "lab.orders.work";
    private static final String WORK_KEY = "orders.created";
    private static final String DLX_EXCHANGE = "lab.orders.dlx";
    private static final String FAILED_QUEUE = "lab.orders.failed";
    private static final String FAILED_KEY = "orders.failed";

    private LifecycleLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            usage();
            return;
        }

        String command = args[0];
        ConnectionFactory factory = new ConnectionFactory();
        String uri = System.getenv().getOrDefault(
                "AMQP_URI", "amqp://lab:labpass@localhost:5672/%2F");
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);
        factory.setConnectionTimeout(5_000);

        // Plain Java client; Spring AMQP has its own recovery.
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);

        try (Connection connection =
                     factory.newConnection("lifecycle-lab-" + command);
             Channel channel = connection.createChannel()) {

            switch (command) {
                case "setup" -> setup(channel);
                case "publish" -> {
                    if (args.length < 2) {
                        usage();
                        return;
                    }
                    String eventId = args.length >= 3
                            ? args[2] : UUID.randomUUID().toString();
                    publish(channel, args[1], eventId);
                }
                case "worker" -> worker(channel);
                case "status" -> status(channel);
                default -> usage();
            }
        }
    }

    private static void setup(Channel channel) throws Exception {
        // This topology setup belongs to lab code. In production,
        // it should have a separate owner: IaC/Topology Operator/admin.
        channel.exchangeDeclare(
                EVENTS_EXCHANGE, BuiltinExchangeType.TOPIC, true);
        channel.exchangeDeclare(
                DLX_EXCHANGE, BuiltinExchangeType.DIRECT, true);

        Map<String, Object> workArgs = new HashMap<>();
        workArgs.put("x-queue-type", "quorum");
        workArgs.put("x-dead-letter-exchange", DLX_EXCHANGE);
        workArgs.put("x-dead-letter-routing-key", FAILED_KEY);

        channel.queueDeclare(
                WORK_QUEUE, true, false, false, workArgs);

        Map<String, Object> failedArgs = new HashMap<>();
        failedArgs.put("x-queue-type", "quorum");
        channel.queueDeclare(
                FAILED_QUEUE, true, false, false, failedArgs);

        channel.queueBind(WORK_QUEUE, EVENTS_EXCHANGE, WORK_KEY);
        channel.queueBind(FAILED_QUEUE, DLX_EXCHANGE, FAILED_KEY);

        log("TOPOLOGY_READY", "-",
                EVENTS_EXCHANGE + " -> " + WORK_QUEUE
                + "; " + DLX_EXCHANGE + " -> " + FAILED_QUEUE);
        log("TOPOLOGY_NOTE", "-",
                "quorum queues on one lab node have NO node-level HA");
    }

    private static void publish(
            Channel channel, String mode, String eventId)
            throws Exception {
        if (!Set.of("ok", "slow", "fail", "unroutable")
                .contains(mode)) {
            throw new IllegalArgumentException(
                    "mode must be ok|slow|fail|unroutable");
        }
        if (!eventId.matches("[A-Za-z0-9._-]{1,80}")) {
            throw new IllegalArgumentException(
                    "eventId may only contain letters, digits, ._-");
        }

        // Publisher confirms are enabled once per channel.
        channel.confirmSelect();
        CountDownLatch returnLatch = new CountDownLatch(1);

        // Callback is dispatched asynchronously. Lab code publishes
        // exactly one event per channel/process, so a latch suffices.
        channel.addReturnListener(
                (replyCode, replyText, exchange, routingKey,
                 properties, body) -> {
                    log("BASIC_RETURN", properties.getMessageId(),
                            "replyCode=" + replyCode
                            + " replyText=" + replyText
                            + " routingKey=" + routingKey);
                    returnLatch.countDown();
                });

        String routingKey = "unroutable".equals(mode)
                ? "orders.unmatched" : WORK_KEY;

        String body = "{\"eventId\":\"" + eventId + "\","
                + "\"kind\":\"" + mode + "\","
                + "\"occurredAt\":\"" + Instant.now() + "\"}";

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .type(mode)
                    .contentType("application/json")
                    .contentEncoding("utf-8")
                    .deliveryMode(2)  // Persistent message.
                    .timestamp(new Date())
                    .headers(Map.of(
                        "traceId", eventId,
                        "schemaVersion", 1,
                        "producer", "lifecycle-lab"))
                    .build();

        log("PUBLISH_ATTEMPT", eventId,
                "key=" + routingKey + " body=" + body);

        // mandatory=true: if no queue matches, broker sends basic.return.
        channel.basicPublish(
                EVENTS_EXCHANGE, routingKey, true, properties,
                body.getBytes(StandardCharsets.UTF_8));

        try {
            channel.waitForConfirmsOrDie(10_000);
            log("PUBLISH_CONFIRM_ACK", eventId,
                    "broker confirmed the publish");
        } catch (Exception uncertain) {
            // NACK or timeout/connection failure; publish may still
            // have succeeded. Production needs a durable outbox.
            log("PUBLISH_NOT_CONFIRMED", eventId,
                    uncertain.getClass().getSimpleName()
                    + " - investigate before retrying");
            throw uncertain;
        }

        // Return callback may run on a different executor.
        // For unroutable, wait for callback for clearer observation.
        long waitMillis = "unroutable".equals(mode) ? 3_000 : 200;
        boolean returned = returnLatch.await(
                waitMillis, TimeUnit.MILLISECONDS);

        if (returned) {
            log("ROUTE_RESULT", eventId, "UNROUTABLE");
        } else {
            log("ROUTE_RESULT", eventId,
                    "NO_RETURN_OBSERVED (inspect queue/bindings)");
        }
    }

    private static void worker(Channel channel) throws Exception {
        // Maximum 5 unACKed deliveries per consumer in the lab.
        channel.basicQos(5);

        // DEMO ONLY! This in-memory set is lost on process restart.
        // Production must use a DB inbox with unique(eventId).
        Set<String> processedIds =
                ConcurrentHashMap.newKeySet();

        DeliverCallback onDelivery =
                (consumerTag, delivery) ->
                        handleDelivery(channel, processedIds, delivery);

        CancelCallback onCancel = consumerTag ->
                log("CONSUMER_CANCELLED", "-",
                        "consumerTag=" + consumerTag);

        String consumerTag = channel.basicConsume(
                WORK_QUEUE, false, onDelivery, onCancel);

        log("CONSUMER_STARTED", "-",
                "queue=" + WORK_QUEUE
                + " prefetch=5 autoAck=false"
                + " consumerTag=" + consumerTag);
        System.out.println(
                "Press ENTER in this terminal to stop the worker.");
        System.in.read();

        channel.basicCancel(consumerTag);
        log("CONSUMER_STOPPED", "-", "cancel requested");
    }

    private static void handleDelivery(
            Channel channel,
            Set<String> processedIds,
            Delivery delivery) throws java.io.IOException {

        long deliveryTag =
                delivery.getEnvelope().getDeliveryTag();
        AMQP.BasicProperties properties =
                delivery.getProperties();

        String eventId = properties.getMessageId();
        String kind = properties.getType();
        String payload = new String(
                delivery.getBody(), StandardCharsets.UTF_8);

        log("BASIC_DELIVER", eventId,
                "deliveryTag=" + deliveryTag
                + " redelivered="
                + delivery.getEnvelope().isRedeliver()
                + " type=" + kind
                + " payload=" + payload);

        boolean success = false;
        try {
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException(
                        "missing eventId");
            }
            if ("fail".equals(kind)) {
                throw new IllegalStateException(
                        "simulated permanent business failure");
            }
            if ("slow".equals(kind)) {
                log("WORK_IN_PROGRESS", eventId,
                        "sleeping 12 seconds for Unacked demo");
                Thread.sleep(12_000);
            }

            if (processedIds.add(eventId)) {
                // SIMULATED business commit success.
                // NOT a real DB transaction.
                log("BUSINESS_COMMIT_SIMULATED", eventId,
                        "kind=" + kind);
            } else {
                log("DUPLICATE_SKIPPED_IN_MEMORY", eventId,
                        "already processed in this JVM");
            }
            success = true;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            log("BUSINESS_INTERRUPTED", eventId,
                    "lab task was interrupted");
        } catch (RuntimeException businessFailure) {
            log("BUSINESS_FAILED", eventId,
                    businessFailure.getMessage());
        }

        // ACK/NACK placed OUTSIDE business catch to avoid double-ACK
        // if basicAck itself throws IOException.
        if (success) {
            channel.basicAck(deliveryTag, false);
            log("CONSUMER_BASIC_ACK", eventId,
                    "deliveryTag=" + deliveryTag);
        } else {
            // requeue=false => DLX if work queue has valid DLX config.
            channel.basicNack(deliveryTag, false, false);
            log("CONSUMER_BASIC_NACK", eventId,
                    "requeue=false; inspect failed queue");
        }
    }

    private static void status(Channel channel)
            throws Exception {
        AMQP.Queue.DeclareOk work =
                channel.queueDeclarePassive(WORK_QUEUE);
        AMQP.Queue.DeclareOk failed =
                channel.queueDeclarePassive(FAILED_QUEUE);

        log("STATUS", "-",
                WORK_QUEUE + " ready="
                + work.getMessageCount()
                + " consumers=" + work.getConsumerCount());

        log("STATUS", "-",
                FAILED_QUEUE + " ready="
                + failed.getMessageCount()
                + " consumers=" + failed.getConsumerCount());

        log("STATUS_NOTE", "-",
                "AMQP passive declare counts READY only;"
                + " inspect Management UI/API for Unacked");
    }

    private static void log(
            String stage, String eventId, String detail) {
        System.out.printf(
                "%s | %-32s | eventId=%s | %s%n",
                Instant.now(), stage, eventId, detail);
    }

    private static void usage() {
        System.out.println("""
                Usage:
                  java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar setup
                  java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar worker
                  java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish ok
                  java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish slow
                  java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish fail
                  java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish unroutable
                  java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish ok EVENT_ID
                  java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar status
                """);
    }
}
```

**Execution requirements:** Uses Java 17+ and the RabbitMQ Java Client declared in `pom.xml`. Every `Exchange/Queue` is created **only when running `setup`**; the `publish` and `worker` modes do not auto-declare topology, allowing configuration/routing errors to be observed.

### 7.1. Why Not Put Everything Into a Single Java Run?

This lab intentionally creates **multiple processes** so that:

- The publisher exits after waiting for confirm while the worker keeps running on a separate connection.
- You can publish before the worker comes online to see `Ready` increase.
- You can open the UI while the worker processes `slow` to see `Unacked`.
- You can trigger simulated `fail` errors and observe the dead-letter queue.
- You can stop/restart the worker in the lab to observe redelivery.

Production systems typically use separate microservices or applications using `RabbitTemplate` / `@RabbitListener` with connection pooling. Using multiple commands in one JAR simply makes the lifecycle easy to observe clearly.

### 7.2. Intentional Limitations of the Example

1. **No real business database:** `BUSINESS_COMMIT_SIMULATED` only logs, and `processedIds` is an in-memory Set.
2. **No transactional outbox:** A publisher experiencing a confirm timeout does not durably persist events in a DB before sending.
3. **No bounded retry for transient errors:** Every error in the demo NACKs without requeue into the DLQ; unsuitable for transient API/DB errors without adding a retry workflow.
4. **No TLS on the lab broker:** The AMQP URI is unencrypted on loopback, although the app supports configuring the URI.
5. **No HA:** The quorum queue runs on a single node; node failure interrupts service.
6. **No automatic business-state recovery on connection loss:** The Java client's automatic recovery does not safely replay unconfirmed publishes.
7. **No centralized log retention or message audit:** Production requires OpenTelemetry, Micrometer/Prometheus, and redaction.

This is **runnable reference code** for learning AMQP behavior, not a production-ready library.

## 8. Package and Initialize Topology

Run inside `rabbitmq-lifecycle-lab` after RabbitMQ is healthy:

```bash
mvn -q -DskipTests package

java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar setup
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar status
```

Sample output (actual timestamps/IDs will differ):

```text
2026-11-28T08:00:00Z | TOPOLOGY_READY | eventId=- | lab.orders.events -> lab.orders.work; lab.orders.dlx -> lab.orders.failed
2026-11-28T08:00:00Z | TOPOLOGY_NOTE  | eventId=- | quorum queues on one lab node have NO node-level HA
2026-11-28T08:00:01Z | STATUS         | eventId=- | lab.orders.work ready=0 consumers=0
2026-11-28T08:00:01Z | STATUS         | eventId=- | lab.orders.failed ready=0 consumers=0
```

**When running in PowerShell:** Maven uses the same `-DskipTests` syntax above. If `mvn` or `java` is not in PATH, check `mvn -version` and `java -version` before modifying code.

### 8.1. Inspect Topology Directly via RabbitMQ CLI

```bash
docker exec rabbitmq-lifecycle-lab \
  rabbitmqctl list_exchanges -p / name type durable

docker exec rabbitmq-lifecycle-lab \
  rabbitmqctl list_queues -p / name type messages_ready messages_unacknowledged consumers

docker exec rabbitmq-lifecycle-lab \
  rabbitmqctl list_bindings -p / source_name destination_name routing_key
```

CLI field names must match the RabbitMQ version in the container; check `rabbitmqctl help` if using a different version. These commands only read state and do not create or delete messages.

### 8.2. Verification Questions Before Publishing

- Is exchange `lab.orders.events` `topic` and `durable`?
- Are queues `lab.orders.work` and `lab.orders.failed` `quorum` or default queue type?
- Is there a binding `orders.created` from the exchange to the work queue?
- Is there a binding `orders.failed` from the DLX to the failed queue?
- Does the work queue have the right `x-dead-letter-exchange` and `x-dead-letter-routing-key`?
- Is the vhost `/` on both publisher and worker?

**If any answer is wrong, do not start testing.** Mismatched `x-queue-type` and queue arguments can trigger `PRECONDITION_FAILED`; never delete important queues just to "make the error go away."

## 9. Normal Lifecycle: publish → Ready → deliver → ACK

To see a message in Ready state, **do not start the worker yet**.

**Terminal A — Publish an event:**

```bash
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish ok
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar status
```

Illustrative output:

```text
... | PUBLISH_ATTEMPT     | eventId=8fa... | key=orders.created body={...}
... | PUBLISH_CONFIRM_ACK | eventId=8fa... | broker confirmed the publish
... | ROUTE_RESULT        | eventId=8fa... | NO_RETURN_OBSERVED (inspect queue/bindings)
... | STATUS              | eventId=-      | lab.orders.work ready=1 consumers=0
```

**Terminal B — Start the worker:**

```bash
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar worker
```

Expected:

```text
... | CONSUMER_STARTED            | eventId=-      | queue=lab.orders.work prefetch=5 autoAck=false...
... | BASIC_DELIVER               | eventId=8fa... | deliveryTag=1 redelivered=false type=ok ...
... | BUSINESS_COMMIT_SIMULATED   | eventId=8fa... | kind=ok
... | CONSUMER_BASIC_ACK          | eventId=8fa... | deliveryTag=1
```

**State sequence explanation:**

1. `basicPublish` sends frames to the exchange with `routingKey=orders.created`.
2. The topic binding matches and the message enters the work queue. Before the worker runs, the queue holds it in `Ready` state.
3. The broker confirms to the publisher with `basic.ack` under the confirm protocol; the consumer callback is not involved yet.
4. When the worker starts, RabbitMQ sends `basic.deliver` with a `deliveryTag` scoped to the worker's channel.
5. Because `autoAck=false`, the message transitions to `Unacknowledged` until the worker ACKs it.
6. The code logs `BUSINESS_COMMIT_SIMULATED` and then sends `basicAck(tag,false)`.
7. RabbitMQ records the ACK, decrements Unacked, and will not redeliver this delivery unless the ACK was lost or the connection failed before it arrived.

**Extra practice:** Publish three distinct `ok` events while the worker is running. Each event gets its own `messageId` and delivery tags 1, 2, 3… valid only within the **current channel**, with no guarantee of matching across restarts.

## 10. Slow-Processing Lifecycle: Observing Ready and Unacknowledged

Keep **Terminal B** running the worker. In **Terminal A**, send a `slow` message:

```bash
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish slow
```

The worker will log:

```text
... | BASIC_DELIVER     | eventId=... | deliveryTag=... redelivered=false type=slow ...
... | WORK_IN_PROGRESS  | eventId=... | sleeping 12 seconds for Unacked demo

[During ~12 seconds, the message remains awaiting ACK]

... | BUSINESS_COMMIT_SIMULATED | eventId=... | kind=slow
... | CONSUMER_BASIC_ACK        | eventId=... | deliveryTag=...
```

While the worker sleeps, open Management UI → **Queues and Streams** → `lab.orders.work`. Expect `messages_unacknowledged` to rise temporarily while `messages_ready` may be 0. After ACK, Unacked drops.

**What happens if you publish 10 slow messages?**

- The consumer uses `prefetch=5`; it can hold up to roughly 5 unACKed deliveries at a time (subject to QoS scope and queue type).
- The lab callback processes sequentially, so deliveries already sent but not yet processed stay in-flight.
- After each ACK, the broker regains credit to deliver more, so Ready gradually drains.
- Because the callback runs sequentially, the consumer **does not have 5 parallel workers** despite `prefetch=5`.

A lab exercise may ask learners to record Ready, Unacked, and ACK/s every 2–3 seconds over 30 seconds. Do not use `Ready=0` to declare that all orders have finished processing.

### 10.1. Distinguishing Throughput from Concurrency

Suppose a task takes 12 seconds and there is only a single sequential consumer callback; throughput is roughly one event per 12 seconds at best. Raising prefetch from 5 to 100 **does not make the code run 100 tasks in parallel**. To increase concurrency, you must add an appropriate number of consumers/channels/workers while controlling downstream DB/API capacity.

### 10.2. Observing That Consumer ACK Is a Different Signal from Publisher Confirm

This exercise introduces a clear time gap:

- `PUBLISH_CONFIRM_ACK` appears before the worker finishes running.
- `WORK_IN_PROGRESS` may last 12 seconds.
- `CONSUMER_BASIC_ACK` only appears after the simulation finishes.

This proves that a publisher confirm is **not** evidence that the consumer completed business processing.

## 11. Failure Lifecycle: NACK, Dead-Letter Exchange, and DLQ

Keeping the worker running, send from the publisher terminal:

```bash
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish fail
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar status
```

Example worker output:

```text
... | BASIC_DELIVER        | eventId=evt-... | ... type=fail
... | BUSINESS_FAILED      | eventId=evt-... | simulated permanent business failure
... | CONSUMER_BASIC_NACK  | eventId=evt-... | requeue=false; inspect failed queue
```

If both topology and DLX target are ready, `lab.orders.failed` increases `messages_ready`. Open UI → **Queues and Streams** → `lab.orders.failed` to see the message count.

### 11.1. How Does the Broker Handle NACK?

1. `basic.nack(deliveryTag, multiple=false, requeue=false)` signals that the current delivery **should not be redelivered from the source queue**.
2. The work queue has optional arguments `x-dead-letter-exchange=lab.orders.dlx` and `x-dead-letter-routing-key=orders.failed`.
3. RabbitMQ dead-letters the message to exchange `lab.orders.dlx`.
4. The direct binding `orders.failed` routes the message into queue `lab.orders.failed`.
5. The message sits in the DLQ for analysis or controlled recovery; the demo program **neither auto-consumes nor auto-deletes** from the DLQ.

```mermaid
sequenceDiagram
    participant W as Java Worker
    participant Q as lab.orders.work
    participant X as lab.orders.dlx
    participant D as lab.orders.failed
    Q->>W: basic.deliver(eventId=evt-23)
    W->>W: Business failure
    W->>Q: basic.nack(tag,false,false)
    Q->>X: Dead-letter with key orders.failed
    X->>D: Route and enqueue
    Note over D: DLQ Ready increases; requires operator/replay policy
```

**Why NACK without requeue?** Mode `fail` simulates a *permanent failure* (e.g., invalid schema). If you repeatedly call `basicNack(tag,false,true)` while the consumer keeps failing on every delivery, you can create a **hot requeue loop**, driving up CPU and redeliveries with zero business success.

### 11.2. DLX Does Not Automatically Guarantee Zero Message Loss

Dead-lettering is an internal broker publish step. According to RabbitMQ documentation, the default mechanism can be **at-most-once** when transferring to a DLX target; if the destination queue is unavailable or misrouted, loss can occur. Quorum queues support **at-least-once dead-lettering** under specific configuration conditions (e.g., an appropriate dead-letter strategy and overflow setting), which is not enabled automatically merely by making the work queue a quorum queue.

In production:

- Prefer configuring DLX via **policies** so it can be adjusted without redeclaring queues; the lab hardcodes `x-dead-letter-*` for brevity.
- Monitor the DLX target exchange/queue and the permissions of the declaring user.
- Control backlog, disk, retention, and replay approval processes.
- Inspect `x-death` and related headers; do not arbitrarily alter `x-death` on the client to fake retry history.
- For critical messages, test scenarios where the target DLQ loses quorum or hits a disk alarm rather than assuming DLX always succeeds.

### 11.3. Inspecting `x-death` in the Lab Without Losing Messages

In the UI, queue details can display message properties/headers via the **Get messages** tool. **Warning:** This is a **consume** operation, not a read-only GET. If you use it in the lab:

1. Select only `lab.orders.failed` in vhost `/`.
2. Fetch only **one** test message and use requeue mode to keep it (if supported by the UI, e.g., `ack_requeue_true`).
3. Read `messageId`, `x-death`, and `x-first-death-*`.
4. Verify the message returned to the DLQ and Ready count was not lost.
5. Do not include sensitive payload contents in reports.

`x-death` is a list of dead-letter history entries per queue/reason; a single event can have multiple entries or compressed counts. Do not use `x-death` alone as the business attempt count, especially with application-driven retries that republish messages.

### 11.4. Do Not Confuse DLQ with Retry Queue

| Component | Destination | Next-step policy |
| --- | --- | --- |
| Work queue | Consumer processes normally | ACK or failure outcome |
| Retry queue | Temporarily failed messages needing delayed/backoff retry | Returns to work queue after timeout/trigger |
| DLQ | Unprocessable messages or retry budget exhausted | Requires investigation, fix/controlled replay |
| Outbox | Business events needing publish/retry when unconfirmed | Publisher worker replays with the same eventId |

This lab **does not include a retry queue yet**. All `fail` modes go straight to the DLQ. The demo does this to show one clear path; it is not a complete retry policy for transient failures.

## 12. Unroutable Lifecycle: Mandatory Return Still Produces Confirm ACK

Run:

```bash
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish unroutable
```

The message is sent to the **existing exchange** `lab.orders.events`, but using routing key `orders.unmatched`. The topic exchange only has binding `orders.created` to the work queue, so no destination queue matches.

Expected publisher log:

```text
... | PUBLISH_ATTEMPT     | eventId=evt-... | key=orders.unmatched ...
... | BASIC_RETURN        | eventId=evt-... | replyCode=312 replyText=NO_ROUTE ...
... | PUBLISH_CONFIRM_ACK | eventId=evt-... | broker confirmed the publish
... | ROUTE_RESULT        | eventId=evt-... | UNROUTABLE
```

**Line ordering may vary because callbacks run asynchronously**, though at the protocol level RabbitMQ sends `basic.return` before the publisher confirm for a mandatory unroutable publish. The demo code waits on the return callback separately for clearer observation.

### 12.1. Why Can Publisher Confirm ACK Accompany `basic.return`?

Publisher confirms verify that the broker processed the publish according to exchange/queue-type semantics. The broker can determine that **no queue will receive the message** and still send a confirm ACK; if `mandatory=true`, it also sends `basic.return` so the publisher knows the event was unroutable.

```text
Publisher basic.publish(existing exchange, mandatory=true)
        │
        ▼
    Topic exchange
        │
        ├── Matching binding? Yes -> route to queue -> confirm ACK
        │
        └── Matching binding? No  -> basic.return -> confirm ACK
```

This differs from:

- **Non-existent exchange:** Publishing to a non-existent exchange name can **close the channel** with `NOT_FOUND`, rather than a normal `basic.return NO_ROUTE`.
- **Publisher NACK:** The broker hit an internal error preventing the publish from being accepted; different from `basic.return`.
- **Consumer NACK:** A worker rejects a received delivery; completely independent of publish-time return.

### 12.2. What If Mandatory Is Turned Off?

Per AMQP, when publishing to an existing exchange with no matching route, if there is no alternate exchange and `mandatory=false`, the message may be **silently dropped** without a return to the producer. Publisher confirm still does not prove a receiving queue exists.

Therefore, for events that must not be lost due to misrouting:

1. Enable `mandatory=true`.
2. Register a return listener; correlate `messageId` or correlation data with the publish.
3. Monitor publisher confirms, returns, and exceptions.
4. Record outbox/unroutable review items if required by the business.
5. Verify exchanges, routing keys, and bindings before replaying.

### 12.3. Only One In-Flight Publish in the Demo

The lab code publishes only **one message per process/channel**, so a single `CountDownLatch` suffices for illustration. High-throughput production producers **must not** use a global `returned=true` flag to blame every publish. They need a correlation map/`CorrelationData`, confirm sequence numbers, bounded outstanding publishes, timeouts, and thread-safe callback processing.

### 12.4. Why Is `NO_RETURN_OBSERVED` Not Sufficient Proof of Delivery?

In the `ok` branch, the demo logs `NO_RETURN_OBSERVED` after a short wait. That only states that **no return callback was observed within the window**; it is not mathematical proof of successful routing. Combine publisher confirms, topology bindings, queue ingress metrics, tracing, and end-to-end business receipts to draw conclusions.

## 13. Event ID, Trace ID, Delivery Tag, and Idempotency

The following IDs look similar but have different meanings:

| Name | Created by | Scope | Used for |
| --- | --- | --- | --- |
| `eventId` | Producer application | One business event, stable across retries | Dedup, outbox/inbox, audit |
| `messageId` | AMQP property set by publisher | Inside message metadata | Correlating logs or business events |
| `traceId` | Tracing layer or demo publisher | One distributed trace | Linking producer→broker→consumer |
| `deliveryTag` | Broker on consumer channel | **Only that channel** | ACKing/NACKing the exact delivery |
| `consumerTag` | Consumer registration | Subscription/channel | Identifying the consumer |
| `publisher confirm sequence` | Publisher channel | Publish order on channel | Correlating async ACK/NACK |
| `x-death` | RabbitMQ on dead-letter | DLX transition history | Observing reason/queue/count |

**Do not use `deliveryTag` as a business ID.** On reconnect or a different channel, tags can restart from 1. `eventId` is not automatically enforced as unique by RabbitMQ: if you publish twice with the same `eventId`, the broker can accept both messages.

### 13.1. Intentionally Test Publishing Duplicate IDs

Start the worker and keep the worker process running continuously:

```bash
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish ok demo-dup-001
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish ok demo-dup-001
```

Expected:

```text
... | BASIC_DELIVER             | eventId=demo-dup-001 | ...
... | BUSINESS_COMMIT_SIMULATED | eventId=demo-dup-001 | ...
... | CONSUMER_BASIC_ACK        | eventId=demo-dup-001 | ...

... | BASIC_DELIVER             | eventId=demo-dup-001 | ...
... | DUPLICATE_SKIPPED_IN_MEMORY | eventId=demo-dup-001 | ...
... | CONSUMER_BASIC_ACK        | eventId=demo-dup-001 | ...
```

Each delivery is ACKed individually on **its own `deliveryTag`**, while the simulated business side effect only runs the first time within the **same JVM**.

**Mandatory limitation:** `ConcurrentHashMap.newKeySet()` loses data on app restart and is not shared across multiple consumer instances. It does **not** guarantee production idempotency. For that, use a unique constraint in the DB inside the same transaction as the business update.

### 13.2. A Durable Inbox/Outbox Structure

Conceptual SQL schema example (adapt to actual PostgreSQL/MySQL syntax):

```sql
CREATE TABLE consumer_inbox (
    event_id VARCHAR(80) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE publisher_outbox (
    event_id VARCHAR(80) PRIMARY KEY,
    payload TEXT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Inside a business DB transaction:

1. Read/validate the event ID from the message.
2. `INSERT` into the inbox with a unique key, **catching duplicate errors per DB semantics** (or using `ON CONFLICT DO NOTHING` in PostgreSQL).
3. Only when the new insert succeeds, apply business state changes **in the same transaction**.
4. Commit the DB, then let the consumer ACK the delivery.
5. If the connection drops after commit but before ACK, the message may be redelivered; the inbox skips duplicate side effects.
6. If the ACK reaches the broker before the business transaction commits, there is **risk of losing the business effect**, so never ACK early.

For external APIs outside the DB transaction, an idempotency key, compensation, or persisted workflow state is required. A unique inbox record alone does not make a DB and a remote payment API atomic together.

### 13.3. Uncertain Publisher State

If `waitForConfirmsOrDie` times out or the connection drops before ACK, you **do not know for sure** whether the broker accepted the message. Do not generate a new `eventId` for a retry. In production:

- The business transaction writes to the outbox first.
- The outbox publisher sends the message with a fixed ID.
- Confirm ACK and no return → mark confirmed.
- NACK/timeout/connection loss → keep pending, retry with backoff and bounded outstanding publishes.
- The consumer is idempotent because duplicate events may be sent.

## 14. Restart and Redelivery: Testing At-Least-Once Boundaries

**Run only on the local lab broker.** Do not simulate disconnections on a shared RabbitMQ cluster.

### 14.1. Restarting the Broker with Ready Messages

1. Ensure the worker is stopped or not running.
2. Publish an `ok` message.
3. Run `status`: Ready=1.
4. Restart **only the lab container**.
5. Wait for the broker to become healthy and run `status` again.
6. Start the worker and verify the message is delivered and ACKed.

```bash
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish ok persist-demo-001
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar status

docker compose restart rabbitmq
docker exec rabbitmq-lifecycle-lab rabbitmq-diagnostics -q ping

java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar status
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar worker
```

Because the work queue is durable, the message is persistent, and the named volume retains data, the lab expects the message to survive a **graceful** restart. This **does not prove** resilience against every crash or disk loss; a single-node quorum still has no HA.

### 14.2. Connection Loss During Processing, Redelivery, and ACK

To observe redelivery:

1. Publish a `slow` message while the worker is running.
2. During the 12-second processing window, terminate the **lab worker process** before ACK (only in a disposable environment).
3. Observe connection closure; the broker can return unACKed deliveries to Ready.
4. Start a new worker process and observe that `redelivered=true` may appear (redelivery flag semantics are not a comprehensive guarantee regarding business duplicates).
5. Match the `eventId` against prior logs and explain the "business committed but ACK never reached broker" scenario.

**Testing warning:** Killing the process before ACK can lead to duplicate deliveries. In the demo code, `processedIds` is lost across restarts, so the simulated business commit may appear **twice**. This is precisely why production requires a durable inbox, rather than hiding the issue with auto-ACK.

### 14.3. Why Not Attempt to ACK an Old Tag After Recovery?

Delivery tags are valid only on the channel that received the delivery. If a consumer creates a new channel after recovery, using an old `deliveryTag` may be rejected by RabbitMQ and close the channel with `PRECONDITION_FAILED - unknown delivery tag`. Every ACK/NACK must refer to a **delivery on the current channel**.

### 14.4. Cases Not Proven by This Lab

- Multi-node quorum replication.
- Publisher confirm guarantees during network partitions.
- At-least-once dead-lettering and DLQ target outages.
- Rollback when changing queue types.
- Exactly-once business side effects involving a DB and payment API.
- Bounded reconnect/backoff and poison-message delivery limits in newer releases.
- Data survival under full disk loss or volume corruption.

These topics require dedicated cluster testing and chaos engineering with explicit owners, backups, and SLOs.

## 15. Observing via the RabbitMQ Management HTTP API

The Management UI is convenient for humans; the HTTP API helps collect metrics and feed scripts. The following examples **only read state**, unlike `/get` or `/contents` endpoints which mutate messages.

### 15.1. Inspecting Overview

```bash
# Lab password is visible in CLI; production must use a credential helper.
curl --fail --silent --show-error \
  --user lab:labpass \
  http://127.0.0.1:15672/api/overview
```

The JSON output may include version, queue totals, message rates, and object counts. Do not rely on `GET /api/overview` as a substitute for inspecting individual queue/consumer states.

### 15.2. Querying the Exact Queue in Vhost `/`

The default vhost `/` must be URL-encoded as `%2F`:

```bash
curl --fail --silent --show-error \
  --user lab:labpass \
  'http://127.0.0.1:15672/api/queues/%2F/lab.orders.work'

curl --fail --silent --show-error \
  --user lab:labpass \
  'http://127.0.0.1:15672/api/queues/%2F/lab.orders.failed'
```

Fields to cross-check:

| JSON field | Meaning | Used in step |
| --- | --- | --- |
| `messages` | Ready + Unacked | All |
| `messages_ready` | Undelivered messages | Before starting worker |
| `messages_unacknowledged` | Deliveries awaiting ACK | `slow` |
| `consumers` | Number of consumer subscriptions | After starting worker |
| `message_stats.publish` | Publishes recorded in that scope | `ok` and `fail` |
| `message_stats.deliver_get` | Number of deliveries/gets | While worker runs |
| `message_stats.ack` | Consumer ACKs | `ok`, `slow` |
| `message_stats.redeliver` | Redelivered messages | After worker interruption |
| `arguments` | Queue type, DLX args | After `setup` |
| `type` | Queue type | Quorum verification |

**Limitation:** RabbitMQ Management API statistics may omit fields before corresponding events occur, and rates depend on sampling intervals. Never infer an absent field equals "absolute zero" without checking scope and version.

### 15.3. Never Confuse Read-Only GETs with Destructive Actions

| Endpoint | Impact |
| --- | --- |
| `GET /api/queues/{vhost}/{name}` | Reads metadata/metrics |
| `GET /api/exchanges/{vhost}/{name}` | Reads exchange |
| `GET /api/bindings/{vhost}` | Reads bindings |
| `POST /api/queues/{vhost}/{name}/get` | **Consumes messages** from queue per ackmode; not strictly read-only |
| `DELETE /api/queues/{vhost}/{name}/contents` | **Purges Ready messages**, destructive |
| `DELETE /api/queues/{vhost}/{name}` | Deletes queue and associated data |

Never "check status" in production using `POST .../get`, nor delete or inspect personal payloads without an approved playbook. Even in the lab, reading a DLQ message with requeue can momentarily alter delivery order or state.

### 15.4. Creating a Manual Observation Table

In your lab report, record at least:

| Timestamp | Action | Work Ready | Work Unacked | Failed Ready | ACK/s | Return/Confirm |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| T0 | After `setup` | 0 | 0 | 0 | 0 | – |
| T1 | `publish ok`, no worker | 1 | 0 | 0 | 0 | Confirm ACK |
| T2 | `worker` handles `ok` | 0 | 0 | 0 | >0 in window | ACK |
| T3 | `publish slow`, sleeping | 0 | 1 | 0 | May be 0 | Confirm ACK |
| T4 | `slow` finishes | 0 | 0 | 0 | >0 | ACK |
| T5 | `publish fail` | 0 | 0 | 1 | 0 for fail delivery | Confirm ACK; consumer NACK |
| T6 | `publish unroutable` | 0 | 0 | 1 | 0 | Basic.return + confirm ACK |

This table shows **ideal expected values** when tests run sequentially with no other messages; actual metrics may lag due to sampling. Record real timestamps and clear markers so others can reproduce your observations.

## 16. Extending Observability with Prometheus

The Management HTTP API suits manual inspection of a single queue. With many queues and continuously running workers, Prometheus/Grafana help track trends, ACK rates, redeliveries, and alerting.

### 16.1. Enable the RabbitMQ Prometheus Plugin in the Lab

The official RabbitMQ image can enable `rabbitmq_prometheus`. Port 15692 is already mapped in `compose.yaml` on loopback only:

```bash
docker exec rabbitmq-lifecycle-lab \
  rabbitmq-plugins enable rabbitmq_prometheus

curl --fail --silent --show-error \
  http://127.0.0.1:15692/metrics
```

If metrics are missing, check that the plugin is enabled, along with broker logs, listeners, and port mappings. Do not expose port 15692 on public networks by default: it exposes operational/infrastructure metadata.

### 16.2. Use `/metrics/detailed` to Avoid Scraping Too Many Objects

```bash
curl --fail --silent --show-error \
  'http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count&family=queue_delivery_metrics&vhost=%2F'
```

Per RabbitMQ documentation, `/metrics/detailed` returns only the requested metric families, making it more suitable than scraping all per-object metrics on large clusters. You can also filter `queue` with a URL-encoded regex if needed.

Key series to inspect:

| Metric | Type | Role in lab |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Gauge | Ready increases before worker starts |
| `rabbitmq_detailed_queue_messages_unacked` | Gauge | May increase during `slow` |
| `rabbitmq_detailed_queue_messages` | Gauge | Total Ready + Unacked |
| `rabbitmq_detailed_queue_consumers` | Gauge | Whether worker is subscribed |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Counter | Deliveries with manual ACK |
| `rabbitmq_detailed_queue_messages_acked_total` | Counter | Deliveries ACKed |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Counter | Redelivered messages |

Some counters may start at 0 or not appear over very short windows. Adjust the scrape interval and run several publish/consume cycles if needed.

### 16.3. Queue-Specific PromQL Queries

**Ready:**

```promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/", queue="lab.orders.work"
}
```

**Unacknowledged:**

```promql
rabbitmq_detailed_queue_messages_unacked{
  vhost="/", queue="lab.orders.work"
}
```

**Consumer ACKs per second:**

```promql
rate(
  rabbitmq_detailed_queue_messages_acked_total{
    vhost="/", queue="lab.orders.work"
  }[5m]
)
```

**Redeliveries per second:**

```promql
rate(
  rabbitmq_detailed_queue_messages_redelivered_total{
    vhost="/", queue="lab.orders.work"
  }[5m]
)
```

**DLQ depth:**

```promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/", queue="lab.orders.failed"
}
```

When scraping multiple nodes in a real cluster, verify **node-local vs. queue leader/replica reporting** to avoid double-counting. In this single-node lab, cross-checking with the CLI/Management API is straightforward.

**Distinguishing gauges from counters:**

- `messages_ready` and `messages_unacked` are **gauges**; use their current values.
- `messages_acked_total` and `messages_redelivered_total` are **counters**; use `rate()` or `increase()` over a range.
- `rate(messages_ready[5m])` is **not ACK/s** because Ready changes due to publishes, deliveries, and requeues.
- **Do not put event IDs or trace IDs in Prometheus labels**; keep them in logs/traces with appropriate retention and redaction.

### 16.4. What Should a Simple Dashboard Answer?

Place side by side:

1. Application-observed publish confirmed/s.
2. Queue `Ready` and `Unacked`.
3. Consumer count and `ACK/s`.
4. Redelivery/s and DLQ Ready.
5. Application business success/s and processing p95/p99.
6. Broker disk/memory alarms and node health.
7. Publisher returns and NACK/confirm timeouts.

If publisher confirms are steady while `ACK/s` drops and backlog grows, suspect consumer/DB issues. If `ACK/s` is steady while business success drops, suspect premature consumer ACKs or broken business metrics. If `DLQ` grows, inspect processing errors, permanent failures, and DLX policies.

## 17. Translating the Java Client Model to Spring AMQP

The foundational exercise uses the RabbitMQ Java Client to expose low-level frame operations. When moving to a Spring Boot microservice, roles map as follows:

| Java Client in this lab | Spring AMQP equivalent |
| --- | --- |
| `ConnectionFactory` and `Channel` | `CachingConnectionFactory` and listener infrastructure |
| `channel.basicPublish` | `RabbitTemplate.convertAndSend` |
| `channel.confirmSelect` / `waitForConfirmsOrDie` | Correlated publisher confirms with `CorrelationData` |
| `addReturnListener` | Publisher returns + `mandatory=true` |
| `basicConsume(autoAck=false)` | `@RabbitListener` using container ACK modes |
| `basicAck` after work | Spring `AcknowledgeMode.AUTO` when synchronous listener returns normally |
| `basicNack(requeue=false)` | Listener exception/error handler or MANUAL ACK/NACK |
| `queueDeclare/exchangeDeclare/queueBind` | `RabbitAdmin`, `Declarables` bean, Topology Operator, or IaC |

Illustrative configuration for **a separate Spring Boot lab app**, **not** inside the Maven executable JAR from Section 7:

```yaml
spring:
  rabbitmq:
    host: 127.0.0.1
    port: 5672
    virtual-host: /
    username: lab
    password: LAB_PASSWORD_FROM_SECRET
    dynamic: false
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 5
        concurrency: 1
        default-requeue-rejected: false
```

- `spring.rabbitmq.dynamic=false` helps when topology is provisioned externally and the app should not redeclare it. Ensure code also does not manually invoke `RabbitAdmin`.
- Spring's `AUTO` is container ACK **after the listener succeeds**, **not** AMQP autoAck/no-ack.
- `default-requeue-rejected=false` requires DLX/DLQ to be configured and tested; without a DLX, exceptions can drop messages.
- Use real credentials and TLS in production; never commit lab passwords to Git.

### 17.1. Spring AMQP Publisher

```java
import java.util.UUID;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SpringOrderPublisher {
    private final RabbitTemplate template;

    public SpringOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CorrelationData publish(String payload) {
        String eventId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(eventId);
        template.convertAndSend(
            "lab.orders.events",
            "orders.created",
            payload,
            message -> {
                message.getMessageProperties().setMessageId(eventId);
                return message;
            },
            correlation);
        return correlation;
    }
}
```

This is only a sample producer. Callers must observe `correlation.getFuture()`, check ACK/NACK and `correlation.getReturned()` when mandatory returns are enabled, and handle timeouts and outbox storage. **`convertAndSend` returning normally does not mean broker confirmed.**

### 17.2. Spring AMQP Listener

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SpringOrderWorker {
    private final OrdersService ordersService;

    public SpringOrderWorker(OrdersService ordersService) {
        this.ordersService = ordersService;
    }

    @RabbitListener(queues = "lab.orders.work")
    public void onMessage(String payload) {
        ordersService.processAndCommitIdempotently(payload);
        // With AUTO: container ACKs after the method returns normally.
    }
}
```

`OrdersService` is implemented by the application; the business transaction and inbox must commit before the method returns. If an exception is thrown, the container decides NACK/reject/requeue according to retry configuration. Never assume every error enters a DLQ without explicit configuration.

**Do not stack two recovery mechanisms:** Spring AMQP manages connection/channel recovery; RabbitMQ Java client automatic recovery is for applications using the client **directly**. Do not force Java client auto-recovery underneath Spring without verifying framework lifecycle behavior.

### 17.3. When to Use Plain Java Client vs. Spring

- **Plain Java Client:** Learning protocol mechanics, small batch utilities, fine-grained channel/callback control, or non-Spring integrations.
- **Spring AMQP:** Spring Boot apps needing dependency injection, listener factories, retry/error handlers, metrics, transaction integration, and conventions.
- **RabbitMQ Streams client/protocol:** When the problem requires append-only logs, offsets, replay, and retention streaming—do not confuse AMQP queue semantics with streams.

Regardless of client choice, exchanges/queues/bindings, confirms, ACKs, idempotency, bounded retries, DLQs, and data safety still require clear ownership.

## 18. Troubleshooting Table During Practice

| Symptom | Likely cause | How to check or fix |
| --- | --- | --- |
| Docker `port is already allocated` | Port 5672/15672 already used by another service | `docker compose ps`, check host ports, avoid stopping production containers |
| `java: command not found` | JDK not installed or wrong PATH | `java -version`, JDK 17+ |
| `mvn: command not found` | Maven not installed or wrong PATH | `mvn -version` |
| `Unable to access jarfile` | Maven package not run or wrong directory | `mvn package` and check `target` path |
| `no main manifest attribute` | Shade plugin did not run or POM misconfigured | Check `pom.xml`, rebuild |
| `Connection refused` | RabbitMQ container not healthy yet or wrong port | `docker compose ps/logs`, `rabbitmq-diagnostics ping` |
| `ACCESS_REFUSED` | Wrong user/password/vhost | Check `AMQP_URI`, Management login, permissions |
| `NOT_FOUND - no exchange` | `setup` not run or wrong vhost | Provision topology, inspect exchanges |
| `NOT_FOUND - no queue` | Work/DLQ not declared | Run `setup` and check `list_queues` |
| `PRECONDITION_FAILED inequivalent arg` | Queue with same name exists with different type/arguments | Inspect actual arguments; in disposable lab pick new name or clean safely |
| `unknown delivery tag` | Duplicate ACK or ACK on wrong channel | ACK current tag on matching channel, `multiple=false` |
| Publisher gets confirm ACK but queue Ready=0 | Worker consumed quickly, or unroutable | Check `BASIC_RETURN` and ACK/delivery metrics |
| `unroutable` produces no return | Mandatory/return listener misconfigured or route unexpectedly matches | Check exchange/bindings and callback code |
| `fail` does not enter DLQ | Wrong DLX exchange/queue/binding, missing permissions, target unavailable | Inspect queue args, DLX route, broker logs |
| Queue Ready=0, Unacked=1 for a long time | Worker sleeping/hung or missing ACK | Check `WORK_IN_PROGRESS` logs and consumer channel |
| `redelivered=true` after restart | UnACKed delivery was redelivered | Check eventId/idempotency; not automatically queue corruption |
| `processedIds` forgets ID after restart | Deduplication stored in RAM | Implement durable DB inbox with unique key |
| Prometheus returns 404 on 15692 | Plugin disabled or port unmapped | `rabbitmq-plugins list`, compose port mapping |
| PromQL returns no data | Wrong metric family, scrape, labels, or scope | Inspect raw `/metrics/detailed` |
| Management API 401 | Wrong lab credentials or missing management tag/permission | Verify account/API permissions |
| Quorum queue unavailable after broker loss | Lab has 1 member, no HA | Restart broker, try 3-node HA extension exercise |
| Message dropped on NACK false | Missing DLX/route or DLX safety requirements unmet | Verify DLX/target before relying on it |

### 18.1. Errors You Must Not "Fix" by Losing Data

Do not run `rabbitmqctl reset`, `docker compose down -v`, `purge_queue`, delete volumes, or try to change `x-queue-type` in place to fix runtime issues on production brokers. In the lab, destructive cleanup is acceptable only when **all messages are test data**, inventoried, and approved.

### 18.2. If Code Hangs on Pending Confirm

`waitForConfirmsOrDie(10_000)` has a finite timeout. When it throws an exception:

- Do not assume the message definitely does not exist on the broker.
- Do not blindly raise the timeout to infinity to hide disk/network congestion.
- Check broker alarms and queue durability.
- In production, keep the outbox pending with a stable event ID for controlled retry.
- Reconcile with the consumer inbox because the publish may have been stored before connection loss.

### 18.3. If the Worker Cannot ACK

The channel may have closed, the consumer may have been cancelled, or the broker connection dropped. Never keep a `deliveryTag` from an old channel and try to ACK it on a new channel. Let client recovery/consumer subscriptions re-establish, handle redelivery via idempotency, and log the ACK failure at an appropriate severity.

## 19. Eight Progressive Comprehensive Practice Exercises

> **Rules:** These exercises use only `rabbitmq-lifecycle-lab` and test messages. Do not induce NACK loops, node failures, network drops, or DLQ deletions in environments holding real business data. For each exercise, record **input evidence, actions, expected outcome, and actual outcome**.

### Exercise A — Topology and Routing Map

1. Start local RabbitMQ via Compose and verify the container is healthy.
2. Run `mvn package` and `java -jar ... setup`.
3. Open Management UI and record exchange types, queue types, vhost, and bindings.
4. Draw the flow `lab.orders.events` → `lab.orders.work` and the DLX/DLQ path.
5. Explain why routing key `orders.created` matches one exact topic binding.
6. Point out the differences between `durable`, `persistent`, and `quorum replication` in a single-node lab.

**Pass:** Valid diagram, two exchanges and two queues visible in vhost `/`, and clear understanding that a quorum queue on one node is **not HA**.

### Exercise B — Publish Before a Consumer Exists

1. Do not start the worker.
2. Publish an `ok` event with a custom ID you choose.
3. Wait for publisher confirm.
4. Run `status` and query the Management API.
5. Record `Ready=1` and `consumers=0`.
6. Then start the worker and observe `BASIC_DELIVER` and `CONSUMER_BASIC_ACK`.
7. Confirm `Ready=0` after ACK.

**Pass:** A single unique event ID appears consistently across publish/deliver/ACK logs and queue metrics.

### Exercise C — Unacked During Slow Processing

1. Start the worker.
2. Send `slow`.
3. During the 12-second processing window, use the UI/API to observe `Unacked`.
4. Record the timestamps of `WORK_IN_PROGRESS` and `CONSUMER_BASIC_ACK`.
5. Compare `ACK/s`, `Ready`, and `Unacked` before and after.
6. Explain why increasing prefetch does not automatically shorten `Thread.sleep`.

**Pass:** Clear distinction between Ready vs. Unacked and producer confirm vs. consumer ACK.

### Exercise D — Poison Message Entering the DLQ

1. Ensure topology and queue arguments are correct.
2. Send a `fail` event.
3. Observe `BUSINESS_FAILED` and `CONSUMER_BASIC_NACK` in worker logs.
4. Observe the work queue decrement and the failed queue increment.
5. Use the lab Management UI to inspect `x-death` without ACKing/deleting the message.
6. List at least two scenarios where DLX might fail to preserve a message as expected.

**Pass:** Correct routing to DLQ, understanding of `requeue=false`, and not confusing DLQ with retry queue.

### Exercise E — Unroutable Mandatory Publish

1. Send mode `unroutable`.
2. Observe `BASIC_RETURN` and `PUBLISH_CONFIRM_ACK` for the same event ID.
3. Record return code `NO_ROUTE` and the unmatched routing key.
4. Verify the work queue count does not increase for that event.
5. Explain why `confirm ACK` does not mean "a consumer received it."
6. Propose a publisher outbox approach when real events must never be lost.

**Pass:** Distinguishes returns from confirms and consumer ACKs, with correlation recorded by event ID.

### Exercise F — Duplicate Delivery and Idempotent Business Processing

1. Start the worker and keep the same JVM running.
2. Publish twice with the same `eventId=demo-dup-001`.
3. Observe two `BASIC_DELIVER` events and two consumer ACKs.
4. Verify only one `BUSINESS_COMMIT_SIMULATED` occurred in that JVM.
5. Restart the worker and publish that ID again.
6. Observe that the in-memory inbox was lost, and redesign it using a DB unique key.
7. Draw the DB commit → ACK boundary.

**Pass:** Understands RabbitMQ does not deduplicate by `messageId` and an in-memory Set is not a production inbox.

### Exercise G — Conditional Restart and Recovery

1. With the worker stopped, publish a persistent event.
2. Restart the lab Docker container while keeping the named volume.
3. Re-run `status`, start the worker, and ACK the event.
4. In another run, use `slow` and kill the lab worker before ACK to observe redelivery.
5. Track `redelivered` and the difference between event ID and delivery tag.
6. Explain why losing the connection before confirm leaves publish state uncertain.
7. Explicitly note what has NOT been proven: cluster quorum, host disk loss, exactly-once.

**Pass:** Understands the limits of single-node durable storage, manual ACK, and client automatic recovery.

### Exercise H — Dashboard and End-to-End Report

1. Enable `rabbitmq_prometheus` in the lab container.
2. Collect `Ready`, `Unacked`, `ACK/s`, `redelivery/s`, and DLQ depth.
3. Run a sequence of events: `ok` → `slow` → `fail` → `unroutable`.
4. Capture logs sharing the same `eventId` across producer and consumer for delivered steps.
5. Compare the dashboard with the Management API and AMQP `status`.
6. Identify remaining observability blind spots: business DB commit, outbox, confirm p99, external API latency.
7. Design an alert triggered by **high Unacked + low ACK/s** rather than merely `Unacked>0`.
8. Write a final report containing PASS/FAIL results, screenshots, or exported metrics in the lab.

**Pass:** An end-to-end message lifecycle report covering OK, failed, returned, and redelivered states.

## 20. Acceptance Criteria and Report Template

### 20.1. Functional Test Matrix

| ID | Scenario | PASS Condition | Learner Status |
| --- | --- | --- | --- |
| TC-01 | Docker RabbitMQ healthy | `rabbitmq-diagnostics -q ping` exit code 0 | PENDING |
| TC-02 | Initialize topology | Two exchanges, two queues, correct bindings | PENDING |
| TC-03 | Quorum work queue | `type=quorum`, vhost `/` | PENDING |
| TC-04 | Publish `ok` without worker | Publisher confirm ACK; Work Ready increments | PENDING |
| TC-05 | Start worker | Delivery with same eventId, ACK succeeds | PENDING |
| TC-06 | Publish `slow` | Unacked rises during processing, drops after ACK | PENDING |
| TC-07 | Publish `fail` | Worker NACK without requeue; DLQ Ready increments | PENDING |
| TC-08 | Publish `unroutable` | `BASIC_RETURN` and confirm ACK; Work does not receive event | PENDING |
| TC-09 | Publish duplicate ID | Two deliveries, one simulated side effect in JVM | PENDING |
| TC-10 | Restart broker keeping volume | Persistent Ready event survives graceful restart | PENDING |
| TC-11 | Worker loses connection before ACK | Event may redeliver; identified by eventId | PENDING |
| TC-12 | Management HTTP API | Accurately reads Ready/Unacked/arguments without consuming | PENDING |
| TC-13 | Prometheus detailed | Scrapes queue metrics and distinguishes gauges vs. counters | PENDING |
| TC-14 | Lab cleanup | Does not touch containers/volumes outside the lab | PENDING |

**PENDING is not PASS.** Results depend on environment, configuration, timing, and test data; learners must actually run the tests, capture evidence, and record observed logs.

### 20.2. Copyable Short Report Template

```text
LAB REPORT — RabbitMQ Java Full Message Lifecycle

Author:
Date/time / timezone:
Java version:
Maven version:
RabbitMQ image/digest:
RabbitMQ Java client version:
Target vhost / queue:

TC-01..TC-14 PASS/FAIL/PENDING:
Number of event IDs sent:
Number of consumer ACKs (verified in logs + broker):
Number of events routed to DLQ:
Number of mandatory returns:
Did redelivery occur:
Were there duplicate event IDs:
Simulated business state and limitations:

Evidence:
  - Publish / consume logs
  - Queue Ready / Unacked / DLQ snapshots
  - Topology, bindings, queue arguments
  - Prometheus/HTTP API metrics

Unresolved risks:
  - In-memory idempotency is not durable
  - No real transactional outbox
  - DLQ strategy on real cluster not tested
  - Single-node lab is not HA

Conclusion:
Required steps before production:
```

### 20.3. Distinguishing Code PASS from Data-Safety PASS

**The lab PASSES** if the learner reproduces the state flows and understands their meaning. That does **not** mean the application meets production SLAs. Going to production requires:

- AMQPS connections, certificate hostname/CA verification, and secret rotation.
- Least-privilege user/vhost permissions; never use administrator accounts for publishers/consumers.
- A RabbitMQ cluster with appropriate quorum and capacity; measured fault/failover tests.
- Explicit ownership of queue types, DLX, retry policies, and retention rather than every replica auto-declaring.
- Bounded publishes and publisher confirm callbacks with correlation/timeouts/retries.
- Durable transactional outbox/inbox and idempotency across multiple workers.
- Metrics/trace IDs, data redaction, auditing, and incident runbooks.
- Automated testing against isolated brokers/containers rather than purely manual runs.

## 21. Proper Lab Cleanup and Incident Prevention

### 21.1. Stopping Worker and Container While Retaining Data

In the worker terminal, press **Enter** so the worker executes `basicCancel` and closes its channel/connection. Then run:

```bash
docker compose down
```

This stops and removes the Compose container and network while **preserving the named volume by default**, so running `docker compose up -d` again typically retains RabbitMQ data on the volume.

### 21.2. Completely Deleting Lab Data — Only When Certain

If you want a clean reset because all messages are **test data inside this container**:

```bash
# DESTRUCTIVE: only for the rabbitmq-lifecycle-lab project
# once the owner confirms no data needs to be kept.
docker compose down -v
```

`down -v` deletes the named volume attached to the Compose project, including persisted message stores and topology. Do not run this command inside another system's Compose directory or if important messages exist in the lab. When unsure, run only `docker compose down`.

### 21.3. Why Is `purge_queue` Excluded from the Normal Flow?

`purge_queue` deletes **Ready** messages and does not resolve in-flight Unacked deliveries. A safe learning workflow uses dedicated lab names, ACKs or keeps the DLQ for inspection, and deletes the **disposable lab** volume once at the end. Do not put purge commands into scripts that might accidentally run against shared environments.

### 21.4. Operational Checklist Before Closing the Lab

- [ ] Used the proper lab RabbitMQ container/vhost, without connecting to a shared cluster.
- [ ] No production credentials in `compose.yaml` or stdout.
- [ ] Distinguished exchange routing from consumer delivery.
- [ ] Verified publisher confirms and mandatory returns are two distinct mechanisms.
- [ ] Observed messages passing through Ready and Unacked.
- [ ] Consumer ACKs after processing and on the matching channel/delivery tag.
- [ ] `fail` errors NACKed without requeue, with DLQ retaining messages for inspection.
- [ ] Did not run an infinite `requeue=true` loop.
- [ ] Understood `messageId` and `eventId` do not imply automatic broker deduplication.
- [ ] Understood in-memory `processedIds` is lost across worker restarts.
- [ ] Verified persistent messages survive a graceful restart.
- [ ] Observed redelivery when the worker lost its connection before ACK.
- [ ] Did not treat publisher confirm as proof of DB commit.
- [ ] Did not read production messages using Management API `/get`.
- [ ] Filtered metrics by exact queue/vhost without confusing counters and gauges.
- [ ] Completed TC-01..TC-14 report with actual evidence and results.
- [ ] Deleted the named volume only when verified to belong to a disposable lab.

### 21.5. Suggested Next-Level Exercises

1. **Bounded retries:** Add retry queues/backoff or delayed retry capabilities supported by your RabbitMQ version, with an attempt budget and DLQ.
2. **Real HA:** Build a three-node cluster with 3-replica quorum queues, test leader election and publisher confirm p99 during single-node loss.
3. **Spring Boot:** Split publisher and consumer services; integrate Micrometer, `RabbitTemplate` returns/confirms, `@RabbitListener`, and Testcontainers.
4. **DB inbox/outbox:** Use PostgreSQL, `unique(eventId)`, transaction boundaries, and an outbox worker.
5. **Topology-as-code:** Use RabbitMQ Messaging Topology Operator or IaC, granting runtime users only minimal read/write permissions.
6. **Security:** Enable TLS/AMQPS, secret injection, per-vhost permissions, and network policies.
7. **Load tests:** Use PerfTest and application benchmarks to distinguish broker CPU/disk/network bottlenecks from consumer DB bottlenecks.

## 22. Self-Check Questions and Official Documentation

### 22.1. Theory and Log-Reading Questions

1. Does a producer send directly to a queue or to an exchange? When does the default exchange exception apply?
2. How does a topic exchange apply bindings and routing keys?
3. What durability/exclusive/autoDelete/arguments parameters does `queueDeclare` take?
4. Does `x-queue-type: quorum` mean a single-node cluster has HA?
5. How does `deliveryMode=2` differ from a durable queue?
6. When can `basicPublish` return without the message yet being confirmed by the broker?
7. Is `confirmSelect` enabled per channel or per message?
8. What does `waitForConfirmsOrDie` guarantee, and what does it **not** guarantee?
9. Why can a publisher confirm ACK accompany a `basic.return`?
10. Which failure case does `mandatory=true` help detect?
11. How does a non-existent exchange differ from an existing exchange with no matching binding?
12. When does `messages_ready` increase?
13. How does `messages_unacknowledged` differ from `messages_ready`?
14. What effect does `basicConsume(autoAck=false)` have on Unacked?
15. When should a consumer call `basicAck(tag,false)`?
16. Why must a `deliveryTag` never be reused after reconnect?
17. How does `basicNack(tag,false,false)` affect the source queue?
18. Why must both the DLX exchange and the DLQ binding exist?
19. What does `x-death` describe, and is it automatically a business retry count?
20. If the DLX target cannot receive the message, is zero data loss guaranteed?
21. What is the difference between a retry queue and a DLQ?
22. Why does infinite `requeue=true` easily cause a hot loop?
23. Where should `messageId`, `eventId`, and `traceId` be used?
24. Does RabbitMQ automatically deduplicate two messages with the same `messageId`?
25. Why is an in-memory `processedIds` set not production idempotency?
26. When should the DB unique inbox be committed relative to the consumer ACK?
27. If the DB commits and the ACK is lost, what can happen?
28. If the ACK is sent before the DB commits, what is the risk?
29. Does `publish unroutable` increase work queue Ready? Why?
30. Why is `NO_RETURN_OBSERVED` in the lab not 100% proof of routing?
31. What is the difference between AMQP `basic.return` and consumer `basic.nack`?
32. When a worker is stopped before ACK, with what event ID can the message redeliver?
33. When is `redelivered=true` a signal requiring investigation?
34. Which message count does `queueDeclarePassive` return, and which does it omit?
35. How does `GET /api/queues/{vhost}/{name}` differ from `POST /get` in data impact?
36. Why does `%2F` appear in URLs for the default vhost?
37. Which metrics in the dashboard are gauges, and which are counters?
38. Why shouldn't `rate(messages_ready[5m])` be used instead of ACK/s?
39. Why can `basic.return` callbacks appear out of log order relative to confirms?
40. How do Java Client primitives map to `RabbitTemplate` and `@RabbitListener`?
41. Is Spring `AcknowledgeMode.AUTO` the same as AMQP `autoAck=true`?
42. Why shouldn't you use Spring recovery and force Java Client recovery simultaneously?
43. What must be added to turn the producer into a production-ready outbox publisher?
44. If a queue has Ready=0 and Unacked=5, are all messages finished processing?
45. When is it safe to run `docker compose down -v`?

### 22.2. Official Documentation and Version References

- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Java Tutorial 1: Hello World](https://www.rabbitmq.com/tutorials/tutorial-one-java)
- [RabbitMQ — Java Tutorial 2: Work Queues](https://www.rabbitmq.com/tutorials/tutorial-two-java)
- [RabbitMQ — Java Tutorial 4: Routing](https://www.rabbitmq.com/tutorials/tutorial-four-java)
- [RabbitMQ — Java Tutorial 5: Topics](https://www.rabbitmq.com/tutorials/tutorial-five-java)
- [RabbitMQ — Java Tutorial 7: Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Management HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Java Client Javadoc](https://rabbitmq.github.io/rabbitmq-java-client/api/current/)
- [RabbitMQ — Server Downloads and Docker Instructions](https://www.rabbitmq.com/docs/download)
- [Docker Hub — RabbitMQ Official Image](https://hub.docker.com/_/rabbitmq)
- [Maven Central — RabbitMQ amqp-client](https://central.sonatype.com/artifact/com.rabbitmq/amqp-client)
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — Asynchronous Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Kubernetes — Stateful Applications and Configuration](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)

**Conclusion:** Completing this lesson means you have proven that **the same event ID** can be traced through publisher attempt → exchange routing → queue Ready → consumer delivery/Unacked → consumer ACK, or along the failure branch to the DLQ or the unroutable branch to publisher return. A message lifecycle is considered a "business success" only when backed by evidence of actual consumer/DB completion, **never** by a publisher confirm ACK alone.
