# Simulating Broker/Consumer Interruptions and Verifying Recovery

A **Spring AMQP** system cannot be considered reliable merely because `RabbitTemplate.convertAndSend(...)` throws no exception or a `@RabbitListener` runs cleanly under healthy network conditions. In production, RabbitMQ can restart, connections/channels can drop mid-publish, a consumer can be killed after database commit yet **before ACK**, or a message can be redelivered after an application reconnects. Safe recovery means the system **never loses processing intent**, never applies duplicate business side effects, and keeps pending events observable.

This comprehensive lab belongs to the **SPRING_AMQP** module: integrating RabbitMQ with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; routing messages, confirming deliveries, handling retries, dead-lettering, transactions, and system observability to build reliable asynchronous processing.

We will build **an isolated test environment** consisting of RabbitMQ, PostgreSQL, and a Spring Boot application. Rather than relying solely on unit mocks returning `IOException`, the lab uses **stopping/restarting the broker**, **pausing/resuming the listener**, and **abruptly halting the JVM after DB commit yet before ACK**. Every scenario specifies a hypothesis, fault-injection steps, metrics to inspect, and clear PASS/FAIL criteria.

> **Safety Scope:** all `docker compose stop/kill/down` commands and fault injections in this lesson **run strictly against lab containers**, never against production RabbitMQ, databases, or services. Sample credentials are for localhost use only; never expose RabbitMQ Management to the Internet.

## 1. What Must Be Proven After This Lesson?

| Code | Invariant to Verify | Mechanism |
|---|---|---|
| **I1** | Once the API records an event in the DB, **send intent survives** even when RabbitMQ is down | Transactional outbox |
| **I2** | Mark the outbox row sent only after an appropriate publisher confirm and checking returned messages | Correlated confirms + mandatory returns |
| **I3** | Messages already in a queue yet unacked still get processed after consumer restart | Durable queue, persistent message, manual ACK, redelivery |
| **I4** | A consumer that committed DB yet crashed before ACK can re-process the same event **without applying the business effect twice** | Inbox / unique constraint inside the same DB transaction |
| **I5** | Permanent-failure messages never loop infinitely on `requeue` | Reject/NACK without requeue, dead-letter/parking |
| **I6** | When the broker recovers, listeners and publishers resume without deleting queues or restarting the whole app in normal outage cases | Spring AMQP connection/listener recovery |
| **I7** | Ability to distinguish "pending send", "broker confirmed", "business processed", and "in DLQ" | Outbox, inbox/business table, broker metrics |

**Never claim exactly-once delivery.** Standard RabbitMQ with ACKs/confirms supports **at-least-once** design. Events can still be published or delivered multiple times across certain failure windows; the lab's goal is an **exactly-once business effect in the sample database** via unique keys and transactions.

### 1.1. Lab Architecture

~~~mermaid
flowchart LR
    HTTP["POST /lab/events/{eventId}"] --> DB["PostgreSQL"]
    DB --> OUT["lab_outbox (PENDING)"]
    OUT --> RELAY["@Scheduled OutboxRelay"]
    RELAY --> RT["RabbitTemplate + confirms"]
    RT --> X["lab.orders.x"]
    X -->|"orders.created"| Q["lab.orders.q<br/>durable"]
    Q --> L["@RabbitListener<br/>manual ACK"]
    L --> TX["BusinessService @Transactional"]
    TX --> INBOX["lab_processed"]
    TX --> EFFECT["lab_business_effect"]
    L -->|"ACK after commit"| Q
    L -->|"reject/requeue=false"| DLX["lab.parking.x"]
    DLX --> PARK["lab.parking.q"]
~~~

The lab uses **one** Spring Boot instance for straightforward control; API, relay, and consumer live in the same process on separate threads. This is convenient for demonstrating **both relay and consumer being interrupted mid-flight**. In production, running multiple instances requires outbox claim/lease coordination to avoid duplicate work.

## 2. Understanding Failure Windows Before Running Commands

### 2.1. Publisher Confirm Is Not Consumer ACK

~~~mermaid
sequenceDiagram
    participant API as HTTP/API
    participant DB as PostgreSQL
    participant R as Outbox relay
    participant B as RabbitMQ
    participant C as Consumer
    API->>DB: COMMIT event to outbox
    R->>B: Publish persistent message
    B-->>R: Confirm ACK
    R->>DB: Update outbox.sent_at
    B->>C: Delivery
    C->>DB: COMMIT business effect + inbox
    C-->>B: Consumer basicAck
~~~

**Two distinct confirmations:**

- **Publisher confirm**: broker confirms the publish per its configured guarantees; does not prove the consumer ran.
- **Consumer ACK**: consumer confirms the delivery was processed; not an atomic transaction between RabbitMQ and PostgreSQL.

### 2.2. Why Are Both Outbox and Inbox Required?

Suppose a service commits an order while RabbitMQ is unavailable. If the API just calls `convertAndSend` and throws, you face a dilemma about what HTTP response to return and where the send intent went. The outbox solves this by **persisting send intent in the database in the same transaction as the source data**.

On the receiving side, if the DB commits yet the JVM dies before `basicAck`, the broker considers the delivery unsettled and **may redeliver** once the connection closes. The inbox uses `eventId` as a unique key so redeliveries never apply the business effect a second time.

~~~text
Relay crashes after broker confirm yet before outbox SENT
    -> event stays PENDING, may be republished.

Consumer crashes after DB COMMIT yet before RabbitMQ ACK
    -> broker may redeliver the same event.

Inbox(eventId UNIQUE) and business effect inside one transaction
    -> repeated processing remains safe at the database layer.
~~~

**Important:** this sample protects a transaction inside the **same PostgreSQL instance**. If the consumer also sends emails, hits payment gateways, or calls external HTTP APIs, pass a third-party idempotency key or use a separate outbox/workflow; a DB unique key cannot roll back external side effects.

## 3. Environment Requirements and Lab Limits

You need:

- JDK **17 or newer** and a Maven version compatible with the chosen Spring Boot release.
- Docker Engine + Docker Compose v2 with permission to run containers.
- Spring Boot 3.x with `spring-boot-starter-amqp`, `spring-boot-starter-web`, and `spring-boot-starter-jdbc`; this lesson uses standard Spring AMQP 0-9-1 APIs from the 3.x line.
- Ability to send HTTP requests (e.g., `curl.exe` on PowerShell or `curl` on Linux/macOS).
- Sufficient disk space for two Docker volumes (RabbitMQ and PostgreSQL).

The sample POM below uses **Spring Boot 3.5.0** to illustrate a consistent API set. For real projects, pick an **actively supported patch release** compatible with your environment rather than pinning an old version solely because it appeared in an example.

### 3.1. Illustrative Project Structure

~~~text
rabbit-recovery-lab/
  pom.xml
  compose.yaml
  src/main/java/com/example/recovery/
    RecoveryLabApplication.java
    RabbitTopology.java
    EventIntakeService.java
    OutboxRelay.java
    BusinessService.java
    LabFaultSwitch.java
    OrdersListener.java
    LabController.java
  src/main/resources/
    application.yml
    schema.sql
~~~

**Reproducibility note:** the code blocks below correspond to their respective files, all in package `com.example.recovery`. Fault-injection tests intentionally halt the JVM and cause Maven to report a non-zero exit—that is the **expected outcome** of the scenario, not a build failure.

## 4. Starting RabbitMQ and PostgreSQL with Docker Compose

`compose.yaml`:

~~~yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-lab
    environment:
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: lab-only-password
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitmq-lab-data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 12

  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: recoverylab
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: lab-only-password
    ports:
      - "127.0.0.1:5432:5432"
    volumes:
      - postgres-lab-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U lab -d recoverylab"]
      interval: 5s
      timeout: 3s
      retries: 20

volumes:
  rabbitmq-lab-data:
  postgres-lab-data:
~~~

Start up:

~~~bash
docker compose up -d
docker compose ps
~~~

Once healthchecks settle, the RabbitMQ Management UI is at `http://127.0.0.1:15672` (`lab` / `lab-only-password`). Ports bind strictly to **loopback**, not exposed externally. If ports 5432/5672/15672 are already occupied on your machine, change host-side ports and update Spring config accordingly.

**Persistence note:** `docker compose stop` and `docker compose start` preserve volumes and data. `docker compose down` preserves named volumes by default, whereas **`docker compose down -v` deletes all lab data**. Do not run `down -v` while still comparing results across runs.

### 4.1. Verifying the Broker Before Fault Injection

~~~bash
docker compose exec rabbitmq rabbitmq-diagnostics -s listeners
docker compose exec rabbitmq rabbitmqctl status
docker compose exec postgres pg_isready -U lab -d recoverylab
~~~

Expected: RabbitMQ accepts AMQP connections on the configured port, Management UI responds, and PostgreSQL is ready. If the broker is not healthy yet, do **not** blame Spring AMQP recovery just because an early test fired before readiness.

## 5. Declaring the Spring Boot Application

### 5.1. `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>rabbit-recovery-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.0</version>
        <relativePath/>
    </parent>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-amqp</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-jdbc</artifactId>
        </dependency>
        <dependency>
            <groupId>org.postgresql</groupId>
            <artifactId>postgresql</artifactId>
            <scope>runtime</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.amqp</groupId>
            <artifactId>spring-rabbit-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The `spring-rabbit-test` test dependency is optional for extending the lab into automated integration tests. The main lab uses Spring Boot and Docker Compose; **no RabbitMQ Stream Protocol or AMQP 1.0 client is needed**.

### 5.2. `application.yml`

~~~yaml
server:
  address: 127.0.0.1
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
  datasource:
    url: jdbc:postgresql://127.0.0.1:5432/recoverylab
    username: lab
    password: lab-only-password
  sql:
    init:
      mode: always
  rabbitmq:
    host: 127.0.0.1
    port: 5672
    username: lab
    password: lab-only-password
    virtual-host: /
    connection-timeout: 3s
    requested-heartbeat: 20s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        acknowledge-mode: manual
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
        default-requeue-rejected: false

lab:
  outbox:
    poll-ms: 1000
~~~

**Why deliberately set `concurrency=1` and `prefetch=1`?** It is much easier to observe "which message is awaiting ACK" without dozens of deliveries in flight. After passing, raise concurrency to prove idempotency under parallel load. With `acknowledge-mode: manual`, **the listener must call ACK/NACK explicitly**; `default-requeue-rejected` does not replace manual settlement in your code.

Key properties here:

- `publisher-confirm-type: correlated`: links publish outcomes to `CorrelationData`.
- `publisher-returns: true` and `mandatory: true`: catches cases where the exchange accepts a publish that **cannot route to any queue**.
- `connection-timeout` bounds TCP connection establishment, **different** from publisher confirm wait timeout.
- `requested-heartbeat` helps detect dead connections; it is not a guarantee of recovery in exactly 20 seconds.
- `server.shutdown: graceful` applies on normal process stops. The `Runtime.halt` fault injection later **intentionally bypasses graceful shutdown**.

Demo credentials here are strictly for localhost. Real deployments must load passwords from a secret manager/env, enable TLS, enforce per-vhost permissions, and keep RabbitMQ Management UI private.

### 5.3. `schema.sql`

~~~sql
-- Publish intent: one row per eventId.
CREATE TABLE IF NOT EXISTS lab_outbox (
    event_id VARCHAR(64) PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Inbox: marks processed event in the same transaction as business effect.
CREATE TABLE IF NOT EXISTS lab_processed (
    event_id VARCHAR(64) PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Illustrative business effect: one row per event.
CREATE TABLE IF NOT EXISTS lab_business_effect (
    event_id VARCHAR(64) PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS lab_outbox_ready_idx
    ON lab_outbox (next_attempt_at, created_at)
    WHERE sent_at IS NULL;
~~~

`CREATE TABLE IF NOT EXISTS` ensures restarting the app does not wipe tables and start over. This schema targets **PostgreSQL**; `ON CONFLICT DO NOTHING`/`TIMESTAMPTZ` syntax is not portable verbatim to all databases.

In real domains writing `orders` or `invoices`, business updates and inbox inserts must share **the same DB transaction**. In the lab, `lab_business_effect` represents that mutation.

## 6. Spring AMQP Topology: Exchange, Queue, Binding, and Parking

`RabbitTopology.java`:

~~~java
package com.example.recovery;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitTopology {
    public static final String EVENTS_EXCHANGE = "lab.orders.x";
    public static final String ORDERS_QUEUE = "lab.orders.q";
    public static final String ROUTING_KEY = "orders.created";
    public static final String PARKING_EXCHANGE = "lab.parking.x";
    public static final String PARKING_QUEUE = "lab.parking.q";
    public static final String PARKING_KEY = "orders.failed";

    @Bean
    DirectExchange labOrdersExchange() {
        return new DirectExchange(EVENTS_EXCHANGE, true, false);
    }

    @Bean
    DirectExchange labParkingExchange() {
        return new DirectExchange(PARKING_EXCHANGE, true, false);
    }

    @Bean
    Queue labOrdersQueue() {
        return QueueBuilder.durable(ORDERS_QUEUE)
                .deadLetterExchange(PARKING_EXCHANGE)
                .deadLetterRoutingKey(PARKING_KEY)
                .build();
    }

    @Bean
    Queue labParkingQueue() {
        return QueueBuilder.durable(PARKING_QUEUE).build();
    }

    @Bean
    Binding labOrdersBinding(
            @Qualifier("labOrdersQueue") Queue queue,
            @Qualifier("labOrdersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(ROUTING_KEY);
    }

    @Bean
    Binding labParkingBinding(
            @Qualifier("labParkingQueue") Queue queue,
            @Qualifier("labParkingExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(PARKING_KEY);
    }
}
~~~

Once RabbitMQ is ready, Spring Boot's `RabbitAdmin` declares these `Queue`, `Exchange`, and `Binding` beans. Across broker restarts, **durable topology persists** if the broker and storage are intact; also observe Spring AMQP listeners automatically reconnecting and re-subscribing.

**Note:** `durable` queue and `persistent` message are distinct properties. The lab uses both along with publisher confirms. Production should evaluate queue type (classic/quorum), replication, disk durability, failover, and retention policies against SLOs.

## 7. Building the Spring Boot App and Intent-Intake API

`RecoveryLabApplication.java`:

~~~java
package com.example.recovery;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableScheduling
public class RecoveryLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(RecoveryLabApplication.class, args);
    }
}
~~~

`EventIntakeService.java`:

~~~java
package com.example.recovery;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EventIntakeService {
    private final JdbcTemplate jdbc;

    public EventIntakeService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void enqueue(String eventId) {
        jdbc.update("""
                INSERT INTO lab_outbox(event_id)
                VALUES (?)
                ON CONFLICT (event_id) DO NOTHING
                """, eventId);
    }
}
~~~

The `enqueue` API **only writes the intent to the DB**; it does not wait on the broker. Thus while RabbitMQ is stopped, new requests are still accepted as long as PostgreSQL and the app are up. "API accepted the request" here means **the DB transaction committed**, not that the message reached the broker or was processed by the consumer.

In real domains, mutating the order and `INSERT INTO lab_outbox` must share **the same transaction**; separate transactions open a window where "DB mutated without an event".

## 8. Outbox Relay: Clear `PENDING` Only After Publisher Confirm

`OutboxRelay.java`:

~~~java
package com.example.recovery;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class OutboxRelay {
    private static final Logger log =
            LoggerFactory.getLogger(OutboxRelay.class);

    private final JdbcTemplate jdbc;
    private final RabbitTemplate template;

    public OutboxRelay(JdbcTemplate jdbc, RabbitTemplate template) {
        this.jdbc = jdbc;
        this.template = template;
    }

    @Scheduled(fixedDelayString = "${lab.outbox.poll-ms:1000}")
    public void relayPending() {
        // Lab runs a single relay process.
        // Multi-instance production needs claim/lease + SKIP LOCKED.
        List<String> ids = jdbc.queryForList("""
                SELECT event_id FROM lab_outbox
                WHERE sent_at IS NULL
                  AND next_attempt_at <= now()
                ORDER BY created_at
                LIMIT 10
                """, String.class);

        for (String id : ids) {
            try {
                publishAndAwaitConfirm(id);
                jdbc.update("""
                        UPDATE lab_outbox
                        SET sent_at = now()
                        WHERE event_id = ? AND sent_at IS NULL
                        """, id);
                log.info("OUTBOX_SENT eventId={}", id);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                return;
            } catch (Exception ex) {
                log.warn("OUTBOX_RETRY eventId={} cause={}",
                        id, ex.toString());
                jdbc.update("""
                        UPDATE lab_outbox
                        SET attempts = attempts + 1,
                            next_attempt_at = now() + INTERVAL '5 seconds'
                        WHERE event_id = ? AND sent_at IS NULL
                        """, id);
            }
        }
    }

    private void publishAndAwaitConfirm(String id) throws Exception {
        MessageProperties props = new MessageProperties();
        props.setMessageId(id);
        props.setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN);
        props.setContentEncoding(StandardCharsets.UTF_8.name());
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
                id.getBytes(StandardCharsets.UTF_8), props);
        CorrelationData attempt =
                new CorrelationData(UUID.randomUUID().toString());

        template.send(
                RabbitTopology.EVENTS_EXCHANGE,
                RabbitTopology.ROUTING_KEY,
                message,
                attempt);

        CorrelationData.Confirm confirm =
                attempt.getFuture().get(5, TimeUnit.SECONDS);

        if (!confirm.isAck() || attempt.getReturned() != null) {
            throw new IllegalStateException(
                    "publish NACK or unroutable eventId=" + id);
        }
    }
}
~~~

What matters is the **exact sequence**:

1. Write to outbox first.
2. `RabbitTemplate.send` with a stable message ID.
3. Await `CorrelationData` confirm while also checking `getReturned()` (with `mandatory` and returns active).
4. **Only afterward**, update `sent_at`.

If the connection drops before the confirm arrives, the relay **cannot tell whether the broker received the message**. Here, it leaves the row pending and retries after 5 seconds. That can cause **duplicate publishes**, which is why the consumer must be idempotent.

**Demo vs. production boundaries:**

- The lab runs **one instance** and one scheduler. Multi-pod/multi-thread production needs claim/lease coordination (e.g., `FOR UPDATE SKIP LOCKED`, lease expiration, or job coordinators) to minimize duplicate sends.
- `INTERVAL '5 seconds'` is a fixed delay for easy observation; production uses exponential backoff, jitter, retry limits, and stuck-event alerts.
- If the DB fails **after confirm yet before updating `sent_at`**, the next poll republishes. That is an expected outbox failure window; never mark `SENT` before confirm just to "hide" duplicates at the cost of losing events.
- Publisher confirms apply only when `ConnectionFactory` and template are configured for them. Switching brokers/APIs requires redefining what "accepted" means.

## 9. Consumer Inbox: Business Transaction and Manual ACK

`BusinessService.java`:

~~~java
package com.example.recovery;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BusinessService {
    private final JdbcTemplate jdbc;

    public BusinessService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean applyOnce(String eventId) {
        int inserted = jdbc.update("""
                INSERT INTO lab_processed(event_id)
                VALUES (?)
                ON CONFLICT (event_id) DO NOTHING
                """, eventId);

        if (inserted == 0) {
            // Event was already processed and committed earlier.
            return false;
        }

        jdbc.update("""
                INSERT INTO lab_business_effect(event_id)
                VALUES (?)
                """, eventId);
        return true;
        // Transaction commits when method returns through the Spring proxy.
    }
}
~~~

Both `INSERT INTO lab_processed` and `INSERT INTO lab_business_effect` run inside **one PostgreSQL transaction** via `@Transactional`. If the business insert fails, the inbox row rolls back too. If the event already exists in the inbox, the method returns `false` and **skips repeating the business effect**.

**Never move `@Transactional` into an internal `this.applyOnce(...)` call** expecting the Spring proxy to run. Here the listener invokes a separate `BusinessService` bean, ensuring Spring's transaction proxy intercepts the call.

### 9.1. Fault Switch: Injecting Two Deliberate Failures

`LabFaultSwitch.java`:

~~~java
package com.example.recovery;

import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.stereotype.Component;

@Component
public class LabFaultSwitch {
    private final AtomicBoolean crashAfterCommit = new AtomicBoolean(false);
    private final AtomicBoolean rejectBeforeCommit = new AtomicBoolean(false);

    public void armCrashAfterCommit() {
        crashAfterCommit.set(true);
    }

    public void armRejectBeforeCommit() {
        rejectBeforeCommit.set(true);
    }

    public boolean takeCrashAfterCommit() {
        return crashAfterCommit.getAndSet(false);
    }

    public boolean takeRejectBeforeCommit() {
        return rejectBeforeCommit.getAndSet(false);
    }
}
~~~

Both flags live **in JVM RAM**. `take...()` triggers once and resets; after a restart, flags reinitialize to `false`. That keeps redelivered messages after a crash from repeating the fault infinitely.

### 9.2. Manual ACK After DB Commit

`OrdersListener.java`:

~~~java
package com.example.recovery;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import com.rabbitmq.client.Channel;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersListener {
    private static final Logger log =
            LoggerFactory.getLogger(OrdersListener.class);

    private final BusinessService businessService;
    private final LabFaultSwitch faults;

    public OrdersListener(
            BusinessService businessService, LabFaultSwitch faults) {
        this.businessService = businessService;
        this.faults = faults;
    }

    @RabbitListener(
            id = "labOrdersListener",
            queues = RabbitTopology.ORDERS_QUEUE,
            ackMode = "MANUAL",
            concurrency = "1")
    public void consume(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String id = new String(
                message.getBody(), StandardCharsets.UTF_8);

        try {
            if (!id.matches("[A-Za-z0-9_-]{1,64}")) {
                throw new IllegalArgumentException("invalid eventId");
            }

            if (faults.takeRejectBeforeCommit()) {
                throw new IllegalArgumentException(
                        "LAB injected permanent business error");
            }

            boolean applied = businessService.applyOnce(id);
            log.info("DB_COMMITTED eventId={} applied={}", id, applied);

            if (faults.takeCrashAfterCommit()) {
                log.error("LAB_CRASH_AFTER_COMMIT eventId={}", id);
                System.out.flush();
                System.err.flush();
                Runtime.getRuntime().halt(137); // LAB ONLY!
            }
        } catch (RuntimeException error) {
            log.warn("REJECT eventId={} error={}", id, error.toString());
            channel.basicReject(tag, false); // Do not requeue; goes to DLX.
            return;
        }

        channel.basicAck(tag, false);
        log.info("ACKED eventId={}", id);
    }
}
~~~

**Safe execution flow:**

1. Read `deliveryTag` on the **delivery's exact channel**.
2. Parse/validate the event.
3. Call `BusinessService.applyOnce` on the separate bean; DB commits **before the method returns**.
4. If the fault switch is armed, halt the JVM **before `basicAck`**.
5. Otherwise, `channel.basicAck(tag, false)` settles the delivery.
6. Validation/business failures call `basicReject(tag, false)` to move to DLX/parking without a requeue loop.

**Why not catch every Exception and ACK anyway?** If the DB rolls back and the listener ACKs, the business action is lost. Conversely, calling NACK `requeue=true` without backoff on permanent errors spins in a hot loop. In the lab, unhandled errors **park**; production classifies transient failures and applies bounded retries/backoff.

**Connection note:** `basicAck` or `basicReject` can throw if the channel already closed. RabbitMQ then redelivers per broker semantics. Never try to ACK on a new channel with a delivery tag from an old channel; delivery tags are **channel-scoped**.

### 9.3. Why Does `Runtime.halt` Differ from `System.exit`?

`Runtime.getRuntime().halt(137)` terminates the JVM immediately, **skipping shutdown hooks** and normal graceful shutdown. This cleanly simulates "DB committed yet broker never got ACK". `System.exit` triggers shutdown hooks, altering timing.

Keep this fault hook strictly inside **isolated lab code**. Never deploy a `halt`-triggering endpoint to production. In real automated tests, kill containers/processes or cut networks externally without embedding kill switches in production business code.

## 10. API to Control Consumer and Fault Injection

`LabController.java`:

~~~java
package com.example.recovery;

import java.util.Map;
import java.util.Objects;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/lab")
public class LabController {
    private final EventIntakeService intake;
    private final LabFaultSwitch faults;
    private final RabbitListenerEndpointRegistry registry;
    private final JdbcTemplate jdbc;

    public LabController(
            EventIntakeService intake,
            LabFaultSwitch faults,
            RabbitListenerEndpointRegistry registry,
            JdbcTemplate jdbc) {
        this.intake = intake;
        this.faults = faults;
        this.registry = registry;
        this.jdbc = jdbc;
    }

    @PostMapping("/events/{eventId}")
    public ResponseEntity<Map<String, String>> enqueue(
            @PathVariable String eventId) {
        if (!eventId.matches("[A-Za-z0-9_-]{1,64}")) {
            return ResponseEntity.badRequest()
                    .body(Map.of("error", "invalid eventId"));
        }
        intake.enqueue(eventId);
        return ResponseEntity.accepted()
                .body(Map.of(
                        "eventId", eventId,
                        "state", "PERSISTED_TO_OUTBOX"));
    }

    @PostMapping("/consumer/pause")
    public Map<String, Object> pause() {
        var container = listener();
        container.stop();
        return Map.of("consumerRunning", container.isRunning());
    }

    @PostMapping("/consumer/resume")
    public Map<String, Object> resume() {
        var container = listener();
        container.start();
        return Map.of("consumerRunning", container.isRunning());
    }

    @PostMapping("/faults/crash-after-commit/arm")
    public Map<String, String> armCrash() {
        faults.armCrashAfterCommit();
        return Map.of("fault", "CRASH_AFTER_COMMIT_ARMED");
    }

    @PostMapping("/faults/reject-next/arm")
    public Map<String, String> armReject() {
        faults.armRejectBeforeCommit();
        return Map.of("fault", "REJECT_NEXT_ARMED");
    }

    @GetMapping("/status")
    public Map<String, Integer> status() {
        return Map.of(
                "outboxPending", count(
                        "SELECT count(*) FROM lab_outbox WHERE sent_at IS NULL"),
                "outboxSent", count(
                        "SELECT count(*) FROM lab_outbox WHERE sent_at IS NOT NULL"),
                "processed", count("SELECT count(*) FROM lab_processed"),
                "businessEffects", count(
                        "SELECT count(*) FROM lab_business_effect"));
    }

    private int count(String sql) {
        return jdbc.queryForObject(sql, Integer.class);
    }

    private MessageListenerContainer listener() {
        return Objects.requireNonNull(
                registry.getListenerContainer("labOrdersListener"),
                "Listener container not yet registered");
    }
}
~~~

`/lab/status` reflects **PostgreSQL tables**, not RabbitMQ queue metrics. To verify `ready`, `unacked`, consumer count, or the parking queue, use the broker's Management UI or CLI as shown later.

`/lab/consumer/pause` and `/lab/consumer/resume` stop/start the **Spring listener container** without deleting queues. `stop()` is a framework-managed shutdown that waits for in-flight work; it is **not** a hard-crash simulation. Only `crash-after-commit` simulates a process vanishing without ACKing.

**Security:** these endpoints have **no authentication** because they run strictly on a local lab machine. Never expose this app to the Internet or ship these endpoints in production—they can disrupt the service or halt the JVM.

## 11. Starting Up and Running the Baseline Test

In the project directory, start the two containers if not already running:

~~~bash
docker compose up -d
docker compose ps
~~~

Start the Spring Boot app **on the host machine**, not inside Compose:

~~~bash
mvn spring-boot:run
~~~

The app connects to PostgreSQL at `127.0.0.1:5432` and RabbitMQ at `127.0.0.1:5672`; Spring Boot creates tables from `schema.sql` and declares RabbitMQ topology. If running **the app inside Docker**, change hostnames from `127.0.0.1` to the Compose service names (`rabbitmq`, `postgres`); `localhost` inside one container does not reach another container.

Open another terminal:

~~~bash
# PowerShell: use curl.exe to avoid Windows PowerShell's "curl" alias.
curl.exe -s -X POST http://127.0.0.1:8080/lab/events/baseline-001
curl.exe -s http://127.0.0.1:8080/lab/status
~~~

Once the relay and listener finish, expect:

~~~json
{
  "outboxPending": 0,
  "outboxSent": 1,
  "processed": 1,
  "businessEffects": 1
}
~~~

These counts are for **one run on an empty database**; cumulative runs add to them. The API returns `202 Accepted` on outbox commit, **not** when the business effect finishes. Polling `/lab/status` immediately may show `outboxPending=1` or `outboxSent=1` with `businessEffects=0`; wait for the final state rather than assuming synchronous completion.

Check the broker:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues \
  -p / name messages_ready messages_unacknowledged consumers
~~~

In PowerShell terminals, enter it on **one line** if `\` line continuation is unsupported:

~~~powershell
docker compose exec rabbitmq rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
~~~

Normally `lab.orders.q` shows `messages_ready=0` and `messages_unacknowledged=0` after processing, with `consumers=1` while the listener runs. `lab.parking.q` is empty. App logs should show:

~~~text
OUTBOX_SENT eventId=baseline-001
DB_COMMITTED eventId=baseline-001 applied=true
ACKED eventId=baseline-001
~~~

**Do not rely on the relative order of `OUTBOX_SENT` and `DB_COMMITTED` logs.** RabbitMQ can deliver the message to the listener right after publish, before the relay writes `sent_at` to the database. Both run concurrently; correctness is enforced by the outbox contract, publisher confirms, and DB transactions.

### 11.1. Verifying One Event Never Applies Twice

Resend the same `eventId`:

~~~bash
curl.exe -s -X POST http://127.0.0.1:8080/lab/events/baseline-001
~~~

`INSERT ... ON CONFLICT DO NOTHING` at intake creates no new outbox row, so **no new publish attempt runs**. Verify `businessEffects` stays 1.

To simulate **real duplicate deliveries** rather than API idempotency, run the "crash after commit before ACK" fault case in Section 14. That forces the broker to redeliver the message, and the outbox may also republish if `SENT` was not yet persisted.

## 12. Case A — Consumer Paused, Messages Stay in the Queue

**Goal:** prove messages do not vanish when a consumer stops, and that resuming drains the backlog cleanly.

**Hypothesis:** while `labOrdersListener` is paused, the outbox relay still publishes to RabbitMQ. The durable queue retains messages in `ready` state; after `resume`, the listener consumes and ACKs each message.

### 12.1. Steps

Ensure no previous events remain pending. In the second terminal:

~~~bash
curl.exe -s -X POST http://127.0.0.1:8080/lab/consumer/pause

curl.exe -s -X POST http://127.0.0.1:8080/lab/events/paused-001
curl.exe -s -X POST http://127.0.0.1:8080/lab/events/paused-002

curl.exe -s http://127.0.0.1:8080/lab/status
docker compose exec rabbitmq rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
~~~

Wait for the relay to publish, then verify:

- `lab_outbox` shows two new events with non-null `sent_at`.
- `lab_business_effect` **does not yet** contain `paused-001` or `paused-002`.
- `lab.orders.q` shows **2 ready messages** and `consumers=0` (assuming only the lab listener exists).

Resume the consumer:

~~~bash
curl.exe -s -X POST http://127.0.0.1:8080/lab/consumer/resume
curl.exe -s http://127.0.0.1:8080/lab/status
~~~

Verify `lab.orders.q` returns to 0 ready / 0 unacked, and `lab_business_effect` increases by **exactly 2**. If status hasn't updated immediately after resuming, wait briefly with a timeout and re-check.

### 12.2. PASS/FAIL Criteria

| Observation | PASS | FAIL Requiring Investigation |
|---|---|---|
| While paused | `consumers=0`; confirmed messages remain `ready` | Messages disappear or an unexpected consumer remains |
| After resume | Listener restarts; queue drains | Container fails to start/recover, or wrong queue binding |
| DB state | One business row per event | Missing event or duplicate business effect |
| Logs/metrics | No retry storm, no unexpected DLQ items | Continuous requeues or conversion failures |

**Test limit:** `container.stop()` is a graceful stop, not equivalent to an OS kill or network drop. To verify redelivery of **unacked** messages after a crash, run Case C in Section 14.

## 13. Case B — RabbitMQ Stops While the API Still Accepts Events

**Goal:** verify that during a broker outage, events persist in the **transactional outbox** and automatically drain once RabbitMQ restarts.

**Hypothesis:** HTTP requests still succeed because they only write to PostgreSQL; the scheduled relay hits errors/timeouts while publishing, leaving `sent_at` `NULL` and retrying with backoff. Once the broker returns, Spring AMQP recovers the connection and listener, and the relay receives publisher confirms and marks the outbox sent.

### 13.1. Stopping RabbitMQ Cleanly

While the Spring app stays running:

~~~bash
docker compose stop rabbitmq
docker compose ps
~~~

Stop **only the lab Compose `rabbitmq` service**. PostgreSQL must stay healthy. Then enqueue two events:

~~~bash
curl.exe -s -X POST http://127.0.0.1:8080/lab/events/outage-001
curl.exe -s -X POST http://127.0.0.1:8080/lab/events/outage-002
curl.exe -s http://127.0.0.1:8080/lab/status
~~~

The API returns **202 Accepted** for both requests. In PostgreSQL, both events have `lab_outbox` rows with `sent_at = NULL`. The relay logs:

~~~text
OUTBOX_RETRY eventId=outage-001 cause=...
OUTBOX_RETRY eventId=outage-002 cause=...
RabbitMQ connection lost / connection refused ...
~~~

**Do not think the app must return HTTP 503 just because the broker is down.** In an outbox architecture, the intake endpoint only needs DB commit. Conversely, if PostgreSQL goes down, the endpoint must fail—it **must never acknowledge an unpersisted intent**.

Inspect rows directly while the broker is still down:

~~~bash
docker compose exec postgres psql -U lab -d recoverylab \
  -c "SELECT event_id, attempts, sent_at FROM lab_outbox WHERE event_id LIKE 'outage-%' ORDER BY event_id;"
~~~

In PowerShell on one line:

~~~powershell
docker compose exec postgres psql -U lab -d recoverylab -c "SELECT event_id, attempts, sent_at FROM lab_outbox WHERE event_id LIKE 'outage-%' ORDER BY event_id;"
~~~

Expect `sent_at` to be **NULL** while the broker is down. `attempts` grows above 0 depending on how long you wait. Note `outboxPending` is a global count; if prior unsent events exist, it may not equal 2.

### 13.2. Restoring the Broker and Observing Spring AMQP Reconnect

~~~bash
docker compose start rabbitmq
docker compose ps
docker compose exec rabbitmq rabbitmq-diagnostics -q ping
~~~

Watch the application and run again:

~~~bash
curl.exe -s http://127.0.0.1:8080/lab/status
docker compose exec rabbitmq rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
~~~

Wait long enough for the retry schedule (5 seconds per retry in the demo), then verify:

- `outage-001` and `outage-002` have non-null `sent_at`.
- `lab_processed` and `lab_business_effect` contain **one row per event**.
- `lab.orders.q` drains back to zero backlog when downstream is healthy.
- The listener re-registered (`consumers=1`) and the relay resumed publishing **without deleting queues or restarting the app**.

On the broker, old connections/channels vanish and fresh ones appear. That is normal **reconnection**, not an error unless messages were lost.

### 13.3. Planned Stop vs. Crash

`docker compose stop rabbitmq` sends a graceful shutdown signal. To simulate an **abrupt broker crash** in the lab:

~~~bash
# Only after verifying the container and volume belong to this lab.
docker compose kill rabbitmq
docker compose start rabbitmq
~~~

Killing the broker after durable queues/messages were persisted tests a harsher recovery path than a graceful stop. However, **never conclude from a single-node test that quorum failover or zero data loss is proven across all power failures**. Production HA requires multi-node clusters, quorum queues, and leader-loss/network-partition tests matching your topology.

### 13.4. PASS/FAIL Criteria

| Step | PASS | FAIL |
|---|---|---|
| Broker down, API records events | New outbox rows with `sent_at=NULL` | API returns success without saving to DB |
| Relay attempts publish | Logs error/timeout, keeps event `PENDING` | Marks `sent_at` without a confirm |
| Broker starts | Connection and listener recover | Progress requires restarting the entire app |
| After recovery | Both events have exactly one business effect each | Lost event or duplicate DB application |
| Observability | Confirms, retries, and queue lag observable | Unable to tell which events remain pending |

**Empirical measurement:** recovery time = elapsed time from broker becoming healthy until `outboxPending` for both events hits 0 and business tables commit. Avoid writing "self-healed" without actual timings.

## 14. Case C — JVM Halts After DB COMMIT Yet Before Consumer ACK

This is the **most important test** in the lab: creating a *failure window* where RabbitMQ has no idea the consumer already finished its DB transaction. Testing only broker downtime leaves **duplicate business effects** unproven.

### 14.1. Preconditions

Before arming the fault, verify:

1. RabbitMQ and PostgreSQL are healthy.
2. Listener is running, `lab.orders.q` has zero backlog, and no old jobs are in flight.
3. Choose a fresh `eventId`, e.g., `crash-001`.
4. The Spring app is running in a terminal where you can **restart it** after the JVM exits.

The fault switch is a one-shot global flag that triggers on **the very next message**. Never arm it with backlog present or other clients sharing the queue, or the wrong event may trigger the crash.

### 14.2. Arm the Fault and Send the Event

~~~bash
curl.exe -s -X POST http://127.0.0.1:8080/lab/faults/crash-after-commit/arm
curl.exe -s -X POST http://127.0.0.1:8080/lab/events/crash-001
~~~

The application will:

1. Write `crash-001` to the outbox.
2. Relay publishes the message to RabbitMQ.
3. Consumer receives the message and calls `BusinessService.applyOnce`.
4. PostgreSQL commits both `lab_processed` and `lab_business_effect`.
5. Listener logs `LAB_CRASH_AFTER_COMMIT` and calls `Runtime.halt(137)` **before `basicAck`**.

When the JVM halts, the terminal running `mvn spring-boot:run` exits with a non-zero status. That is the **expected outcome** of the fault injection. If the JVM did not exit, verify you armed the fault before the listener received the message and no competing listener consumed it.

### 14.3. Verifying DB State While the App Is Dead

The REST API is now unreachable, while PostgreSQL stays up:

~~~powershell
docker compose exec postgres psql -U lab -d recoverylab -c "SELECT event_id FROM lab_processed WHERE event_id = 'crash-001';"
docker compose exec postgres psql -U lab -d recoverylab -c "SELECT count(*) AS business_count FROM lab_business_effect WHERE event_id = 'crash-001';"
docker compose exec rabbitmq rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
~~~

**Expected:** `lab_processed` holds `crash-001` and `business_count = 1`. Once RabbitMQ detects the closed connection, the unacked delivery returns to `ready`. Transitioning `unacked → ready` is not always instantaneous because the broker must detect socket closure.

**A second failure window can also occur:** the relay may **not have updated `outbox.sent_at`** before the consumer halted the whole JVM. Thus on restart, the outbox row may still be `PENDING` and republish the event; that **does not fail the test**—it is another reason the inbox deduplicates.

### 14.4. Restarting the App, Observing Redelivery and Idempotency

In the app terminal:

~~~bash
mvn spring-boot:run
~~~

The fault switch reinitializes to `false`. **One or more deliveries** of the same `eventId` may occur due to unacked redelivery and/or outbox republishing. Logs before the crash should show:

~~~text
DB_COMMITTED eventId=crash-001 applied=true
LAB_CRASH_AFTER_COMMIT eventId=crash-001
~~~

and after restart:

~~~text
DB_COMMITTED eventId=crash-001 applied=false
ACKED eventId=crash-001
~~~

Re-check DB and outbox:

~~~powershell
docker compose exec postgres psql -U lab -d recoverylab -c "SELECT count(*) AS processed_count FROM lab_processed WHERE event_id = 'crash-001';"
docker compose exec postgres psql -U lab -d recoverylab -c "SELECT count(*) AS business_count FROM lab_business_effect WHERE event_id = 'crash-001';"
docker compose exec postgres psql -U lab -d recoverylab -c "SELECT event_id, sent_at, attempts FROM lab_outbox WHERE event_id = 'crash-001';"
~~~

**PASS:** `processed_count = 1`, `business_count = 1`, outbox eventually records `sent_at`, and the queue holds no unacked deliveries for this event. Seeing `applied=false` in the listener log proves the idempotency guard skipped repeating the side effect.

If `applied=false` never appeared even though `business_count = 1`, inspect RabbitMQ redeliveries and outbox status to confirm the crash really happened before ACK. **Never accept a test that checks only final DB counts without proving the fault fired at the intended boundary.**

### 14.5. Why Must the Unique Key Share the Same Transaction?

Code structured like this is **unsafe**:

~~~text
if (!alreadyProcessed(eventId)) {
    chargeCreditCard(eventId)
    saveProcessed(eventId)
}
~~~

Two threads/consumers can read `alreadyProcessed=false` concurrently and both execute the side effect—or the side effect succeeds and the JVM dies before `saveProcessed`.

In this lab, `INSERT ... ON CONFLICT DO NOTHING` backed by a unique primary key makes an atomic PostgreSQL decision and writes the business effect inside **the same transaction**. That protects **the lab's DB effect**, while external payment/email providers still require target-side idempotency keys.

## 15. Case D — Permanent Consumer Failure, Message Routed to Parking Queue

**Goal:** verify the **reject without requeue** path, dead-letter topology, and the boundary between "publish succeeded" and "business processing succeeded".

**Hypothesis:** arming `reject-next` causes the listener to throw **before the DB transaction**, then invoke `basicReject(tag, false)`. RabbitMQ routes the message to `lab.parking.x` and into `lab.parking.q`; nothing enters the inbox or business table.

### 15.1. Arm Reject and Send Event

Confirm the main queue is empty and the listener is running:

~~~bash
curl.exe -s -X POST http://127.0.0.1:8080/lab/faults/reject-next/arm
curl.exe -s -X POST http://127.0.0.1:8080/lab/events/rejected-001
curl.exe -s http://127.0.0.1:8080/lab/status
~~~

After the relay publishes and the listener handles it:

~~~powershell
docker compose exec rabbitmq rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
docker compose exec postgres psql -U lab -d recoverylab -c "SELECT event_id FROM lab_processed WHERE event_id = 'rejected-001';"
docker compose exec postgres psql -U lab -d recoverylab -c "SELECT event_id FROM lab_business_effect WHERE event_id = 'rejected-001';"
~~~

Expected results:

- `rejected-001` has non-null `sent_at` in `lab_outbox`: **broker accepted the publish**.
- `lab_processed` and `lab_business_effect` contain **no row** for `rejected-001`.
- `lab.orders.q` no longer holds the message.
- `lab.parking.q` has **1 ready message** (if empty beforehand).
- No thousands of redeliveries from a `requeue=true` loop.

**Note:** `outboxSent` rising does not mean `businessEffects` rose. Each state marks a different boundary.

### 15.2. When to Retry vs. Reject?

| Failure Type | Example | Proper Behavior |
|---|---|---|
| **Permanent** | Bad schema, invalid enum, malformed data | Reject/park for investigation; never requeue infinitely |
| **Transient** | DB timeout, HTTP 503, busy connection pool | Bounded retry with backoff/jitter, then park if exhausted |
| **Indeterminate** | Payment gateway times out after sending request | Query status / use idempotency key before retrying |
| **Infra interruption** | Broker down mid-publish/confirm | Keep outbox intent and retry after recovery |

RabbitMQ DLX only defines **where dead-lettered messages route next**; it does not provide error classification, exponential backoff, or remediation workflows. To redrive `lab.parking.q` safely, use a permission-restricted tool/process that preserves `eventId`, logs audits, fixes root causes, and replays carefully. **Never bulk-requeue all parked messages back to the main queue** before confirming they can succeed.

## 16. Case E — Lost Publisher Confirm: Indeterminate Outcome

This case is harder to time **precisely** than earlier cases. The producer can finish writing a message, RabbitMQ can persist it, and the TCP socket can drop before the confirm reaches the app. Running `docker compose kill rabbitmq` mid-publish **can** trigger it, though not deterministically every time.

~~~mermaid
sequenceDiagram
    participant R as OutboxRelay
    participant B as RabbitMQ
    participant C as Consumer
    R->>B: Publish eventId=e99
    B->>C: Delivery e99 (may already happen)
    B--xR: Connection drops before confirm
    Note over R: Indeterminate whether e99 was accepted
    R->>R: Keep outbox PENDING
    R->>B: Retry eventId=e99 after recovery
    B->>C: Possible duplicate delivery e99
    C->>C: Inbox/eventId protects DB effect
~~~

### 16.1. Approximate Experiment

1. Ensure broker/DB/app are healthy.
2. Enqueue a batch of distinct events to generate continuous publish attempts.
3. In another terminal, run `docker compose kill rabbitmq` while the relay is publishing.
4. Inspect `OUTBOX_RETRY` logs, `sent_at` values, and broker state.
5. Run `docker compose start rabbitmq` and let the relay resume automatically.
6. Compare **unique event IDs** between outbox and business table, not just raw delivery counts.

Example generating 30 events in PowerShell:

~~~powershell
1..30 | ForEach-Object {
    curl.exe -s -X POST "http://127.0.0.1:8080/lab/events/burst-$($_)"
}
~~~

These commands generate lab traffic rather than an exact network partition. For deterministic automated testing, use **Toxiproxy**, a controlled network proxy, or connection-layer fault injection to drop confirm frames after broker acceptance—that reliably reproduces the failure window.

### 16.2. Correct Rules When Confirms Are Lost

- Never set `sent_at` without observing a valid confirm ACK.
- On NACK or returned messages, retain the event for retry/investigation per policy.
- **Never** treat a timeout as proof the broker missed the message.
- Retry using **the same `eventId`**—never mint a new business ID for the same operation.
- Consumers must handle duplicate deliveries safely.
- Track metrics for outbox pending count, attempts, and oldest unsent event age.

**Test limits:** a single RabbitMQ node with one disk volume cannot prove quorum-queue or cluster failover guarantees. Evaluating production RPO/RTO requires a matching cluster and tests for node loss, disk loss, quorum loss, network partitions, and TLS/proxy failures.

## 17. Case F — Graceful Shutdown vs. Process Crash

| Stop Mechanism | What Happens | Expected Behavior |
|---|---|---|
| `container.stop()` or Spring lifecycle stop | Container stops accepting new deliveries and may wait for in-flight work | Graceful; unacked drops as tasks finish |
| `SIGTERM` + Spring Boot graceful shutdown | Framework shuts down resources per lifecycle within timeout | Finishes in-flight work if within grace period |
| `SIGKILL`, `Runtime.halt`, `OOMKilled` | JVM dies without cleanup | Broker redelivers unacked once socket closes; DB remains consistent |
| Temporary network partition | Connection times out then reconnects | Possible duplicate/unknown publish outcomes; handled idempotently |

**Extension practice:** run the app in a container with `terminationGracePeriodSeconds` (Kubernetes) or test `docker stop`/`docker kill` on a lab-only app container, then inspect backlogs and idempotency. Never assume graceful shutdown always ACKs every delivery: if a task exceeds the grace period, the process is still killed.

### 17.1. Spring AMQP Recovery Management

With `CachingConnectionFactory` and Spring AMQP listener containers, the framework manages connection/channel recovery and restarts consumers across failure paths. In standard setups, Spring AMQP **does not need RabbitMQ Java client's `automaticRecoveryEnabled` turned on separately**; two competing recovery layers can misbehave if combined improperly.

After a broker restart, observe:

- Reconnection logs from `CachingConnectionFactory`.
- Listener container recovery and `consumers` returning on the broker.
- Relay acquiring a fresh channel and resuming confirm waits.
- Durable topology intact; if queues/exchanges were unexpectedly deleted, check `RabbitAdmin` and declaration policies.

Verify three separate milestones: **connection restored**, **listener re-registered**, and **messages drained**. Never check only "TCP socket connected" and declare PASS.

## 18. Summary Matrix of Expected Outcomes

| Case | Fault Injection | Outbox | RabbitMQ Queue | Business DB | PASS Evidence |
|---|---|---|---|---|---|
| Baseline | None | `SENT` after confirm | Message ACKed | 1 effect/event | Publish log + DB commit + ACK |
| A | Pause consumer | `SENT` | `Ready` rises while `consumers=0` | Unchanged while paused; rises accurately after resume | Backlog drains completely |
| B | Stop/start broker | `PENDING` while down, `SENT` after recovery | Persistent state per durability config | 1 effect/event after recovery | Zero lost outbox intent |
| C | Halt JVM after DB commit | `SENT` or `PENDING` by timing; `SENT` eventually | Unacked can redeliver | Still 1 effect/event | `applied=true` pre-crash, `applied=false` post-redelivery |
| D | Reject before DB commit | `SENT` | Main queue drains, parking rises | Zero effect for failed event | Rejected without requeue; no hot loop |
| E | Drop connection mid-publish | `PENDING` if unconfirmed | May or may not have received | Deduplicated by inbox | `UNKNOWN` retried safely |
| F | Graceful vs. hard stop | Depends on publish timing | Unacked deliveries may return | No duplicate effects | Different recovery paths, consistent DB |

**Important:** when reading cumulative counts on `/lab/status`, account for prior test runs. After Case D, outbox may show `SENT` while business effects did not rise—that is **correct** because the event went to parking. Never enforce `outboxSent == businessEffects` as a global invariant.

## 19. Using SQL and RabbitMQ Metrics for Exact Verification

Never trust an `ACKED` log line alone. Logs can be lost on JVM death, flushed late, or printed before another transaction commits. Reconcile **PostgreSQL + RabbitMQ** by each event's ID.

### 19.1. Inspecting Every Event's State in One Query

~~~powershell
docker compose exec postgres psql -U lab -d recoverylab -c "SELECT o.event_id, (o.sent_at IS NOT NULL) AS published, (p.event_id IS NOT NULL) AS processed, (b.event_id IS NOT NULL) AS business_effect, o.attempts FROM lab_outbox o LEFT JOIN lab_processed p ON p.event_id=o.event_id LEFT JOIN lab_business_effect b ON b.event_id=o.event_id ORDER BY o.created_at, o.event_id;"
~~~

Interpreting states:

| Published | Processed | Business Effect | Interpretation |
|---|---|---|---|
| false | false | false | Outbox awaiting relay/broker; **not yet confirmed sent** |
| true | false | false | Broker confirmed publish, yet consumer hasn't committed or message went to parking |
| false | true | true | Consumer committed before relay updated `sent_at` (possible on well-timed crashes) |
| true | true | true | Publish confirmed and business effect committed |
| any | true | false | **DB invariant violated** in lab schema (inbox and effect must share a transaction) |
| any | false | true | **DB invariant violated**; investigate transaction/SQL |

`published=true` here means **the app recorded `sent_at` after seeing confirm**, not end-to-end business completion. This query does not show broker rejects/parking or unacked states; inspect queue metrics too.

### 19.2. Inspecting Queues and Consumers

~~~powershell
docker compose exec rabbitmq rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
~~~

Key metrics:

- `messages_ready`: messages queued and available for delivery.
- `messages_unacknowledged`: delivered to consumers yet awaiting ACK.
- `consumers`: consumers subscribed to the queue.
- `lab.parking.q`: backlog of rejected/dead-lettered messages.

**A single snapshot can mislead:** when listeners consume/ACK rapidly, `unacked` spikes only briefly and may read 0 in the CLI. Case C uses `Runtime.halt` to make the window clear, though you should still verify the broker detected connection closure.

### 19.3. Writing a Bounded-Wait Assertion

In PowerShell, replace fixed 30-second sleeps with conditional polling:

~~~powershell
$deadline = (Get-Date).AddSeconds(60)
$count = ""

do {
    $count = docker compose exec -T postgres psql -U lab -d recoverylab -tAc "SELECT count(*) FROM lab_business_effect WHERE event_id = 'crash-001';"
    if ($LASTEXITCODE -ne 0) {
        throw "Could not read lab database"
    }
    if ($count.Trim() -eq "1") {
        break
    }
    Start-Sleep -Seconds 1
} while ((Get-Date) -lt $deadline)

if ($count.Trim() -ne "1") {
    throw "FAIL: crash-001 does not have exactly one business effect"
}

Write-Host "PASS: crash-001 has one business effect"
~~~

This is **one assertion**, not all of Test C. To prove recovery, also confirm **the fault fired**, the listener actually crashed **before ACK**, the broker redelivered or relay republished, and the app recovered cleanly. A test checking only `count=1` right after commit can pass even if the app **never restarted**.

### 19.4. Recommended Logs and Metrics to Collect

| Metric / Event | Source | Why |
|---|---|---|
| `OUTBOX_RETRY`, attempts, pending age | App logs + PostgreSQL | Detects broker downtime or lost confirms |
| `OUTBOX_SENT` | App logs + `sent_at` | Verifies publish outcome recorded in DB |
| `DB_COMMITTED`, `applied=true/false` | Consumer logs + business table | Separates fresh processing from duplicates |
| `ACKED` / `REJECT` | Listener logs + broker queue stats | Tracks delivery settlement or rejection |
| Ready/unacked/consumer count | RabbitMQ Management/CLI/Prometheus | Detects backlogs, missing consumers, and recovery |
| Connection/heartbeat failures | Spring AMQP/RabbitMQ logs | Detects disconnects and reconnects |
| DLQ depth/age | `lab.parking.q` | Surfaces unprocessable messages |
| CPU/heap/GC/thread pool/DB pool wait | JVM + Micrometer/DB metrics | Identifies bottlenecks slowing recovery |

In production, include `eventId`, consumer identity, routing key, message ID, and publish attempt ID in tracing. Never log sensitive payloads, RabbitMQ passwords, or DB credentials.

## 20. Troubleshooting Unexpected Results

| Symptom | Likely Cause | What to Check | Fix |
|---|---|---|---|
| App fails to start though Postgres is up | Cannot connect to DB, `schema.sql` error, port conflict | `docker compose ps`, JDBC URL, startup exception | Fix DB/ports before testing recovery |
| Topology bean fails with `PRECONDITION_FAILED` | Existing queue has different durability/arguments | RabbitMQ Management and definitions | Use new lab queue name or reset **lab environment only** |
| `POST` returns 202 yet outbox has no row | Transaction didn't commit or querying wrong DB | JDBC URL, query `eventId` | Never return success before DB commit |
| Outbox stays `PENDING` while broker is healthy | Wrong auth/vhost/port, template unconfirmed, missing exchange | App logs, `CorrelationData`, connection, returns | Fix connection/topology and retain event for retry |
| Broker down causes `POST` to fail too | PostgreSQL down or controller coupled synchronously to broker | DB health and controller flow | Decouple DB intent from broker publish |
| Consumer resumes yet zero consumers appear | Listener not started, wrong permissions/queue, connection unrecovered | Registry, broker `consumers`, Spring logs | Inspect container, credentials, topology |
| Messages stay `ready` forever | No consumer subscribed or handler blocked | `consumers`, listener exceptions, thread dump | Restore consumer and downstream |
| Messages stay `unacked` forever | Listener blocked / DB slow while channel stays open | Listener thread, DB pool, transaction duration | Add timeouts, tune consumer/prefetch, inspect blocked calls |
| After crash, DB lacks `crash-001` | Fault fired before DB commit or event hadn't reached listener | Fault/transaction logs, query `eventId` | Check command ordering, use fresh event and rerun |
| After crash, DB has 2 business rows | Missing unique key/transaction or external side effect | Schema PK, transaction boundary | Enforce inbox/unique transaction and external idempotency |
| No redelivery observed | Message already ACKed, fault never fired, or broker hasn't detected disconnect | `LAB_CRASH` log, queue, `eventId`, connection | Rerun with empty queue; verify ACK timing |
| Parking queue empty after reject | Wrong DLX/binding, listener didn't reject, wrong queue | Exchange/queue/binding, `basicReject` | Fix topology and manual ACK |
| Parking grows rapidly | Global converter/validation bug or bad retry policy | Classification logs, schema, producer version | Halt rollout, fix bug, redrive safely |
| Excessive outbox retries | Backoff too tight, broker flow control, publisher NACK/return | `attempts`, broker memory/disk alarms | Exponential backoff/jitter; inspect broker |
| Recovery causes app OOM | Huge prefetch/concurrency, retry burst, large payloads | Heap/RSS, unacked, GC, executor | Backpressure, load limits, sizing adjustments |
| Publisher reports confirm ACK yet business table unchanged | Consumer paused/rejected/DB failed or message queued | Queue, parking, inbox, and listener logs | Separate publish acceptance from consumer commit |

**Never fix a failing test by extending `Thread.sleep` endlessly.** Inspect data and metrics at the exact boundary: outbox → publisher confirm → queue ready/unacked → listener → DB commit → ACK.

### 20.1. Connection Recovery Is Not Exactly-Once

When RabbitMQ or the JVM is interrupted, calls fail with timeouts, NACKs, or exceptions. **You can never conclude from an exception that the broker definitely did not receive the message.** Producer retries must keep the business `eventId`, and consumers must handle duplicates safely.

### 20.2. Listener Catching Exception and Returning Silently Drops Messages

Common mistake with `AcknowledgeMode.AUTO`:

~~~java
@RabbitListener(queues = "orders.q")
public void handle(String payload) {
    try {
        updateDatabase(payload);
    } catch (Exception ex) {
        log.error("business failed", ex);
        // Method still returns normally!
    }
}
~~~

Under `AUTO` ACK, returning normally tells the container to ACK the message **even though the DB failed**. Let exceptions propagate per your error/retry policy or settle explicitly. In this lab we chose manual ACK so success and failure paths stay crystal clear.

### 20.3. Resending the Same `eventId` vs. a New Event Has Different Meanings

Resending the same `eventId` is a **retry of the same business operation**; minting a new ID for the same action makes the consumer treat it as a brand-new operation. In payment, invoicing, or email flows, use a stable business idempotency key (e.g., payment ID or command ID), not just a random UUID per HTTP retry.

## 21. Turning the Lab into Automated CI Tests

Once manual steps pass, automate into integration/fault tests:

| Layer | Suggested Tooling | Key Test |
|---|---|---|
| Unit test | JUnit 5, Mockito | `BusinessService.applyOnce` writes effect only on first call |
| DB integration test | Spring JDBC + PostgreSQL Testcontainers | Transaction rollback and unique constraint under concurrency |
| RabbitMQ integration | `spring-rabbit-test`, `@RabbitAvailable`, or RabbitMQ Testcontainers | Exchange/binding, persistent messages, ACK/reject/DLX |
| Broker fault | Testcontainers stop/start, Toxiproxy | Relay keeps `PENDING` while broker down, resumes after recovery |
| Consumer fault | Kill Spring process/container at exact failpoint | DB commit before ACK, redelivery, non-duplicated business effect |
| End-to-end | API + DB + RabbitMQ metrics | Invariants I1–I7 and recovery duration |

**Never assume `@RabbitAvailable` fails when no broker is running**: some setups skip tests if the broker is missing. In required CI pipelines, ensure jobs fail rather than passing green when all integration tests are skipped. Isolate queue/vhost names and never grant CI permission to purge/delete production queues.

### 21.1. Useful Automated Test Assertions

~~~text
GIVEN event e100 persisted to outbox while RabbitMQ is down
WHEN RabbitMQ restarts
THEN outbox(e100).sent_at becomes non-null before deadline
 AND business_effect_count(e100) == 1
 AND queue does not retain delivery e100 forever

GIVEN consumer COMMITTED event e101
WHEN process dies before ACK and restarts
THEN redelivery or retry of e101 settles cleanly
 AND processed_count(e101) == 1
 AND business_effect_count(e101) == 1

GIVEN event e102 is rejected without requeue
WHEN RabbitMQ dead-letters it
THEN e102 appears in the parking queue
 AND business_effect_count(e102) == 0
~~~

A solid fault test verifies **the intended fault actually fired**. If the broker restarts before a publish attempt or the JVM is killed before DB commit, counts might still look right without proving the target failure window.

### 21.2. Do Not Blindly Parallelize Shared Lab State

Fault-arming endpoints flip in-RAM flags for **the next message**, and the main queue is shared. Running two tests concurrently or leaving messages from earlier runs can crash the wrong event. When automating:

- Give each test its own queue/vhost and DB/schema, or serialize fault tests.
- Target faults by **specific `eventId`** instead of a global flag (a natural upgrade to this lab).
- Clean up test resources per lifecycle without purging shared queues.
- For broker restarts, poll health/readiness with bounded timeouts rather than fixed sleeps.
- Add instrumentation emitting clear **DB committed**, **before ACK**, **connection closed**, and **redelivered** signals.

## 22. What Changes When Moving from Lab to Production?

The lab exercises core failure windows yet is not a complete production blueprint. Use this table to avoid copying lab shortcuts:

| Lab Component | Production Additions Needed |
|---|---|
| Single RabbitMQ container | HA topology matching RPO/RTO, quorum queues or durable alternatives, clustering/replication, backup/restore, failover drills |
| `lab` user and file password | TLS, secret manager, dedicated service accounts, least-privilege vhost ACLs, credential rotation, internal-only Management API |
| Single PostgreSQL container | DB HA/backups, transaction observability, schema migrations, connection pooling, storage sizing |
| Single scheduled outbox relay | Multi-instance claim/lease, batching/backpressure, exponential backoff/jitter, max attempts, monitoring |
| Fixed 5-second confirm wait | SLO-aligned timeouts, bounded in-flight window, circuit breakers, indeterminate-outcome reconciliation |
| Manual ACK rejecting all errors | Retryable vs. permanent classification, retry queues/schedules, parking/quarantine, audited redrive |
| Single consumer, `prefetch=1` | Tune concurrency/prefetch for throughput, CPU, DB capacity, and ordering needs |
| `eventId`-only inbox | Business idempotency keys, inbox retention policies, isolation tuning, external side-effect handling |
| Endpoint calling `Runtime.halt` | **Remove completely** from production artifacts; drive fault injection externally from test infra |
| `/lab/status` row counts | Micrometer/Prometheus metrics, `eventId` tracing, alerts on queue lag, DLQ, outbox age, confirm/ACK errors |
| Local Docker volumes | Backups/snapshots, DR drills, node failover, upgrade runbooks, health probes |

### 22.1. Broker Availability Is Not Data Durability

Restarting a RabbitMQ container once and seeing data survive does not prove:

- Data survives total host disk loss.
- Quorum queues stay available if a cluster loses a majority of replicas.
- Producer confirms mean consumers committed.
- Transient and durable queues/messages have identical persistence guarantees.
- Sudden power loss behaves identically to `docker compose stop`.

Distinguish four properties:

- **Availability:** the service continues serving or recovers when a component stops.
- **Durability:** policy-accepted messages survive covered failure modes.
- **Delivery:** the broker remains responsible for delivering unacked messages.
- **Business consistency:** business effects are neither lost nor duplicated.

Those are **four separate tests**. This lab primarily verifies application recovery and idempotency; cluster-level HA requires dedicated tests against quorum/replicated topologies.

### 22.2. Multiple Consumers and Race Risks

Adding replicas or `@RabbitListener(concurrency="4")` enables parallel processing, yet allows concurrent deliveries of the same `eventId` (from producer retries or redeliveries).

The unique constraint on `lab_processed.event_id` and its transaction ensure DB effects happen once. When the business effect invokes an external HTTP API, use an idempotency key/endpoint on the target or a reconciliation workflow to prevent duplicates.

If per-`orderId` ordering is required, implement sharded routing or version guards; raising concurrency alone lets **completion order** diverge from **delivery order**.

### 22.3. Protecting the Broker from Retry Storms

When a broker or database recovers from an extended outage, many relays and consumers may retry simultaneously. Combine:

- Exponential backoff + jitter on connection or downstream failures.
- Bounded in-flight publishes and capped channel/connection usage.
- `prefetch`/concurrency sized to DB/API capacity.
- Bounded retries moving poison messages to parking queues.
- Monitoring outbox pending age, redelivery rate, and DLQ age.
- Checking broker memory/disk alarms and flow control, not only HTTP health.

**Never trade reliability for throughput:** ACKing before DB commit risks losing work; skipping confirms changes publisher guarantees. Evaluate every tuning change across speed, p95/p99 latency, failure recovery, and business correctness.

## 23. Lab Completion Checklist

1. [ ] Docker Compose runs lab-only RabbitMQ/PostgreSQL; Management port is not public.
2. [ ] Spring app boots with `lab.orders.x`, `lab.orders.q`, and `lab.parking.q` declared.
3. [ ] Intake API accepts events only after writing outbox; `202` is not confused with business completion.
4. [ ] Correlated publisher confirms and mandatory returns are enabled; `sent_at` writes only after valid ACK with no return.
5. [ ] Listener uses manual ACK **after** `BusinessService.applyOnce` commits.
6. [ ] Inbox and business effect share one DB transaction with a unique key.
7. [ ] Baseline: each new event yields one business effect and queues drain to zero ready/unacked.
8. [ ] Case A: pause consumer → queue `ready` rises; resume → backlog drains cleanly.
9. [ ] Case B: broker down → outbox stays `PENDING`; broker up → listener/relay recover.
10. [ ] Case C: fault fires after DB commit before ACK; restart → safe redelivery/retry, DB effect count remains 1.
11. [ ] Case D: permanent error → message moves to parking queue with no hot retry loop.
12. [ ] Case E: lost confirm treated as **indeterminate (`UNKNOWN`)**, retried with same `eventId`.
13. [ ] Case F: graceful stop distinguished from hard crash; stop/recovery plan documented.
14. [ ] Evidence collected from **SQL and broker queue stats**, not merely `"connected"` logs.
15. [ ] Recovery duration, remaining edge cases, and improvement notes recorded.
16. [ ] Lab stopped and cleaned safely without removing other projects' volumes.

### 23.1. Experiment Report Template

Record a brief report after each run:

| Field | Example Content |
|---|---|
| Case | C — crash after commit, before ACK |
| Versions | Spring Boot/AMQP, JDK, RabbitMQ, PostgreSQL, image digests |
| Load | 1 `eventId`, listener `concurrency=1`, `prefetch=1` |
| Fault | `Runtime.halt(137)` after DB commit, before `basicAck` |
| Evidence | `DB_COMMITTED` pre-kill; DB count=1; listener reconnected and logged duplicate |
| Recovery time | JVM restart timestamp → steady DB/queue state |
| Data | Outbox `PENDING`/`SENT`, processed count, business count, ready/unacked |
| Conclusion | PASS/FAIL, root cause if FAIL, next steps |

When testing in teams, use distinct event IDs and capture timestamped metric snapshots or screenshots; avoid sharing one queue while global fault switches are armed.

## 24. Stopping the Lab and Cleaning Up Safely

When finished, press `Ctrl+C` in the app terminal to shut down Spring Boot cleanly. Stop and remove Compose containers:

~~~bash
docker compose down
~~~

That command **preserves named volumes** so you can reopen the lab and inspect prior data. To wipe **all data belonging solely to this lab Compose project** after recording results:

~~~bash
# DELETES LAB DATA inside declared named volumes!
docker compose down -v
~~~

**Verify the project/container name before running `down -v`.** Never run it in another service's Compose directory, never run global volume-prune commands, and never touch production brokers. To repeat the lab from an empty state, use isolated lab project/volumes or reset deliberately after confirming old data is no longer needed.

Note when reusing a RabbitMQ volume: changing `RABBITMQ_DEFAULT_USER`/`RABBITMQ_DEFAULT_PASS` in Compose **does not automatically update credentials already persisted in an existing broker volume**. For labs, start from a fresh volume; for production, follow proper user/secret management procedures.

## 25. Misleading Assumptions to Avoid

| Misconception | Reality |
|---|---|
| "`convertAndSend` returning means the broker persisted the message." | Observe the matching publisher confirm; timeouts yield an indeterminate outcome. |
| "Publisher confirm ACK means the consumer finished processing." | Publish confirm and consumer ACK/DB commit are two separate boundaries. |
| "A durable queue guarantees zero message loss." | Also depends on message persistence, confirms, topology, disk/replication, and failure modes. |
| "Broker restart loses all unacked messages." | When connections close, unacked deliveries can be requeued if persisted/durable. |
| "Once the consumer commits the DB, the broker automatically deletes the message." | DB commits do not atomically transmit consumer ACKs. |
| "Manual ACK gives exactly-once delivery." | ACKs can be lost on connection drops; idempotency must protect business effects. |
| "Marking outbox `SENT` before publishing prevents duplicates." | Drops events permanently if the broker never receives the publish. |
| "Confirm timeout proves the broker didn't receive it." | Outcome is indeterminate; retry with the same event ID. |
| "Pausing a consumer deletes the queue." | The queue stays intact; routed messages wait in `ready`. |
| "Resuming the consumer guarantees completion in strict order." | Concurrency, retries, and side effects can reorder completions relative to deliveries. |
| "NACK `requeue=true` is always a good retry." | Permanent errors cause hot loops and broker overload. |
| "`default-requeue-rejected=false` is enough for manual ACK." | In manual ACK, your code must explicitly ACK/NACK/reject or handle settlement. |
| "App restarting cleanly proves recovery works." | Must verify outbox, broker deliveries, inbox/DB effects, and DLQ. |
| "`Runtime.halt` behaves like graceful shutdown." | It skips cleanup hooks to simulate a hard crash. |
| "Stopping one RabbitMQ node proves cluster HA." | Cluster/quorum/network failures require dedicated multi-node topology tests. |

### Official References by Version

- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, `CorrelationData`, confirms, and returns.
- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers, acknowledgements, and consumer lifecycle.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, connection recovery, and publisher connections.
- [Spring AMQP — Rabbit Listener Annotation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener`, manual ACK, and listener configuration.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): both confirmation mechanisms and failure scenarios.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): recovery, delivery guarantees, and durable data.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing, reject/NACK, and policies.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue durability, types, and consumer delivery.
- [Docker Compose](https://docs.docker.com/compose/): start/stop, volumes, and isolated lab environments.

**Conclusion:** resilience in a Spring AMQP application cannot be proven merely by stopping RabbitMQ and watching the app reconnect. You must test **both producer and consumer paths**: broker down while the outbox preserves intent, lost publisher confirms retried safely by the relay, consumer paused and draining backlog upon resume, and especially **JVM halting after DB commit yet before ACK** without duplicating the business effect. Only with evidence across outbox, RabbitMQ ready/unacked/parking, inbox, and business transactions can you state that asynchronous processing **recovers accurately across the tested failure windows**—rather than making impossible claims of "zero lost or duplicate messages" under all conditions.
