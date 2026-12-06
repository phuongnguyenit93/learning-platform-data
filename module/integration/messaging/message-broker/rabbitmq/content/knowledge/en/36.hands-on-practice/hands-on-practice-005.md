# Building a Bounded Retry Chain, DLQ, and Replay Tool with RabbitMQ

In an order-processing system, the payment service consumes `orders.created` via RabbitMQ. If the database temporarily loses connectivity, a message should **wait and retry**, rather than being lost or spinning in an immediate loop. If the payload is invalid, or all attempts are exhausted, the message must go to a **dead-letter queue (DLQ)** for investigation. After fixing the root cause, operators need **controlled replay**, without accidentally causing duplicate charges or wiping unprocessed messages.

This **comprehensive hands-on** lesson builds a complete pipeline using **RabbitMQ AMQP 0-9-1 + Java 17**, combining exchanges, queues, bindings, routing, publisher confirms, manual consumer acknowledgements, TTL, dead-letter exchanges (DLX), retry budgets, and a replay CLI. Extensions cover Spring AMQP integration and Testcontainers testing. All examples run in an **isolated lab vhost**; never run purge or delete commands against production data.

## 1. Deliverables

By the end of this lesson, learners must produce:

1. A RabbitMQ topology with a **main queue**, two **retry queues**, a retry exchange, a DLX, and a **final DLQ**.
2. A consumer allowing **at most three attempts** per logical event: initial attempt plus two retries spaced roughly **5 seconds and 30 seconds** apart.
3. Transient failures republished to the appropriate retry stage, ACKing the source delivery **only after** the broker confirms the publish to the new stage.
4. Permanent errors or exhausted retry budgets settled with `basicReject/basicNack(requeue=false)`, flowing to the DLQ per broker policy.
5. A **DLQ replay** utility featuring read-only inspection by default, explicit execution mode, batch limits, and replay-count caps.
6. A scenario suite proving success, single retry, double retry, budget exhaustion, permanent error, DLQ replay, routing failure, and consumer restart.
7. Evidence using **stable event IDs**, publisher confirms, `x-retry-count`, `x-replay-count`, `x-death`, and logs/metrics.
8. A checklist separating **at-least-once processing** from **exactly-once business effects**, without promising guarantees RabbitMQ does not provide.

**Acceptance rule:** A message is never ACKed before its forward transfer is confirmed, attempts remain finite, the DLQ is inspectable by ID, replay is bounded, and duplicates remain guarded when failures strike between publish-confirm and consumer ACK.

## 2. Architecture and Component Responsibilities

```mermaid
flowchart LR
    PUB["Producer<br/>persistent + confirms"] -->|orders.created| EX{{"orders.events<br/>direct"}}
    EX --> MAIN[("orders.work<br/>main queue")]
    MAIN --> WORKER["Java Worker<br/>attempt 0,1,2"]
    WORKER -->|"success: basicAck"| DB[("Business DB<br/>idempotent inbox")]
    WORKER -->|"transient attempt=0<br/>confirm then ACK"| REX{{"orders.retry<br/>direct"}}
    WORKER -->|"transient attempt=1<br/>confirm then ACK"| REX
    REX -->|"retry.5s"| R1[("orders.retry.5s<br/>TTL 5s")]
    REX -->|"retry.30s"| R2[("orders.retry.30s<br/>TTL 30s")]
    R1 -->|"expired / DLX"| EX
    R2 -->|"expired / DLX"| EX
    WORKER -->|"permanent OR attempt=2<br/>basicNack false"| DLX{{"orders.dlx<br/>direct"}}
    MAIN -. "broker dead-letter" .-> DLX
    DLX -->|"dead.orders"| DLQ[("orders.dlq<br/>quarantine")]
    DLQ --> REPLAY["Replay CLI<br/>dry-run / bounded execute"]
    REPLAY -->|"publish confirm then ACK DLQ"| EX
```

**Clarifying the two transfer paths:**

- **Transient retry:** the Java application **actively republishes** the message to `orders.retry` with `x-retry-count` incremented by 1; only after the broker confirms the publish does the app ACK the source delivery. The retry queue applies a fixed TTL, after which the broker **dead-letters on expiration** back to `orders.events`/`orders.work`. This combines application forwarding with TTL/DLX.
- **Final DLQ:** the application **does not republish** directly to the DLQ. When retries are exhausted or a permanent error occurs, it calls `basicNack(tag,false,false)` on `orders.work`; the broker uses the main queue's DLX to route into `orders.dlq`. The `x-death.reason=rejected` header proves broker dead-lettering occurred.

Thus **no infinite main → retry → main loop exists**: code selects stages via its own counter and stops once the budget runs out. Broker `x-death` entries from TTL hops are not the source of truth for business attempt counts.

### 2.1. Routing Contract Table

| Resource | Type | Binding or config | Role |
| --- | --- | --- | --- |
| `orders.events` | Direct exchange, durable | `orders.created → orders.work` | Entry point and post-TTL return target |
| `orders.work` | Classic queue, durable | DLX `orders.dlx`, key `dead.orders` | Business consumer work queue |
| `orders.retry` | Direct exchange, durable | Two bindings below | Entry point where app picks retry stage |
| `orders.retry.5s` | Classic queue, durable | Binding `retry.5s`; TTL 5,000 ms; DLX `orders.events`, key `orders.created` | First retry stage |
| `orders.retry.30s` | Classic queue, durable | Binding `retry.30s`; TTL 30,000 ms; DLX `orders.events`, key `orders.created` | Second retry stage |
| `orders.dlx` | Direct exchange, durable | `dead.orders → orders.dlq` | Final dead-lettering |
| `orders.dlq` | Classic queue, durable | Non-auto-delete, no auto consumer in lab | Quarantine and manual replay |

**Why direct exchanges?** We want exact, easily audited routing keys. On topic exchanges, `retry.*` is a binding pattern rather than an actual routing key. When migrating this topology to production, consider policies instead of hardcoded x-arguments, least-privilege per-role users, and appropriate HA/quorum queues.

### 2.2. Unambiguous Retry Budget

Lab convention:

| Processing attempt | `x-retry-count` on receipt | On transient failure | Wait before next attempt |
| --- | ---: | --- | ---: |
| First | 0 | Publish `retry.5s` with count 1 | 5 seconds |
| Second | 1 | Publish `retry.30s` with count 2 | 30 seconds |
| Third | 2 | **Reject without requeue** to DLQ | No more retries |

`MAX_ATTEMPTS=3` **includes the initial attempt**, not "three retries after the first attempt." An event with `failUntilAttempt=2` fails at attempts 0 and 1 and succeeds at attempt 2; `failUntilAttempt=3` goes to the DLQ. Never use `basicNack(requeue=true)` as a "retry": it can redeliver immediately with no delay, fails to increment any application counter, and triggers retry storms.

## 3. Prerequisites, Environment Limits, and Safety Checks

Requirements: **Java 17+**, **Maven 3.9+**, Docker + Compose, RabbitMQ 4.x with Management UI for visibility, and Maven dependencies `com.rabbitmq:amqp-client` and Jackson. Lab machines may use single-node classic queues; **never mistake that for production high availability**.

**Data-safety rules:**

- Create a dedicated **`retry_lab` vhost** and exact lesson resources; never test in vhost `/` serving other apps.
- Use synthetic event IDs; never place PII, payment cards, or secrets in payloads or the DLQ.
- Never run `docker compose down -v`, `queue.purge`, or `queue.delete` while messages remain to be reconciled.
- The replay tool must **default to not consuming DLQ messages**, only counting them; execution must require an explicit flag and cap.
- Publisher confirm ACK is **not** proof of a business DB commit; consumers must implement idempotency.
- The lab uses classic queues for simplicity; for critical workloads, evaluate quorum queues and at-least-once dead-lettering in the extension sections.

### 3.1. Docker Compose for the Lab Broker

Place this config in `compose.yaml` **inside the learner's practice project**:

```yaml
name: rabbitmq-retry-lab
services:
  rabbitmq:
    image: rabbitmq:4.1.0-management
    hostname: rabbitmq-retry-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: lab_admin
      RABBITMQ_DEFAULT_PASS: "${RABBITMQ_LAB_PASSWORD:?set_lab_password}"
    volumes:
      - rabbitmq_data:/var/lib/rabbitmq
    stop_grace_period: 90s
volumes:
  rabbitmq_data:
```

Image tag `4.1.0-management` serves as a **pinned lab example**, not a production upgrade recommendation or claim of being the latest release. You may swap in an environment-approved 4.x version, provided you re-verify queue argument and confirm semantics. In production, pin digests, use TLS/secret stores, and grant least-privilege users.

```bash
# Export LAB password via your study machine's environment/secret store:
export RABBITMQ_LAB_PASSWORD='REPLACE_WITH_LAB_ONLY_SECRET'
docker compose up -d

# Create dedicated vhost and grant permissions to lab_admin only on that vhost:
docker compose exec rabbitmq rabbitmqctl add_vhost retry_lab
docker compose exec rabbitmq rabbitmqctl set_permissions -p retry_lab \
  lab_admin '.*' '.*' '.*'

docker compose exec rabbitmq rabbitmq-diagnostics -q ping
docker compose exec rabbitmq rabbitmqctl list_vhosts
```

This creates an experimental environment; **do not** copy `.* .* .*` wildcard permissions to production runtime accounts. `RABBITMQ_DEFAULT_PASS` only bootstraps credentials when the database is initialized; on an existing volume, editing Compose values and restarting **does not automatically rotate passwords** of existing users.

### 3.2. Maven Project Layout

```text
retry-pipeline-lab/
├── compose.yaml
├── pom.xml
└── src/main/java/example/rabbitmq/practice/
    └── RetryPipelineLab.java
```

In this lesson, all main logic resides in **one Java class** for easy copying and running. This is a learning scaffold; production systems should separate topology, workers, publishers, DLQ inspectors/replayers, APIs, and integration tests into modules with distinct permissions.

## 4. Maven Build for Running the Java Client

Example `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.rabbitmq</groupId>
  <artifactId>retry-pipeline-lab</artifactId>
  <version>1.0.0</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>com.rabbitmq</groupId>
      <artifactId>amqp-client</artifactId>
      <version>5.21.0</version>
    </dependency>
    <dependency>
      <groupId>com.fasterxml.jackson.core</groupId>
      <artifactId>jackson-databind</artifactId>
      <version>2.17.2</version>
    </dependency>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-simple</artifactId>
      <version>2.0.13</version>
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
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-shade-plugin</artifactId>
        <version>3.5.2</version>
        <executions>
          <execution>
            <phase>package</phase>
            <goals><goal>shade</goal></goals>
            <configuration>
              <createDependencyReducedPom>false</createDependencyReducedPom>
              <transformers>
                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                  <mainClass>example.rabbitmq.practice.RetryPipelineLab</mainClass>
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

Dependency versions are **pinned for reproducibility**, not claimed as the newest releases or verified to build in this lesson authoring environment. Before real use, check CVEs and compatibility with your active RabbitMQ and Java versions.

## 5. Design Decisions to Prevent Infinite Replays

### 5.1. Application Headers Must Be Independent of `x-death`

| Field | Set by | Rule |
| --- | --- | --- |
| `eventId` in JSON and AMQP `messageId` | Producer; preserved across retries/replays | Used for reconciliation/dedup |
| `failUntilAttempt` | Lab fixture | Simulates dependency failure up to given attempt |
| `permanent` | Lab fixture | Simulates invalid data: enters DLQ immediately |
| `x-retry-count` | Worker on **republish** | Initialized at 0, incremented by 1 per transient failure |
| `x-replay-count` | Replay tool | Caps operator replay cycles |
| `x-death` | RabbitMQ on **dead-letter** | Diagnostics only; never use as app retry budget |
| `x-first-death-*` | RabbitMQ | Origin/reason of first death |
| `x-delivery-count` | Quorum queue (if used) | Redelivery count, **distinct** from `x-retry-count` |

**Why not forward all headers when republishing?** `x-death` is broker-generated metadata. The worker intentionally copies only an **allowlist of application headers**, constructs fresh message properties, and preserves `messageId`. The retry counter remains predictable even as events pass through TTL/dead-letter hops across multiple queues.

### 5.2. No Atomic Transaction Between Publish and ACK

```text
Worker receives E1 from orders.work:
   1. publish E1 -> orders.retry (mandatory=true)
   2. await publisher confirm ACK + no basic.return
   3. basicAck original delivery in orders.work
```

If a crash happens **before step 2**, the source delivery redelivers when the channel closes. If the broker accepted the publish yet the worker crashes **before step 3**, both **a copy in the retry queue and a redelivered source copy** may exist simultaneously. This is **at-least-once transfer** semantics, **not exactly-once**.

Therefore:

- **Immutable IDs** across retries/replays and database **inbox uniqueness** guard business side effects.
- Never ACK before the broker confirms and reports zero `basic.return`.
- Timeout/connection loss during confirm is **UNKNOWN**; never conclude the message definitely failed to publish.
- Never call `basicNack(requeue=true)` after an `UNKNOWN` publish outcome on the same channel as a "quick fix"; that can multiply copies. Close/recover the channel per runbook and let deduplication handle duplicates.

### 5.3. Default Broker DLQ Behavior and Guarantee Limits

Once the retry budget is exhausted, the worker calls `basicNack(tag,false,false)`, and the broker routes via the DLX. In the **lab classic queue** setup, dead-lettering defaults to **at-most-once**, lacking end-to-end confirms like an application publish retry. If the DLX exchange is missing, misbound, or the target is unavailable at that moment, the dead letter **can be lost**.

For higher safety requirements, consider a **quorum source** with `dead-letter-strategy=at-least-once` and `overflow=reject-publish`, a quorum target with live majority, and monitoring on pending dead letters. **Switch queue types only through controlled migration**, never by redeclaring an existing classic queue as quorum in code.

## 6. Java Program: Topology, Publisher, Bounded Worker, and DLQ Replayer

Place the following code in `src/main/java/example/rabbitmq/practice/RetryPipelineLab.java`. One class implements five commands:

- `setup`: declares exchanges, queues, DLXs, and bindings in the lab vhost.
- `send EVENT_ID FAIL_UNTIL PERMANENT`: publishes a JSON event with a stable ID and publisher confirm.
- `work SECONDS`: time-bounded polling consumer handling retries and DLQ routing.
- `inspect`: **reads queue counts only**; never consumes payloads from the DLQ.
- `replay --execute LIMIT`: explicitly moves up to `LIMIT` messages from DLQ back to main, ACKing DLQ only after publisher confirm.

Note that this code is **an intentionally simplified practice program** (single worker/channel, one outstanding publish at a time). It does not configure TLS, has no real business DB, and provides no production-grade HA. Production additions are detailed at the end of the lesson.

### 6.1. Imports, Constants, and CLI

```java
package example.rabbitmq.practice;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.util.Map;
import java.util.HashMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class RetryPipelineLab {
    private static final ObjectMapper JSON = new ObjectMapper();

    private static final String MAIN_EX = "orders.events";
    private static final String MAIN_KEY = "orders.created";
    private static final String MAIN_Q = "orders.work";
    private static final String RETRY_EX = "orders.retry";
    private static final String RETRY_5_KEY = "retry.5s";
    private static final String RETRY_30_KEY = "retry.30s";
    private static final String RETRY_5_Q = "orders.retry.5s";
    private static final String RETRY_30_Q = "orders.retry.30s";
    private static final String DLX_EX = "orders.dlx";
    private static final String DEAD_KEY = "dead.orders";
    private static final String DLQ = "orders.dlq";
    private static final int MAX_ATTEMPTS = 3;
    private static final int MAX_REPLAYS = 1;

    public record Event(
            String eventId, int failUntilAttempt, boolean permanent) {}

    private static String env(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing env: " + key);
        }
        return value;
    }

    private static String envOr(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static ConnectionFactory connectionFactory() {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost(envOr("RABBITMQ_HOST", "127.0.0.1"));
        f.setPort(5672);
        f.setVirtualHost(envOr("RABBITMQ_VHOST", "retry_lab"));
        f.setUsername(env("RABBITMQ_USER"));
        f.setPassword(env("RABBITMQ_PASSWORD"));
        f.setConnectionTimeout(5_000);
        return f;
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            throw new IllegalArgumentException(
                "Usage: setup | send ID FAIL_UNTIL PERMANENT"
                + " | work SECONDS | inspect | replay --execute LIMIT");
        }
        String command = args[0];

        try (Connection conn = connectionFactory()
                    .newConnection("retry-lab-" + command);
             Channel ch = conn.createChannel()) {

            // Keep only one outstanding publish on the channel at a time.
            ch.confirmSelect();
            AtomicReference<String> returned = new AtomicReference<>();
            ch.addReturnListener((code, reply, exchange, key, props, body) ->
                    returned.set("return " + code + " " + reply
                            + " exchange=" + exchange + " key=" + key));

            switch (command) {
                case "setup" -> {
                    requireArgs(args, 1);
                    setup(ch);
                }
                case "send" -> {
                    requireArgs(args, 4);
                    send(ch, returned, args[1],
                            Integer.parseInt(args[2]),
                            Boolean.parseBoolean(args[3]));
                }
                case "work" -> {
                    requireArgs(args, 2);
                    int seconds = Integer.parseInt(args[1]);
                    if (seconds < 1 || seconds > 600) {
                        throw new IllegalArgumentException(
                                "Use 1..600 seconds per lab run");
                    }
                    runWorker(ch, returned, seconds);
                }
                case "inspect" -> {
                    requireArgs(args, 1);
                    inspect(ch);
                }
                case "replay" -> {
                    requireArgs(args, 3);
                    if (!"--execute".equals(args[1])) {
                        throw new IllegalArgumentException(
                            "Replay requires explicit --execute flag");
                    }
                    int limit = Integer.parseInt(args[2]);
                    if (limit < 1 || limit > 20) {
                        throw new IllegalArgumentException(
                            "Replay limit must be 1..20");
                    }
                    replay(ch, returned, limit);
                }
                default -> throw new IllegalArgumentException(
                        "Unknown command: " + command);
            }
        }
    }

    private static void requireArgs(String[] args, int expected) {
        if (args.length != expected) {
            throw new IllegalArgumentException(
                    "Wrong number of arguments for " + args[0]);
        }
    }
```

**To produce a valid Java file:** Sections 6.1–6.5 are **consecutive blocks inside the same class**. Only Section 6.1 contains `package`, `imports`, the `class` declaration, and `main`; **insert Sections 6.2–6.5 right before the closing class brace `}` at the end of 6.1** (note that 6.1 ends at the end of `requireArgs`, so append 6.2–6.5 directly inside the class), keeping consistent indentation, and close the class with the single `}` at the end of 6.5. Do not create five separate classes or duplicate `package`/`imports`.

### 6.2. Declaring Exchanges, Queues, and Two TTL Tiers

```java
    private static void setup(Channel ch) throws Exception {
        ch.exchangeDeclare(MAIN_EX, "direct", true);
        ch.exchangeDeclare(RETRY_EX, "direct", true);
        ch.exchangeDeclare(DLX_EX, "direct", true);

        // Final DLQ: non-auto-delete and no TTL in the lab.
        ch.queueDeclare(DLQ, true, false, false,
                Map.of("x-queue-type", "classic"));
        ch.queueBind(DLQ, DLX_EX, DEAD_KEY);

        // MAIN: reject(requeue=false) triggers broker dead-letter to DLQ.
        ch.queueDeclare(MAIN_Q, true, false, false,
                Map.of("x-queue-type", "classic",
                       "x-dead-letter-exchange", DLX_EX,
                       "x-dead-letter-routing-key", DEAD_KEY));
        ch.queueBind(MAIN_Q, MAIN_EX, MAIN_KEY);

        // RETRY stage 1: after 5s broker dead-letters back to main exchange.
        ch.queueDeclare(RETRY_5_Q, true, false, false,
                Map.of("x-queue-type", "classic",
                       "x-message-ttl", 5_000,
                       "x-dead-letter-exchange", MAIN_EX,
                       "x-dead-letter-routing-key", MAIN_KEY));
        ch.queueBind(RETRY_5_Q, RETRY_EX, RETRY_5_KEY);

        // RETRY stage 2: after 30s broker dead-letters back to main exchange.
        ch.queueDeclare(RETRY_30_Q, true, false, false,
                Map.of("x-queue-type", "classic",
                       "x-message-ttl", 30_000,
                       "x-dead-letter-exchange", MAIN_EX,
                       "x-dead-letter-routing-key", MAIN_KEY));
        ch.queueBind(RETRY_30_Q, RETRY_EX, RETRY_30_KEY);

        System.out.println("SETUP_OK main=" + MAIN_Q
                + " retry=[" + RETRY_5_Q + "," + RETRY_30_Q
                + "] dlq=" + DLQ);
    }
```

**Why declare the DLX before the queue?** When a queue declaration specifies `x-dead-letter-exchange`, RabbitMQ may check `configure` permission on the queue, `read` on the source, and `write` on the DLX at declaration time. Use a dedicated **topology user** with appropriate permissions in production. An existing queue with different arguments triggers `406 PRECONDITION_FAILED`; **never delete a queue to bypass the error** if it holds data.

### 6.3. Properties Helper, Mandatory Publish, and Publisher Confirm

```java
    private static AMQP.BasicProperties properties(
            String eventId, int retryCount, int replayCount) {
        Map<String, Object> headers = new HashMap<>();
        headers.put("x-retry-count", retryCount);
        headers.put("x-replay-count", replayCount);

        return new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .deliveryMode(2) // persistent
                .contentType("application/json")
                .contentEncoding("utf-8")
                .headers(headers)
                .build();
    }

    private static int countHeader(
            AMQP.BasicProperties props, String name) {
        Object raw = props.getHeaders() == null
                ? null : props.getHeaders().get(name);
        if (raw == null) {
            return 0;
        }
        try {
            int value = Integer.parseInt(String.valueOf(raw));
            if (value < 0 || value > 100) {
                throw new IllegalArgumentException("Out-of-range " + name);
            }
            return value;
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                    "Invalid header " + name, ex);
        }
    }

    private static void publishConfirmed(
            Channel ch, AtomicReference<String> returned,
            String exchange, String key,
            AMQP.BasicProperties props, byte[] body) throws Exception {
        // One outstanding publish on the channel at a time.
        returned.set(null);
        ch.basicPublish(exchange, key, true, props, body);
        ch.waitForConfirmsOrDie(5_000);
        if (returned.get() != null) {
            throw new IllegalStateException(
                "Unroutable publish: " + returned.get());
        }
    }

    private static void send(
            Channel ch, AtomicReference<String> returned,
            String eventId, int failUntilAttempt,
            boolean permanent) throws Exception {
        if (!eventId.matches("[A-Za-z0-9._-]{1,80}")
                || failUntilAttempt < 0 || failUntilAttempt > 99) {
            throw new IllegalArgumentException("Invalid lab event");
        }
        Event event = new Event(eventId, failUntilAttempt, permanent);
        publishConfirmed(ch, returned, MAIN_EX, MAIN_KEY,
                properties(eventId, 0, 0), JSON.writeValueAsBytes(event));
        System.out.println("PUBLISHED_CONFIRMED id=" + eventId);
    }
```

**Two signals must be checked together:**

- `publisher confirm ACK`: broker accepted the publish per queue/exchange semantics.
- No `basic.return` when `mandatory=true`: message routed to at least one queue at publish time.

Because RabbitMQ sends `basic.return` before confirm on the same channel for an unroutable mandatory publish, the helper awaits confirm and then checks the `returned` flag. Using **one outstanding publish at a time** keeps the lab simple; high-throughput production needs correlation/confirm callbacks and return tracking per message ID. On timeout or disconnect, the outcome may be **UNKNOWN**; never ACK the source delivery.

### 6.4. Bounded Retry Worker Using Manual Acknowledgement

```java
    private static void runWorker(
            Channel ch, AtomicReference<String> returned, int seconds)
            throws Exception {
        long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(seconds);
        int deliveries = 0;

        // Time-bounded polling for reproducible demo and clean exit.
        // Production should use basicConsume + prefetch + managed lifecycle.
        while (System.nanoTime() < deadline) {
            GetResponse delivery = ch.basicGet(MAIN_Q, false);
            if (delivery == null) {
                Thread.sleep(200);
                continue;
            }
            deliveries++;
            processOne(ch, returned, delivery);
        }
        System.out.println("WORKER_STOP deliveries=" + deliveries);
    }

    private static void processOne(
            Channel ch, AtomicReference<String> returned, GetResponse d)
            throws Exception {
        long tag = d.getEnvelope().getDeliveryTag();
        String messageId = d.getProps().getMessageId();

        Event event;
        int retryCount;
        int replayCount;
        try {
            event = JSON.readValue(d.getBody(), Event.class);
            retryCount = countHeader(d.getProps(), "x-retry-count");
            replayCount = countHeader(d.getProps(), "x-replay-count");

            if (event == null || event.eventId() == null
                    || !event.eventId().matches("[A-Za-z0-9._-]{1,80}")
                    || !event.eventId().equals(messageId)
                    || event.failUntilAttempt() < 0
                    || event.failUntilAttempt() > 99
                    || retryCount >= MAX_ATTEMPTS) {
                throw new IllegalArgumentException("Invalid event/metadata");
            }
        } catch (com.fasterxml.jackson.core.JsonProcessingException
                 | IllegalArgumentException invalid) {
            // Malformed payload: permanent failure, do not retry forever.
            ch.basicNack(tag, false, false);
            System.err.println("REJECT_INVALID id=" + messageId
                    + " reason=" + invalid.getClass().getSimpleName());
            return;
        }

        System.out.println("RECEIVED id=" + messageId
                + " attempt=" + retryCount
                + " replayCount=" + replayCount);

        if (event.permanent()) {
            ch.basicNack(tag, false, false);
            System.out.println("REJECT_PERMANENT id=" + messageId);
            return;
        }

        // Lab-only switch SIMULATING that a downstream dependency was fixed.
        // Production NEVER bypasses business logic via an environment variable.
        boolean dependencyFixed =
                Boolean.parseBoolean(
                    envOr("LAB_DEPENDENCY_FIXED", "false"))
                && event.failUntilAttempt() >= MAX_ATTEMPTS;
        boolean simulateFailure =
                !dependencyFixed
                && retryCount < event.failUntilAttempt();

        if (!simulateFailure) {
            // LAB ONLY: replace with DB transaction + inbox unique(event_id)
            // in production; console log is NOT a durable commit.
            System.out.println("BUSINESS_COMMIT_SIMULATED id="
                    + messageId + " attempt=" + retryCount);
            ch.basicAck(tag, false);
            return;
        }

        if (retryCount >= MAX_ATTEMPTS - 1) {
            // Third failure -> MAIN's broker DLX routes to DLQ.
            ch.basicNack(tag, false, false);
            System.out.println("RETRY_EXHAUSTED_TO_DLX id=" + messageId
                    + " attempts=" + MAX_ATTEMPTS);
            return;
        }

        int nextRetryCount = retryCount + 1;
        String targetKey =
                nextRetryCount == 1 ? RETRY_5_KEY : RETRY_30_KEY;

        try {
            publishConfirmed(ch, returned, RETRY_EX, targetKey,
                    properties(messageId, nextRetryCount, replayCount),
                    d.getBody());
        } catch (Exception transferFailure) {
            // DO NOT ACK original. On channel close, broker redelivers.
            // Publish may have succeeded: must deduplicate by eventId.
            System.err.println("TRANSFER_UNKNOWN_DO_NOT_ACK id="
                    + messageId + " target=" + targetKey);
            throw transferFailure;
        }

        ch.basicAck(tag, false);
        System.out.println("RETRY_SCHEDULED_CONFIRMED id=" + messageId
                + " nextRetryCount=" + nextRetryCount
                + " stage=" + targetKey);
    }
```

**Core verification point:** On a transient failure, the worker **does not** call `basicNack(requeue=true)`. It explicitly publishes to the retry queue and **awaits publisher confirm before ACKing the source**; the TTL queue holds the message for the configured interval, after which RabbitMQ routes it back to the main queue.

**Do not copy `x-death` manually:** `properties()` builds fresh headers containing only `x-retry-count` and `x-replay-count`. The TTL queue attaches `x-death.reason=expired` upon returning the message to main; on the next app republish, the lab code intentionally drops broker-generated headers. **The retry budget is an application counter**, not the sum of `x-death` counts.

**Practice limitation:** `BUSINESS_COMMIT_SIMULATED` is only a log line. To prevent duplicate payment/order side effects in production, replace it with a database transaction and inbox idempotency with a unique constraint as described in Section 11, followed by ACK. If DB commit succeeds yet ACK is lost, redelivery can still occur.

### 6.5. Non-Consuming Inspection and Bounded Replay

```java
    private static void inspect(Channel ch) throws Exception {
        for (String queue : new String[] {
                MAIN_Q, RETRY_5_Q, RETRY_30_Q, DLQ }) {
            AMQP.Queue.DeclareOk state = ch.queueDeclarePassive(queue);
            System.out.println("QUEUE=" + queue
                    + " ready=" + state.getMessageCount()
                    + " consumers=" + state.getConsumerCount());
        }
        System.out.println("INSPECT_READ_ONLY; DLQ content not consumed");
    }

    private static void replay(
            Channel ch, AtomicReference<String> returned, int limit)
            throws Exception {
        int published = 0;
        for (int i = 0; i < limit; i++) {
            GetResponse dead = ch.basicGet(DLQ, false);
            if (dead == null) {
                System.out.println("DLQ_EMPTY");
                break;
            }

            long tag = dead.getEnvelope().getDeliveryTag();
            String messageId = dead.getProps().getMessageId();
            int replayCount;
            Event event;
            try {
                replayCount = countHeader(
                        dead.getProps(), "x-replay-count");
                event = JSON.readValue(dead.getBody(), Event.class);
                if (event == null || event.eventId() == null
                        || !event.eventId().equals(messageId)
                        || !messageId.matches("[A-Za-z0-9._-]{1,80}")) {
                    throw new IllegalArgumentException(
                            "Event ID mismatch or absent");
                }
            } catch (com.fasterxml.jackson.core.JsonProcessingException
                     | IllegalArgumentException invalid) {
                // Keep original in DLQ for investigation; do not drop.
                ch.basicNack(tag, false, true);
                System.err.println("REPLAY_BLOCKED_INVALID id="
                        + messageId);
                break;
            }

            if (replayCount >= MAX_REPLAYS) {
                // Keep message in DLQ; avoid infinite replay loop.
                ch.basicNack(tag, false, true);
                System.err.println("REPLAY_BLOCKED_LIMIT id="
                        + messageId + " replayCount=" + replayCount);
                break;
            }

            // Reset processing budget for one operator-approved replay;
            // PRESERVE stable eventId and body, drop broker x-death headers.
            try {
                publishConfirmed(ch, returned, MAIN_EX, MAIN_KEY,
                        properties(messageId, 0, replayCount + 1),
                        dead.getBody());
            } catch (Exception failure) {
                System.err.println("REPLAY_UNKNOWN_DO_NOT_ACK_DLQ id="
                        + messageId);
                // Do not ACK: channel closes as exception unwinds.
                // If publish succeeded before confirm loss, duplicate occurs.
                throw failure;
            }

            ch.basicAck(tag, false);
            published++;
            System.out.println("REPLAYED_CONFIRMED id=" + messageId
                    + " replayCount=" + (replayCount + 1));
        }
        System.out.println("REPLAY_COMPLETE moved=" + published);
    }
} // End of class RetryPipelineLab
```

**How to assemble the code:** To compile, remove any extra class-closing `}` if you added one after 6.1, concatenate blocks **6.2, 6.3, 6.4, and 6.5** inside the class; the final `}` at the end of 6.5 closes the class. Do not paste Markdown prose between blocks into `.java`.

**Why doesn't `inspect` read message bodies or mutate the DLQ?** AMQP 0-9-1 has no true non-delivering "peek message" operation. Calling `basicGet(...,false)` followed by `basicNack(requeue=true)` to inspect bodies **still counts as a delivery**, potentially affecting ordering and redelivery counts. Therefore dry-run inspection checks only `queueDeclarePassive` and queue counts. When payload inspection before replay is needed, build a dedicated audit inspection/quarantine workflow or DR clone.

**Limitations of `replay`:** It does not reclassify payloads, repair schemas, or prevent duplicate business side effects. After one replay, if an event still fails, it returns to the DLQ with `x-replay-count=1` and the CLI **refuses further replays** unless a different remediation decision is taken. Never "solve" this by deleting the counter header to loop infinitely.

### 6.6. An Invariant to Remember When Reading the Code

```text
Transient retry:
  source delivery → retry exchange confirmed → ACK source

Final reject:
  source delivery → NACK(requeue=false) → broker DLX (at-most-once lab)

Operator replay:
  DLQ delivery → main exchange confirmed → ACK DLQ
```

If publishing to retry/main fails or returns an uncertain outcome, **DO NOT ACK source/DLQ**. When the channel closes, unacked deliveries normally requeue. Duplicates can arise if the publish succeeded before the confirm was lost; an **idempotent consumer** is required. Never mistake this for an exactly-once transaction between two queues.

## 7. Running the Pipeline End to End

Open a terminal in `retry-pipeline-lab` and start RabbitMQ via Compose per Section 3. Then configure Java Client environment variables:

```bash
export RABBITMQ_HOST='127.0.0.1'
export RABBITMQ_VHOST='retry_lab'
export RABBITMQ_USER='lab_admin'
export RABBITMQ_PASSWORD="$RABBITMQ_LAB_PASSWORD"

# Run once pom.xml + RetryPipelineLab.java are saved per Sections 4–6:
mvn -q -DskipTests package

# All commands run in the same project using the Maven-built shaded JAR:
java -jar target/retry-pipeline-lab-1.0.0.jar setup
java -jar target/retry-pipeline-lab-1.0.0.jar inspect
```

**These commands are learner instructions**, not executed during lesson authoring. If Maven reports class/file syntax errors, confirm methods from 6.2–6.5 are assembled **inside** the single class with one opening and one closing brace. If the broker requires TLS, configure `ConnectionFactory` per your environment's security profile; never disable SSL verification just to test.

### 7.1. Stage A — Three Events Succeeding at Different Attempts

```bash
java -jar target/retry-pipeline-lab-1.0.0.jar send E-ok-001 0 false
java -jar target/retry-pipeline-lab-1.0.0.jar send E-5s-001 1 false
java -jar target/retry-pipeline-lab-1.0.0.jar send E-35s-001 2 false

# Poll main queue for up to 45 seconds to observe both 5s + 30s delays:
java -jar target/retry-pipeline-lab-1.0.0.jar work 45
java -jar target/retry-pipeline-lab-1.0.0.jar inspect
```

Expected logical outcomes:

| Event | Initial attempt | After 5s | After 30s | Final result |
| --- | --- | --- | --- | --- |
| `E-ok-001` | Succeeds | No | No | `BUSINESS_COMMIT_SIMULATED attempt=0` |
| `E-5s-001` | Transient fail, count=1 | Succeeds | No | `BUSINESS_COMMIT_SIMULATED attempt=1` |
| `E-35s-001` | Transient fail, count=1 | Transient fail, count=2 | Succeeds | `BUSINESS_COMMIT_SIMULATED attempt=2` |

**Millisecond precision is not guaranteed:** TTL is a **minimum queue residence limit**, not a job scheduler promising delivery at exact second 5 or 35. Queue backlog, node load, network latency, and the 200ms poll interval cause actual delivery times to vary.

### 7.2. Stage B — Exhausted Budget Routes to DLQ

Run only after Stage A finishes and lab queues hold no leftover data:

```bash
java -jar target/retry-pipeline-lab-1.0.0.jar send E-exhaust-001 3 false
java -jar target/retry-pipeline-lab-1.0.0.jar work 45
java -jar target/retry-pipeline-lab-1.0.0.jar inspect
```

Logs must show:

```text
RECEIVED id=E-exhaust-001 attempt=0
RETRY_SCHEDULED_CONFIRMED id=E-exhaust-001 nextRetryCount=1 stage=retry.5s
RECEIVED id=E-exhaust-001 attempt=1
RETRY_SCHEDULED_CONFIRMED id=E-exhaust-001 nextRetryCount=2 stage=retry.30s
RECEIVED id=E-exhaust-001 attempt=2
RETRY_EXHAUSTED_TO_DLX id=E-exhaust-001 attempts=3
```

`inspect` should report `orders.dlq ready=1` assuming no DLQ consumer or other events exist. This **does not** mean the message was processed by the business; it has been **quarantined**.

### 7.3. Stage C — Replay After Fixing the Dependency (Simulated)

**Before running**, inspect the lab vhost/queues and confirm **only the intended event(s)** sit in the DLQ:

```bash
# Does not touch DLQ payloads:
java -jar target/retry-pipeline-lab-1.0.0.jar inspect

# Mutating action that MOVES messages; requires explicit operator action:
java -jar target/retry-pipeline-lab-1.0.0.jar replay --execute 1

# Lab-only switch: simulate that the downstream dependency was fixed.
export LAB_DEPENDENCY_FIXED=true
java -jar target/retry-pipeline-lab-1.0.0.jar work 10
java -jar target/retry-pipeline-lab-1.0.0.jar inspect
unset LAB_DEPENDENCY_FIXED
```

Expect `REPLAYED_CONFIRMED id=E-exhaust-001 replayCount=1`, followed by the worker logging `BUSINESS_COMMIT_SIMULATED` at attempt=0 under the simulated healthy dependency. The `LAB_DEPENDENCY_FIXED` flag is **not a production error-handling mechanism**; in real systems, the downstream dependency must actually recover, payloads/schemas must be corrected through an audited workflow, or fixed consumer code must be deployed prior to replay.

### 7.4. Stage D — Poison Messages Must Not Replay Infinitely

```bash
java -jar target/retry-pipeline-lab-1.0.0.jar send E-poison-001 0 true
java -jar target/retry-pipeline-lab-1.0.0.jar work 8
java -jar target/retry-pipeline-lab-1.0.0.jar inspect

# Lab operator attempts replay exactly once:
java -jar target/retry-pipeline-lab-1.0.0.jar replay --execute 1
java -jar target/retry-pipeline-lab-1.0.0.jar work 8

# Second replay attempt must be blocked, leaving the message in the DLQ:
java -jar target/retry-pipeline-lab-1.0.0.jar replay --execute 1
java -jar target/retry-pipeline-lab-1.0.0.jar inspect
```

Expect `REPLAY_BLOCKED_LIMIT` on the last command with the message **still in the DLQ**. This is an intentional safety gate; never "fix" it by raising `MAX_REPLAYS` to 999. Invalid-data messages require a **schema/data repair workflow** or an approved dismissal decision, never blind automated replay.

### 7.5. Outputs to Capture in Your Report

| Milestone | Log/snapshot to capture | Why |
| --- | --- | --- |
| After `setup` | Exchanges, queues, arguments, bindings | Proves topology matches spec |
| After `send` | Event ID, publisher confirm/return | Proves publish responsibility accepted |
| After 1st failure | Retry key + `x-retry-count=1` | Correct stage transition |
| After 2nd failure | Retry key + `x-retry-count=2` | Not unbounded |
| After 3rd failure | DLQ ID, `x-death.reason=rejected` | Final broker DLX |
| Before replay | DLQ ready count, run ID, approval | Defines replay scope |
| After replay | Confirm ACK + DLQ ACK logs, `replayCount=1` | Confirmed data transfer |
| After new worker | Business ID receipt, backlog | Confirms real flow recovery |
| After poison replay | Blocked limit, DLQ holds message | Stop condition works |

## 8. Verifying Topology and Headers Directly in RabbitMQ

### 8.1. Read-Only Commands for the Lab

```bash
docker compose exec rabbitmq rabbitmqctl list_exchanges \
  -p retry_lab name type durable

docker compose exec rabbitmq rabbitmqctl list_queues \
  -p retry_lab name type durable arguments \
  messages_ready messages_unacknowledged consumers

docker compose exec rabbitmq rabbitmqctl list_bindings \
  -p retry_lab source_name destination_name \
  destination_kind routing_key arguments

docker compose exec rabbitmq rabbitmqctl list_policies -p retry_lab
```

If a queue exists with the same name but different arguments, `setup` can fail with `406 PRECONDITION_FAILED`. Never delete queues in a shared vhost. In an isolated lab, pick a fresh vhost or clean individual resources through a process verified to hold no needed data.

### 8.2. Reading `x-death` Without the Replay CLI

Once a message reaches the DLQ, the broker adds `x-death` (AMQP 0-9-1), recording dead-letter history **per source queue/reason pair**. You can use a test consumer in the **lab vhost** with manual ACK to read headers and NACK `requeue=true` to preserve it if undecided. However, that **still counts as a delivery and can affect order/headers**; do not call it a read-only peek.

Key fields:

| Header | When it appears | Meaning |
| --- | --- | --- |
| `x-death.queue` | When broker dead-letters | Queue from which the message was dead-lettered |
| `x-death.reason=rejected` | Worker final NACK false | Not requeued due to permanent error or exhausted attempts |
| `x-death.reason=expired` | Retry queue TTL expires | Broker returned message from retry queue to main |
| `x-death.count` | Multiple deaths from same queue/reason | Not the total business attempt count |
| `x-first-death-queue` | First death event | Initial dead-letter source |
| `x-last-death-queue` | Most recent death event | Latest dead-letter source |
| `x-retry-count` | Set by code on republish | Application-level attempt counter |
| `x-replay-count` | Set by replayer | Operator replay counter; does not alter `x-death` |

**Note on lesson code:** When the worker **republishes** to the retry exchange, it creates fresh `BasicProperties`, dropping `x-death` from earlier TTL hops. Consequently, the final DLQ message may show only the broker rejection from `orders.work`; **event ID logs and `x-retry-count`** provide the authoritative record of the three attempts.

### 8.3. When Both Source Queue and DLQ Are Empty

Do not immediately conclude "no errors occurred":

1. Did the initial publisher get `basic.return` or fail to confirm?
2. Did the worker `ACK` after succeeding rather than failing?
3. Did the worker republish the retry successfully? Is the message sitting in `orders.retry.5s`/`30s`?
4. Has the TTL expired and routed back to main yet?
5. Did the broker receive main's `basicNack(requeue=false)`?
6. Do DLX `orders.dlx`, binding `dead.orders`, and the DLQ exist and remain available?
7. Is a DLQ consumer ACKing too fast, or is a TTL/purge active on the DLQ?
8. Did a policy or conflicting `x-args` override queue arguments?

Always reconcile by individual **messageId** and logs rather than staring at a single `messages_ready` count.

## 9. Testing Retry Budget Properties with a Matrix

| Case | Input | Path to prove | Result |
| --- | --- | --- | --- |
| T1 | `E-ok-001 0 false` | Main attempt 0 | ACK; DLQ unchanged |
| T2 | `E-5s-001 1 false` | Main → 5s retry → Main | ACK at attempt 1 |
| T3 | `E-35s-001 2 false` | Main → 5s → Main → 30s → Main | ACK at attempt 2 |
| T4 | `E-exhaust-001 3 false` | Main → 5s → Main → 30s → Main → DLX | DLQ, retry count=2 |
| T5 | `E-poison-001 0 true` | Main → DLX immediately | DLQ, reason rejected |
| T6 | Replay E-exhaust after dependency fixed | DLQ → Main | Confirm and ACK DLQ; business success |
| T7 | Replay E-poison twice | DLQ → Main → DLQ, then blocked | No infinite loop |
| T8 | Drop `retry.5s` binding in lab then transient fail | Main→retry publish mandatory returned | Source NOT ACKed when unroutable |
| T9 | Stop broker before publish confirm | Outcome `UNKNOWN` | Original not ACKed; may redeliver |
| T10 | Restart worker after delivery before ACK | Source redelivery | Requires inbox idempotency |
| T11 | DLQ target unavailable on final reject | Classic DLX at-most-once risk | Must explain potential loss |
| T12 | Queue exists with different `x-args` | `setup` fails with 406 | Never delete queues holding data |

Rows T8–T12 are **extension scenarios** to simulate in a **separate test vhost or cluster**. Never stop live brokers or remove live bindings just to demonstrate a scenario.

### 9.1. Crucial Assertion for the Retry Chain

An event with `failUntilAttempt=2` must have at most three business attempts:

```text
received(E-35s-001, attempt=0)
retryScheduled(E-35s-001, nextRetryCount=1, retry.5s)
received(E-35s-001, attempt=1)
retryScheduled(E-35s-001, nextRetryCount=2, retry.30s)
received(E-35s-001, attempt=2)
businessCommitted(E-35s-001)
```

Verify **no `attempt=3` occurs**, no infinite requeue occurs, and after succeeding it **does not enter the DLQ**. When network or confirm ambiguity creates duplicates, **physical deliveries** can exceed 3, yet **idempotency** must cap business side effects at one.

### 9.2. Timing Variance Does Not Mean the Algorithm Is Broken

RabbitMQ TTL/dead-lettering is **not an exact deadline scheduler**: 5 seconds is the minimum duration a message resides in the retry queue before becoming eligible for expiration; broker load, queue scanning, head-of-line ordering, and consumer availability can delay delivery beyond that. Per-message TTL suffers even worse from head-of-line blocking; this lesson picks **fixed per-queue TTL** to avoid skew from mixed TTLs inside one queue.

## 10. The Replay Tool: From Lab Action to Operations Runbook

**Replay differs from automatic retry.** Retry is a worker's predefined response to a transient failure; replay is an **operator's deliberate decision** after analyzing root cause, blast radius, safety, and event IDs. Replays can re-trigger payments, emails, or inventory changes; a replay tool lacking guardrails easily causes a secondary incident.

### 10.1. Safe Operational Flow

```mermaid
flowchart TD
    A["DLQ holds messages needing review"] --> B["Check queue counts, incident ID,<br/>PII-free payload audit"]
    B --> C{"Root cause fixed?<br/>Downstream healthy?"}
    C -->|"No"| HOLD["Keep in DLQ, do not replay"]
    C -->|"Yes"| D{"Business owner approved<br/>scope/batch/rate?"}
    D -->|"No"| HOLD
    D -->|"Yes"| E["Fetch one delivery from DLQ<br/>manual ACK mode"]
    E --> F{"Schema, eventId,<br/>replayCount valid?"}
    F -->|"No"| G["NACK requeue=true and stop<br/>investigate data"]
    F -->|"Yes"| H["Publish to main<br/>mandatory + confirm"]
    H --> I{"Confirm ACK and<br/>no basic.return?"}
    I -->|"No / UNKNOWN"| J["DO NOT ACK DLQ<br/>close/recover channel; reconcile"]
    I -->|"Yes"| K["ACK DLQ copy<br/>record audit messageId"]
    K --> L{"Within batch limit?"}
    L -->|"Yes"| E
    L -->|"No"| END["Finish, reconcile inbox/DLQ"]
```

**What the lab CLI lacks:** It does not filter by individual event IDs or interpret rich business schemas. It processes **available messages in DLQ order**, capped at 20 per invocation. Production replayers typically need **review/approval tickets, event ID or incident ID allowlists, rate limiters, idempotency lookups, max-age checks, an audit DB, RBAC, and emergency stop controls**. Never run this raw CLI directly against a DLQ containing customer data.

### 10.2. Three Layers of Bounds

| Bound | Where enforced | What it prevents | What it does NOT replace |
| --- | --- | --- | --- |
| `MAX_ATTEMPTS=3` | Worker / main queue | Infinite transient retries | DLQ replay loop |
| `MAX_REPLAYS=1` | Replay metadata | Re-entering DLQ and replaying forever | Business deduplication |
| `--execute LIMIT=1..20` | Operator CLI | Oversized batch in a single run | Approvals and event ID filtering |

A permanently failing message can be replayed **once**, then returns to the DLQ with count=1 and stays quarantined. If a producer/replayer submits a **different `eventId` for the same business operation**, none of these three limits can catch the **duplicate side effect**; business-layer idempotency keys are essential.

### 10.3. Replay Must Never Silently Mutate Bad Data

If a payload fails schema validation, **never** let a replayer edit fields on the fly, blank sensitive fields, or tweak `orderId` just to "push it through." Follow the standard procedure:

1. Classify the error: schema/contract mismatch, missing reference data, handler bug, or temporary downstream outage.
2. If fixing **consumer code**, deploy the patch and regression tests before replaying.
3. If **data correction** is needed, issue a **new corrected event** carrying audit references to the original event ID, business approval, and explicit contract version.
4. If a message must never be processed, record an approved **quarantine/dismissed** decision in the audit log rather than silently purging.
5. Reconcile counts of **replayed**, **business-committed**, **still-failing**, **duplicates**, and **retained**.

### 10.4. Do Not Conflate Broker Audit with Business Audit

`REPLAYED_CONFIRMED id=E1` only states that RabbitMQ accepted the new publish with no return in this configuration. It does **not** confirm that the business updated its database. Also log a **business receipt ID**, transaction ID, or inbox record to verify post-replay processing.

## 11. Achieving Exactly-Once Business Side Effects via Inbox Idempotency

With manual ACK and publisher confirms, RabbitMQ provides **at-least-once delivery** under normal assumptions, never **exactly-once business execution**. Even in a well-engineered pipeline, this can happen:

```text
1. Consumer receives E42.
2. Database COMMITs order/payment successfully.
3. Process crashes before basicAck.
4. RabbitMQ redelivers E42.
5. Consumer receives E42 a second time.
```

If the handler blindly applies side effects again, the business runs twice. The standard solution is a **transactional inbox**:

### 11.1. Sample PostgreSQL Schema

```sql
CREATE TABLE consumer_inbox (
  consumer_name TEXT NOT NULL,
  event_id      TEXT NOT NULL,
  processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer_name, event_id)
);
```

To process a message inside the same transaction as the business update:

```sql
BEGIN;

INSERT INTO consumer_inbox (consumer_name, event_id)
VALUES ('billing-worker', 'E42')
ON CONFLICT DO NOTHING
RETURNING event_id;

-- If no row INSERTed: event already processed -> COMMIT and ACK.
-- If a new row was inserted: execute business UPDATE/INSERT in the same transaction.
-- Illustrative example; actual business SQL depends on system schema.

COMMIT;
-- Only after COMMIT succeeds, call basicAck on the delivery.
```

**Crucial:** If the business update fails, the transaction rolls back the inbox insert as well. If the inbox row already exists, skip the side effect. When calling an external API outside the DB transaction (like a payment gateway), pass an **idempotency key** to that API or use outbox/saga/compensation, because a local DB inbox alone cannot make remote side effects atomic.

### 11.2. Two Duplicate Types to Monitor

| Type | Cause | Guarantee required |
| --- | --- | --- |
| **Physical message duplicate** | Confirm/ACK ambiguity, redelivery, replay | Must not repeat side effects |
| **Logical event duplicate** | Producer re-sends same order under a new `eventId` | Deduplicate via business key / transaction contract |

If a producer calls `UUID.randomUUID()` on every retry of a failed logical event, it turns one logical event into multiple distinct IDs. **The event ID must be generated once at the source**, persisted in an outbox, and preserved across retries and replays.

### 11.3. Transactional Outbox on the Publisher

The producer handles an order creation request by writing **the orders row + outbox event** in a single database transaction. A relay publishes the event to RabbitMQ, waits for confirms, and marks the outbox sent. If the relay crashes between confirm and mark-sent, it may publish a duplicate, yet **consumer inbox deduplication** preserves a single business effect.

```mermaid
flowchart LR
    API["Create order API"] --> TX[("Orders DB transaction<br/>order + outbox E42")]
    TX --> RELAY["Outbox relay<br/>confirm + retry"]
    RELAY --> RMQ[("RabbitMQ pipeline")]
    RMQ --> INBOX[("Consumer inbox<br/>UNIQUE(event_id)")]
    INBOX --> BIZ["Business DB commit"]
```

In a retry/DLQ pipeline, the outbox also enables **recovering logical events** if an at-most-once broker DLX hop or volume failure loses a physical message. That requires **outbox and source-data retention** aligned with real RPO targets, not merely adding a table and claiming RPO=0.

## 12. Extending to Spring AMQP Without Losing Invariants

In Spring Boot, topology should be created by **deployment/IaC/dedicated-user RabbitAdmin**. Runtime workers use `@RabbitListener`, manual acknowledgement, and a `RabbitTemplate` configured for **correlated publisher confirms + mandatory returns**. Avoid letting the framework auto-ACK before a retry publish receives broker confirmation.

### 12.1. Illustrative Spring Boot 3.x Configuration

```yaml
spring:
  rabbitmq:
    host: rabbitmq.lab.internal
    port: 5672
    virtual-host: retry_lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    # When topology is infra-managed, avoid auto-creating AmqpAdmin.
    dynamic: false
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 20
        default-requeue-rejected: false
```

`acknowledge-mode: manual` means the listener must **explicitly ACK/NACK**. This differs from Spring `AUTO` (container ACKs on normal return) and Java Client `autoAck=true` (broker considers delivery ACKed on dispatch). Under manual ACK, do not assume a thrown Java exception automatically routes to a DLX; understand your error handler and explicit NACK behavior.

### 12.2. Sample Republish Inside a Listener Using `CorrelationData`

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;
import java.util.concurrent.TimeUnit;

@Component
public class RetryDispatchListener {
    private final RabbitTemplate template;

    public RetryDispatchListener(RabbitTemplate template) {
        this.template = template;
    }

    @RabbitListener(queues = "orders.work", ackMode = "MANUAL")
    public void onMessage(Message inbound, Channel channel)
            throws Exception {
        long tag = inbound.getMessageProperties().getDeliveryTag();
        String id = inbound.getMessageProperties().getMessageId();

        // Isolated sample for a single branch where the worker determined
        // a transient failure at attempt 0 needing a 5s retry.
        MessageProperties p = new MessageProperties();
        p.setContentType("application/json");
        p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        p.setMessageId(id);
        p.setHeader("x-retry-count", 1);
        p.setHeader("x-replay-count", 0);
        Message outgoing = new Message(inbound.getBody(), p);

        CorrelationData correlation = new CorrelationData(id);
        try {
            template.send(
                    "orders.retry", "retry.5s", outgoing, correlation);
            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(5, TimeUnit.SECONDS);
            if (!confirm.isAck() || correlation.getReturned() != null) {
                throw new IllegalStateException(
                        "Retry publish not safely confirmed");
            }
            channel.basicAck(tag, false);
        } catch (Exception publishUnknown) {
            // DO NOT ACK source when outcome is uncertain.
            // In production: close/recover consumer channel cleanly,
            // track UNKNOWN, and rely on inbox idempotency.
            throw publishUnknown;
        }
    }
}
```

**This snippet illustrates a single branch, not a complete production worker.** It hardcodes stage `retry.5s` and headers, skips reading current `x-retry-count`, lacks permanent/transient classification, lacks DB idempotency, and omits listener container recovery on `UNKNOWN` outcomes. For production, move `processOne` logic into a tested service, use a properly configured **independent publisher connection/channel**, and ensure no path double-ACKs or double-NACKs.

Spring `CorrelationData.getFuture()` delivers the publisher confirm, and `getReturned()` captures returns when publisher returns/mandatory are properly configured. Check how your exact Spring AMQP version handles returned message delivery and completion ordering. On publish timeout, **do not ACK the original delivery**, and do not blindly call `basicNack(requeue=true)` and continue reusing an uncertain channel.

### 12.3. Why Not Rely Solely on Spring `RetryInterceptor`?

Spring AMQP provides **stateless/stateful retry interceptors + backoff + recoverers**, which cover part of the problem. However:

| Approach | Where does retry wait? | Limitations |
| --- | --- | --- |
| Retry interceptor in listener | Inside app process/JVM/container | Process restart alters state; ties up listener threads/slots |
| TTL retry queues | Inside durable RabbitMQ queues | Broker TTL is not an exact scheduler; DLX hops have failure modes |
| Spring `RepublishMessageRecoverer` | App publishes error event | Requires publisher confirms and careful ACK/metadata handling |
| Broker `basicNack(requeue=false)` to DLX | Broker republishes to DLX | Classic/default at-most-once DLX |
| Quorum native delayed retries | Broker manages delay per version/config | Requires understanding quorum queue semantics and deployment constraints |

This lesson chooses **TTL retry queues** because they visualize exchanges, bindings, DLX, and TTL clearly while keeping waiting messages outside the application process. For real workloads, assign **one clear owner per retry decision**; never combine multiple `RetryInterceptor`s, manual republishes, and auto-requeues simultaneously, or a single failure can multiply attempts or loop.

## 13. Fault Injection: Testing Transitions Prone to Loss or Duplication

In production, "a message didn't reach the DLQ" can stem from an unroutable publish, unexpired queue TTL, an unACKed source delivery, an at-most-once DLX drop, or a DLQ consumer ACKing prematurely. A complete lab needs **negative tests**, not just the happy path.

### 13.1. Missing Binding on the Retry Exchange

Run in a **separate lab vhost** or after preserving needed data:

1. Deploy topology as in Section 6.
2. Intentionally omit the binding `orders.retry --retry.5s--> orders.retry.5s` in the **fresh lab**.
3. Publish `E-routefail-001 1 false`.
4. Worker attempts to publish to `orders.retry` key `retry.5s` with `mandatory=true`.
5. The broker may send `basic.return NO_ROUTE` followed by confirm ACK for the exchange publish; the helper detects **unroutable** and throws.
6. The worker **does not `basicAck`** the source delivery; once the channel/connection closes, RabbitMQ redelivers.
7. Restore the binding, restart the worker, and verify the event progresses.

**Pass when:** Source is never ACKed/deleted while the retry publish is unroutable. **Note:** Broker confirm ACK and `basic.return` **do not contradict each other**; confirm means the publish was processed, while return indicates no matching destination queue.

### 13.2. Crash After Confirm but Before Source ACK

In a **lab copy** of `RetryPipelineLab`, insert a failpoint right **before** `ch.basicAck(tag, false)` in the retry branch right after `publishConfirmed` returns:

```java
// LAB FAULT INJECTION ONLY - never keep this in production!
if (Boolean.parseBoolean(
        System.getenv().getOrDefault("LAB_CRASH_BEFORE_ACK", "false"))) {
    System.err.println("SIMULATED_CRASH_AFTER_CONFIRM");
    Runtime.getRuntime().halt(42);
}
// ch.basicAck(tag, false) runs only when failpoint is off.
```

After the abrupt halt, **the retry copy was confirmed by the broker**, yet the original source copy remains unACKed. When the broker detects the dropped connection, it can redeliver the source, creating **multiple physical copies** of one event ID. Restart the worker with the flag disabled, let queues drain, and verify **inbox unique business ID** stops duplicate side effects.

**Pass when:** You recognize this not as a RabbitMQ bug, but as a **dual-write window without distributed transactions**, mitigated by idempotency.

### 13.3. Crash After Business DB Commit but Before ACK

When a real inbox is in place:

1. Consumer receives `E-commit-001`.
2. Executes the inbox+business transaction and COMMITs.
3. Kills the process right before `basicAck`.
4. Broker redelivers after connection loss.
5. Consumer finds `inbox(consumer,eventId)` already exists, **skips repeating the business effect**, and ACKs the delivery.

**Pass when:** Business side effect count=1 despite physical delivery count > 1. Never treat `System.out.println` as proof of a committed DB transaction.

### 13.4. Missing DLX or Quorum-less Target

With a classic main queue in the lab, construct an isolated test with a missing DLX or broken binding, then perform a final NACK. Expect the message to risk **being discarded** because default broker dead-lettering is at-most-once. **Never delete a live DLX holding real data to reproduce this.**

With a quorum source and `at-least-once dead-lettering`, if the target cannot confirm, messages can be **retained at the source** for internal retry, provided `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, topology, and version compatibility are properly configured. Never equate merely using a quorum main queue with full end-to-end at-least-once safety.

### 13.5. Multiple Consumers Break Global FIFO Ordering

With multiple consumers on the main queue, newer messages can be processed ahead of an older message waiting in `orders.retry.30s`. Retry delays **break strict processing order** even when initial publish order was sequential.

If the domain requires per-`orderId` ordering, implement sequencing/`aggregateVersion`, per-key partitioning, single-active-consumer where suitable, or transactional conflict checks. Never promise that a retry-queue pipeline preserves global business FIFO; an older event returning after 30s could overwrite newer state if the handler omits version checks.

## 14. Verification Criteria: Function, Safety, Operations

### 14.1. Functional Assertions

| Group | PASS Criterion | Evidence |
| --- | --- | --- |
| Topology | 3 exchanges, 4 queues, bindings, and DLX accurate | `list_exchanges/list_queues/list_bindings` |
| Producer | Persistent message, stable `messageId`, confirmed, no return | `PUBLISHED_CONFIRMED` + broker metrics |
| Retry stage 1 | Attempt 0 failure routes to `retry.5s` | `RETRY_SCHEDULED_CONFIRMED count=1` |
| Retry stage 2 | Attempt 1 failure routes to `retry.30s` | `... count=2` |
| Retry budget | Zero application attempts >= 3 | Logs/ID audit |
| Success | Business commit before ACK; never enters DLQ | Inbox/business state |
| Final reject | DLQ receives with `x-death.reason=rejected` | DLQ receipt + headers |
| Replay | Confirmed before ACKing DLQ | Replay audit |
| Replay max | Second replay blocked and DLQ preserves message | `REPLAY_BLOCKED_LIMIT` |
| Missing binding | Source not ACKed when retry publish returns | Fault injection |

### 14.2. Safety Assertions

- Zero lost events when a worker dies between **retry publish and source ACK**, assuming the source queue/volume remains intact; accept **duplicates** and resolve via inbox.
- Never use `autoAck=true` in Java Client; use manual ACK properly in Spring.
- On publish timeout/UNKNOWN, **never ACK** the source or DLQ delivery.
- Never purge/delete queues just to make tests pass.
- Never replay out-of-scope/unapproved messages; the lab CLI only has a batch cap, so production needs stronger guardrails.
- Never grant admin rights to every runtime application.
- When the DLQ holds invalid/poison messages, **quarantine under control** instead of looping.
- Never treat single-node classic queues or at-most-once DLX as durable across broker/host loss.

### 14.3. Operational Assertions

```text
Metric/Signal                    Healthy expectation for controlled lab
----------------------------------------------------------------------
Retry queue ready                grows briefly, drains after TTL
Main unacked                     near zero after worker finishes
Main/Retry/DLQ binding errors    zero
DLQ ready                        increases only for exhausted/permanent
Replayed confirmations           <= approved batch limit
Replay count on second attempt   blocked
Consumer business duplicate      zero (when DB inbox implemented)
Publisher confirms UNKNOWN       investigated, never silently ACKed
```

Never rely solely on `message count = 0` as proof: messages could have been dropped by DLX, ACKed by a rogue DLQ consumer, or never accepted by the source. Reconcile using event IDs and business receipts.

## 15. A Production Topology Can Use Policies Instead of x-arguments

In the lab, `setup()` hardcodes `x-message-ttl` and `x-dead-letter-exchange` for clarity. In production, RabbitMQ recommends **policies** when TTL/DLX may need adjustments without recreating queues. Queues already created with fixed x-arguments typically **take precedence over policy keys of the same name**, so applying a new policy **will not automatically override existing x-arguments**.

### 15.1. Example Policies for Retry Queues

```bash
# Only in a test vhost whose queues DO NOT hardcode the matching x-args.
rabbitmqctl set_policy -p retry_lab RETRY_5_TTL \
  '^orders[.]retry[.]5s$' \
  '{"message-ttl":5000,"dead-letter-exchange":"orders.events",
    "dead-letter-routing-key":"orders.created"}' \
  --apply-to queues --priority 20

rabbitmqctl set_policy -p retry_lab RETRY_30_TTL \
  '^orders[.]retry[.]30s$' \
  '{"message-ttl":30000,"dead-letter-exchange":"orders.events",
    "dead-letter-routing-key":"orders.created"}' \
  --apply-to queues --priority 20

rabbitmqctl list_policies -p retry_lab
rabbitmqctl list_queues -p retry_lab name arguments policy
```

This is a **policy illustration**, not an extra step to apply onto the lab queues that already hardcoded these keys. In RabbitMQ, a queue can match multiple policies, yet only the **highest-priority** matching policy applies; never introduce a higher-priority policy containing only DLX and accidentally drop TTL/max-length keys from a lower-priority policy.

### 15.2. Final DLX Policy for Main

```bash
rabbitmqctl set_policy -p retry_lab MAIN_DLX \
  '^orders[.]work$' \
  '{"dead-letter-exchange":"orders.dlx",
    "dead-letter-routing-key":"dead.orders"}' \
  --apply-to queues --priority 20
```

In the current lab, `orders.work` already declared `x-dead-letter-exchange` and `x-dead-letter-routing-key` in Java; **this policy does not override existing x-args**. To test policy management genuinely, build a **policy-managed topology from the start in a fresh lab vhost** rather than deleting populated queues to switch declaration styles.

### 15.3. When Quorum Sources and Final DLQs Require Stronger Data Safety

Reference configuration for a **quorum main source** (only after controlled migration verifying queue types/replicas):

```bash
rabbitmqctl set_policy -p retry_lab MAIN_QUORUM_SAFE_DLX \
  '^orders[.]work$' \
  '{"dead-letter-exchange":"orders.dlx",
    "dead-letter-routing-key":"dead.orders",
    "dead-letter-strategy":"at-least-once",
    "overflow":"reject-publish"}' \
  --apply-to quorum_queues --priority 30
```

Quorum `at-least-once` retains dead letters at the source until targets confirm, yet **does not protect the two TTL retry queues** if those remain classic. To achieve stronger guarantees across **every hop**, evaluate quorum retry queues plus at-least-once DLX per TTL hop, target availability, and source retention/disk headroom. Never switch `at-least-once → at-most-once` or `reject-publish → drop-head` while dead letters are pending, as messages may be lost.

**Important:** Quorum source policies do not prevent application duplicates caused by republishing between publish confirm and ACK; inbox/outbox remain required. Quorum replication and at-least-once DLX do not turn the workflow into exactly-once.

## 16. Accounts and Permission Model for Three Roles

The example code uses `lab_admin` to build topology and run all commands. **Never deploy this pattern to production**: publishers, consumers, and replayers must not be able to delete queues or modify DLX policies.

| Role | Vhost | `configure` | `write` | `read` |
| --- | --- | --- | --- | --- |
| `topology_deployer` | `retry_lab` | Owned exchanges/queues | Destination queues on bind + declared DLXs | Source exchanges on bind + queues with DLX |
| `orders_producer` | `retry_lab` | `^$` | `^orders[.]events$` | `^$` |
| `orders_worker` | `retry_lab` | `^$` | `^orders[.]retry$` | `^orders[.]work$` |
| `orders_replayer` | `retry_lab` | `^$` | `^orders[.]events$` | `^orders[.]dlq$` |
| `dlq_auditor` | `retry_lab` | `^$` | `^$` | Per audit tool; does not consume DLQ by default |

**Special route permission check:** The worker does not publish directly to the DLX on final reject; that is a broker dead-letter operation whose DLX permissions are checked for the topology deployer at queue declaration time. The replayer must **read DLQ + write main exchange**. If an operator has Management UI access without matching AMQP read/write permissions, the Java replay CLI **cannot** fetch/publish messages.

### 16.1. Illustrative Lab Permission Commands

```bash
# These users must already have been created by the lab administrator.
# Commands below MODIFY ACLs; never run during a production incident
# without approval and a permission baseline.

rabbitmqctl set_permissions -p retry_lab orders_producer \
  '^$' '^orders[.]events$' '^$'

rabbitmqctl set_permissions -p retry_lab orders_worker \
  '^$' '^orders[.]retry$' '^orders[.]work$'

rabbitmqctl set_permissions -p retry_lab orders_replayer \
  '^$' '^orders[.]events$' '^orders[.]dlq$'

rabbitmqctl list_permissions -p retry_lab
```

These regexes cover the **lab runtime paths** once topology already exists. To declare a queue with `x-dead-letter-exchange`, the deployer also needs **configure** and **read** on the queue plus **write** on the DLX exchange at declare time, alongside bind permissions (`write` on destination queue and `read` on source exchange). If a runtime framework auto-runs `queue.declare`, it will likely fail with `403 ACCESS_REFUSED`; separate infrastructure provisioning from runtime.

### 16.2. DLQ Protection Principles

DLQs may contain sensitive data from failed requests. Restrict:

- Who can view payloads/batch metadata, who can replay, and who can delete/purge.
- Retention, masking/encryption, audit logging, and capacity alerts.
- Running the replayer under a dedicated identity with rate limits and source/destination queue allowlists.
- Never log message bodies, full AMQP URIs with passwords, OAuth tokens, or raw exception stacktraces into public logs.
- If operations must "permanently dismiss" a message, record an approved audit decision rather than deleting data to make queue depth look clean.

## 17. Diagnosing When Retries or DLQ Fail to Work

| Symptom | Possible cause | Evidence | Fix direction |
| --- | --- | --- | --- |
| `setup` fails with 406 | Existing queue has different x-args | Broker `PRECONDITION_FAILED` | Use new vhost/migration; never delete queue |
| `send` returns | Missing source exchange/binding | Returned exchange/key | Check `orders.events → orders.work` |
| Worker retry returns | Missing stage binding or wrong key | `return NO_ROUTE` | Check `orders.retry → orders.retry.5s/30s` |
| Worker repeatedly gets `attempt=0` | Header not updated or `NACK requeue=true` | `x-retry-count` logs | Fix republish helper and ACK ordering |
| Message stuck in retry queue too long | TTL/queue head, broker load, conflicting policy | Effective queue arguments/oldest age | Inspect retry queue TTL and DLX |
| Retry TTL expired yet never returned to main | Wrong retry queue DLX/routing key | Exchange/bindings + `x-death` | Check `orders.events` and `orders.created` |
| Worker commits yet sees same ID again | Redelivery after lost ACK, producer retry | Inbox/event audit | Deduplicate; never purge |
| Attempts exhausted yet DLQ empty | Missing main DLX, wrong binding, unavailable target | Main queue args/DLX binding | Fix topology and reconcile losses |
| DLQ ready=0 despite incoming errors | Recovery worker consuming rapidly | DLQ consumers + ACK/ingress metrics | Check receipts; don't assume loss |
| Replay tool aborts immediately | Invalid ID/JSON or `replayCount` at cap | `REPLAY_BLOCKED_*` | Review data/approval; don't remove guards |
| Replayed message keeps failing | Root cause unfixed or genuinely permanent event | Exception + business logs | Quarantine/patch consumer |
| Publisher confirm timeout | Broker/network backpressure, target down | Channel/connection state, alarms | Do not ACK source; mark `UNKNOWN` |
| Permission 403 | Runtime auto-declaring or missing exact permission | Broker method/resource | Least privilege; separate topology |
| Spring listener skips DLX | `requeue=true`, error handler catching exception | Listener container logs | Verify actual ACK/NACK/recoverer |
| Queue full, publisher NACKed | `reject-publish` overflow or resource alarm | Queue policies, disk alarm | Backpressure/outbox retry; never ignore |
| Retry message lost on node crash | Classic queue/DLX at-most-once | Queue type, logs, PV status | HA/quorum + source journal per RPO |
| Out-of-order events after retry | Delay/replay reorders processing | Aggregate version/IDs | Sequencing/idempotent state machine |

### 17.1. The First Error Usually Matters More Than the Last

An unroutable `basicPublish` can cause the helper to throw, which in turn leads Java code to log `ShutdownSignalException`/`AlreadyClosedException` as the channel tears down. Always read the **first error naming the exchange and routing key**, not just the tail of a retry storm.

### 17.2. Never Relax Safety Flags Just to "Get Past" Errors

Never move `basicAck` before `publishConfirmed`, disable `mandatory`, disable publisher confirms, set `MAX_ATTEMPTS` to infinite, or raise `MAX_REPLAYS` just to watch the DLQ shrink. Those shortcuts destroy **audit evidence and safety invariants**.

### 17.3. Never Use the DLQ as an Unbounded Backlog

A DLQ holding 500,000 messages with no consumer, retention, or runbook is simply **deferred technical debt**. Define:

- Oldest message age, business deadlines, and appropriate TTL/retention.
- Disk footprint when source/target quorum queues replicate data.
- Error/DLQ ingress rate compared to triage/replay capacity.
- Messages lacking valid business context to replay (e.g., order already refunded).
- When DLQ payloads should be archived to durable object storage or a schema-governed, encrypted event journal instead of sitting forever in the broker.

## 18. Monitoring and Alerting for the Retry Pipeline

Metrics to monitor **together**:

| Layer | Example metrics | Purpose |
| --- | --- | --- |
| Producer | Publisher confirms ACK/NACK/UNKNOWN, returns | Routing failures vs. broker unavailability |
| Main queue | Ready/unacked, consume/ack/redeliver rates | Stuck workers or duplicate bursts |
| Retry queues | Ready, ingress/egress, oldest message age | Verify stages drain after TTL |
| DLX | Dead-letter routed/unroutable, broker logs | Verify final rejects reach DLQ |
| DLQ | Ready/unacked, ingress, consumer ACKs | New errors and unaddressed backlog |
| Replay | Approved count, confirmed count, blocked count | Enforce approved scope/limits |
| Business DB | Inbox duplicate rejects, business commits/failures | Real deduplication verification |
| Broker | Disk/memory alarms, partitions, quorum health | Backpressure and loss risk |

### 18.1. Avoid Unbounded Label Cardinality

With Prometheus/Micrometer, label by `cluster`, `vhost`, `flow`, `retry_stage`, and `result`. **Never label by `eventId` or payload hash**: creating a new time series per event explodes monitoring cost and complexity. Keep event IDs in **structured audit logs or databases** with explicit retention.

### 18.2. Example Alerts (Not Built-In Metric Names)

```text
APP_retry_scheduled_total{stage="5s"}
APP_retry_scheduled_total{stage="30s"}
APP_retry_exhausted_total
APP_retry_transfer_unknown_total
APP_dlq_replay_confirmed_total
APP_dlq_replay_blocked_total{reason="limit"}
APP_business_duplicate_suppressed_total
```

These are **suggested logical names for application instrumentation**, not metrics emitted automatically by RabbitMQ exporters. Base alert thresholds on traffic baselines and SLOs—such as DLQ spikes after deployments, oldest retry age exceeding deadlines, or rising `UNKNOWN` publisher confirms.

### 18.3. Measuring Throughput and Backlog Drain

Suppose a downstream outage leaves 18,000 events needing reprocessing while live arrivals continue at 400 events/s and consumers process 700 events/s:

```text
Net drain rate (ideal) = 700 - 400 = 300 events/s
Backlog drain time     = 18,000 / 300 = 60 seconds
```

This is an **ideal estimate**, excluding retry delays, DB rate limits, dead-letter fan-out, ACK latency, and unprocessable messages. Never scale concurrency blindly to clear backlog if the downstream DB is overloaded; use rate limiting, backpressure, and bounded autoscaling.

## 19. Operator Runbook: When to Replay and When to Stop

### Phase A — Pre-Replay Assessment

1. Record incident ID, vhost, DLQ name, message count, oldest age, and failure source.
2. Verify root cause is resolved (DB recovered, schema handler deployed, permissions/connections working).
3. Identify business event IDs, whether data repair is required vs. pure retry, and duplicate/side-effect risks.
4. Reconcile source outbox and consumer inbox; never replay events that already committed unless explicit compensation is intended.
5. Select an allowlist or bounded batch range in **production tooling**; use the lesson CLI strictly on isolated lab DLQs.
6. Define rate, batch size, owner, and stop criteria if errors recur.

### Phase B — Execution and Reconciliation

1. Run `inspect` (non-consuming).
2. Obtain approval for the replay batch.
3. Run `replay --execute N` with the small approved batch.
4. Verify each `REPLAYED_CONFIRMED id=...`; never ACK the DLQ on an unknown outcome.
5. Let the consumer run; monitor business commits/inbox and DLQ growth.
6. If messages return to the DLQ or permanent failures appear, **halt subsequent batches**.
7. Produce a report: requested IDs, attempted IDs, confirmed/returned/unknown, business committed, duplicates, still-in-DLQ.

### Phase C — Safe Stop

**Stop conditions:**

- Unclear event ID/schema or missing audit data for reconciliation.
- Downstream still failing or under-provisioned; replay will overload it.
- Non-idempotent payment/email/inventory side effects involved.
- Rising confirm timeouts/UNKNOWN or routing returns.
- DLQ message exceeds `MAX_REPLAYS`—never bypass policy.
- Broker resource alarms, lost quorum, or unavailable source/target queues.
- Two tools/operators detected replaying the same batch without distributed coordination.
- Unapproved batch or unclear event scope.

**Never purge the DLQ after replay by guesswork.** Originals are ACKed only once destination publishes confirm; business recovery requires independent reconciliation plus retention/audit for forensic needs.

## 20. Automating Tests Instead of Eyeballing Logs

Once you understand the flow with a manual worker, convert each invariant into an **integration test** running against a real broker in isolated CI.

### 20.1. Test Matrix for Testcontainers or Docker Compose CI

| Test | Setup | Automatable assertion |
| --- | --- | --- |
| `success_once` | Event `failUntilAttempt=0` | Inbox count for ID = 1; DLQ count unchanged |
| `first_retry` | Event `failUntilAttempt=1` | Retry header shifts 0→1; skips 30s stage |
| `second_retry` | Event `failUntilAttempt=2` | Attempts 0,1,2; zero attempt=3 |
| `exhaustion_to_dlq` | Event `failUntilAttempt=3` | DLQ holds ID, `x-death.reason=rejected` |
| `permanent_to_dlq` | `permanent=true` | Skips retry stages; goes straight to DLQ |
| `missing_retry_binding` | Isolated lab missing binding | Publisher return; original not ACKed |
| `transient_publish_unknown` | Cut connection around confirm | Original recoverable/redelivered; duplicate deduped |
| `replay_bounded` | DLQ holds poison event | Replays once; subsequent replay blocked |
| `replay_success_after_fix` | Previously failed event, healthy dep | Same ID preserved; single business effect |
| `no_dlq_loss_claim_without_evidence` | DLX target unreachable | Test flags RPO/risk; does not claim loss-free under classic at-most-once |

### 20.2. What Must Testcontainers Isolate?

Testcontainers `RabbitMQContainer` launches a real RabbitMQ broker with randomized ports and post-suite cleanup; it does not prove backups or cross-node quorum. For this lab:

1. Start a dedicated RabbitMQ container, test vhost, and test user per suite.
2. Inject `getHost()`, mapped AMQP port, and credentials into the factory (never hardcode `127.0.0.1:5672` in test harnesses).
3. Declare topology with **test-run prefixes** or fresh instances.
4. Use **unique event IDs** and an embedded/fake or verifiable audit inbox DB.
5. Use **eventual assertions with explicit timeouts**, not a blind `Thread.sleep(5000)` followed by one check.
6. Avoid running parallel tests against the same queue unless explicitly testing concurrency.
7. After tests, reconcile ready/unacked messages across all routes instead of asserting a single console log line.

A JVM-only unit suite without a real RabbitMQ broker misses **wrong routing keys, non-matching policies, unrouted TTL expirations, permission errors, and channel closures**. Conversely, broker integration tests do not replace **business database transaction** tests.

### 20.3. Property-Based Reasoning: Retries Must Strictly Progress Toward Termination

With `MAX_ATTEMPTS=3` and state:

```text
state = (eventId, retryCount, replayCount)

if permanent:
   dead-letter immediately
else if business succeeded:
   commit and ack
else if retryCount < 2:
   retryCount = retryCount + 1
   delay = [5s,30s][retryCount - 1]
else:
   dead-letter
```

For every **failed business attempt**, `retryCount` either increments by 1 or transitions terminally to DLQ; no branch leaves `retryCount` unchanged while republishing back to main infinitely. You can unit-test this property directly on a pure decision function:

```text
decide(0, transient) = Retry(stage5s, nextCount=1)
decide(1, transient) = Retry(stage30s, nextCount=2)
decide(2, transient) = DeadLetter
decide(any, permanent) = DeadLetter
decide(any, success)   = Ack
```

**However, do not deduce that total physical deliveries are always ≤ 3:** worker crashes or lost ACKs can cause redeliveries at the same `retryCount`. Build **idempotency** to protect business state and monitor metrics for retry amplification.

## 21. Completion Criteria and Grading Rubric

Learners can self-assess against the 100-point rubric below; if a real inbox database was not implemented, mark it clearly as **simulated** rather than claiming production safety.

| Category | Max points | Evidence |
| --- | ---: | --- |
| Exchange/queue/binding/DLX/TTL topology accurate | 15 | CLI screenshots/output of test vhost |
| Publisher mandatory + confirm + persistent | 10 | Event IDs and confirm audit |
| 5s then 30s retry stages without tight loops | 15 | Attempt logs and queue transitions |
| Retry budget capped at three attempts | 10 | T1–T5, zero `attempt=3` in normal flow |
| ACK only after successful retry publish | 10 | Code review + missing-binding test |
| Final broker DLX and `x-death` | 10 | Matching ID, reason rejected |
| Replay dry-run/execute/limit/`replayCount` | 10 | T6/T7 with same event IDs |
| Crash/unknown outcome and business idempotency | 10 | Fault test + inbox proof or clear limitation analysis |
| Monitoring, security, and runbook | 5 | Checklists/alerts/roles |
| Accurate reporting without assuming unexecuted runs | 5 | Expected/actual/evidence, blockers |
| **Total** | **100** | |

**Mandatory gate regardless of score:** No production credentials, no deleting unprocessed messages, no ACKs before publisher confirms, no unbounded replays, and no claiming exactly-once from broker confirms alone. Any data/safety violation requires redoing that section before moving toward real environments.

### 21.1. Lab Worksheet Template

```text
Exercise: RabbitMQ bounded retry + DLQ + replay
Run ID: retry-YYYYMMDD-NN
RabbitMQ image/version: ...
Java version / Maven build: ...
Vhost: retry_lab

Topology:
  main exchange/queue: ...
  retry exchanges/queues/TTLs: ...
  DLX/DLQ: ...

Case E-ok-001:
  physical attempts observed: ...
  business committed: ...
  DLQ state: ...

Case E-5s-001:
  retry stages visited: ...
  time from first failure to success: ...

Case E-35s-001:
  retry stages visited: ...
  time from first failure to success: ...

Case E-exhaust-001:
  attempts: ...
  DLQ x-death reason: ...
  replay confirmation: ...
  business receipt after fix: ...

Case E-poison-001:
  final DLQ receipt: ...
  replayCount after one replay: ...
  second replay blocked: ...

Fault injection:
  missing binding -> original ACK? ...
  crash after confirm -> duplicate deliveries? ...
  inbox unique eventId -> duplicate effects? ...

Safety checks:
  no destructive queue operations: ...
  access limited to lab: ...
  no secrets in logs: ...

Result: PASS | FAIL | INCONCLUSIVE
Evidence: ...
Open issues: ...
```

The template leaves `...` placeholders so you **fill in observed results after running it yourself**. Never copy the lesson's expected outputs as "actual" without real broker logs and metrics.

## 22. Pitfalls to Avoid

### 22.1. "Having `x-retry-count` Automatically Limits Retries"

The header is just metadata. **Code must read, increment, and stop when the budget is exceeded.** Resetting `x-retry-count=0` on every delivery causes infinite cycling.

### 22.2. "NACK `requeue=true` Is Delayed Retry"

`requeue=true` puts the message straight back onto the source queue, typically redelivering immediately. The 5s/30s delays here come from **retry queues configured with `x-message-ttl`**.

### 22.3. "Retry Publish Succeeded, So Delete the Source Immediately"

Only after **publisher confirm + no `basic.return`** may you ACK the source. Publishes can fail or go `UNKNOWN`; ACKing early loses messages.

### 22.4. "Publisher Confirms Prevent Duplicate Processing"

Confirms do not form atomic transactions across two queues, between broker and DB, or between broker and external APIs. Stable IDs and inbox/idempotency remain mandatory.

### 22.5. "NACKing into the DLQ Guarantees Durable Storage"

Default classic/at-most-once DLX can drop messages if the DLX or target is unavailable. Quorum `at-least-once` requires explicit configuration and capacity headroom.

### 22.6. "DLQ `ready=0` Proves Zero Errors"

Messages may sit in retry queues, remain unacked in main, have been dropped by DLX, or have been ACKed by a DLQ worker. Trace the entire path and IDs.

### 22.7. "Replay Means Re-Sending Everything in the DLQ"

Replaying without checking scope, age, schema, or duplicate business effects can worsen the original outage. Require approvals, caps, auditing, and emergency stop controls.

### 22.8. "Events in a Retry Queue Deliver at Exact Wall-Clock Times"

TTL does not guarantee precise scheduling or business ordering. Never tie legal payment deadlines strictly to TTL expiration timing.

### 22.9. "A Policy Can Override Hardcoded `x-DLX` Queue Arguments"

Client `x-arguments` generally take precedence over matching keys in user policies. Differing queue arguments on active redeclaration cause `406 PRECONDITION_FAILED`.

### 22.10. "Spring `RetryInterceptor` and TTL Retries Can Be Combined Freely"

Combining two retry layers multiplies attempt counts, blocks listener threads, and complicates outcome tracking. Enforce **one clear retry policy** with a total bounded attempt cap, error classification, and final DLQ ownership.

## 23. Self-Check Questions

1. What attempts are included in this lesson's "three attempts" retry budget?
2. Why is `basicNack(requeue=true)` not a delayed retry?
3. Why use two fixed-TTL queues instead of one retry queue with variable per-message TTL?
4. How does exchange `orders.retry` differ in role from `orders.dlx`?
5. Why does the main source queue configure a DLX?
6. To which exchange and routing key do retry queues dead-letter after TTL expires?
7. Why must `retryCount` increment **before** republishing to the next stage?
8. Can `x-death.count` replace `x-retry-count`? Why or why not?
9. After `attempt=2` fails, where does the message go?
10. Why must publisher confirms be paired with `mandatory=true` and basic returns?
11. Can the broker send confirm ACK and `basic.return` for the same publish?
12. If a retry publish returns `UNKNOWN`, may you ACK the source message?
13. When crashing between confirm and source ACK, where can two physical copies of the same ID exist?
14. On what key must the idempotent inbox place a unique constraint?
15. Why must inbox and business side effects commit in the same DB transaction?
16. If business committed yet the consumer has not ACKed, what can happen?
17. Why is a `BUSINESS_COMMIT_SIMULATED` console log insufficient proof of exactly-once?
18. For permanent errors, why avoid burning both retry delays?
19. Why isn't a DLQ guaranteed safe just because the main queue is durable?
20. Which `overflow` setting does quorum `at-least-once` dead-lettering require?
21. If only the main queue is quorum while retry queues remain classic, is the entire pipeline safe against node loss?
22. Under which mode can default DLX routing failure drop messages?
23. Why must a replay preserve the stable `eventId`?
24. How does `x-replay-count` differ from `x-retry-count`?
25. How must a message reaching `MAX_REPLAYS` be handled?
26. Why doesn't `inspect` call `basicGet` as a "read-only peek"?
27. What features does the lesson's replay CLI lack before production use?
28. Why check the business inbox/receipt even after replay confirms?
29. When a retry queue already has `x-arguments`, which keys might a new policy fail to override?
30. Which AMQP error code is returned on a queue declaration mismatch?
31. Why shouldn't runtime workers hold `configure` permission on all queues?
32. Which permissions does a replayer need to read the DLQ and publish to the main exchange?
33. What happens if a producer generates a fresh `eventId` on every retry of a logical event?
34. Why must the **source outbox** also be protected when designing for RPO?
35. Does a 5s/30s pipeline guarantee strict event ordering per `orderId`?
36. When both DLQ and main are empty, what places must you check before assuming an event doesn't exist?
37. What must the negative "missing retry binding" test prove regarding source ACKs?
38. Why is injecting a fault after confirm but before ACK valuable?
39. Which metrics should trigger alerts before retry queues or DLQs exceed disk budgets?
40. Can you mark a lab PASS simply by reading expected outputs in Markdown? Why?

## References

- [RabbitMQ — Work Queues / Java Tutorial Two](https://www.rabbitmq.com/tutorials/tutorial-two-java): durable queues, persistent messages, manual acknowledgement.
- [RabbitMQ — Routing / Java Tutorial Four](https://www.rabbitmq.com/tutorials/tutorial-four-java): direct exchanges, routing keys, bindings.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): broker dead-letter triggers, `x-death`, policies/`x-args`, and routing.
- [RabbitMQ — TTL and Expiration](https://www.rabbitmq.com/docs/ttl): queue message TTL, per-message expiration, and delayed dead-lettering.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): confirms, ACK/NACK, and failure scenarios.
- [RabbitMQ — Queue Length Limits](https://www.rabbitmq.com/docs/maxlength): overflow, `reject-publish`, DLX, and backpressure.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): at-least-once dead-lettering, delivery-limit, member majority, and data safety.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): policy priority, x-argument precedence, operator policies.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): data safety, duplicates, channel/network failures, recovery.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): unacked deliveries, throughput, and load control.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): configure/write/read permissions and DLX declaration ACLs.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue/consumer/node health and alarms.
- [RabbitMQ Java Client — API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): `queueDeclare`, `basicGet`, `basicAck`, `basicNack`, confirms.
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): listener lifecycle and manual acknowledgements.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): correlated confirms, mandatory returns, connection behavior.
- [Spring AMQP — Error Handling and Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): retry/recoverers, reject/requeue semantics.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): provisioning RabbitMQ brokers for Java integration tests.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): inbox uniqueness and idempotent business processing.

**Conclusion:** A solid retry chain is not just a `retry queue` and a `DLQ`; it requires a **finite retry budget, controlled delays, ACKs only after forward-transfer confirmation, stable event IDs, database-level deduplication, approved manual replays, and observability across every hop**. Here, three attempts and one operator replay establish clear bounds; moving to production requires adding HA/quorum, protecting every dead-letter hop, security, auditing, batching, and business-aligned RPO/RTO. **Never treat publisher confirm or DLQ alone as proof of exactly-once execution.**
