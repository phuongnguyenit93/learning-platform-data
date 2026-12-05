# Regression Testing, Progressive Delivery, and Recovery Planning in Spring AMQP

A Spring AMQP upgrade can **start up cleanly, connect to RabbitMQ, and still break business outcomes**. For example: a new consumer fails to read JSON messages already sitting in a queue; altered retry configuration makes poison messages requeue forever; a rolling deployment leaves two consumer versions producing different side effects; or a producer emits a new event version right before operators roll consumers back to old code that no longer understands that schema.

In the **Upgrades and Compatibility** chapter of **SPRING_AMQP**, this lesson develops **regression testing** and **progressive delivery** practices for applications integrating RabbitMQ via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings. The goal is not merely "deploy without errors", but preserving guarantees for **routing, publisher confirms, acknowledgements, retries, dead-lettering, idempotency, ordering, and business results**.

This lesson focuses on three questions:

1. **Before upgrading, which behaviors must be tested to catch regressions?**
2. **How can old and new versions coexist during a transition window without losing or duplicating data?**
3. **If metrics degrade, how do you stop, roll back, or recover messages safely?**

Examples target Spring Boot, Java 17+, and Spring AMQP over **AMQP 0-9-1**. Specific APIs, BOMs, auto-configurations, and broker images must be adjusted to your project's versions; this lesson does not assume one Spring Boot–RabbitMQ pair fits every environment.

## 1. What Does "Regression" Mean in Asynchronous Systems?

In an HTTP app, a regression shows up immediately when an endpoint that returned 200 starts returning 500. With RabbitMQ, a single event spans multiple stages:

```mermaid
flowchart LR
    DB["Business commit"]
    O["Outbox / publish intent"]
    P["RabbitTemplate"]
    X["Exchange + binding"]
    Q["Queue"]
    L["@RabbitListener"]
    S["Side effect / DB"]
    A["Consumer ack"]
    DB --> O --> P --> X --> Q --> L --> S --> A
```

A regression can occur at any arrow:

| Regression | Observable Symptom | Consequence |
|---|---|---|
| **Serialization** | New consumer cannot read legacy payloads/headers | Retries, DLQ growth, backlog |
| **Routing** | Producer changes routing key before bindings update | Events never reach the intended queue |
| **Publish reliability** | Correlated confirms/returns accidentally disabled | Unconfirmed or unroutable publishes go undetected |
| **Acknowledgement** | Listener ACKs early or forgets manual ACK | Lost retry opportunity or growing unacked count |
| **Retry/recoverer** | Permanent errors requeue endlessly, or exhaustion is mishandled | Retry storm, wrong dead-lettering |
| **Idempotency** | Redelivery triggers duplicate email/charge/payment | Duplicate side effects |
| **Ordering** | New consumer alters concurrency/batching | State updated out of order |
| **Performance** | P95 rises; prefetch buffers too many messages | Lag, OOM, slower time-to-recover |
| **Observability** | Meter names or tags change after framework bump | Dashboards/alerts falsely show green |

**A test checking "`convertAndSend` did not throw" does not verify this entire chain.** Under at-least-once delivery, duplicates can still arrive when publish or ACK outcomes are unknown. Regression tests must verify **final business outcomes**, not just a single local signal.

## 2. Capture a Baseline Before Changing Code or Broker

Before starting, record a **snapshot of known-good configuration and behavior**. It serves as the reference for comparing canaries and deciding rollbacks.

### 2.1. Minimum Inventory

| Group | Data to Record |
|---|---|
| Runtime | Java/JDK, Spring Boot, Spring AMQP, RabbitMQ Java client, RabbitMQ broker versions |
| Topology | Virtual host, exchange types, queue types, durability, bindings/routing keys, DLX/DLQ |
| Producer | `RabbitTemplate` beans used, converters, confirms, returns, `mandatory`, outbox |
| Consumer | Listener IDs, container types, `acknowledgeMode`, prefetch, concurrency, retry advice/recoverer |
| Event contract | `eventType`, `schemaVersion`, content type, headers, required fields |
| Data integrity | Idempotency keys, inbox/outbox tables, business transaction boundaries |
| Metrics | Publish attempts/confirms/returns, ready/unacked, ack rate, DLQ, listener errors, latency |
| Operations | Rollout strategy, rollback authority, replay sources, retention/backlog, and halt criteria |

Especially record the **actual resolved runtime dependency graph**, not just starter names in `build.gradle`, because the Spring Boot BOM and overrides can select different library versions than expected.

### 2.2. Baselines Should Reflect Representative Load

Example pre-upgrade snapshot for queue `orders.email.q`:

```text
Publish attempts:          1,000/min
Publisher confirm NACK:    0
Mandatory returns:         0
Listener business success: 995/min
Retry attempts:            8/min
DLQ ingress:               1/min
Listener p95:              120 ms
Queue ready:               fluctuates 0–300
Unacked:                   fluctuates 10–40
```

These figures are **simulated sample numbers illustrating how to set a baseline**, not target thresholds for every system. In real operations, compare under matching traffic mix, peak hours, payload sizes, replica counts, and downstream health. A canary receiving fewer requests does not automatically prove better latency or error rates.

## 3. Test Pyramid: What Requires a Real Broker?

An effective strategy combines multiple test tiers with distinct goals:

| Tier | How It Runs | Verifies Well | Insufficient to Prove |
|---|---|---|---|
| **Unit** | JUnit/Mockito invoking services with mocked `RabbitTemplate` | Validation, business mapping, pure retry decisions | Broker routing, acks, confirms |
| **Brokerless component** | `TestRabbitTemplate` invoking listeners in a Spring context | Converters/adapters, listener methods, simple replies | Exchanges/bindings, TTL, DLX, networking |
| **Contract** | JSON/schema fixtures from V1, V2 producers and consumers | Message contract compatibility | Real broker routing and retention |
| **Broker-backed integration** | Spring context against real RabbitMQ / Testcontainers | Routing, confirms, returns, consumer acks, DLQ, ACLs | Production load, multi-node failures |
| **E2E / smoke** | Producer, queue, consumer, and real business data | End-to-end effect keyed by `eventId` | Every failure path / chaos condition |
| **Load / chaos** | Representative load, connection/pod drops, broker restarts | Backlog draining, redelivery, recovery, SLOs | Does not replace contract testing |

**Key distinction:** `TestRabbitTemplate` is great for fast listener tests, yet it routes straight to listeners by **queue name**. It does not simulate exchanges, bindings, publisher confirms, consumer ACKs, DLXs, or real prefetch. Verifying those requires a **real RabbitMQ broker**.

### Why Multiple Tiers Matter

- Unit tests give rapid feedback and catch business logic bugs early.
- Contract tests keep producers/consumers compatible during staggered deployments.
- Integration tests validate real topology and wire protocol behavior.
- Smoke tests answer: "Did the event produce the expected business outcome?"
- Fault tests uncover failures invisible on happy-path runs.

## 4. Mandatory Regression Matrix for `RabbitTemplate` and `@RabbitListener`

Do not stop at "happy-path tests". A meaningful suite covers at least these categories.

### 4.1. Producer and Routing

| Scenario | Required Assertion |
|---|---|
| Publish with valid exchange/routing key | Intended queue receives the exact `eventId` |
| Invalid routing key with `mandatory=true` | Publisher receives returned message when no queue matches |
| Nonexistent exchange | Channel/protocol error caught; not confused with unroutable |
| Exchange with multiple target queues | Verify **every mandatory queue** receives the message, not just confirm ACK |
| Confirm ACK | Broker acknowledged publish per confirm mode; **does not imply consumer finished** |
| Confirm NACK or timeout | Outbox/retry handles unknown outcome safely without losing the event |
| Producer crashes after DB commit before send | Outbox relay publishes the event upon recovery |
| Producer crashes after send before recording confirm | Replay produces no duplicate side effects |

Notably, a **mandatory return** generally fires only when a message cannot route to **any queue** under the active rules. If a message enters queue A while queue B lost its binding, no return may occur. Pub/sub tests must assert every subscription individually.

### 4.2. Consumer, ACK, and Error Handling

| Scenario | Required Assertion |
|---|---|
| Valid payload | Listener processes and ACKs after business commit |
| Invalid payload/schema | Error classifier/recoverer routes to defined state without infinite looping |
| Dependency timeout | Exact retry/backoff attempts, then DLQ per policy |
| Crash after DB commit before ACK | Delivery may redeliver; logical side effect applies only once |
| `AcknowledgeMode.MANUAL` | Every execution branch calls ack/nack on the exact delivery tag |
| Prefetch/concurrency changes | Stays within resource budgets without creating business race conditions |
| Multiple consumers on one queue | Each delivery goes to one consumer in the group, not broadcast by default |
| Async listener | Future completion/exception drives ACK as designed, never ACKing early |
| DLQ redrive | Event retains ID for deduplication without infinite retry cycles |

**Never equate "listener invocation count" with "successful logical events processed".** Retries and redeliveries can invoke a listener multiple times for the same `eventId`; correctness is measured by final side effects and inbox state.

### 4.3. Compatibility Matrix Across Old and New Releases

| Producer | Consumer | Data to Test | Meaning |
|---|---|---|---|
| V1 | V1 | Event V1 | Baseline |
| V1 | **V2** | Event V1, including pre-existing queued backlog | New consumer must handle aged backlogs |
| **V2** | V1 | Event V2 if legacy consumers remain | Must not emit breaking schemas prematurely |
| **V2** | **V2** | Events V1 and V2 on replay | Clean state once rollout completes |

Do not test only a minimal JSON payload. Maintain **fixtures** for omitted optional fields, nulls, unknown enums, Java time values, headers, routing keys, content types, and the oldest schema version still lingering in queues.

## 5. An Event Contract as the Regression Anchor

Sample `OrderCreatedV1` event:

```json
{
  "eventId": "evt-7c1f",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ORD-501",
  "occurredAt": "2026-11-26T06:00:00Z"
}
```

Contract principles:

1. `eventId` is the **logical event** identity, never regenerated on retry/replay.
2. `schemaVersion` tells consumers how to interpret the payload.
3. `occurredAt` carries an explicit timezone; never use timestamps as idempotency keys.
4. New fields should be added backward/forward compatibly when legacy consumers exist.
5. Never silently change the meaning or type of an existing field.
6. Never publish raw database entities containing lazy references or unnecessary sensitive data.

Sample Java record in a **separate file**:

```java
import java.time.Instant;

public record OrderCreatedV1(
        String eventId,
        String orderId,
        Instant occurredAt,
        int schemaVersion) {
}
```

When using JSON converters (such as Spring AMQP's Jackson-based converter), test both **body and headers**. Upgrading Spring AMQP/Jackson can alter type metadata generation, target typing, and `Instant` serialization. **Consumer V2 code must never assume it only receives events from producer V2**, because queues can still hold unacked V1 messages published hours earlier.

### Explicit Contract Test Specification

```text
Given: fixture file for OrderCreatedV1 (real payload published by V1)
When: consumer/converter V2 deserializes it
Then:
  eventId, orderId, occurredAt, schemaVersion all match
  no side effects execute before validation finishes
  new fields (if any) do not corrupt legacy data
  invalid payloads follow failure policy without looping forever
```

If an incompatible `OrderCreatedV2` must be published, consider a **new routing key/queue**, a translation adapter, or controlled dual-publishing instead of silently changing schemas under the same routing key.

## 6. Real-Broker Integration Test: Infrastructure Setup

This example uses Spring Boot 3.x, Java 17+, JUnit 5, and Testcontainers. It verifies a **real publish through a direct exchange and binding**, distinguishing valid from invalid routing keys.

Example Gradle dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.amqp:spring-rabbit-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:rabbitmq'
}
```

When targeting a different Spring Boot major version, verify starter names and BOM per the target release. To test AMQP 0-9-1 with `RabbitTemplate`, select the **matching Spring Rabbit starter** rather than assuming every AMQP-named starter keeps identical APIs across Boot generations.

### Sample Test Using an Isolated Queue Without Competing Listeners

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest
class OrderRoutingRegressionIT {
    private static final String EX = "it.orders.events";
    private static final String Q = "it.orders.created";
    private static final String KEY = "order.created.v1";

    @Container
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry properties) {
        properties.add("spring.rabbitmq.host", rabbit::getHost);
        properties.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        properties.add("spring.rabbitmq.username",
                rabbit::getAdminUsername);
        properties.add("spring.rabbitmq.password",
                rabbit::getAdminPassword);
        properties.add("spring.rabbitmq.publisher-confirm-type",
                () -> "correlated");
        properties.add("spring.rabbitmq.publisher-returns",
                () -> "true");
        properties.add("spring.rabbitmq.template.mandatory",
                () -> "true");
    }

    @Autowired RabbitTemplate rabbitTemplate;
    @Autowired RabbitAdmin rabbitAdmin;

    @BeforeEach
    void createTopology() {
        DirectExchange exchange = new DirectExchange(EX);
        Queue queue = new Queue(Q, true);
        rabbitAdmin.declareExchange(exchange);
        rabbitAdmin.declareQueue(queue);
        rabbitAdmin.declareBinding(
                BindingBuilder.bind(queue).to(exchange).with(KEY));
        rabbitAdmin.purgeQueue(Q, false); // Wait for purge completion in test.
    }

    @Test
    void expectedRoutingKeyReachesQueue() throws Exception {
        String eventId = "evt-" + UUID.randomUUID();
        CorrelationData correlation = new CorrelationData(eventId);

        rabbitTemplate.convertAndSend(EX, KEY, eventId, correlation);
        var confirm = correlation.getFuture().get(5, TimeUnit.SECONDS);

        assertThat(confirm.isAck()).isTrue();
        assertThat(correlation.getReturned()).isNull();
        assertThat(rabbitTemplate.receiveAndConvert(Q, 5000))
                .isEqualTo(eventId);
    }

    @Test
    void wrongRoutingKeyIsReturned() throws Exception {
        String eventId = "evt-" + UUID.randomUUID();
        CorrelationData correlation = new CorrelationData(eventId);

        rabbitTemplate.convertAndSend(
                EX, "order.creatd.v1", eventId, correlation);
        var confirm = correlation.getFuture().get(5, TimeUnit.SECONDS);

        assertThat(confirm.isAck()).isTrue();
        assertThat(correlation.getReturned()).isNotNull();
        assertThat(correlation.getReturned().getRoutingKey())
                .isEqualTo("order.creatd.v1");
    }
}
```

**Scope and prerequisites:** this test requires a Spring Boot context with auto-configured `RabbitAdmin`, a broker container, declaration permissions, correlated confirms/returns, `mandatory=true`, and no other consumer draining the queue. The `rabbitmq:4.1-management` tag is **an example for running tests**, not necessarily the exact broker version you deploy; CI should pin the patch image approved by your organization.

This tests **routing and confirms/returns**, not listener business logic. Never share queues with production or other tests; `purgeQueue` in the snippet is **valid only for a dedicated test queue**. For real consumer tests, replace `receiveAndConvert` with a test recorder/inbox/latch awaiting `@RabbitListener` execution.

### Adding Negative-Path Tests

On an isolated test broker, add cases for:

- Publishing to a nonexistent exchange, inspecting channel exceptions and recovery.
- Removing a binding and publishing; asserting the returned message.
- Running a consumer on validation errors; asserting the DLQ actually receives the event.
- Dropping the connection **after DB commit but before ACK**; asserting redelivery and idempotency.
- Restarting the broker/consumer mid-processing; measuring backlog and recovery time.

**Never intentionally break topology or publish poison messages onto production queues** just to test negative paths.

## 7. Testing Idempotency Against Real Data, Not Call Counts

A handler can commit to the DB and crash before sending the ACK; RabbitMQ will redeliver the message. When upgrading listeners, test:

```text
eventId = evt-7c1f

Attempt 1: business write succeeds, crashes before ACK.
Attempt 2: RabbitMQ redelivers the same event.

Expected result:
  delivery or listener invocation count may be 2,
  yet business state mutates exactly once.
```

An inbox table with a unique primary key:

```sql
CREATE TABLE consumer_inbox (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);
```

Example service using PostgreSQL and Spring transactions:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {
    private final JdbcTemplate jdbc;

    public OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderCreatedV1 event) {
        int inserted = jdbc.update("""
                INSERT INTO consumer_inbox(consumer_group, event_id)
                VALUES (?, ?)
                ON CONFLICT DO NOTHING
                """, "order-projection", event.eventId());

        if (inserted == 0) {
            return; // Logical event already processed in an earlier transaction.
        }

        jdbc.update("""
                INSERT INTO order_projection(order_id, last_event_id)
                VALUES (?, ?)
                ON CONFLICT (order_id)
                DO UPDATE SET last_event_id = EXCLUDED.last_event_id
                """, event.orderId(), event.eventId());
    }
}
```

**Mandatory prerequisites:** this example requires Spring JDBC and an active transaction manager; `order_projection` must exist with a unique constraint on `order_id`, and both inbox and projection writes must occur in the **same database transaction**. This code illustrates projection for `OrderCreatedV1` only and does not cover ordering/versioning across multiple event types mutating one aggregate.

If the listener calls **external APIs** (payments, email), a database transaction does not cover the external provider's side effects. You need provider-level idempotency keys, an outbox for outbound calls, or dedicated reconciliation. **An inbox alone does not guarantee exactly-once for non-DB actions.**

## 8. Regression Testing Retries, Reject/Requeue, and DLQ

Upgrading Spring AMQP/framework versions or switching listener factories can significantly alter behavior here even when business code is untouched.

### Scenarios to Construct Deliberately

| Failure | Test Setup | Expectation |
|---|---|---|
| Unrecoverable validation error | Event missing a required field | Reject/quarantine per policy; no infinite requeue |
| Transient HTTP timeout | Stub downstream to time out twice then succeed | Exact attempt count; zero duplicate side effects |
| Database permanently unavailable | Stub DB to always fail | Retries exhaust -> DLQ or parking lot per policy |
| Poison message among valid messages | One bad payload mixed with good payloads | Does not stall the entire consumer group indefinitely |
| Misconfigured dead-letter routing | DLX missing binding or queue deleted in test | Test catches missing DLQ delivery; never assumes "no loss" |
| Redrive from DLQ | Replay with the same `eventId` | Deduplicates cleanly without creating a retry–DLQ loop |
| Forgotten manual ACK | Omit ack/nack on one code branch | Test detects rising unacked and exhausted QoS credit |

**Note:** `AcknowledgeMode.AUTO` means the container ACKs upon normal listener return, not broker auto-ack on delivery. With `MANUAL`, application code must invoke `basicAck`/`basicNack` on the right channel and delivery tag. Test exception paths after transaction commit, before ACK, and after retry exhaustion.

### Sample Listener Configuration with a Dead-Letter Path

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderQueues {
    @Bean
    DirectExchange events() {
        return new DirectExchange("orders.events");
    }

    @Bean
    DirectExchange deadEvents() {
        return new DirectExchange("orders.dead");
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable("orders.created.q")
                .deadLetterExchange("orders.dead")
                .deadLetterRoutingKey("created.failed")
                .build();
    }

    @Bean
    Queue ordersDlq() {
        return QueueBuilder.durable("orders.created.dlq").build();
    }

    @Bean
    Binding incoming() {
        return BindingBuilder.bind(ordersQueue())
                .to(events()).with("order.created.v1");
    }

    @Bean
    Binding deadLetterBinding() {
        return BindingBuilder.bind(ordersDlq())
                .to(deadEvents()).with("created.failed");
    }
}
```

With a complete DLX/DLQ declared, tests can intentionally have the listener reject with `requeue=false` and verify the message arrives in `orders.created.dlq`. This configuration **does not set retry counts or backoff** by itself; configure a separate retry policy and verify it against your Spring AMQP version.

Never modify arguments of an existing production queue just to add a DLX in a release without compatibility planning. Changing arguments can trigger `PRECONDITION_FAILED`; for existing queues, use broker policies or a controlled queue migration.

## 9. Defining "Progressive Delivery" for Producers and Consumers

Progressive delivery normally uses **canary**, **rolling update**, or **blue–green** patterns. However, these behave **differently from HTTP request routing** when apps read from a shared RabbitMQ queue.

### For Producers

If an ingress/load balancer routes a slice of HTTP requests to a new producer version, both old and new producers still publish into the **same exchange**. Safety requires that **existing consumers can read both old and new events**.

When canarying producers:

- Never switch to a breaking routing key or schema for 1% of requests while 99% of consumers remain on V1.
- Optionally gate new behavior behind a feature flag keyed to a stable business identifier.
- Measure publish confirms, returns, outbox lag, and outcomes specifically for V2-emitted events.

### For Consumers

When **V1 and V2 deployments consume the same queue**, RabbitMQ distributes deliveries across ready consumers. Running 1 canary pod out of 10 pods **does not guarantee exactly 10% of messages** reach V2, because prefetch, processing speed, consumer count, and ACK timing skew dispatch.

```mermaid
flowchart TD
    Q["orders.created.q"]
    V1A["Consumer V1 replica A"]
    V1B["Consumer V1 replica B"]
    V2["Consumer V2 canary"]
    Q -->|"Competing consumers"| V1A
    Q -->|"Competing consumers"| V1B
    Q -->|"Competing consumers"| V2
```

Share a queue for a canary only when **both V1 and V2 can safely process every message in the queue**, and side effects can be deduplicated and reconciled. Never attach a V2 consumer that breaks on remaining V1 backlog messages to the shared queue.

### Shadow Consumption via a Dedicated Queue

A safer pattern to validate new processing logic:

```text
Topic exchange: orders.events
       |
       +-- orders.created.q        -> Consumer V1 production
       |
       +-- orders.created.shadow.q -> Consumer V2 shadow
```

**A shadow queue receives its own copy** from the moment its binding is added; it does not backfill earlier events. You must **disable or sandbox all real side effects** on the shadow consumer (emails, payments, production writes) while bounding retention and broker load. Shadowing compares parsing, validation, and logic, **and does not replace a real canary for final side effects**.

If you need a precise traffic split by business key, build explicit routing or feature flags and verify distribution; never assume replica ratios equal delivery ratios.

## 10. Designing Rollouts with Expand → Migrate → Contract

For old and new versions to coexist, apply changes in order: **expand read/routing capacity first, migrate emissions second, contract legacy config last**.

```mermaid
flowchart LR
    A["Expand: add queue/binding/schema support"]
    B["Migrate: deploy consumers reading V1 & V2"]
    C["Gradually emit from Producer V2"]
    D["Observe and drain backlog"]
    E["Contract: remove legacy versions after verification"]
    A --> B --> C --> D --> E
```

### 10.1. Expand Step

- Provision needed topology **before** producers emit with any new routing key.
- Keep legacy bindings active.
- Provision DLQ/parking queues and permissions for the new consumer version.
- Deploy consumer code capable of reading both V1 and V2 schemas, including aged V1 backlog messages.

### 10.2. Migrate Step

- Deploy initial V2 consumers or shadow queues under safety constraints.
- Test against aged backlogs, duplicates, poison messages, and downstream faults.
- Enable V2 publishing behind a feature flag or small traffic cohort once all consumers are compatible.
- Track business success, retry/DLQ, and latency segmented by version.

### 10.3. Contract Step

- Remove V1 bindings/queues/handlers only when certain no V1 data still requires processing or all remaining data has been migrated/replayed.
- Never call `purgeQueue` to "clear the path" in production while valuable backlog exists.
- Document recovery rules and the point of no return for rolling back to V1.

**A queue holding messages is live persisted data, not disposable config.** Consumer upgrades must stay compatible with data *already sitting in the queue*, not only with live producers.

## 11. Setting Release Gates Before Rollout

Every canary ramp step should have pre-agreed **entry criteria, pass criteria, and halt thresholds** before deployment begins.

| Gate | Must Prove | If Not Met |
|---|---|---|
| **G0 — Build & contract** | Dependencies aligned; V1↔V2 and fixture tests pass | Do not release |
| **G1 — Broker integration** | Routing, confirms/returns, ack, retry/DLQ, idempotency pass | Fix tests/config; no canary |
| **G2 — Staging soak/fault** | Load, reconnects, redeliveries, DLQ redrives succeed | Do not promote |
| **G3 — Canary** | No abnormal rise in business failures, DLQ, returns, backlog, latency | Pause/roll back canary |
| **G4 — Rolling** | V1/V2 coexist; backlog and error budget stay within thresholds | Halt rollout ramp |
| **G5 — Complete** | Data drained/reconciled, alarms clear, rollback window closed | Hold off deleting old topology/schemas |

### Illustrative Threshold Example

```text
Canary observation window: 30 minutes
Minimum sample: statistically meaningful event volume

Stop immediately if:
  unexpected mandatory returned messages > 0,
  any duplicate charge/email caused by V2,
  failed messages bypass configured DLQ/retry policy,
  user-facing business outcomes are wrong.

Hold/pause if:
  retry rate or DLQ ingress exceeds approved baseline,
  queue lag climbs steadily under comparable traffic,
  listener p95 degrades significantly unrelated to shared downstreams.
```

These numbers and durations **illustrate the method**. Real thresholds must reflect your SLOs and error budgets; never compare p95s across tiny samples or wildly different event mixes.

### Distinguishing Producer Signals from Consumer Signals

- `RabbitTemplate` returning without error does not prove the message reached a queue.
- Publisher confirm ACK does not prove a consumer processed it.
- `mandatory`/returns do not catch **a single missing subscriber** if another queue still matched.
- Queue `ready=0` may mean fast consumers, not necessarily lost messages.
- Rising listener invocation counts may reflect retries, not higher business throughput.

Effective gates therefore combine **broker metrics and business metrics**.

## 12. Monitoring Canaries and Rolling Deployments

Monitor at least these four metric groups.

### 12.1. Producer

- Publish attempt rates and conversion errors.
- Confirm ACK/NACK/timeout counts and confirmation latency.
- `mandatory` returned messages with bounded exchange/routing-key labels.
- Outbox backlog/age and unreconciled event counts.

### 12.2. Broker

- `messages_ready`, `messages_unacknowledged`, and consumer counts **per queue**.
- Deliver/ack/redelivery rates and queue ingress.
- Resource alarms, memory/disk headroom, connection/channel churn.
- Quorum queue/replica health where applicable.

### 12.3. Consumer

- Listener success/failure counts and P50/P95/P99 latencies.
- Retry counts, exception categories, and DLQ transfer rates.
- Actual consumer counts, prefetch, batch sizes, and graceful shutdown duration.
- Dedup/inbox state and downstream error rates.

### 12.4. Business

- Order update rates, sent emails, or search index completions.
- Duplicate side effects per `eventId`/business key.
- Event age / end-to-end latency from creation to final business completion.
- Events awaiting replay and backlog recovery time.

Sample decision table:

| Signal | Likely Cause | Response |
|---|---|---|
| Producer confirms normal, queue `ready` grows | Consumers falling behind or stopped | Check listeners, downstreams, concurrency |
| Returned publishes jump right after deploy | Wrong routing key/binding | Pause new producer, fix topology, identify events to replay |
| DLQ spikes only on consumer V2 | V2 converter/logic regression | Halt V2; preserve DLQ for investigation |
| Duplicate business outcomes | Broken idempotency or ACK/replay handling | Stop side-effect path; reconcile data before replaying |
| High unacked with active consumers | Forgotten manual ACK, slow handler, excessive prefetch | Inspect ACKs, threads, DB, and API health |
| Metrics vanish after framework upgrade | Meter/tag or Observation changes | Restore instrumentation/alerts before promoting |

**Never use `eventId`, `orderId`, or `traceId` as Micrometer/Prometheus labels** due to unbounded cardinality. Keep them in structured logs, distributed traces, and controlled inbox/outbox tables.

## 13. When to Pause, Roll Back, or Roll Forward?

Not every error calls for an immediate rollback; sometimes fixing a binding or flipping a feature flag is safer. Base decisions on **what already happened to messages and data**.

| Scenario | Typical Best Action | Condition |
|---|---|---|
| Canary V2 fails parsing V1 events while producers still emit V1 | **Roll back/pause consumer V2** | Consumer V1 can still process backlog |
| New producer V2 emits breaking V2 payloads | **Stop emitting V2**; consider adapter/roll-forward | Never roll consumers back to V1 while unprocessed V2 sits in queues |
| Missing new binding causes unroutables | **Fix topology**, reconcile/replay from outbox | Events have a durable source and idempotency |
| Retry policy causes requeue loop | **Stop faulty consumers**, fix policy, preserve DLQ/backlog | Never delete waiting data |
| DB schema underwent one-way migration | May need **roll-forward** or controlled restore | Binary rollback will not revert DB schemas |
| Broker major upgrade altered feature flags/queue types | Follow **dedicated broker recovery plan** | Never assume broker downgrade is supported |
| External payment/email side effects ran wrongly | Business incident response + reconciliation | Redeploying old code does not undo external side effects |

**A binary rollback is not "undo all events".** It only swaps running code/config; it does not erase published messages or undo ACKs, database transactions, or external API calls.

## 14. Write Application Rollback Plans Before Releasing

An actionable rollback plan defines **decision makers, trigger conditions, steps to halt faulty flows, recovery methods, verification criteria, and compatibility windows**.

### Recommended Runbook

1. **Detect and confirm:** identify exact metrics/alerts, affected versions, sample event IDs, and start timestamp.
2. **Halt bad side effects:** pause canary, turn off producer V2 feature flags, or isolate side-effect paths per approved runbook.
3. **Preserve data:** safeguard outboxes, ready/unacked queues, and DLQs; never purge queues or delete bindings before assessing.
4. **Assess compatibility:** can consumer V1 read events currently sitting in the queue? Is the DB schema still compatible?
5. **Choose action:** roll back deployment, roll forward a hotfix, repair bindings/feature flags, or isolate queues.
6. **Execute under control:** assign an owner and log timestamp/version/broker/vhost for every change.
7. **Watch redeliveries:** stopping consumer V2 can trigger redelivery of unacked messages; inbox/idempotency must absorb them.
8. **Reconcile and replay:** identify missing/extra events across outbox, DLQ, event store, and business DB; preserve `eventId`.
9. **Verify post-recovery:** new messages route cleanly, backlogs drain, DLQ stabilizes, and zero duplicate side effects occur.
10. **Close incident:** archive evidence, add regression tests, and tighten release gates before the next attempt.

### Illustrative Kubernetes Commands

```bash
# Run only when permitted by rollout policy and operational access.
kubectl rollout status deployment/orders-consumer -n orders

# Pause an ongoing rollout.
kubectl rollout pause deployment/orders-consumer -n orders

# Inspect revisions before choosing a rollback target.
kubectl rollout history deployment/orders-consumer -n orders

# This ONLY reverts deployment binary/config; it does NOT undo messages.
kubectl rollout undo deployment/orders-consumer -n orders
```

**Never run `rollout undo` blindly** if producer V2 already emitted new payloads, the DB schema changed, or topology was replaced. In such cases you may need a **bridge consumer** understanding both V1 and V2 before scaling down versions.

### Pausing a Rollout ≠ Stopping Consumers

`kubectl rollout pause` freezes Deployment rollout progress; **it does not stop already-running pods**. If canary pods are mishandling messages, actively disable their listeners (via feature flag, scaling down, or scheduled queue detach). Merely pausing the Deployment and assuming V2 stopped consuming is wrong.

## 15. Message Recovery: Outbox, DLQ, and Replay

When a bad release loses routes or fails processing, there is rarely a simple "undo". Your recovery source determines what can be replayed:

| Source | Useful For | Caveats |
|---|---|---|
| **Transactional outbox** | Republishing publish intents committed with the DB | Relay may emit duplicates after uncertain confirms |
| **DLQ / parking lot** | Investigating failed payloads and retrying after fixes | Retain metadata, retry policy, and loop guards |
| **Alternate exchange / fallback queue** | Capturing unroutable messages per configured topology | Does not capture messages sent before fallback existed |
| **Event store / CDC** | Backfilling by ID or time window | Preserve ordering, versions, and idempotency |
| **Business DB** | Reconstructing events if source columns suffice | Not all original event details may be reconstructible |
| **No durable source** | Manual investigation/recovery only where possible | Never claim "complete replay" |

### Standard Redrive Procedure

```text
1. Define scope: vhost, exchange, routing key, queue, from T1 to T2.
2. Extract affected eventId list from outbox/DLQ/event store.
3. Fix schema/routing/bindings/retry and test with one non-mutating/sandboxed event.
4. Reconcile which events already produced business outcomes vs. which did not.
5. Replay with original eventId, rate limits, and a replayAttempt marker.
6. Monitor queue ready/unacked, retry/DLQ, confirms, and business success.
7. Halt immediately on duplicate side effects or abnormal backlog growth.
8. Reconcile counts and business results, then save the audit trail.
```

Never treat "republish everything in the DLQ" as a blind standard action. Some events may already have succeeded elsewhere, carry retired schema versions, or re-trigger payments/emails. Always **verify idempotency, schema versions, and access rights** before redriving.

## 16. Broker Upgrades Are Separate Changes with Separate Rollbacks

Upgrading Spring Boot/Spring AMQP and upgrading the RabbitMQ broker **do not have to happen simultaneously**. Whenever possible, separate them to reduce variables and simplify root-cause isolation:

```text
Phase A: upgrade application, keep broker stable
       -> contract tests, integration, canary, rollback window

Phase B: upgrade broker along supported upgrade path
       -> feature flags, Erlang/OTP, queue types, cluster health
       -> test old/new clients and delivery guarantees
```

For major broker upgrades, read **your exact target release's documentation** on upgrade paths, feature flags, classic/quorum queues, plugins, and downgrade support. Many metadata, queue type, or feature flag changes **cannot be reversed by changing a container image tag**.

Broker recovery plans may include:

- Scheduled definitions snapshots/backups plus secure secret/certificate backups.
- Controlled blue–green clusters guarding against dual publishing and duplicates.
- Disk/memory headroom to sustain replication and recovery.
- Producer/consumer cutover sequence and unacked delivery handling.
- Pre/post-migration backlog reconciliation; never assume definitions backups include messages.

**Never perform vendor-unsupported broker downgrades** just to patch an incident quickly. When falling back to an older cluster, account for data already accepted on the new cluster and sync carefully to avoid both message loss and duplication.

## 17. Practice: Simulating a Broken Release and Choosing Recovery

### Context

`orders-producer` and `orders-search-consumer` use:

```text
Exchange: orders.events (topic)
Binding:  order.created.v1 -> orders.search.q
Event:    OrderCreatedV1
Consumer: @RabbitListener(queues="orders.search.q")
```

Release V2 wants to add `customerTier` and change the routing key to `order.created.v2`.

### Broken Deployment

1. Producer V2 starts emitting `order.created.v2`.
2. Binding `order.created.v2` was not provisioned yet.
3. Producer lacked mandatory returns and outbox reconciliation.
4. `orders.search.q` receives zero new events, yet the publish API throws no exception.
5. Operators roll the producer back to V1; V2 events **already sent to a dead route** do not magically regenerate.

### Proper Deployment

1. Provision the V2 binding/schema and test against a real broker first.
2. Deploy consumer V2 supporting both V1 and V2; V1 backlogs keep draining.
3. Enable correlated confirms/returns and outbox reconciliation.
4. Canary producer V2 with metrics segmented by event version and business outcome.
5. If metrics degrade, **stop emitting V2** without deleting V2 topology immediately.
6. Identify missing events from outbox/event store and replay safely using original `eventId`s.
7. Contract/remove V1 only after old queues and consumers have drained and migrated.

### Three Questions Before Rolling Back

1. **Are new payloads sitting in queues/DLQs?** If so, can the old consumer understand them?
2. **Did external side effects already happen?** If so, undoing the binary does not reverse them.
3. **Do we have a source to recover events?** If not, rollback stops new errors without restoring lost data.

## 18. Common Misconceptions

**"A 1/10 consumer canary means exactly 10% of messages go to V2."** False. Competing consumers distribute by credit, prefetch, consumer count, and speed; no exact percentage is guaranteed.

**"Rolling back consumer V2 to V1 is safe as long as CI is green."** Not necessarily. Producers may already have sent incompatible V2 schemas sitting in the queue backlog.

**"Publisher confirm ACK means every subscriber processed the message."** False. Confirm only reflects broker publish acceptance, not consumer business completion.

**"`mandatory` catches every queue missing a binding."** False. If a message still routes to another queue, missing subscribers will not trigger a return.

**"`TestRabbitTemplate` passing means we don't need real broker tests."** False. It does not simulate real broker routing, ACKs, confirms, or DLQs.

**"Retries and redeliveries cannot affect business logic if listeners use `AUTO` ack."** False. If side effects commit before ACK reaches the broker, redelivery can still happen.

**"Increasing consumer concurrency fixes latency regressions."** Not always. If downstreams are already saturated, higher concurrency worsens timeouts and retries.

**"Deleting/purging queues/DLQs gives a clean deploy."** False. Purging destroys data needing processing; evaluate backlogs and replay properly.

**"Reverting the broker's Docker tag automatically restores old state."** False. Broker metadata, feature flags, queue types, and processed messages do not auto-revert.

## 19. Safe Spring AMQP Release Checklist

### Before Release

- [ ] Inventoried runtime/BOM, Java client, broker, topology, and accounts/vhosts.
- [ ] Created V1/V2 fixtures; producers/consumers verified under coexistence.
- [ ] Unit, contract, real-broker integration, DLQ, and idempotency tests all pass.
- [ ] Confirms/returns, retries, ACKs, outbox, and inbox verified along failure paths.
- [ ] Captured baseline and SLO-driven go/no-go thresholds, not just "app starts".
- [ ] Documented topology/data backup and migration plans with a clear rollback window.
- [ ] Assigned on-call owners, operational permissions, and environment-specific runbooks.

### During Release

- [ ] Provisioned compatible topology before producers emit new events.
- [ ] Rolled out new consumers **reading old messages first**, then switched producers/schemas.
- [ ] Observed canaries over sufficient duration and traffic; respected shared vs. shadow queues.
- [ ] Monitored confirms, returns, queue ready/unacked, DLQs, business outcomes, and duplicate effects.
- [ ] Maintained a way to pause/actually disable faulty handlers, not just pause rollout controllers.

### When Recovery Is Needed

- [ ] Confirmed old-consumer compatibility with waiting payloads.
- [ ] Halted bad side effects without losing backlogs.
- [ ] Chose rollback, roll-forward, or bridging based on schema/topology/data state.
- [ ] Protected outboxes, DLQs, event stores, and audit trails.
- [ ] Replayed with deduplication, rate limits, and end-outcome verification.
- [ ] Added post-incident regression tests so the failure cannot recur in future releases.

### Self-Check Questions

1. Why must a `RabbitTemplate`/`@RabbitListener` release test routing, confirms, retries, ACKs, and DLQs—not just business methods?
2. When consumer V2 receives a V1 message still sitting in a queue, which compatibility direction does that verify?
3. Why does one V2 consumer pod alongside nine V1 pods not guarantee receiving exactly 10% of deliveries?
4. What does a shadow queue help observe, and why must real side effects be disabled on it?
5. If producer V2 already emitted V2 events that consumer V1 cannot parse, is rolling consumers back to V1 safe?
6. How do publisher confirm ACKs differ from mandatory returns? Do either prove every subscriber received the message?
7. Why does a crash after DB commit but before consumer ACK require idempotency?
8. Does `kubectl rollout pause` immediately stop consumer V2 from reading the queue?
9. After fixing a missing binding, do previously unroutable events automatically reappear? Which sources enable replay?
10. Why can a major broker upgrade require a different recovery plan than rolling back an application image?

**Remember:** **Progressive delivery is safe only while old versions, new versions, and messages sitting in RabbitMQ remain compatible.** Before releasing, run a real-broker regression suite covering `RabbitTemplate`, `@RabbitListener`, routing, confirms/returns, ACKs, retries, DLQs, and idempotency. During canaries and rolling updates, monitor both delivery signals and business outcomes; with competing consumers, replica counts never guarantee exact traffic percentages. When incidents strike, **preserve data, stop bad side-effect paths, verify schemas/topology, and then execute a controlled rollback, roll-forward, or replay**. Rolling back code never rolls back messages or business transactions.
