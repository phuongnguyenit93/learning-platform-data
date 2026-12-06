# Simulating a Crash Between Processing and Commit to Identify Duplicate Records

A Kafka consumer can complete a business side effect and then terminate abruptly before committing its offset. When the consumer restarts, Kafka redelivers the record because that record's offset has not yet been acknowledged. If the consumer executes the side effect again without a deduplication mechanism, an amount might be credited twice, an order might be created twice, or a notification might be sent repeatedly.

This hands-on lab belongs to the **Hands-on Practice** chapter of the **KAFKA** module. You will set up a Kafka broker running in KRaft mode and PostgreSQL, write a Java/Spring Kafka consumer using manual acknowledgment, intentionally terminate the process in the gap between the database transaction and the offset commit, and observe the record being redelivered. At the end of the lab, you will add an Inbox/idempotency check to prove that redelivery does not duplicate the business effect.

## 1. Objectives and Experimental Model

After completing this lab, you will be able to:

- Distinguish between a database commit and a Kafka consumer offset commit.
- Explain why crashing after processing but before committing offsets causes redelivery.
- Observe the same record being processed twice within a consumer group.
- Use a stable `eventId` and an Inbox table to prevent duplicate business side effects.
- Inspect consumer group offsets before and after restarting.

Experimental flow:

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant K as Kafka
    participant C as Consumer
    participant D as PostgreSQL

    P->>K: Send PaymentRequested (offset 0)
    K->>C: Deliver record
    C->>D: Write business side effect
    D-->>C: Transaction committed
    Note over C: Process crashes before acknowledgment
    Note over K: Offset not yet committed
    K->>C: Redeliver same record after restart
    C->>D: Reprocess event
    D-->>C: May produce second side effect
    C->>K: Acknowledge and commit offset
~~~

Kafka and PostgreSQL are two independent state-storage systems. When the PostgreSQL transaction commits successfully while the consumer offset remains uncommitted, Kafka does not know what effect the database has already applied. Under an at-least-once configuration, redelivery is normal behavior to avoid losing records.

In this lab, the topic has only one partition and the consumer processes only one record per poll. This isolation makes it easy to observe the exact record and offset being tested.

## 2. Environment Setup

Prerequisites:

- JDK 17 or higher.
- Maven or Maven Wrapper.
- Docker and Docker Compose.
- A Spring Boot application with Spring Kafka, Spring JDBC, and the PostgreSQL JDBC driver.

Create `docker-compose.yml`:

~~~yaml
services:
  kafka:
    image: apache/kafka:4.1.0
    hostname: kafka
    ports:
      - "9092:9092"
    environment:
      KAFKA_NODE_ID: 1
      KAFKA_PROCESS_ROLES: broker,controller
      KAFKA_LISTENERS: PLAINTEXT://:9092,CONTROLLER://:9093
      KAFKA_ADVERTISED_LISTENERS: PLAINTEXT://localhost:9092
      KAFKA_CONTROLLER_LISTENER_NAMES: CONTROLLER
      KAFKA_LISTENER_SECURITY_PROTOCOL_MAP: CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT
      KAFKA_CONTROLLER_QUORUM_VOTERS: 1@kafka:9093
      KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR: 1
      KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR: 1
      KAFKA_TRANSACTION_STATE_LOG_MIN_ISR: 1
      KAFKA_GROUP_INITIAL_REBALANCE_DELAY_MS: 0
      KAFKA_NUM_PARTITIONS: 1
      KAFKA_LOG_DIRS: /tmp/kraft-combined-logs
    volumes:
      - kafka-data:/tmp/kraft-combined-logs

  postgres:
    image: postgres:17
    ports:
      - "5432:5432"
    environment:
      POSTGRES_DB: kafka_lab
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: labpass
    volumes:
      - postgres-data:/var/lib/postgresql/data

volumes:
  kafka-data:
  postgres-data:
~~~

Start the infrastructure:

~~~bash
docker compose up -d
~~~

Create a single-partition topic:

~~~bash
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create --if-not-exists \
  --topic payment.requested \
  --partitions 1 \
  --replication-factor 1
~~~

The topic has one partition and a replication factor of 1 because this is a single-broker lab. This configuration is sufficient to learn how redelivery works; real environments require replication and ISR settings suited to data durability requirements.

Use a newly created topic with no prior records before starting so the test record gets offset 0. If the topic already exists and contains data, create a new lab topic or clear old lab data according to an appropriate procedure; otherwise, the actual offset may differ from 0.

## 3. Create the Application Structure

The example uses Maven in a project declaring the Spring Boot parent/BOM and `spring-boot-maven-plugin`, with the following dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.kafka</groupId>
        <artifactId>spring-kafka</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-json</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

The examples assume the package `com.example.kafkacrash`. Create the event:

~~~java
package com.example.kafkacrash;

public record PaymentRequested(
    String eventId,
    String accountId,
    long amount
) {}
~~~

`eventId` is the event's stable identifier. When the same event is re-emitted, the producer or outbox must preserve the same `eventId`; do not generate a new UUID for each application-layer retry.

Create the application main class:

~~~java
package com.example.kafkacrash;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class KafkaCrashLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(KafkaCrashLabApplication.class, args);
    }
}
~~~

Create `application.yml`:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/kafka_lab
    username: lab
    password: labpass
  sql:
    init:
      mode: always
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: crash-lab
      auto-offset-reset: earliest
      enable-auto-commit: false
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      properties:
        session.timeout.ms: 10000
        spring.deserializer.value.delegate.class: org.springframework.kafka.support.serializer.JsonDeserializer
        spring.json.value.default.type: com.example.kafkacrash.PaymentRequested
        spring.json.trusted.packages: com.example.kafkacrash
        spring.json.use.type.headers: false
        max.poll.records: 1
    listener:
      ack-mode: manual_immediate

app:
  topic: payment.requested
  idempotent: false
  crash-before-ack: true
~~~

Auto commit is disabled. The listener acknowledges the record only after the service finishes processing and the simulated crash pause finishes. `MANUAL_IMMEDIATE` requires the listener to call acknowledgment explicitly; when invoked on the consumer thread, the container commits the offset immediately under this mode.

## 4. Prepare the Database to Observe Duplicate Side Effects

Create `src/main/resources/schema.sql`:

~~~sql
CREATE TABLE IF NOT EXISTS account_balance (
    account_id VARCHAR(100) PRIMARY KEY,
    balance BIGINT NOT NULL
);

INSERT INTO account_balance(account_id, balance)
VALUES ('acct-1', 0)
ON CONFLICT (account_id) DO NOTHING;

CREATE TABLE IF NOT EXISTS payment_effect (
    id BIGSERIAL PRIMARY KEY,
    event_id VARCHAR(100) NOT NULL,
    account_id VARCHAR(100) NOT NULL,
    amount BIGINT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS processed_event (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

`payment_effect` records every time the application applies an effect. In the first test run, this table intentionally lacks a unique constraint on `event_id` so you can see the same event creating two effects. `processed_event` will be used in the second run to block duplicate processing.

## 5. Write the Payment Processing Service

Create `PaymentService`. Each call to `apply()` runs inside a PostgreSQL transaction. When the method returns through the Spring proxy, the transaction has already committed before the listener continues.

~~~java
package com.example.kafkacrash;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PaymentService {
    private final JdbcTemplate jdbc;

    public PaymentService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean apply(PaymentRequested event, boolean idempotent) {
        if (idempotent) {
            int inserted = jdbc.update(
                """
                INSERT INTO processed_event(event_id)
                VALUES (?)
                ON CONFLICT (event_id) DO NOTHING
                """,
                event.eventId()
            );

            if (inserted == 0) {
                return false;
            }
        }

        jdbc.update(
            """
            UPDATE account_balance
            SET balance = balance + ?
            WHERE account_id = ?
            """,
            event.amount(),
            event.accountId()
        );

        jdbc.update(
            """
            INSERT INTO payment_effect(event_id, account_id, amount)
            VALUES (?, ?, ?)
            """,
            event.eventId(),
            event.accountId(),
            event.amount()
        );

        return true;
    }
}
~~~

When `idempotent=false`, every record delivery adds the amount and inserts a `payment_effect` row. When `idempotent=true`, the service inserts `eventId` into `processed_event` first. Only the first insert proceeds to credit the balance and write `payment_effect`; redelivery hits the existing primary key and skips the side effect.

Crucially, writing `processed_event` and applying the business effect occur in the same database transaction. If these two operations were not atomic, the application could mark an event as processed without applying the effect, or apply the effect without saving the deduplication marker.

## 6. Create a Pause Window Between Database Commit and Kafka Acknowledgment

Create `CrashWindow` so the process blocks indefinitely after the database transaction has committed. When the log line appears, you will forcefully kill the process from another terminal.

~~~java
package com.example.kafkacrash;

import java.util.concurrent.CountDownLatch;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class CrashWindow {
    private static final Logger log =
        LoggerFactory.getLogger(CrashWindow.class);

    @Value("${app.crash-before-ack:false}")
    private boolean enabled;

    public void pauseIfEnabled(String eventId) throws InterruptedException {
        if (!enabled) {
            return;
        }

        log.error(
            "DB_COMMITTED_BEFORE_ACK eventId={} pid={}",
            eventId,
            ProcessHandle.current().pid()
        );

        new CountDownLatch(1).await();
    }
}
~~~

The listener calls the service first, then enters `CrashWindow`:

~~~java
package com.example.kafkacrash;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.support.Acknowledgment;
import org.springframework.stereotype.Component;

@Component
public class PaymentConsumer {
    private static final Logger log =
        LoggerFactory.getLogger(PaymentConsumer.class);

    private final PaymentService paymentService;
    private final CrashWindow crashWindow;

    @Value("${app.idempotent:false}")
    private boolean idempotent;

    public PaymentConsumer(
        PaymentService paymentService,
        CrashWindow crashWindow
    ) {
        this.paymentService = paymentService;
        this.crashWindow = crashWindow;
    }

    @KafkaListener(topics = "${app.topic}")
    public void onMessage(
        PaymentRequested event,
        Acknowledgment acknowledgment
    ) throws InterruptedException {
        boolean applied = paymentService.apply(event, idempotent);

        log.info(
            "DB_TRANSACTION_FINISHED eventId={} applied={}",
            event.eventId(),
            applied
        );

        crashWindow.pauseIfEnabled(event.eventId());

        acknowledgment.acknowledge();
        log.info("OFFSET_ACK_SENT eventId={}", event.eventId());
    }
}
~~~

`PaymentService` is a separate bean so the call goes through Spring's transaction proxy. When `apply()` returns, the database transaction is already complete. `CrashWindow` sits right after that point and before `acknowledgment`. If the process is forcefully terminated in this interval, the database retains the committed change while the Kafka offset remains unacknowledged.

## 7. Run Test One: Observe Duplicates

Start the application with the default configuration: group `crash-lab`, `idempotent=false`, and `crash-before-ack=true`.

~~~bash
./mvnw spring-boot:run
~~~

On Windows PowerShell, use the batch Maven Wrapper:

~~~powershell
.\mvnw.cmd spring-boot:run
~~~

In PowerShell, when the `DB_COMMITTED_BEFORE_ACK` log appears, note the PID printed in the log. The listener is waiting and has not yet called `acknowledgment`.

Open another terminal and send a record using the console producer:

~~~bash
docker compose exec -it kafka /opt/kafka/bin/kafka-console-producer.sh --bootstrap-server localhost:9092 --topic payment.requested --property parse.key=true --property key.separator=:
~~~

At the producer prompt, enter one line:

~~~text
evt-1001:{"eventId":"evt-1001","accountId":"acct-1","amount":100}
~~~

The consumer writes the transaction to PostgreSQL and then pauses right before acknowledgment. Check the database:

Open a PostgreSQL shell with `docker compose exec postgres psql -U lab -d kafka_lab` and run these SQL queries:

~~~sql
SELECT account_id, balance
FROM account_balance
WHERE account_id = 'acct-1';

SELECT event_id, COUNT(*) AS effect_count
FROM payment_effect
GROUP BY event_id;
~~~

Expected result at this stage: `balance` is 100 and `eventId` `evt-1001` has one row in `payment_effect`. The database has recorded the effect, but the consumer has not sent the acknowledgment.

### Forcefully Stop the Consumer

Use the PID from the log to forcefully terminate the Java process. On Windows PowerShell:

~~~powershell
Stop-Process -Id 12345 -Force
~~~

Replace `12345` with the numeric PID printed in the log.

On Linux/macOS:

~~~bash
kill -9 12345
~~~

Replace `12345` with the numeric PID printed in the log.

This simulates a crash. Do not simply close the terminal or stop the container in a way that might allow the listener to finish; the goal is to terminate the process before it calls `acknowledgment`. The Kafka broker and PostgreSQL remain running, so database state and offsets are preserved.

After killing the process, wait for the consumer group to detect the departed member and finish rebalancing before checking the restart. The lab sets `session.timeout.ms` to 10 seconds so disconnect detection is faster than the default.

Restart the consumer with the same group ID but with the crash window disabled:

~~~powershell
$env:APP_CRASH_BEFORE_ACK = "false"
$env:APP_IDEMPOTENT = "false"
$env:SPRING_KAFKA_CONSUMER_GROUP_ID = "crash-lab"
.\mvnw.cmd spring-boot:run
~~~

Because the offset was never committed, Kafka redelivers record `evt-1001`. The consumer processes it again, adds another 100, and then acknowledges. Check the database:

~~~sql
SELECT account_id, balance
FROM account_balance
WHERE account_id = 'acct-1';

SELECT event_id, COUNT(*) AS effect_count
FROM payment_effect
GROUP BY event_id;
~~~

Expected result: `balance` is 200 and `effect_count` is 2. The same `eventId` produced two side effects. This is a classic example of at-least-once delivery when a consumer commits offsets after executing side effects.

## 8. Verify Consumer Group Offsets

Inspect the group state:

~~~bash
docker compose exec kafka /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group crash-lab
~~~

After the second run's acknowledgment succeeds, `CURRENT-OFFSET` is typically 1 for partition 0 because the record at offset 0 has been processed and the committed offset represents the next position to read. Prior to redelivery, since the group had never committed any record, the consumer started from `earliest` due to `auto-offset-reset`.

Do not confuse `CURRENT-OFFSET` with the offset of the record just processed. The test record has offset 0; a committed offset value of 1 means the consumer group has confirmed advancing past that record.

## 9. Run Test Two: Add an Inbox to Prevent Duplicates

Stop the consumer. Reset the lab data:

~~~sql
TRUNCATE TABLE payment_effect, processed_event;

UPDATE account_balance
SET balance = 0
WHERE account_id = 'acct-1';
~~~

To avoid using the committed offset from the old group, run against the same topic with a new group named `crash-lab-safe`. The new group has no committed offset yet, so `auto-offset-reset=earliest` positions it at record `evt-1001` at offset 0.

Start the application with `idempotent=true` and `crash-before-ack=true`:

~~~powershell
$env:APP_CRASH_BEFORE_ACK = "true"
$env:APP_IDEMPOTENT = "true"
$env:SPRING_KAFKA_CONSUMER_GROUP_ID = "crash-lab-safe"
.\mvnw.cmd spring-boot:run
~~~

When the `DB_COMMITTED_BEFORE_ACK` log appears, inspect the database:

~~~sql
SELECT account_id, balance
FROM account_balance
WHERE account_id = 'acct-1';

SELECT event_id, COUNT(*) AS effect_count
FROM payment_effect
GROUP BY event_id;

SELECT event_id
FROM processed_event;
~~~

Expected result: `balance` is 100, `payment_effect` has one row, and `processed_event` contains `evt-1001`. The transaction recorded both the Inbox marker and the business effect.

Forcefully kill the process using the PID from the log. Then restart with the same group `crash-lab-safe` and disable the crash window:

~~~powershell
$env:APP_CRASH_BEFORE_ACK = "false"
$env:APP_IDEMPOTENT = "true"
$env:SPRING_KAFKA_CONSUMER_GROUP_ID = "crash-lab-safe"
.\mvnw.cmd spring-boot:run
~~~

Kafka redelivers `evt-1001` because the offset was not committed. The service attempts to insert `eventId` into `processed_event`, encounters the existing primary key, receives 0 inserted rows, and skips updating the balance. The listener still proceeds to `acknowledgment` so the consumer group advances its offset.

Check the database again. The expected result remains `balance` equal to 100, `effect_count` equal to 1, and one row in `processed_event`. The consumer received the record twice, yet the business effect happened only once.

## 10. Comparing the Two Runs

| Observation | Without Inbox | With Inbox/Idempotency |
|---|---:|---:|
| Number of record deliveries | 2 | 2 |
| Number of listener transactions executed | 2 | 2 |
| Number of business side effects | 2 | 1 |
| Number of `payment_effect` rows | 2 | 1 |
| Final balance | 200 | 100 |
| Offset after successful acknowledgment | 1 | 1 |

The Inbox does not stop Kafka from redelivering records. It makes repeated processing safe. This is the core principle: at-least-once delivery permits redelivery, while idempotency ensures business side effects are not duplicated when the same event is reprocessed.

## 11. Things to Control in Real Systems

### Place Acknowledgment After Side Effects Complete

If you commit offsets before the database transaction completes, a crash can cause Kafka not to redeliver the record while the database lacks the effect. With database processing, the standard order is to commit the database transaction first and then acknowledge the offset; the Inbox handles crashes occurring in the gap between the two operations.

### Inbox and Side Effects Must Be Atomic

Do not write `eventId` to the Inbox in one transaction and apply the business side effect in a separate transaction. If the application crashes between the two steps, the event can be marked processed without the side effect occurring. Record the marker and apply the business update in the same database transaction.

### Idempotency Keys Must Be Stable

Do not use the Kafka offset as the sole idempotency key if the same event can be re-emitted to another topic, another partition, or another environment. `eventId` should be generated at the event origin and preserved across all retries. You may store topic, partition, and offset alongside it for traceability.

### Side Effects Outside the Database

If a consumer makes an HTTP call to a payment gateway or sends an email, a PostgreSQL transaction cannot roll back the external service's effect. Pass `eventId` as an idempotency key if the target service supports it. Otherwise, design processing states, an outbox, or reconciliation workflows appropriately; never assume `@Transactional` covers network calls.

### Ordering and Concurrency

This lab uses one partition and concurrency of 1. In multi-partition applications, different records can be processed concurrently. The Inbox must have an appropriate unique key and sufficient transaction isolation so two consumers cannot apply the same `eventId` simultaneously. If multiple distinct events update the same account, consider business ordering, row-level locking, or optimistic locking.

### Kafka Transactions Do Not Automatically Cover the Database

Kafka transactions can combine Kafka reads and writes with transactional offset commits in consume-transform-produce workflows. They do not automatically merge a Kafka transaction and a PostgreSQL transaction into a single atomic transaction. When target side effects live in a database, an Inbox or equivalent coordination pattern is still required.

## 12. Extended Exercises

1. Send two distinct events for the same `accountId` and verify the balance updates to the exact sum of the amounts.
2. Resend the same `eventId` with a changed `amount`. Define how the contract should handle such conflicting data; do not silently apply the second one.
3. Add a `payload_hash` column to `processed_event` to detect the same `eventId` arriving with a different payload.
4. Run two consumer instances in the same group and inspect how Kafka distributes partitions. Explain why one partition is assigned to only one consumer within the same group at a time.
5. Switch acknowledgment to auto commit in an experimental branch and observe the risk of lost effects when offsets commit before the database.
6. Simulate a database failure before commit and verify transaction rollback; then observe Kafka redelivery.
7. Design a Transactional Outbox for the producer and an Inbox for the consumer to build a resilient event publish/consume flow.

## 13. Completion Checklist

- [ ] Kafka runs in KRaft mode and topic `payment.requested` has one partition.
- [ ] Consumer uses a fixed group ID, `enable-auto-commit=false`, and `manual_immediate` acknowledgment.
- [ ] Database transaction completes before the listener acknowledges.
- [ ] Forcefully killed the process after seeing the `DB_COMMITTED_BEFORE_ACK` log.
- [ ] Upon restarting with the same group, the old record was redelivered.
- [ ] Without Inbox: balance increased twice and `payment_effect` had two rows.
- [ ] With Inbox: record was still redelivered, yet balance increased only once.
- [ ] Verified committed offset advanced from record offset 0 to `CURRENT-OFFSET` 1.
- [ ] Explained why Kafka offsets and database transactions are not atomic with each other.

This hands-on exercise shows that a crash between database commit and Kafka offset commit can produce duplicates even when the producer emits an event only once. Consumers must never rely on the assumption that each record will be delivered only once. Design idempotent business side effects, store `eventId` in an Inbox within the same transaction as the side effect, and acknowledge only after the transaction completes.
