# Building Bounded Retries, DLQs, and a Controlled Replay Workflow

## 1. Practice Problem: Handling Order Commands Without Losing Failure Visibility

In the **SPRING_AMQP** module, we use `RabbitTemplate` to send messages through an **exchange**, **routing key**, **binding**, and **queue**; and `@RabbitListener` to receive commands, handle **consumer ACKs**, **retries**, **dead-lettering**, transactions, and observability. This comprehensive hands-on lab brings those pieces together into a concrete **remediation and replay workflow**.

Suppose the `order-worker` service receives a command:

```json
{
  "eventId": "evt-2026-0001",
  "orderId": "ord-1024",
  "action": "CONFIRM",
  "schemaVersion": 1
}
```

A message can experience at least four outcomes:

1. **Success:** validate data, update PostgreSQL inside a transaction, return normally; the Spring container ACKs.
2. **Transient failure:** database deadlock, temporary loss of a downstream service, or recoverable timeout; retry **up to a bounded number of times** with backoff.
3. **Permanent failure:** malformed JSON, unsupported schema, invalid business state; **do not retry pointlessly**, move to DLQ/quarantine.
4. **Retries exhausted:** still failing after the configured retry attempts; reject without requeue so the broker dead-letters to the error queue, awaiting a human operator or approved workflow to decide the next step.

The hard part is **replay**: how do operators select the exact message to rescue, verify the root cause is fixed, avoid accidentally re-running a payment command, avoid dropping a message between pulling from the DLQ and republishing, and still observe every replay attempt?

This lesson builds a **mini-project ready to evolve into a production pattern**:

- Ingress layer: `RabbitTemplate` → `orders.commands.exchange` → `orders.commands.q`.
- Consumer: validation, idempotent transaction, **4 total attempts per delivery** (1 initial try + 3 retries).
- Terminal failure: broker DLX → `orders.commands.dlq`.
- Quarantine: a **rate-limited manual task** copies DLQ messages into a durable quarantine store, ACKing the DLQ copy only after the DB commit succeeds.
- Operator gate: only messages that were investigated, approved, and checked against policy enter the **replay outbox**.
- Replay dispatcher: publishes with **correlated confirms + returns**, tracks indeterminate outcomes, and preserves the **same business event ID** so the consumer prevents duplicate processing.
- Observability/testing: proves success, transient, permanent, exhausted, redelivery, and replay paths with real-RabbitMQ integration tests.

**Illustrative Version Scope:** Java 17+, Spring Boot 3.x, Spring AMQP 3.x, Spring Retry 2.x, PostgreSQL, and RabbitMQ AMQP 0-9-1. Use the BOM and APIs matching your deployment version; do not port examples straight to RabbitMQ Streams or AMQP 1.0 without revisiting semantics.

### Completion Goals

Learners complete this lab when they can prove:

- A valid message produces only **one** business side effect even if sent multiple times.
- Transient failures are retried within bounds with delays between attempts.
- Permanent-failure messages **do not** monopolize consumers in an infinite loop.
- Once retries are exhausted, the message lands in the DLQ **when** DLX/binding/broker operate properly.
- Nobody can replay an unapproved message.
- After approval, replay uses a durable outbox; a disconnect between publish and DB update **is never claimed to be exactly-once**.
- After replay, you can trace origin, operator, ticket, attempt count, outcome, and business state.
- On broker or database failure, the system keeps the message in an investigable state instead of silently dropping it.

## 2. Identifying the Four Delivery Boundaries

```mermaid
flowchart LR
    P["Order API / outbox relay"]
    EX["orders.commands.exchange"]
    Q["orders.commands.q"]
    W["@RabbitListener<br/>validate + retry"]
    DB[("PostgreSQL<br/>inbox + business")]
    DX["orders.commands.dlx"]
    DLQ["orders.commands.dlq"]
    STORE[("Quarantine Store")]
    G["Approval Gate"]
    OUT[("Replay Outbox")]
    DISP["Replay Dispatcher<br/>confirm + return"]
    P -->|RabbitTemplate| EX --> Q --> W
    W -->|commit + ACK| DB
    W -->|reject, requeue=false| DX --> DLQ
    DLQ -->|controlled archive + ACK| STORE --> G --> OUT --> DISP
    DISP -->|approved replay| EX
```

A publish is a request to the broker, not an end-to-end processing guarantee.

| Milestone | Signal | Meaning | What Is Not Yet Guaranteed |
|---|---|---|---|
| Publish call returns | `RabbitTemplate.send/convertAndSend` returns | Java call did not throw synchronously | Broker confirmed receipt |
| Publisher confirm ACK | `CorrelationData.getFuture()` ACK | Broker confirmed the publish per configuration | Message reached the right queue/consumer |
| Publisher return | `CorrelationData.getReturned()` non-null | Publish was returned by the broker as unroutable on that path | Delivered to the expected queue |
| Delivery to listener | Broker `basic.deliver` | Consumer received a delivery | DB committed |
| Business commit | PostgreSQL transaction commit | Business side effect is durable | RabbitMQ received consumer ACK |
| Consumer ACK | Container sends `basic.ack` | Delivery acknowledged by consumer | Event was never redelivered earlier |
| Broker dead-letter | Reject/NACK no requeue + DLX/binding | Broker attempts moving message to dead-letter destination | Quarantine store archived it or replay is safe |
| Replay confirm ACK | Replay publisher receives confirm | Broker handled the republish | Consumer processed the replay and committed |

**Crucial detail:** a broker can confirm ACK an unroutable message. With publisher returns and `mandatory=true`, the application must treat **ACK + returned** as a routing failure.

## 3. Defining Contract Invariants Before Writing Code

A reliable retry/DLQ/replay system needs testable **invariants**.

| ID | Invariant | How to Verify |
|---|---|---|
| I01 | A business event keeps a stable `eventId` across all retries/replays | Contract tests and logs |
| I02 | An event applies its side effect at most once per domain key | Unique constraint in DB |
| I03 | Contract-invalid data is not retried like a transient failure | Count handler invocations |
| I04 | Retries within a single delivery do not exceed 4 attempts per lab policy | Unit/integration tests |
| I05 | Exhausted failures do not requeue onto the same queue forever | DLQ assertions, redelivery metrics |
| I06 | Never delete a DLQ message before the quarantine transaction commits | Fault injection between save and ACK |
| I07 | Replays are created only after approval and policy checks | Authorization tests |
| I08 | Every replay carries an audit record and distinct generation/attempt ID | SQL constraints and logs |
| I09 | Replay publishes inspect confirms/returns rather than treating `void` return as success | Publisher integration tests |
| I10 | Confirm timeout yields `UNKNOWN`, not proof the message was not sent | Simulated network timeout |
| I11 | Worker crash after DB commit before ACK does not duplicate side effects | Redelivery/idempotency integration tests |
| I12 | Replays have rate limits, quotas, and a kill switch | Operational tests |

**No single mechanism enforces all 12 invariants.** Retry only repeats work, DLQ only holds failed deliveries per config, and replay only emits a new publish. Transactions, outboxes, idempotency, ACLs, and approval workflows combine to deliver reliable behavior.

## 4. Choosing a Retry Strategy: Three Distinct Options

### 4.1. In-Listener Retry

While a delivery is being processed, `RetryTemplate` can re-invoke business logic several times before the listener returns:

```text
Broker delivers 1 message
  -> attempt #1 -> DB timeout
  -> backoff 200 ms
  -> attempt #2 -> DB timeout
  -> backoff 400 ms
  -> attempt #3 -> success
  -> DB commit
  -> listener returns
  -> consumer ACK
```

Pros: simple to implement, no retry queues needed. Cons: keeps the delivery `unacked` and occupies a consumer thread during backoff; if the worker crashes or the broker redelivers, **the in-memory counter resets for a fresh retry cycle**.

### 4.2. Queue-Based Retry with TTL/DLX

Another design moves messages to **retry queues** and relies on TTL/DLX to return them to the source queue:

```mermaid
flowchart LR
    Q["orders.commands.q"]
    C["Consumer"]
    R1["orders.retry.5s"]
    R2["orders.retry.30s"]
    D["orders.commands.dlq"]
    Q --> C
    C -->|transient, attempt 1| R1 -->|TTL + DLX| Q
    C -->|transient, attempt 2| R2 -->|TTL + DLX| Q
    C -->|attempts exhausted| D
```

Pros: avoids blocking consumer threads during long backoffs; retry state survives app restarts. Cons: requires retry queue topology, **durable attempt counts**, accurate routing, dead-letter monitoring, and protection against **infinite cycles**. Declaring a DLQ does not make RabbitMQ magically perform "three backoff retries".

Upgrading to this approach requires dedicated design: retry topology, a reliable attempt ledger, TTL queues or a delayed-message mechanism, and a terminal DLQ. Never rely **solely** on a publisher-supplied custom header to count attempts; even with `x-death`, understand broker-managed history and version caveats.

### 4.3. External Retry via Outbox/Job

When minutes/hours of delay, cross-system quotas, or stateful business workflows are required, persist a **retry job** in the database and schedule republishes. That requires locking, attempt tracking, idempotency, and confirms/returns just like a replay dispatcher.

**This lab picks in-listener retries for brief transient failures, followed by DLQ and manual replay for long or indeterminate failures.** Later extension sections compare queue-based retries and quorum queue delivery limits.

### 4.4. What Does "Max 4 Attempts" Mean?

`RetryTemplate.maxAttempts(4)` normally includes **the initial execution**:

| Attempt | Time Relative to Delivery | Assumed Outcome |
|---|---:|---|
| 1 | 0 ms | DB timeout |
| 2 | after ~200 ms | DB timeout |
| 3 | after ~400 ms more | DB timeout |
| 4 | after ~800 ms more | DB timeout; exhausted |

Backoffs in the example are 200/400/800 ms—three sleeps, not four. Actual timings vary due to scheduling, CPU, and callback latency.

**Important limitation:** the 4-attempt policy applies to **one invocation/delivery handled through `RetryTemplate`**. If the consumer crashes on attempt #3, the broker redelivers and the listener creates a fresh `RetryContext`, so total physical executions can exceed 4. Enforcing a **global cap across redeliveries** requires a durable attempt ledger, a broker delivery limit (where appropriate with quorum queues), or a stateful retry workflow.

## 5. Mini-Project Structure and Dependencies

One way to organize layers:

```text
src/main/java/com/example/orders/
  config/
    OrderTopology.java
    RetryAndListenerConfig.java
    PublisherSettings.java
  contract/
    OrderCommand.java
  ingress/
    OrderCommandListener.java
    OrderPublisher.java
  application/
    OrderCommandService.java
    TransientOrderException.java
    PermanentOrderException.java
  quarantine/
    QuarantinePullJob.java
    QuarantineArchiveService.java
    ReplayApprovalService.java
    ReplayDispatcher.java
  observability/
    OrderMetrics.java

src/main/resources/
  application.yml
  db/migration/V1__orders_and_quarantine.sql

src/test/java/com/example/orders/
  OrderRetryUnitTest.java
  OrderDlqIntegrationTest.java
  ReplayApprovalTest.java
  ReplayFailureWindowIT.java
```

This listing is a **reference project layout**, not files required to be created outside this assigned Markdown lesson.

Maven dependencies under the Spring Boot 3.x BOM:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.retry</groupId>
        <artifactId>spring-retry</artifactId>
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
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>rabbitmq</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>postgresql</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Depending on your BOM/Testcontainers version, you may also need the `junit-jupiter` module or Testcontainers integration starters. Avoid mixing Spring AMQP 3.x with Spring Framework 7.x dependencies simply by copying version numbers. Integration tests require real RabbitMQ and PostgreSQL in the test environment, not just mocked `RabbitTemplate`.

## 6. Initializing the Lab Environment

If you already have a broker and PostgreSQL instance, create a dedicated vhost/credential, database, and queues for this lab. If using Docker Compose (illustrative):

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    ports:
      - "5672:5672"
      - "15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: lab_orders
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_LAB_PASSWORD}
      RABBITMQ_DEFAULT_VHOST: /orders-lab
    volumes:
      - rabbit-data:/var/lib/rabbitmq

  postgres:
    image: postgres:16
    ports:
      - "5432:5432"
    environment:
      POSTGRES_DB: orders_lab
      POSTGRES_USER: lab_orders
      POSTGRES_PASSWORD: ${POSTGRES_LAB_PASSWORD}
    volumes:
      - pg-data:/var/lib/postgresql/data

volumes:
  rabbit-data:
  pg-data:
```

This example uses Compose environment substitution; learners must supply secret variables in their lab environment. **Never use production passwords or expose the Management UI to the Internet.** On shared machines or corporate networks, restrict host bindings and firewall ports rather than exposing them publicly.

Spring Boot application configuration:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /orders-lab
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
        max-concurrency: 2

  datasource:
    url: jdbc:postgresql://localhost:5432/orders_lab
    username: ${POSTGRES_USER}
    password: ${POSTGRES_PASSWORD}

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

In production, use Kubernetes Secrets/secret managers and TLS for protected connections. `max-concurrency` and `prefetch` values are merely starting points for experimentation; tune them by watching the DB pool and `unacked` depth.

## 7. Declaring Topology: Separating Main Queue and DLQ

Diagram:

```mermaid
flowchart LR
    P["RabbitTemplate"]
    EX["orders.commands.exchange (direct)"]
    Q["orders.commands.q (durable)"]
    C["@RabbitListener"]
    DLX["orders.commands.dlx (direct)"]
    DLQ["orders.commands.dlq (durable)"]
    P -->|"order.command"| EX --> Q --> C
    C -->|"reject(requeue=false)"| DLX -->|"orders.dead"| DLQ
```

Spring AMQP code:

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
public class OrderTopology {

    public static final String COMMAND_EXCHANGE =
            "orders.commands.exchange";
    public static final String COMMAND_KEY = "order.command";
    public static final String COMMAND_QUEUE =
            "orders.commands.q";

    public static final String DLX = "orders.commands.dlx";
    public static final String DEAD_KEY = "orders.dead";
    public static final String DLQ = "orders.commands.dlq";

    @Bean("orderCommandExchange")
    DirectExchange orderCommandExchange() {
        return new DirectExchange(COMMAND_EXCHANGE, true, false);
    }

    @Bean("orderDeadExchange")
    DirectExchange orderDeadExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean("orderCommandQueue")
    Queue orderCommandQueue() {
        return QueueBuilder.durable(COMMAND_QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean("orderDeadQueue")
    Queue orderDeadQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding orderCommandBinding(
            @Qualifier("orderCommandQueue") Queue queue,
            @Qualifier("orderCommandExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(COMMAND_KEY);
    }

    @Bean
    Binding orderDeadBinding(
            @Qualifier("orderDeadQueue") Queue queue,
            @Qualifier("orderDeadExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(DEAD_KEY);
    }
}
```

**Production note:** RabbitMQ recommends **policies** for DLX when operational adjustments may be needed without redeclaring queues with immutable arguments. Hardcoded queue arguments are used here for lab readability. On existing queues, changing incompatible arguments causes `PRECONDITION_FAILED`. Manage topology through IaC/permissions and test changes ahead of time.

### 7.1. What Sends a Message to the DLQ?

Given a primary queue with the DLX and binding above, dead-letter triggers include:

- Consumer `basic.reject` or `basic.nack` with `requeue=false`.
- Message TTL/expiration elapsed.
- Queue exceeded length limits per overflow policy.
- Queue-type-specific triggers, such as `delivery-limit` on quorum queues.

These are **broker mechanisms**—not every Java exception automatically creates a DLQ item. Java exceptions must be mapped by the listener container into the corresponding reject/nack.

### 7.2. Reliability Limits of Dead-Lettering

Broker dead-lettering **does not form a default atomic transaction between source and target queues** across all queue types and versions. For near-zero-loss requirements, review the RabbitMQ docs on **quorum queue at-least-once dead-lettering**, its prerequisites and version limits, or implement durable error storage at the application layer.

In the lab, after every failure test, **verify the DLQ actually received the message** rather than trusting annotations/queue arguments alone. If the DLX or binding is missing, a message rejected without requeue can vanish from the expected flow.

## 8. Data Contract: Business ID and Replay Metadata

Java record:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record OrderCommand(
        @NotBlank
        @Pattern(regexp = "[A-Za-z0-9:_-]{1,80}")
        String eventId,

        @NotBlank
        @Size(max = 80)
        String orderId,

        @NotBlank
        @Pattern(regexp = "CONFIRM|CANCEL")
        String action,

        @NotNull
        Integer schemaVersion
) {}
```

Inside the service, also validate `schemaVersion == 1`, tenant/authorization, and order state. `eventId` must remain stable across **broker redeliveries, retries, and replays**. Never mint a new event ID just to bypass a unique constraint; that opens the door to duplicate business execution.

### 8.1. Separating Three Types of IDs

| ID | Role | Changes on Replay? |
|---|---|---|
| `eventId` | Business command/event identity used for idempotency | **No** when replaying the same event |
| `publishAttemptId` | Publisher confirm correlation for one send to the broker | Yes |
| `replayRequestId` | Audit trail of an operator's replay decision | Yes, per approved decision |
| `quarantineId` | Record identifier for a stored dead-letter/error instance | Unchanged |
| `traceId` | Distributed tracing correlation for an observation flow | May start a new span/trace; keep linkage |

A true **replay** re-emits an unprocessed business event. If you must **modify command content** (e.g., fix an amount or `orderId`), issue a **new command with a new ID**, business approval, and a `supersedesEventId` link rather than silently editing the old payload under the same `eventId`.

### 8.2. Minimum Headers

```text
messageId = eventId
contentType = application/json
contentEncoding = UTF-8
deliveryMode = PERSISTENT
x-app-schema-version = 1
x-app-source = order-api
x-app-replay-request-id = <present only on replay>
x-app-replay-generation = <approved replay count>
```

Custom headers are untrusted data from publishers; never trust `x-app-source` or `x-app-replay-generation` alone for authorization or quota enforcement. **Permissions and replay quotas must live in a trusted approval store**, with headers serving correlation only. Never blindly copy `x-death`/retry headers from the DLQ onto a fresh publish.

## 9. Configuring a Confirm/Return-Aware Publisher

The producer sends controlled JSON bytes. Example:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate template;
    private final ObjectMapper mapper;

    public OrderPublisher(RabbitTemplate template, ObjectMapper mapper) {
        this.template = template;
        this.mapper = mapper;
    }

    public CorrelationData publish(OrderCommand command)
            throws JsonProcessingException {

        byte[] body = mapper.writeValueAsBytes(command);
        MessageProperties props = new MessageProperties();
        props.setMessageId(command.eventId());
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding(StandardCharsets.UTF_8.name());
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setHeader("x-app-schema-version", 1);

        CorrelationData correlation = new CorrelationData(
                command.eventId() + ":" + UUID.randomUUID());

        template.send(
                OrderTopology.COMMAND_EXCHANGE,
                OrderTopology.COMMAND_KEY,
                new Message(body, props),
                correlation);

        return correlation; // Broker confirm future, not business ACK.
    }
}
```

This is a simple lab producer. In production, losing connection right after calling `publish` leaves the outcome **unknown** even if the broker received the message. To avoid dropping events after a DB commit, use a **producer transactional outbox**, publisher confirms/returns, and reconciliation. Never place a direct publish side effect inside a DB transaction assuming RabbitMQ and the DB commit atomically.

### 9.1. Post-Publish Verification

```java
CorrelationData correlation = publisher.publish(command);

// Wait only in tests/jobs/workers with a bounded timeout;
// avoid blocking HTTP request threads indefinitely.
CorrelationData.Confirm confirm =
        correlation.getFuture().get(5, TimeUnit.SECONDS);

if (!confirm.isAck()) {
    throw new IllegalStateException("Broker NACK");
}
if (correlation.getReturned() != null) {
    throw new IllegalStateException("Publish unroutable");
}
```

`TimeUnit` comes from `java.util.concurrent`. All exceptions/timeouts must be classified and in-flight publishes bounded. `ACK + no return` does not prove the consumer committed; it is only a **minimum precondition** to consider the publish accepted by the intended topology.

## 10. Business Layer: Idempotency and Transactions

A consumer can receive and process a delivery more than once because:

- Producer timed out and resent.
- Broker redelivered when the channel/consumer died before ACK.
- An operator replayed the same event.
- A retry ran after a timeout with unknown side-effect state.

Therefore the transaction must check **whether the command ID was already processed** before applying side effects.

### 10.1. Minimal PostgreSQL Schema

```sql
CREATE TABLE processed_order_commands (
    event_id VARCHAR(80) PRIMARY KEY,
    order_id VARCHAR(80) NOT NULL,
    action VARCHAR(20) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE order_projection (
    order_id VARCHAR(80) PRIMARY KEY,
    last_action VARCHAR(20) NOT NULL,
    last_event_id VARCHAR(80) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### 10.2. Proper Transaction

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {
    private final JdbcTemplate jdbc;

    public OrderCommandService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean applyOnceAndCommit(OrderCommand cmd) {
        // PostgreSQL: unique eventId prevents double side effects.
        int inserted = jdbc.update("""
            INSERT INTO processed_order_commands(
                event_id, order_id, action)
            VALUES (?, ?, ?)
            ON CONFLICT (event_id) DO NOTHING
            """,
            cmd.eventId(), cmd.orderId(), cmd.action());

        if (inserted == 0) {
            return false; // Duplicate already committed in an earlier run.
        }

        // Demo projection: production needs state/version/authorization checks.
        jdbc.update("""
            INSERT INTO order_projection(
                order_id, last_action, last_event_id)
            VALUES (?, ?, ?)
            ON CONFLICT (order_id)
            DO UPDATE SET
                last_action = EXCLUDED.last_action,
                last_event_id = EXCLUDED.last_event_id,
                updated_at = now()
            """,
            cmd.orderId(), cmd.action(), cmd.eventId());

        return true;
    }
}
```

When invoked through the Spring transaction proxy, the inbox insert and projection update share **the same database transaction**. If updating the projection fails, inserting into `processed_order_commands` rolls back rather than leaving a false "processed" marker.

**Not yet production-complete:** this simple projection can reorder updates if multiple events for the same order run concurrently. Per-order ordering requires aggregate versions, checkpoints/optimistic locking, or sharded queues. If business logic triggers emails/payment HTTP calls after DB commit, use a separate **outbox/side-effect idempotency** pattern; a DB transaction does not cover HTTP calls.

### 10.3. Testing the Crash Window

```mermaid
sequenceDiagram
    autonumber
    participant Q as RabbitMQ
    participant C as Order consumer
    participant DB as PostgreSQL
    Q->>C: Deliver eventId=evt-001
    C->>DB: BEGIN; INSERT inbox; UPDATE order
    DB-->>C: COMMIT OK
    C--xQ: Process crash before ACK
    Q->>C: Redeliver evt-001
    C->>DB: INSERT inbox ON CONFLICT DO NOTHING
    DB-->>C: Duplicate, no side effect
    C-->>Q: ACK
```

**This is at-least-once delivery + idempotent processing**, not broker-guaranteed exactly-once delivery. Messages may be delivered multiple times, while transactional side effects apply at most once per event ID.

## 11. Failure Classification: What Should Be Retried?

Define two application-controlled exception hierarchies:

```java
public class TransientOrderException extends RuntimeException {
    public TransientOrderException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class PermanentOrderException extends RuntimeException {
    public PermanentOrderException(String message) {
        super(message);
    }
}
```

| Example | Class | Retried in Lab? | Explanation |
|---|---|---|---|
| Classified DB deadlock/lock timeout | Transient | Yes, max 4 attempts | Can recover after backoff |
| Brief partner API 503 | Transient | Yes, if operation is idempotent | Never blindly retry when remote outcome is unknown |
| Malformed JSON | Permanent | No | Broken bytes will not turn into valid JSON |
| Missing `eventId` / bad schema | Permanent | No | Contract violation |
| Unsupported action | Permanent | No | Retries cannot fix unsupported business semantics |
| Unauthorized tenant | Permanent/security | No | Never retry permission denials |
| Wrong DB password | Configuration/incident | Usually not fast-retried | Fix configuration and alert |
| Remote payment timeout after side effect | Unknown | Do not retry before reconciling | Payment may already have been charged |
| Already-processed duplicate | Success-idempotent | No | Safe to ACK with no side effect |
| Programming bug NPE | Unexpected | Never assume transient | Alert, quarantine/debug |

Never treat every `DataAccessException` as transient in all cases. Classify by **specific exception/driver cause and business semantics**. For remote API errors, besides status codes, verify whether the operation is idempotent.

## 12. RetryTemplate: Bounding Attempts and Backoff

### 12.1. Isolated Configuration for Testable Policy

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.support.RetryTemplate;

@Configuration
public class OrderRetryConfig {

    @Bean("orderRetryTemplate")
    RetryTemplate orderRetryTemplate() {
        return RetryTemplate.builder()
                .maxAttempts(4)
                .exponentialBackoff(200, 2.0, 2_000)
                .retryOn(TransientOrderException.class)
                .build();
    }
}
```

Semantics in Spring Retry 2.x:

- `maxAttempts(4)`: 1 initial try + up to 3 retries.
- `exponentialBackoff(200, 2.0, 2_000)`: initial wait 200 ms, multiplier 2, capped at 2 seconds.
- `retryOn(TransientOrderException.class)`: **only** failures classified as transient are retried under this policy.
- Retries run **within a single listener invocation**, without persisting attempt counts across restarts.
- Backoff sleeps on the consumer thread, consuming capacity. For long delays, use retry queues/outboxes instead of sleeping threads for minutes.

**Production check:** builder APIs and method names must match the Spring Retry version managed by your BOM. Older apps may configure `SimpleRetryPolicy`/`ExponentialBackOffPolicy` instead of the builder; the semantics remain bounding attempts and retrying only matching exception classes.

### 12.2. Tracking Attempt Count

`RetryTemplate.execute` passes a `RetryContext` with `getRetryCount()`, typically starting at 0 for the first invocation. Example inside the listener:

```java
retryTemplate.execute(context -> {
    int humanAttempt = context.getRetryCount() + 1;
    log.debug("Processing attempt {}", humanAttempt);
    orderService.applyOnceAndCommit(command);
    return null;
});
```

Never increment a custom `x-retry-count` header **only in RAM** and assume you have a durable retry count. If the consumer dies and the broker redelivers, a new `RetryContext` starts. Export `retryCount` in metrics tagged by error class, never attaching `eventId` as a metric label.

## 13. Listener: Validate → Bounded Retry → ACK or DLQ

### 13.1. Listener Factory

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderListenerConfig {

    @Bean("orderCommandListenerFactory")
    SimpleRabbitListenerContainerFactory factory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(10);

        // On unhandled failure, do not requeue infinitely.
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

**Spring `AcknowledgeMode.AUTO` is not RabbitMQ auto-ack.** The container sends ACK after the listener finishes normally; when the callback throws, it rejects/nacks per error policy. `defaultRequeueRejected(false)` maps unhandled exceptions to reject without requeue, so **a working DLX and monitoring are mandatory**. Never use this setting to hide failures without inspecting the DLQ.

### 13.2. Listener Receiving Raw Message to Validate Before Jackson

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import java.util.Set;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.retry.support.RetryTemplate;

@Component
public class OrderCommandListener {

    private final ObjectMapper mapper;
    private final Validator validator;
    private final RetryTemplate retry;
    private final OrderProcessingPort processingPort;

    public OrderCommandListener(
            ObjectMapper mapper,
            Validator validator,
            @Qualifier("orderRetryTemplate") RetryTemplate retry,
            OrderProcessingPort processingPort) {
        this.mapper = mapper;
        this.validator = validator;
        this.retry = retry;
        this.processingPort = processingPort;
    }

    @RabbitListener(
            id = "orderCommands",
            queues = OrderTopology.COMMAND_QUEUE,
            containerFactory = "orderCommandListenerFactory")
    public void onMessage(Message raw) {
        OrderCommand command = parseAndValidate(raw);

        try {
            retry.execute(context -> {
                processingPort.apply(command);
                return null;
            });
        } catch (TransientOrderException exhausted) {
            // After up to 4 attempts in this delivery.
            throw new AmqpRejectAndDontRequeueException(
                    "RETRY_EXHAUSTED", exhausted);
        } catch (PermanentOrderException permanent) {
            throw new AmqpRejectAndDontRequeueException(
                    "BUSINESS_PERMANENT", permanent);
        }
        // Normal return -> container ACKs after service commit.
    }

    private OrderCommand parseAndValidate(Message raw) {
        byte[] body = raw.getBody();

        if (body == null || body.length == 0
                || body.length > 64 * 1024) {
            throw new AmqpRejectAndDontRequeueException(
                    "INVALID_BODY_SIZE");
        }

        if (!MessageProperties.CONTENT_TYPE_JSON.equals(
                raw.getMessageProperties().getContentType())) {
            throw new AmqpRejectAndDontRequeueException(
                    "UNSUPPORTED_CONTENT_TYPE");
        }

        final OrderCommand command;
        try {
            command = mapper.readValue(body, OrderCommand.class);
        } catch (JsonProcessingException ex) {
            throw new AmqpRejectAndDontRequeueException(
                    "INVALID_JSON", ex);
        }

        Set<ConstraintViolation<OrderCommand>> violations =
                validator.validate(command);

        if (!violations.isEmpty()
                || command.schemaVersion() != 1) {
            throw new AmqpRejectAndDontRequeueException(
                    "INVALID_SCHEMA_OR_VALIDATION");
        }

        return command;
    }
}
```

Key takeaways:

- **Validation sits outside the retry block**: malformed bodies/schemas are rejected immediately without wasting four attempts.
- `RetryTemplate` retries only `TransientOrderException`. `OrderProcessingPort` in Section 13.4 translates transient DB exceptions into that type **after the service transaction rolls back**; never "retry every `RuntimeException`".
- After exhaustion, `AmqpRejectAndDontRequeueException` triggers reject without requeue, and the broker dead-letters when queue + DLX/binding are right.
- When `applyOnceAndCommit` returns normally, the Spring container sends AUTO ACK. On duplicate events, the service skips side effects and the listener still ACKs.
- `raw Message` allows inspecting body bytes before Jackson runs, though the RabbitMQ client has already buffered the message into the JVM; enforce oversized-payload limits earlier at broker/ingress boundaries too.
- `@NotNull` on `schemaVersion` ensures Bean Validation catches nulls before unboxing during comparison.
- `PermanentOrderException` represents a **post-parse** business error. The retry policy skips retrying it, and the listener maps it to reject without requeue.

**Note:** the snippet above is the lab core. Production needs parser constraints (JSON depth, string length), strict UTF-8 decoding if required by contract, header allowlists, tenant/authorization checks, and auditing. Never dump raw bodies containing sensitive data into exception messages.

### 13.3. Handling Transient DB Failures After Transaction Rollback

Example adapter classifying Spring DataAccess exceptions:

```java
import org.springframework.dao.TransientDataAccessException;

public void applyClassified(OrderCommand command) {
    try {
        orderService.applyOnceAndCommit(command);
    } catch (TransientDataAccessException ex) {
        throw new TransientOrderException(
                "TRANSIENT_DATABASE_FAILURE", ex);
    }
}
```

**Place the transaction boundary carefully:** if the enclosing method has `@Transactional` and an exception marks the transaction rollback-only, retrying **within the same transaction** cannot start a clean transaction. Here, `OrderCommandService.applyOnceAndCommit` is a `@Transactional` method invoked through the Spring proxy on every attempt; when an exception exits the proxy, that transaction rolls back before the next retry attempt starts.

The `applyClassified` snippet above only illustrates **where to translate exceptions**—do not keep both it and `OrderProcessingPort` from the next section. Section 13.2's listener already calls `processingPort.apply(command)`, so implement `OrderProcessingPort` per Section 13.4. **Never assume** `TransientDataAccessException` is retried automatically when the template only configures `retryOn(TransientOrderException.class)`; without mapping it, errors fall straight through to container error handling.

### 13.4. Implementing OrderProcessingPort to Retry Transient DB Errors

Isolate exception classification inside `OrderProcessingPort` and inject it into the listener instead of the service directly:

```java
import org.springframework.dao.TransientDataAccessException;
import org.springframework.stereotype.Component;

@Component
public class OrderProcessingPort {
    private final OrderCommandService service;

    public OrderProcessingPort(OrderCommandService service) {
        this.service = service;
    }

    public void apply(OrderCommand command) {
        try {
            service.applyOnceAndCommit(command);
        } catch (TransientDataAccessException ex) {
            throw new TransientOrderException(
                    "TRANSIENT_DB", ex);
        }
    }
}
```

`OrderCommandListener` in Section 13.2 injects `OrderProcessingPort` and calls `processingPort.apply(command)` inside the retry callback. Implement this bean **before running the listener** when assembling lab files; it completes the chain `@RabbitListener → RetryTemplate → OrderProcessingPort → @Transactional OrderCommandService`. Classification must sit outside the transaction proxy boundary.

## 14. Concrete Behavior for Each Message Type

| Test Input | Attempts per Lab Logic | Listener Outcome | Expected RabbitMQ Outcome |
|---|---:|---|---|
| Valid, DB succeeds | 1 | Normal return | ACK |
| Valid, duplicate `eventId` | 1 | No-op transaction | ACK |
| Malformed JSON | 0 business attempts | Reject without requeue | DLQ |
| Schema version = 2 | 0 business attempts | Reject without requeue | DLQ |
| Transient DB error twice then success | 3 | Normal return | ACK |
| Persistent transient DB error | 4 | Throws `RETRY_EXHAUSTED` | DLQ |
| Permanent business error | 1 | Reject without requeue | DLQ |
| App crash mid-retry | Not globally bounded | Channel closes, broker redelivers | May redeliver, increasing physical attempts |
| DB commit then crash before ACK | At least one new attempt | Duplicate no-op | ACK after redelivery |

**Tests must separate business method invocation counts from broker delivery counts.** One broker delivery can invoke DB logic three times; conversely, the broker can redeliver multiple times even with one attempt per delivery.

## 15. Inspecting the DLQ and Failure Metadata

After a message is dead-lettered:

- The source queue's `ready/unacked` drops.
- The DLQ's `ready` rises if it exists and routing succeeded.
- RabbitMQ may attach `x-death` or matching dead-letter metadata describing reason and origin.
- The message body **is still the original payload**, potentially containing PII/tokens or malicious input.

`x-death` is not a full business audit log; it reflects broker-specific dead-letter history and may collapse entries by queue/reason. Never treat `x-death.count` as a business event ID or a universal guarantee of "retried exactly N times".

### 15.1. A DLQ Is Not an Audited Archive Store

A queue named `.dlq` is still an ordinary RabbitMQ queue:

- It can be purged or deleted by admin actions.
- It can grow unbounded without capacity/retention limits.
- It can hold sensitive raw payloads needing ACLs, retention limits, and encryption.
- It can miss messages if the DLX/binding is wrong.
- If an automated consumer attaches, messages can be ACKed out of the DLQ and lost.

For critical flows, monitor DLQ depth, oldest message age (where supported), retry exhaustion, and storage pressure, and **separate DLQ consume permissions** from primary consumers.

### 15.2. Never Enable an Auto-Replay DLQ Consumer

Anti-pattern:

```java
@RabbitListener(queues = "orders.commands.dlq")
public void autoReplay(Message deadMessage) {
    rabbitTemplate.send(
            OrderTopology.COMMAND_EXCHANGE,
            OrderTopology.COMMAND_KEY,
            deadMessage);
}
```

If the underlying fault is unfixed, the message goes straight back to the source queue, fails again, and re-enters the DLQ—creating a **hot loop**. It also risks losing messages if the DLQ consumer ACKs before the new publish is confirmed by the broker. And copying raw `x-death`/headers from a dead-lettered message is poor metadata hygiene.

**Never use this pattern in production.** The next sections build an approval-gated replay path backed by an outbox.

## 16. Why Replaying Directly from the DLQ Is Dangerous

A RabbitMQ queue does not support **random access by event ID** like an indexed database. A command saying "replay `eventId=evt-2026-0001`" cannot seek to that message among thousands in the DLQ. Using `basicGet` sequentially pulls the next queued message, which may not be the one an operator approved.

Furthermore, a naive direct replay:

```text
basicGet(DLQ, autoAck=true)
  -> immediately acknowledged out of DLQ
  -> republish fails on network error
  -> original copy is gone from DLQ
```

is unsafe. Even with manual ACK:

```text
basicGet(DLQ, autoAck=false)
  -> publish to source
  -> broker confirm ACK
  -> crash before DLQ ACK
```

After the crash, the original DLQ delivery returns; both the source publish and the DLQ copy exist, causing a **duplicate**. That failure window cannot be eliminated merely by reordering two calls across **two independent resources**.

**This lesson's solution:** never pick and replay ad hoc directly off the queue. Instead, **archive DLQ messages into an indexed quarantine database**, decouple operator approval from publishing, and drive publishing through a **durable replay outbox**. End-to-end correctness relies on consumer idempotency.

## 17. Designing the Quarantine Store

The Quarantine Store persists the **raw body** and minimal metadata; do not require the body to be valid JSON because the DLQ can contain unparseable payloads.

Minimal schema:

```sql
CREATE TABLE quarantine_messages (
    quarantine_id UUID PRIMARY KEY,
    event_id VARCHAR(80),
    message_id VARCHAR(120),
    source_queue VARCHAR(200) NOT NULL,
    original_exchange VARCHAR(200),
    original_routing_key VARCHAR(200),
    raw_body BYTEA NOT NULL,
    body_sha256 CHAR(64) NOT NULL,
    content_type VARCHAR(100),
    error_class VARCHAR(80),
    status VARCHAR(30) NOT NULL DEFAULT 'NEEDS_REVIEW',
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    archive_delivery_count INTEGER NOT NULL DEFAULT 1,
    reviewed_at TIMESTAMPTZ,
    reviewed_by VARCHAR(120),
    review_ticket VARCHAR(120)
);

CREATE INDEX idx_quarantine_event_id
    ON quarantine_messages(event_id);

CREATE INDEX idx_quarantine_status_created
    ON quarantine_messages(status, first_seen_at);
```

Quarantined bodies may contain untrusted or sensitive data. Production must add:

- Encryption-at-rest, size limits, role-based access control, and payload-read audit logs.
- Retention, backup, and purge policies compliant with privacy rules.
- Separation of raw payloads from list views; operators see **sanitized metadata** unless authorized to view details.
- Encrypted object storage with a pointer, checksum, and access policy if payloads are unsafe or too large for the DB.
- Never allow downloading raw payloads in a way that executes scripts/links from untrusted content.

### 17.1. Idempotency in the Archive Step

If archiving commits yet the worker crashes before ACKing the DLQ, the broker redelivers the same DLQ message. Quarantine archiving must **deduplicate on a durable dead-letter identity** or a stable ID stamped at ingress.

In our system, producers require **`messageId/eventId`**, yet broken messages can lack an ID. Therefore **do not make `eventId` alone the primary key for the whole DLQ**, and do not treat a SHA-256 of the body as a unique business identity: two separate events can share identical bodies.

A production solution stamps a unique **`ingressDeliveryId`** at a controlled ingress boundary before publishing, preserving it in messages and quarantine. For legacy messages without IDs, define a policy rather than collapsing identical-body events automatically. In the lab, check for a valid `messageId` and flag `IDENTITY_MISSING` for manual review instead of claiming safe deduplication.

## 18. Quarantine Pull Job: Never Remove from DLQ Before Commit

We use an **operator-triggered maintenance job**, not an unbounded loop draining every DLQ message. Each run pulls at most **one** message, saves it to the DB, and ACKs the DLQ delivery **after the transaction commits**.

### 18.1. `RabbitTemplate.execute` + `basicGet(false)` Pattern

```java
import com.rabbitmq.client.GetResponse;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class QuarantinePullJob {
    private final RabbitTemplate rabbitTemplate;
    private final QuarantineArchiveService archive;

    public QuarantinePullJob(
            RabbitTemplate rabbitTemplate,
            QuarantineArchiveService archive) {
        this.rabbitTemplate = rabbitTemplate;
        this.archive = archive;
    }

    public boolean pullOne() {
        Boolean success = rabbitTemplate.execute(channel -> {
            // autoAck=false: broker keeps delivery unacked.
            GetResponse delivery =
                    channel.basicGet(OrderTopology.DLQ, false);

            if (delivery == null) {
                return false;
            }

            long tag = delivery.getEnvelope().getDeliveryTag();

            try {
                // Service on another bean; @Transactional commits
                // before returning.
                archive.storeCommitted(
                        delivery.getBody(),
                        delivery.getProps(),
                        delivery.getEnvelope());

                // ACK DLQ only after durable archive commits.
                channel.basicAck(tag, false);
                return true;
            } catch (RuntimeException ex) {
                // Return to DLQ, then stop job and alert operator.
                // Never tight-loop pullOne() when DB is failing.
                channel.basicNack(tag, false, true);
                throw ex;
            }
        });

        return Boolean.TRUE.equals(success);
    }
}
```

**Why this is safer than auto-ACK:** `QuarantineArchiveService.storeCommitted` lives on a **separate Spring bean**, executes `@Transactional` via proxy, and returns only after DB commit. If ACK throws `IOException` or the process crashes after commit, the DLQ message redelivers, so the archive must deduplicate/reconcile cleanly. Using `RabbitTemplate.execute` keeps `basicGet` and `basicAck` on the **same channel**; never take a `deliveryTag` on one channel and ACK it on another.

This is a **lab pattern**, not a complete production admin tool. Pulling via `basicGet` from a DLQ in production requires authorization, rate limiting, observability, and locking/ownership so multiple maintenance jobs do not collide. When `basicNack(requeue=true)` runs, calling the job in a tight loop while the archive DB is down causes a hot loop; the job must **stop and alert**.

### 18.2. Archive Interface and Transaction

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Envelope;

public interface QuarantineArchiveService {
    void storeCommitted(
            byte[] body,
            AMQP.BasicProperties properties,
            Envelope envelope);
}
```

An implementation runs inside a **transaction**:

```java
@Service
class JdbcQuarantineArchiveService
        implements QuarantineArchiveService {

    private final QuarantineRepository repository;

    JdbcQuarantineArchiveService(QuarantineRepository repository) {
        this.repository = repository;
    }

    @Override
    @Transactional
    public void storeCommitted(
            byte[] body,
            AMQP.BasicProperties props,
            Envelope envelope) {

        // 1. Validate body/metadata bounds and compute checksum.
        // 2. Resolve archive identity per trusted policy.
        // 3. INSERT or deduplicate on the designed stable key.
        // 4. Persist eventId, original exchange/routing,
        //    raw bytes, and audit metadata.
        // 5. Return only after transactional proxy commits.
        repository.persistSafely(body, props, envelope);
    }
}
```

This is a **Java architectural sketch**; you must add Spring imports, define `QuarantineRepository`, and implement it against your real schema. Do not copy-paste it as a complete service without defining **archive identity**, encryption, retention, and SQL locking.

### 18.3. Archiving Is Not Replaying

`pullOne()` succeeding only means **one DLQ delivery was durably saved into the Quarantine Store and ACKed**. It **does not schedule a replay**; the default status stays `NEEDS_REVIEW`. This boundary keeps uninvestigated messages from bouncing back into the main queue.

## 19. Operator Approval: Who Can Authorize a Replay?

A `NEEDS_REVIEW` record goes through review:

1. Identify the root cause (schema, DB, permissions, bug, business invariant).
2. Confirm the root cause is fixed or a safe handling plan exists.
3. Verify the event has not already committed in the DB—or if it has, confirm replay produces an **idempotent no-op**.
4. Verify the raw payload still satisfies the contract/version; never deserialize arbitrary type headers or Java-serialized objects.
5. Assess impact on money, orders, external APIs, and event ordering.
6. Select the destination from an **application-owned allowlist**, never from an arbitrary message header.
7. Check replay quotas and cooldowns; prepare a rollback/runbook.
8. Record operator identity, approval ticket, reason, and timestamp.
9. Insert an approved replay request into the outbox inside a DB transaction.
10. Allow only the dispatcher to publish to the processing exchange.

### 19.1. Decision Matrix

| Quarantine Reason | Precondition Before Replay | Outcome |
|---|---|---|
| DB outage, code unchanged | DB recovered, event not yet committed | Eligible for replay |
| Corrupted JSON | Cannot silently fix old body during replay | Do not replay verbatim; issue a new command via business flow |
| Older schema version | Tested compatible converter or valid migration exists | Eligible if contract verified |
| Unauthorized tenant | No evidence of newly granted permission | **Deny replay** |
| Event already committed previously | Verified against DB | Usually unnecessary; if replayed for audit, must be idempotent |
| External payment outcome unknown | Reconciled with payment provider by idempotency key | Replay only once proven safe |
| Bug fixed in new deployment | Proven by integration test | Eligible in small batches |
| Event depends on another event | Ordering and aggregate version verified | Replay only in approved sequence |

**Never authorize replay via `x-app-approved=true` on a message.** Any publisher allowed to set headers could bypass controls. Approvals must reside in a trusted database/identity provider.

### 19.2. Access Controls

- Only `REPLAY_REVIEWER` can inspect metadata and approve/reject.
- Sensitive operations require **two-person approval** (four-eyes principle).
- `REPLAY_DISPATCHER` can only read the outbox and publish to allowlisted exchanges.
- Primary workers only consume the main queue and lack permissions to browse DLQ/Quarantine Store.
- Audit all raw-payload reads, approvals, cancellations, dispatches, dispatch retries, and quota changes.

## 20. Replay Store and Outbox: Two Tables to Keep Distinct

Reference schema:

```sql
CREATE TABLE replay_requests (
    replay_request_id UUID PRIMARY KEY,
    quarantine_id UUID NOT NULL
        REFERENCES quarantine_messages(quarantine_id),
    requested_by VARCHAR(120) NOT NULL,
    approved_by VARCHAR(120) NOT NULL,
    approval_ticket VARCHAR(120) NOT NULL,
    reason TEXT NOT NULL,
    replay_generation INTEGER NOT NULL,
    status VARCHAR(30) NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    approved_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_replay_generation
        UNIQUE (quarantine_id, replay_generation)
);

CREATE TABLE replay_outbox (
    outbox_id UUID PRIMARY KEY,
    replay_request_id UUID NOT NULL UNIQUE
        REFERENCES replay_requests(replay_request_id),
    event_id VARCHAR(80) NOT NULL,
    destination_exchange VARCHAR(200) NOT NULL,
    destination_routing_key VARCHAR(200) NOT NULL,
    payload BYTEA NOT NULL,
    content_type VARCHAR(100) NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    dispatch_attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    locked_until TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    last_outcome VARCHAR(60),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_replay_outbox_pending
    ON replay_outbox(status, next_attempt_at);
```

### 20.1. Why Create Request and Outbox in One Transaction?

An approval must not simply flip a status and call `RabbitTemplate` mid-transaction:

```text
BEGIN
mark quarantine APPROVED
RabbitTemplate.publish(...)
COMMIT
```

If the broker publish succeeds and the DB rolls back, an event replays **with no committed approval**. If the DB commits and the JVM crashes before publishing, an approval exists yet the message **was never sent**.

Safer design:

```text
BEGIN
SELECT quarantine row FOR UPDATE
validate approval, quota, contract, authorization
INSERT replay_requests (...)
INSERT replay_outbox (..., status=PENDING)
COMMIT

Independent dispatcher:
  read PENDING rows with lease
  publish message
  await confirm + return outcome
  mark SENT (with audit)
```

This **does not create cross-system atomicity between RabbitMQ and PostgreSQL**, yet guarantees a durable record to resume dispatching and detect pending/unknown publishes. Duplicates after crashes can still occur; consumers must be idempotent.

### 20.2. Approval Pseudocode

```java
@Transactional
public UUID approveReplay(
        UUID quarantineId,
        String operator,
        String ticket) {

    QuarantineRecord q = repository.lockForUpdate(quarantineId);
    authorization.requireRole(operator, "REPLAY_REVIEWER");

    policy.requireReplayedEventIsSafe(q);
    policy.requireReasonResolved(q);
    policy.requireQuotaAvailable(q);
    policy.requireAllowedDestination(
            OrderTopology.COMMAND_EXCHANGE,
            OrderTopology.COMMAND_KEY);

    int generation = repository.nextGeneration(q.id());

    UUID requestId = UUID.randomUUID();

    repository.insertReplayRequest(
            requestId, q.id(), operator, ticket, generation);

    repository.insertReplayOutbox(
            UUID.randomUUID(),
            requestId,
            q.eventId(),
            OrderTopology.COMMAND_EXCHANGE,
            OrderTopology.COMMAND_KEY,
            q.rawBody(),
            "application/json");

    return requestId;
}
```

This is **Java-style pseudocode**, not a standalone compilable class: `QuarantineRecord`, `repository`, `authorization`, and `policy` are abstractions for learners to implement. In two-person approval systems, persist and verify two distinct identities; never allow the same `operator` as both requester and approver.

**Crucial race-condition guard:** `nextGeneration` must be protected by the row lock and unique constraint, never by an unlocked `MAX(generation)+1` across concurrent transactions. If two requests race, only one can win that generation number.

### 20.3. Distinguishing Statuses

| Status | Meaning |
|---|---|
| `NEEDS_REVIEW` | Quarantine record awaiting investigation |
| `REJECTED` | Not permitted to replay |
| `APPROVED` | Valid approval and outbox row created |
| `PENDING` | Outbox row awaiting dispatch |
| `IN_PROGRESS` | Dispatcher holds lease; may crash |
| `PUBLISHED` | Broker confirmed ACK with no return per contract |
| `UNKNOWN` | Timed out or outcome indeterminate |
| `FAILED_PERMANENT` | Unroutable/invalid config; needs human intervention |
| `CONSUMED` | Business logic committed (if a separate receipt mechanism exists) |

Never label outbox `PUBLISHED` as `CONSUMED`. Broker confirm ACK does not prove the listener received or processed the replay.

## 21. Replay Dispatcher: Checking Both Confirms and Returns

The dispatcher processes **committed** outbox rows. It never scans the DLQ directly and never relies on an open HTTP request.

### 21.1. Claim/Lease Query

In PostgreSQL:

```sql
SELECT outbox_id
FROM replay_outbox
WHERE status IN ('PENDING', 'UNKNOWN')
  AND (next_attempt_at IS NULL OR next_attempt_at <= now())
  AND (locked_until IS NULL OR locked_until <= now())
ORDER BY created_at
FOR UPDATE SKIP LOCKED
LIMIT 10;
```

This is **part of the claim transaction** and does not set status/lease on its own. A worker must update `status=IN_PROGRESS` and `locked_until` inside the same transaction before releasing locks, and then publish outside the claim transaction.

When multiple workers compete, enforce atomic claims and lease-owner fencing so a slow dispatcher cannot overwrite a newer worker's status. When a lease expires, the prior publish outcome is unknown, so retrying still carries duplicate risk. **Never delete rows on timeout.**

### 21.2. Publisher Code for One Outbox Record

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class ReplayPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ReplayPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public ReplayPublishResult send(ReplayOutboxRow row)
            throws Exception {

        // Reject arbitrary exchange/routing keys taken from DLQ headers.
        if (!OrderTopology.COMMAND_EXCHANGE.equals(
                row.destinationExchange())
                || !OrderTopology.COMMAND_KEY.equals(
                        row.destinationRoutingKey())) {
            return ReplayPublishResult.FORBIDDEN_DESTINATION;
        }

        MessageProperties props = new MessageProperties();
        props.setMessageId(row.eventId());
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding(StandardCharsets.UTF_8.name());
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setHeader(
                "x-app-replay-request-id",
                row.replayRequestId().toString());
        props.setHeader(
                "x-app-replay-generation",
                row.replayGeneration());

        CorrelationData correlation = new CorrelationData(
                row.outboxId() + ":" + UUID.randomUUID());

        rabbitTemplate.send(
                row.destinationExchange(),
                row.destinationRoutingKey(),
                new Message(row.payload(), props),
                correlation);

        try {
            var confirm = correlation.getFuture()
                    .get(5, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                return ReplayPublishResult.BROKER_NACK;
            }
            if (correlation.getReturned() != null) {
                return ReplayPublishResult.UNROUTABLE;
            }

            return ReplayPublishResult.CONFIRMED;
        } catch (TimeoutException ex) {
            return ReplayPublishResult.UNKNOWN;
        }
    }
}

enum ReplayPublishResult {
    CONFIRMED,
    BROKER_NACK,
    UNROUTABLE,
    UNKNOWN,
    FORBIDDEN_DESTINATION
}
```

`ReplayOutboxRow` is an immutable repository DTO you implement containing at least `outboxId`, `replayRequestId`, `replayGeneration`, `eventId`, `destinationExchange`, `destinationRoutingKey`, and `payload`. Never swallow `InterruptedException`; restore the interrupt flag and preserve outbox state.

**This is a single-message publish adapter**, not the entire dispatcher. The dispatcher still needs:

- Proper claim/lease transactions.
- Timeouts, backoff, and attempt limits.
- Persisting outcomes keyed by lease owner to block stale updates.
- Never retrying `FORBIDDEN_DESTINATION` or `UNROUTABLE` as transient errors.
- Retaining `UNKNOWN` rows for retry/reconciliation using the same business `eventId` to block duplicates.
- Monitoring pending rows, stuck leases, and operator approvals.
- Marking `PUBLISHED` only after confirm ACK and checking `returned`.

### 21.3. Why Can't Every Duplicate Be Eliminated?

Consider this timeline:

```mermaid
sequenceDiagram
    autonumber
    participant DB as Replay Outbox DB
    participant D as Dispatcher
    participant B as RabbitMQ
    participant C as Order consumer
    D->>DB: Claim PENDING row
    D->>B: Publish eventId=evt-001
    B-->>D: Confirm ACK
    D--xDB: Crash before mark PUBLISHED
    D->>DB: New worker reclaims stale lease
    D->>B: Publish same eventId=evt-001 again
    B->>C: First copy
    B->>C: Second copy
    C->>C: Inbox unique eventId prevents duplicate side effect
```

There is **no atomic transaction spanning RabbitMQ publish and PostgreSQL outbox update**. Thus the system uses **at-least-once publication**, accepts duplicate deliveries, and relies on an **idempotent consumer**. That is a verifiable engineering design, not a false promise of exactly-once delivery.

## 22. Never Replay a Bad Message Back Into an Unchanged Consumer

Permanent errors like malformed JSON or an old schema are not solved by "trying more times":

```text
Bad payload -> DLQ -> replay -> same parse failure -> DLQ -> replay -> ...
```

To prevent loops:

1. Replay policy must verify the **root cause is resolved**.
2. Enforce a **maximum replay generation** in the Quarantine Store (e.g., 2), never trusting client headers.
3. Record **each replay** with a distinct `replayRequestId` and outbox row.
4. Apply a minimum cooldown between replays for prolonged transient issues.
5. Halt automatically if DLQ depth or error rates spike after a batch.
6. When schemas are incompatible, use a tested migration tool to emit a **new command** (with new approval) rather than silently altering the original.
7. If an already-committed event is replayed, the consumer hits its inbox unique constraint and returns a no-op success.

### 22.1. When the Original Event Failed Authorization

If `tenantId` was originally invalid, an operator having replay permission **does not grant that tenant permission**. Re-check business authorization against a trusted identity source instead of trusting replay headers. For financial commands, add an external state reconciliation check before replaying.

### 22.2. Replaying After a Bug Fix: Keep or Change the ID?

| Situation | Approach |
|---|---|
| Consumer bug prevented a valid event from committing | Replay with the same `eventId` after the fix |
| DB timeout rolled back the transaction | Replay with the same `eventId` |
| Consumer committed then ACK failed | Safe to replay with the same `eventId`; inbox ensures no-op |
| Payload held a wrong amount due to a producer bug | Issue a **new correction command** via business workflow |
| Legacy schema event needs upgrading | Migrate with audited schema versioning; decide whether to keep ID or issue a new command by semantics |
| Event already triggered a non-idempotent external side effect | Reconcile before taking any action |

Never use "replay" as an informal shortcut to patch business data outside proper workflows.

## 23. Rate, Volume, and Time Limits on Replays

Even with valid approvals, replaying 50,000 messages at once can overwhelm consumers/DBs and starve live traffic.

A replay batch should track:

- **Batch ID**, ticket, approver, total message count, and destination.
- Max messages/second and max concurrent in-flight publish confirmations.
- Circuit-breaker thresholds if DB pool wait, p99 event-to-commit latency, or consumer DLQ rate exceeds limits.
- Dedicated dispatcher retry backoff/limits separate from the listener's 4 attempts.
- Pause/kill switch and resumption from `PENDING` outbox rows.
- A canary of 10–100 messages before large runs.
- Dashboards separating **live** vs. **replay** traffic.
- Post-batch checks on queue depth/drain time and downstream capacity.
- Auditing every replay request outcome.

Illustrative policy configuration:

```yaml
app:
  replay:
    enabled: false
    max-generation: 2
    batch-size: 20
    max-publishes-per-second: 10
    max-in-flight-confirms: 20
    max-dispatch-attempts: 5
    confirm-timeout: 5s
    stop-if-dlq-rate-per-minute-exceeds: 30
```

This is **custom application configuration**; Spring Boot/RabbitMQ do not interpret `app.replay.*` unless you bind `@ConfigurationProperties` and enforce them in code. Do not copy this YAML and assume rate limiting works automatically.

### 23.1. Why `max-generation` in a Header Is Not Enough

Header `x-app-replay-generation=1` can be spoofed or altered by another publisher. If you check only the header, someone can reset it to 0. Quotas must be enforced in the database **`replay_requests`** table with unique constraints and authorization; headers are for tracing only.

## 24. Retries, DLQs, and Replays: Impact on Ordering

When business logic requires commands for the same order to execute in order, retries/replays can break expectations:

```text
ord-1024 v1 -> fails -> DLQ
ord-1024 v2 -> succeeds
operator replays v1 hours later
```

If the consumer applies v1 without version checks, state can **regress to stale data**.

Mitigation strategies:

| Requirement | Control Mechanism |
|---|---|
| No strict ordering needed | Idempotent handlers, fits competing consumers |
| Per-order ordering | Route consistent key to sharded queues or Single Active Consumer per shard |
| Versioned state | Validate `version == currentVersion + 1` inside the transaction |
| Replaying older events | Check version/checkpoint; ignore stale events |
| Preserving slot during retry | Use in-process retries or domain-specific ordering mechanisms |
| Global strict order | Limit concurrency; throughput is bounded |

**Replaying with the same `eventId` does not guarantee ordering.** Idempotency only prevents duplicating **one event**, whereas ordering/version checks stop **an older event from overwriting a newer event**.

## 25. Using Quorum Queue `delivery-limit`

RabbitMQ quorum queues offer a **`delivery-limit`** to dead-letter or drop messages exceeding redelivery thresholds per configuration. It is a **broker-side** redelivery cap, not a replacement for Spring `RetryTemplate`:

- Spring `RetryTemplate` re-runs the method **within one delivery**; the broker does not see each Java attempt as a separate delivery.
- Broker `delivery-limit` governs **quorum queue** delivery/redelivery semantics.
- When a message exceeds `delivery-limit`, ensure a DLX/binding exists to keep it rather than dropping it.
- Behavior, defaults, delivery-count rules, and configuration vary across RabbitMQ versions; consult docs for your exact version.
- Quorum queues have different replication/I/O costs than classic queues; benchmark against your durability needs.

**Never multiply blindly: "`maxAttempts=4 × delivery-limit=5` equals exactly 20 tries".** Crashes, requeues, consumer cancellations, exceptions, and broker rules alter actual counts; enforcing a **global business attempt cap** requires a durable ledger with explicit attempt definitions.

## 26. TTL/DLX Retry Queues: Extension Design

If you need 5-second, 30-second, or 2-minute backoffs without tying up consumer threads, use retry queues:

```text
orders.work
  -> orders.retry.5s  --TTL--> orders.work
  -> orders.retry.30s --TTL--> orders.work
  -> orders.retry.2m  --TTL--> orders.work
  -> orders.dead
```

To make this work, the app needs a **retry router** choosing the next retry queue from a durable attempt state, publishing with confirms, and safely ACKing the original delivery. Do not just declare three TTL queues and expect the broker to know which queue a message belongs in on its second failure.

### 26.1. TTL Queue Example

```java
@Bean
Queue retryFiveSecondsQueue() {
    return QueueBuilder.durable("orders.retry.5s")
            .ttl(5_000)
            .deadLetterExchange(OrderTopology.COMMAND_EXCHANGE)
            .deadLetterRoutingKey(OrderTopology.COMMAND_KEY)
            .build();
}
```

Production use also requires exchanges/bindings routing **into** the retry queues, per-attempt routing policies, a terminal DLQ, and monitoring. TTL is an **expiration bound**, not a millisecond-accurate scheduler: messages can remain queued longer due to queue semantics, operational lag, and queue type.

### 26.2. Controlling Risks When a Retry Router Republishes

If a consumer receives an event, publishes to a retry queue, and ACKs the original:

- Publish fails yet consumer ACKs original → **lost message**.
- Publish succeeds yet consumer crashes before ACKing original → **possible duplicate**.
- Tampered retry headers → loop/quota bypass.

Use publisher confirms/returns, an outbox or suitable at-least-once pattern, a stable business event ID, and a durable attempt ledger to bound failures. **Never promise an atomic move** across two queues via separate publish and ACK calls.

## 27. Metrics and Tracing Must Separate Retries from Replays

Minimum dashboard:

| Metric | Source | Purpose |
|---|---|---|
| `orders_consumer_deliveries_total` | Listener | Delivery callbacks received |
| `orders_consumer_attempts_total` | Retry callback | Business attempts |
| `orders_business_commits_total` | Service/DB | New events committed |
| `orders_duplicates_total` | Inbox check | Duplicate events skipped |
| `orders_retry_exhausted_total` | Listener | Retries exhausted within a delivery |
| `orders_permanent_rejects_total` | Listener | Permanent invalid inputs |
| `rabbitmq_queue_messages_ready` | Matching RabbitMQ metric | Queue backlog |
| `orders_dlq_ready` | Broker dashboard | Messages currently sitting in DLQ |
| `orders_quarantine_archived_total` | Archive job | DLQ messages persisted to DB |
| `orders_replay_approved_total` | Approval service | Approved replay requests |
| `orders_replay_dispatch_total{outcome=...}` | Dispatcher | Confirmed, returned, NACK, unknown |
| `orders_replay_inflight` | Outbox leases | Detect stuck dispatchers |
| `orders_dlq_rate` | Broker/consumer | Detect replay loops |
| `orders_event_to_commit_seconds` | App trace/metrics | End-to-end SLO |

Exact RabbitMQ metric names depend on broker version/exporter and per-queue scraping configuration; inspect the scrape endpoint before writing alerts. Metric labels must stay **low-cardinality** (`queue`, `outcome`, `error_class`). Never put `eventId`, `orderId`, or `replayRequestId` into Prometheus labels; keep detailed IDs in structured logs/traces with appropriate sampling and access controls.

### 27.1. Investigable Log Pattern

```text
action=ORDER_RETRY_ATTEMPT
eventId=evt-2026-0001
deliveryAttempt=3
queue=orders.commands.q
errorClass=TRANSIENT_DB
elapsedMs=812

action=ORDER_RETRY_EXHAUSTED
eventId=evt-2026-0001
outcome=REJECT_NO_REQUEUE

action=QUARANTINE_ARCHIVED
quarantineId=q-123
eventId=evt-2026-0001
bodySha256=...

action=REPLAY_APPROVED
replayRequestId=r-456
ticket=INC-2026-77
operator=ops-reviewer
generation=1

action=REPLAY_CONFIRMED
replayRequestId=r-456
publishAttemptId=...
outcome=CONFIRMED_NOT_RETURNED
```

This shows **log field patterns**, not real values. Never log raw payloads or sensitive info; protect `operator`/`ticket` per audit policy.

## 28. Layered Testing Strategy

### 28.1. Unit Testing the Retry Policy

Mockito and JUnit 5 suffice to verify a callback failing transiently twice then succeeding:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.retry.support.RetryTemplate;

class OrderRetryPolicyTest {

    private final RetryTemplate retry = RetryTemplate.builder()
            .maxAttempts(4)
            .fixedBackoff(1)
            .retryOn(TransientOrderException.class)
            .build();

    @Test
    void succeedsAfterTwoTransientFailures() {
        AtomicInteger attempts = new AtomicInteger();

        String result = retry.execute(context -> {
            int attempt = attempts.incrementAndGet();

            if (attempt <= 2) {
                throw new TransientOrderException(
                        "temporary", null);
            }
            return "COMMITTED";
        });

        assertEquals("COMMITTED", result);
        assertEquals(3, attempts.get());
    }

    @Test
    void doesNotRetryPermanentFailure() {
        AtomicInteger attempts = new AtomicInteger();

        org.junit.jupiter.api.Assertions.assertThrows(
                PermanentOrderException.class,
                () -> retry.execute(context -> {
                    attempts.incrementAndGet();
                    throw new PermanentOrderException("invalid");
                }));

        assertEquals(1, attempts.get());
    }

    @Test
    void exhaustsAfterFourTransientAttempts() {
        AtomicInteger attempts = new AtomicInteger();

        org.junit.jupiter.api.Assertions.assertThrows(
                TransientOrderException.class,
                () -> retry.execute(context -> {
                    attempts.incrementAndGet();
                    throw new TransientOrderException(
                            "still unavailable", null);
                }));

        assertEquals(4, attempts.get());
    }
}
```

`fixedBackoff(1)` is only for fast unit tests, not production. This test verifies `RetryTemplate` policy, **not** that RabbitMQ dead-lettered the message.

### 28.2. Unit Testing Listener Rejection of Invalid JSON

Build a `Message` with `contentType=application/json` and body `{broken`. Mock the service, invoke the listener directly, and assert:

- `AmqpRejectAndDontRequeueException`.
- `OrderProcessingPort` was never called.
- Zero business attempts occurred.
- Full body was not logged.

For stricter JSON validation tests, add Jackson parser constraints on a dedicated mapper.

### 28.3. DLQ Integration Tests Require a Real Broker

Mockito `verify(rabbitTemplate)` knows nothing about real queues, bindings, or consumer ACKs. Use real RabbitMQ or Testcontainers with an isolated namespace/queues:

1. Declare source exchange, primary queue with DLX, DLQ, and bindings.
2. Start the real Spring AMQP listener.
3. Publish a valid command; wait for DB commit and queue drain.
4. Publish malformed JSON; wait for the DLQ copy.
5. Publish an event where the processing port fails transiently 4 times; verify DLQ.
6. Publish an event failing transiently twice then succeeding; verify it stays out of the DLQ.
7. Inspect `x-death` metadata and error metrics per broker version.
8. Intentionally misconfigure DLX on a **test** broker to verify DLQ delivery cannot be assumed when routing is broken.
9. Test DB commit followed by consumer crash before ACK; verify duplicate no-op.

### 28.4. Illustrative Testcontainers Skeleton

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrderDlqIntegrationTest {

    @Container
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:4-management");

    @DynamicPropertySource
    static void rabbitConfig(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }

    @Test
    void invalidMessageEventuallyAppearsInDlq() {
        // 1. Use real RabbitTemplate to publish malformed JSON.
        // 2. Use Awaitility/bounded polling to check DLQ for the message.
        // 3. Assert the listener did not commit to the DB.
        // 4. Clean up the test queue after verification.
    }
}
```

This is a **test skeleton**, not a full test; add PostgreSQL Testcontainers/DataSource, Spring context beans, topology, assertions, and Awaitility. Newer Testcontainers versions may change package/artifact/method names; check your version's docs and BOM. Never run integration tests against production brokers/queues.

### 28.5. Approval and Outbox Tests

Key test cases:

| Case | Action | Expected |
|---|---|---|
| No approval | Dispatcher scans quarantine | No publish |
| Insufficient operator permission | Call approve | Rejected; no outbox row created |
| Generation quota exceeded | Call approve | Rejected |
| Schema still unfixed | Call approve | Rejected |
| Two operators race on same generation | Two concurrent approve transactions | Only one valid record succeeds |
| Valid approval | Call approve | Replay request + outbox commit together |
| DB crash before approval commit | Transaction rolls back | No orphaned outbox row |
| Publish confirm ACK | Dispatcher processes | Marks `PUBLISHED` if no return |
| ACK + return | Dispatcher processes | `UNROUTABLE`, not marked `PUBLISHED` |
| Confirm timeout | Dispatcher processes | `UNKNOWN`/`PENDING` retried per policy |
| Publish ACK then crash before DB update | Restart dispatcher | Possible duplicate; consumer idempotent |
| Replay same already-processed `eventId` | Listener receives again | No-op + ACK |
| Replay permanent failure again | Listener fails | Returns to DLQ; no auto-replay loop |

### 28.6. Never Use `Thread.sleep` as a Success Condition

For asynchronous broker tests:

```java
// Avoid:
Thread.sleep(300);
assertEquals(1, dlqSize);
```

Use bounded polling or Awaitility instead, waiting on **business outcomes** (DB row, DLQ message) rather than merely listener invocation. On a real broker in CI, network, GC, or startup delays can make events take longer.

## 29. Incident and Replay Runbook

### 29.1. When DLQ Depth Spikes Suddenly

1. **Pause the replay dispatcher** if running.
2. Verify queue/vhost/broker, DLQ depth, error rate, and primary error class.
3. Check recent consumer deployments, DB/API health, schema versions, and recent changes.
4. Never purge the queue, enable auto-ack, or bulk-requeue blindly.
5. Reconcile sample event IDs against the DB inbox/business state.
6. If the root cause is code, fix and test on staging with sanitized sample payloads.
7. If the root cause is infrastructure, verify sustained recovery before retrying/replaying.
8. Monitor DLQ storage, replication, and capacity closely; never let backlogs breach safe limits.
9. Only after investigation, trigger archive/approval/replay batches.
10. Monitor post-replay metrics: new DLQ items, DB commits, duplicates, p99 latency, and downstream load.

### 29.2. When Quarantine Archiving Fails

- Never ACK the DLQ if the archive transaction did not commit.
- If `basicNack` requeues, **halt the job** rather than calling `pullOne()` in an infinite loop.
- Alert on database/storage/permission failures.
- If commit succeeded yet ACK failed, expect redelivery of the same message; archiving must deduplicate safely.
- Never ignore messages missing `eventId`; route them to `IDENTITY_MISSING`/investigation rather than merging identical bodies blindly.
- Reconcile DLQ count drops against archive row increases, noting redeliveries/duplicates can cause slight divergence.

### 29.3. When Replay Publisher Returns `UNKNOWN`

- Keep the replay outbox row; never delete it.
- Distinguish transport exception, confirm NACK, unroutable return, and timeout.
- On timeout, never assume the broker missed it; retry with the same `eventId` per policy.
- Check whether the event already exists in `processed_order_commands`.
- If already committed, mark the matching business outcome rather than generating a new command ID.
- Watch for expired outbox leases and dispatcher restarts.
- If `UNKNOWN` surges, halt the batch and investigate broker/network health before resuming.

### 29.4. When Replay Sends Messages Back to the DLQ

- Halt that batch immediately; never auto-approve the next generation.
- Record `replayRequestId` and the new failure reason.
- Cross-check code version, payload schema, and business state.
- Verify whether the failure shares the original root cause or is a new fault.
- Once the replay generation quota is reached, lock manual overrides behind special approval.
- Update the postmortem and add regression tests to prevent recurrence.

## 30. Choosing Solutions by Reliability Level

| Goal | Baseline Solution | When to Upgrade |
|---|---|---|
| Hundreds-of-ms retry | In-process Spring `RetryTemplate` | Long delays or surviving restarts |
| Bounding retries per delivery | `maxAttempts` + exception classification | Need a global cap across redeliveries |
| Dead-letter failed messages | Source queue DLX + DLQ | Need stronger transfer guarantees/archival |
| Replay an entire queue | Not recommended automatically | Usually requires selective approval |
| Replay by event ID | Indexed Quarantine Store | Very large archives → object storage + metadata |
| Block unapproved events | RBAC + approval DB + replay outbox | Independent two-person approval/audit |
| Survive app crash during replay | Durable outbox + dispatcher | Multi-region/HA and replication |
| Prevent duplicate side effects | DB unique inbox + transaction | External side effects → outbox/provider idempotency |
| Protect ordering | Aggregate version/sharded routing | Hot keys / global strict ordering |
| Protect downstream from overload | Rate limits + canary batches + kill switch | Adaptive SLO-driven controller |
| Replay audit trail | Replay request, attempt, outcome, ticket | Compliance/forensic retention |
| End-to-end verification | Real RabbitMQ + DB state + fault injection | Chaos testing / production SLOs |

**Never equate retry count with replay count**: listener retries are in-process handler attempts on one delivery, broker redeliveries are physical re-deliveries, and replay generations are operator-approved re-emissions.

## 31. Pre-Workshop Checklist

### Infrastructure

- [ ] Non-production RabbitMQ and PostgreSQL running.
- [ ] RabbitMQ vhost, credentials, exchange, and queues created properly.
- [ ] Source queue has DLX and binding to DLQ.
- [ ] Publisher confirms/returns/mandatory enabled.
- [ ] DB migrations applied; inbox table has a unique constraint on event ID.
- [ ] Every handler invokes transactional services through a Spring proxy.
- [ ] Dashboards/logs track event IDs and outcomes.

### Functionality

- [ ] Listener accepts raw `Message`, enforces size limits, and validates schema.
- [ ] Transient errors map to `TransientOrderException`.
- [ ] `RetryTemplate` allows at most 4 attempts per delivery.
- [ ] Permanent errors are not retried.
- [ ] Exhausted failures are rejected without requeue.
- [ ] DLQ actually receives messages on failure.
- [ ] Duplicate events produce no duplicate side effects.
- [ ] Quarantine archive ACKs DLQ only after DB commit.
- [ ] No auto-replay consumer listens on the DLQ.
- [ ] Approval atomically writes replay request + outbox rows.
- [ ] Dispatcher checks allowlisted routes, confirms, and returns.
- [ ] Timeouts classify as `UNKNOWN`, not `NOT_SENT`.
- [ ] Replays enforce quotas, rate limits, and a kill switch.
- [ ] Crash between commit and ACK has been tested.

### Operations

- [ ] DLQ read permissions restricted to maintenance roles.
- [ ] Approve/replay permissions separated from ordinary producers/consumers.
- [ ] Audit and retention defined for raw bodies/quarantine.
- [ ] Runbooks exist for DB outages, confirm timeouts, and DLQ spikes.
- [ ] No PII/secrets logged; no event IDs used as metric labels.
- [ ] Canary replay tested before large batch replays.

## 32. Practice Scenarios with Expected Outcomes

### Exercise 1 — Normal Success

Publish a valid `OrderCommand` to `orders.commands.exchange`. Check `processed_order_commands` and `order_projection` for rows and verify the queue drains.

**Expected:** one commit and consumer ACK, nothing in DLQ.

### Exercise 2 — Malformed JSON Never Retried

Send `{broken-json` with `contentType=application/json`. Count invocations of the business port.

**Expected:** 0 business attempts, rejected without requeue, DLQ receives the message when topology is right.

### Exercise 3 — Unsupported Schema Version

Send command `schemaVersion=2` when the listener supports only version 1.

**Expected:** rejected immediately without consuming 4 attempts.

### Exercise 4 — Two Transient Failures Then Success

Simulate `TransientOrderException` on the first two attempts and succeed on the third.

**Expected:** 3 attempts in one delivery, one business commit, consumer ACK, no DLQ entry.

### Exercise 5 — Retries Exhausted

Make the adapter always throw `TransientOrderException`.

**Expected:** 4 attempts then rejected without requeue; message lands in DLQ.

### Exercise 6 — Restart Mid-Retry

Kill the consumer on attempt #3 and restart the worker.

**Expected:** broker may redeliver, a fresh `RetryContext` starts, total attempts can exceed 4, yet business side effects do not duplicate.

### Exercise 7 — Crash After DB Commit Before ACK

Use an integration test or fault injection to stop the consumer right after commit before broker ACK.

**Expected:** redelivery is a no-op via unique `eventId`, never duplicating projection/ledger updates.

### Exercise 8 — Missing DLQ

On a **test** broker, intentionally break/delete the DLX binding and send a failing message.

**Expected:** observe that reject without requeue **does not guarantee** DLQ delivery on its own; restore topology and add monitoring/alerts.

### Exercise 9 — Archiving with Manual ACK

Call `QuarantinePullJob.pullOne()` when the DLQ holds a valid message. Verify the quarantine row commits before the DLQ drops by one message.

**Expected:** message durably saved before DLQ ACK.

### Exercise 10 — Archive DB Failure

Stop PostgreSQL before `storeCommitted`, invoke `pullOne` once, and stop.

**Expected:** job throws, message is requeued (or returns on channel close); never ACKed while archive failed to commit.

### Exercise 11 — Archive Commits Then ACK Fails

Simulate an error on `basicAck` after DB commit. Let the broker redeliver the same message.

**Expected:** archive handles it idempotently without violating policy with duplicate quarantine rows.

### Exercise 12 — Unapproved Replay Blocked

Keep quarantine status `NEEDS_REVIEW` and run the dispatcher.

**Expected:** zero publishes from this record.

### Exercise 13 — Approval Race

Have two operators concurrently approve the same quarantine record/generation.

**Expected:** transaction locking and unique constraints prevent creating two replay outbox rows for the same decision.

### Exercise 14 — ACK + Returned

Publish a replay to the right exchange with an unbound routing key (lab only) and `mandatory=true`.

**Expected:** confirm ACK may arrive alongside `returned`; dispatcher **does not** mark `PUBLISHED`.

### Exercise 15 — Publish Timeout

Simulate publisher confirm missing the deadline.

**Expected:** outbox remains `UNKNOWN`/`PENDING` for reconciliation rather than deleted; retries preserve `eventId`.

### Exercise 16 — Crash After Replay Confirm Before Outbox Update

Force the dispatcher to crash right after broker ACK before writing `PUBLISHED`.

**Expected:** a new dispatcher may republish; the consumer inbox unique constraint protects side effects.

### Exercise 17 — Replay of Unfixed Permanent Failure Returns to DLQ

Intentionally approve an unfixed failing event in a test environment and watch it return to the DLQ.

**Expected:** alerts fire and batch halts with no automatic replay loop.

### Exercise 18 — Replay Altering Business State

Pick an older event already superseded by a newer event for the same order. Attempt replay and check aggregate version.

**Expected:** stale event cannot overwrite newer state; if a correction is needed, issue a new command.

### Exercise 19 — Canary Batch and Rate Limiting

Create 1,000 valid replay requests with `batch-size` 20 and max 10 publishes/s.

**Expected:** dispatcher stays within limits, small canary is verified before proceeding, and live business traffic is not starved.

### Exercise 20 — Postmortem

Write a report tracing event ID, publish attempts, retry attempts, DLQ reason, quarantine ID, operator/ticket, replay request, outbox outcome, and DB commit status.

**Expected:** from a single event ID you can explain **where it went, why it failed, who authorized replay, and whether any side effect occurred**.

## 33. Self-Check Questions

1. Why does `maxAttempts(4)` not guarantee a business event executes at most four times over its entire lifecycle?
2. How do in-process retries and retry queues differ in where delays and delivery states live?
3. Why shouldn't malformed JSON be retried like a DB deadlock?
4. How does Spring's `AcknowledgeMode.AUTO` differ from RabbitMQ auto-ack?
5. Which exception signals reject without requeue in Spring AMQP?
6. Is declaring a DLX on the source queue enough to prove the DLQ always receives failed messages?
7. Why does a publisher confirm ACK not prove the consumer committed?
8. When can an ACK and a publisher return occur together?
9. Why must `messageId`/`eventId` stay stable across retries, redeliveries, and replays?
10. When DB commit succeeds and the consumer dies before ACK, what can happen next?
11. A unique constraint prevents duplicate event IDs, but does it automatically enforce per-aggregate ordering?
12. Why shouldn't `@RabbitListener(queues="...dlq")` immediately republish every message back to the source?
13. What risk does `basicGet(queue, autoAck=true)` introduce if republishing fails?
14. If DB archiving commits yet the DLQ ACK fails to reach the broker, what can happen?
15. Does a DLQ support random-access queries by event ID like a database?
16. Which details must an approval gate store for auditing?
17. Why is an `x-app-approved` header not trustworthy proof of approval?
18. At what moment is a replay outbox row marked `PUBLISHED`?
19. Does a publisher confirm timeout prove RabbitMQ never received the message?
20. Why does an outbox not eliminate the possibility of duplicate publishes?
21. How does replaying with the same `eventId` differ from emitting a correction event with a new ID?
22. When replaying an older event, what must be checked regarding ordering and state versions?
23. Which metrics indicate a replay → DLQ loop?
24. When should a replay batch be stopped even if operators already approved it?
25. Which tests must run against real RabbitMQ instead of Mockito alone?
26. Why should listener retry counts, redelivery counts, and replay generations be tracked separately in audits?
27. When queues hold sensitive data, which permissions should be restricted on DLQs/quarantine?
28. When are quorum queue at-least-once dead-lettering or an application error store needed?
29. Why must a `@Transactional` service be invoked through its Spring proxy on every retry attempt?
30. What technical criterion proves a replay completed **business processing**, not merely broker publish acceptance?

## Key Takeaways

- **Bounded retries** require both **exception classification** and **backoff**, not just `maxAttempts`. Spring `RetryTemplate`'s `4 attempts` caps a single delivery invocation; restarts/redeliveries can increase total executions.
- **A DLQ is not an auto-replay target**. Reject without requeue only routes to a DLQ when DLX/bindings are right; raw messages need ACLs, retention, monitoring, and durability verification.
- **Persist DLQ items before ACKing** via a transactional quarantine archive; if saving or ACKing fails, handle redeliveries and deduplication safely.
- **Controlled replay** starts with root-cause review, authorization, approval tickets, quotas, and a **durable replay outbox**, never a custom header.
- **Publisher confirms + returns** separate broker acceptance from unroutability. Timeouts yield an **indeterminate (`UNKNOWN`)** outcome.
- **An outbox does not create exactly-once publishing**. Because broker publish and DB updates are not atomic, duplicates remain possible; rely on a **stable `eventId` + consumer idempotency**.
- **Ordering, schema, and authorization still need checking during replay**. Replaying stale events out of order can corrupt business state even without double-processing an event ID.
- **Observe the full lifecycle**: publish attempts, listener attempts, rejects, DLQ, quarantine, approvals, replay dispatches, DB commits, and duplicates. Halt replays whenever error rates or SLOs degrade.

## References

- [Spring AMQP — Reference Documentation](https://docs.spring.io/spring-amqp/reference/)
- [Spring AMQP — Exception Handling and Retry](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — RabbitTemplate / Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring Retry — RetryTemplate](https://docs.spring.io/spring-retry/docs/current/apidocs/org/springframework/retry/support/RetryTemplate.html)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Time-to-Live](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Queue Length Limits](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/)
- [Testcontainers — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/)
