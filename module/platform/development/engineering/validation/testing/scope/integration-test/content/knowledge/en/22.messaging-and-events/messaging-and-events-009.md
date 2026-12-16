# Testing Broker Disconnects or Consumer Restarts

## 1. Problem: Restarting a Consumer Does Not Mean Business Logic Runs Only Once

An Order Service publishes `order.created` to Kafka. A consumer receives the event, calls Inventory to reserve stock, and updates the Order status to `CONFIRMED`. While the consumer has committed to PostgreSQL yet **has not committed the Kafka offset**, the broker connection drops or the consumer process terminates abruptly. When the consumer rejoins the group, Kafka can redeliver that exact event. Without idempotency, Inventory gets reserved twice. Conversely, if the offset is acknowledged **before** the business transaction commits, the consumer can lose the business effect if it crashes in between.

A test using only `Mockito.verify(reservationHandler).handle(event)` once or a steady-state `@KafkaListener` never tests those failure windows. You must verify real broker protocols, real consumer lifecycles, and committed data from an independent reader.

This lesson sits in the **Messaging and Events** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module: learning to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable test suites in CI.

After this lesson, you will be able to:

- Distinguish **broker disconnects**, **consumer restarts**, **consumer group rebalances**, **listener pause/stop**, **network partitions**, and **lost producer acknowledgements**.
- Identify the exact milestones: message reaches broker, gets polled/delivered, business transaction commits, consumer acknowledgement/offset commits.
- Stand up Kafka/PostgreSQL Testcontainers or RabbitMQ Testcontainer and inject faults via controlled proxies/checkpoints.
- Test consumer restarts **before processing**, **during processing**, **after DB commit but before offset ack**, and **after offset ack**; verify loss/duplication against the contract.
- Design idempotent consumers using an inbox/processed-event ledger, transactions, and stable operation keys to handle redelivery.
- Classify retries, Dead Letter Topics/Queues (DLT/DLQ), poison messages, commit policies, listener readiness, and CI cleanup.
- Explain the real scope of Kafka producer idempotence/transactions and why they do not automatically guarantee exactly-once across PostgreSQL + HTTP Inventory.

**Key takeaway:** "The consumer invoked the handler" is not "the business transaction committed"; "the broker acked the publish" is not "the consumer processed it"; "the consumer stopped" is not "side effects rolled back".

## 2. End-to-End Example and Invariants to Protect

An Order → Inventory flow contains these components:

```mermaid
flowchart LR
    API["POST /orders"] --> SVC["OrderService"]
    SVC --> DB[("PostgreSQL: orders + outbox")]
    DB --> PUB["Outbox publisher"]
    PUB --> K[("Kafka: order.created")]
    K --> C["Reservation consumer"]
    C --> INV["Inventory HTTP/gRPC"]
    C --> LEDGER[("PostgreSQL: inbox / order status")]
    C --> K
```

Illustrative event envelope:

```json
{
  "eventId": "evt-6f42",
  "eventType": "order.created",
  "eventVersion": 1,
  "occurredAt": "2026-12-01T08:00:00Z",
  "tenantId": "tenant-A",
  "orderId": "ord-314",
  "reservationOperationKey": "reserve:ord-314:v1",
  "items": [
    {"sku": "BOOK-001", "quantity": 2}
  ]
}
```

Before writing tests, define the **invariants**:

1. **At-least-once delivery is tolerated:** an event may arrive multiple times, yet the business observes **only one valid effect** per operation ID.
2. **No premature acknowledgment:** the consumer does not commit the offset as processed if the DB has not committed and no equivalent recovery protocol exists.
3. **Retries preserve identity:** every retry/redelivery of the same reservation must send the **same idempotency key** to Inventory.
4. **Final state is observable:** after faults and recovery, the Order is either rightly `CONFIRMED` or in a contract-defined retryable/failed state—never "stuck" indefinitely without a trace.
5. **No cross-test interference:** event IDs, topics/groups, rows, idempotency ledgers, and mock provider state do not collide across test runs.

For an event `E`, we typically want:

\[
\operatorname{count}(\text{committed business effect of } E) = 1
\]

on the success path, even when:

\[
\operatorname{count}(\text{consumer deliveries of } E) \ge 1
\]

Counting **deliveries**, **handler invocations**, **Inventory HTTP requests**, and **PostgreSQL committed updates** are **different** measurements. Never use one count as a proxy for all of them.

### 2.1. Ideal Success Scenario

```mermaid
sequenceDiagram
    participant O as Order/outbox
    participant K as Kafka broker
    participant C as Consumer
    participant P as PostgreSQL
    participant I as Inventory
    O->>K: Publish event E
    K-->>O: Producer ack
    K->>C: Poll/deliver E
    C->>P: BEGIN, check inbox
    C->>I: POST reserve key=K
    I-->>C: Reservation response
    C->>P: Commit order state + processed event
    P-->>C: COMMIT OK
    C->>K: Commit offset/ack
```

This sequence illustrates a common structure, **not a distributed atomic transaction**. Failure windows still exist between HTTP Inventory, DB commit, and Kafka offset commit; hence idempotency, outcome reconciliation, and retry policies are required.

## 3. Broker Disconnect, Consumer Restart, and Rebalance: Three Different Failures

| Failure | Does Broker Still Hold Messages? | Is Consumer Still Running? | Typical Consequence |
| --- | --- | --- | --- |
| Client loses TCP connection to broker | Broker may still be healthy | May still be running, reconnecting | Poll/send/commit interrupted, in-flight outcome uncertain |
| Broker process stops or node unavailable | Depends on replication/topology | Consumer may keep running | Metadata/leader change, retries, availability |
| Consumer process killed/crashed | Broker keeps them | No, until restart | Uncommitted offsets may replay |
| Intentional listener container `stop()` | Broker keeps them | JVM may stay alive | Graceful stop; in-flight handling depends on lifecycle |
| Consumer group rebalance | Broker keeps them | Consumer may stay running | Partition ownership moves; commit/revoke timing matters |
| Consumer `pause()` | Broker keeps them | Consumer keeps polling/heartbeating per framework | Pauses receiving new records; does **not** undo processed ones |
| One-way network partition | Broker may stay healthy | Consumer stays alive | Client and broker disagree on connection state |
| Authentication/ACL failure | Broker stays healthy | Consumer may fail/loop at startup | Not a transient outage to retry forever |

**Broker unavailable** and **consumer restart** are not synonyms. When a broker is briefly unreachable, a live consumer can reconnect without restarting. When a consumer crashes, the broker can be completely healthy while messages are redelivered based on committed offsets. Rebalances can happen due to membership/heartbeat/poll-cadence changes even with zero broker outages.

### 3.1. Kafka Differs from Queue-Based Brokers Like RabbitMQ

Kafka retains log records per topic partition/retention and consumer-group offset tracking. RabbitMQ (AMQP 0-9-1) typically manages deliveries and `basicAck`/`basicNack` per channel; unacknowledged deliveries can be requeued when a channel closes. Thus "read without ack gets redelivered" sounds similar, yet **when, how acknowledgment works, and how messages are retrieved** differ. The following sections use Kafka as the primary example and contrast RabbitMQ separately.

## 4. Which Timeline Milestones Count as Evidence?

```text
t0  Event E committed in outbox
t1  Producer calls send(E)
t2  Broker persists/acks E according to configuration
t3  Consumer poll receives E
t4  Business processing begins
t5  Inventory may have committed a reservation
t6  PostgreSQL Order/inbox transaction COMMITs
t7  Kafka offset acknowledgement/commit completes
```

Not all milestones occur when errors happen, and **not all are directly observable**. Injecting faults between each pair yields distinct outcomes:

| Failure Window | Possible Outcome | What Tests Must Verify |
| --- | --- | --- |
| Before `t1` | Event sits only in outbox | Does the publisher rescan after recovery? |
| Between `t1`–`t2` | Broker may have written while producer missed ack | Event ID/dedupe, producer retries |
| After `t2`, before `t3` | Event is on broker, consumer has not read | Consumer startup/partition assignment |
| Between `t3`–`t4` | Polled yet unprocessed | Restart rereads from committed offset |
| Between `t4`–`t5` | Business effect may not exist yet | Retry per policy |
| After `t5`, before `t6` | Inventory effect may exist, Order DB uncommitted | Stable reservation key/reconciliation |
| After `t6`, before `t7` | Business effect committed, offset uncommitted | **Redelivery must be idempotent** |
| After `t7` | Offset and DB likely both committed | No automatic redelivery unless replay/reseek/new group |

With Spring Kafka, `Acknowledgment.acknowledge()` and when the offset **actually commits** depend on `AckMode`, sync/async commits, listener container configuration, and lifecycle. **Counting `acknowledge()` calls does not equal a broker-confirmed offset commit**. If tests must prove milestone `t7`, inspect committed group offsets via consumer/admin APIs or control the ack mode explicitly.

## 5. Delivery Guarantees: Do Not Overclaim "Exactly Once"

| Scope | Common Semantics | What Must Not Be Inferred |
| --- | --- | --- |
| Kafka producer ack | Broker received/wrote record per `acks` and cluster config | Consumer processed it |
| Kafka idempotent producer | Limits duplicates from producer retries within session/protocol scope | HTTP Inventory will not double-reserve |
| Kafka transactions | Atomic visibility of Kafka writes and offsets when configured right | PostgreSQL + HTTP share one ACID transaction |
| Consumer at-least-once | Records may be redelivered | Handler runs strictly once |
| Consumer at-most-once | Effects may be lost if acking before processing | Business always succeeds |
| Inbox/idempotency | Repeated business mutations for same event are deduplicated | External subsystems are automatically idempotent |
| Transactional outbox | DB business state + publish intent commit together | Kafka records are never duplicated |

### 5.1. Kafka Offset and PostgreSQL Commit Are Two Different Commits

A Kafka consumer group offset is a **read-position** checkpoint. A PostgreSQL `COMMIT` is a transaction boundary making business rows durable state. No single `@Transactional` annotation automatically combines these two commits plus HTTP Inventory into a global atomic transaction.

### 5.2. "Exactly Once Processing" Always Requires Scope Limits

Kafka supports transactions and exactly-once semantics for certain **Kafka read → process → write Kafka** flows when properly configured and used, including transaction boundaries and `read_committed` consumers as required. However, if a consumer calls an external HTTP provider or updates PostgreSQL in a separate transaction, you must design idempotency/outbox/inbox/reconciliation. A test receiving each event once in a healthy environment does not prove exactly-once under crashes.

## 6. Design the Test Suite Around Failure Boundaries, Not Exception Names

Split tests across layers:

| Layer | What Does the Test Prove? | Suitable Tools |
| --- | --- | --- |
| Handler unit | Business rules, idempotency key generation, classification | JUnit 5, fakes |
| Repository IT | Unique constraints, inbox atomicity, rollbacks | PostgreSQL Testcontainers |
| Kafka adapter IT | Producer send, consumer receive, offsets/acks, group assignment | Kafka Testcontainers |
| Lifecycle IT | Listener stop/start, process restart, rebalances | Spring TestContext + Kafka Testcontainers |
| Network fault IT | Disconnect/reconnect, latency, unreachable broker | Toxiproxy/test networks |
| Full-flow IT | Order/outbox → Kafka → consumer → Inventory → DB | Spring Boot, Postgres/Kafka Testcontainers, HTTP stub |
| Recovery/CI IT | Retries, DLT, restart idempotency, fixture isolation | Worker isolation, event IDs, bounded polling |

**You do not need full-flow tests for every error path.** A Kafka listener test can use a stub handler when only proving offset commits; however, when the goal is "no duplicate order effects", you must read committed PostgreSQL state or a real provider ledger. Every test should explicitly state which boundary it verifies and what it **does not** yet verify.

### 6.1. Priority Scenarios

At minimum, establish a happy path before fault injection, then test:

1. Broker unavailable before producer publish and before consumer poll.
2. Consumer restart while an event's offset is uncommitted.
3. Consumer killed after PostgreSQL commit but before offset commit.
4. Consumer restart after offset commit; acked event is not re-emitted under the same group/offset.
5. Broker reconnects and backlog drains within deadline.
6. Duplicate/redelivered events produce no duplicate business effects.
7. Permanently failing events do not stall the consumer forever and route to retry/DLT per policy.

### 6.2. Do Not Treat Absence of Messages Within a Few Hundred ms as Data Loss

A Kafka consumer may be joining a group, awaiting partition assignment, or waiting in backoff, so `poll` returning nothing does not prove the broker lost data. Use bounded conditions, assignment/readiness barriers, and committed offset/record state rather than `Thread.sleep` followed by asserting `null`.

## 7. Starting Real Kafka and PostgreSQL with Testcontainers

For broker-disconnect and consumer-restart tests to mean anything, at minimum the broker must be a **real instance** managed by the test—not just a mocked `KafkaTemplate`. For DB-backed Order workflows, include a PostgreSQL Testcontainer too:

```java
@Testcontainers
@SpringBootTest
@ActiveProfiles("integration")
class ReservationConsumerRecoveryIT {

    static final String RUN_ID = UUID.randomUUID()
        .toString().replace("-", "");

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("order_it")
            .withUsername("order_it")
            .withPassword("ephemeral-test-only");

    @Container
    static final KafkaContainer KAFKA =
        new KafkaContainer(
            DockerImageName.parse("confluentinc/cp-kafka:7.7.1")
        );

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", POSTGRES::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", POSTGRES::getUsername
        );
        registry.add(
            "spring.datasource.password", POSTGRES::getPassword
        );
        registry.add(
            "spring.kafka.bootstrap-servers",
            KAFKA::getBootstrapServers
        );
        registry.add(
            "app.kafka.orders-topic",
            () -> "order-created-it-" + RUN_ID
        );
        registry.add(
            "app.kafka.reservation-group",
            () -> "reservation-it-" + RUN_ID
        );
    }
}
```

This is a **configuration skeleton**, not yet a test with assertions. `KafkaContainer` class/package and image compatibility depend on your project's Testcontainers version; equivalent Kafka container modules/providers (such as Confluent or Apache Kafka containers) can be used. Images are pinned per policy—never use `latest` arbitrarily. Property names `app.kafka.*` are illustrative custom names; the real application must use them when creating topics/listeners.

### 7.1. Broker Readiness Is More Than Container Process Started

`KAFKA.start()` and a reachable port do not mean topics/consumers are ready. A test may require:

1. Kafka broker started and metadata reachable.
2. Test topic created with compatible partition count/replication factor.
3. Spring listener container started.
4. Consumer group **has received partition assignment**.
5. Producer can publish and receive acks.
6. Only then start fault scenarios or publish test events.

If publishing early with `auto.offset.reset=latest` in a brand-new group before the consumer has committed offsets or assignments, records may be skipped depending on bootstrap order. **Wait for assignment** or configure offsets/startup explicitly.

### 7.2. Standalone Brokers Have Limits

A single-broker Kafka container suffices for testing producer/consumer network I/O, group offsets, retries, consumer restarts, and reconnecting to the **same broker**. It **does not prove** leader election, replication durability, ISR shrinking, rolling broker upgrades, or multi-broker cluster failover. When requirements involve multi-broker failover, stand up an appropriate multi-broker topology and fault the exact node/leader.

### 7.3. Container Lifecycle Must Align with Spring TestContext

Spring TestContext can cache `ApplicationContext` across multiple classes. If a context retains `bootstrap.servers` from class A's stopped Kafka container and gets reused by class B, listeners reconnect to a dead endpoint. Two options: keep the container alive long enough for cached contexts using it, or separate contexts when dynamic properties/ports differ. `@DirtiesContext` can fix some lifecycle mismatches, yet does not automatically wipe broker topics or database rows.

## 8. Isolating IDs and Event Fixtures So Re-Reads Never Affect Other Tests

A fixture helper might look like:

```java
record OrderEventFixture(
    String eventId,
    String orderId,
    String tenantId,
    String operationKey
) {
    static OrderEventFixture fresh() {
        String run = UUID.randomUUID().toString();
        String orderId = "it-order-" + run;
        return new OrderEventFixture(
            "it-event-" + run,
            orderId,
            "tenant-it-" + run,
            "reserve:" + orderId
        );
    }
}
```

Use a **unique `eventId` per business event**, while keeping `eventId`/`operationKey` **constant across redeliveries/retries of that same event**. When testing duplicate handling, resend the exact same event (or induce controlled broker redelivery) and count committed effects. If you generate a new event ID on each resend, the consumer treats them as two valid events and the dedupe test draws wrong conclusions.

### 8.1. Should Topics/Groups Be Fixed or Randomized?

| Approach | Benefit | Trade-Off |
| --- | --- | --- |
| Topic/group per test method | Strong isolation, easy reset | Heavy metadata/topic startup, slower CI |
| Topic per suite, group per class | Balances startup and isolation | Requires unique event IDs and filtering |
| One shared topic/group across all tests | Faster startup | High risk of offset conflicts, late messages, parallel clashes |
| Disposable Kafka per class | Strong network/broker isolation | High Docker startup/resource cost |

If a test needs to **restart a consumer keeping the same group/offset**, do not change the group ID between starts; changing the group ID creates a brand-new group rather than restarting the old consumer. Conversely, to inspect raw retained events from the start for debugging, use a **separate inspection group**, while remembering that an inspection group's results do not prove the business consumer group's offset.

### 8.2. Choosing a Stable Partition Key for Orders

When events for the same order must preserve order within one partition, producers can use `orderId` as the record key. However, Kafka ordering is only guaranteed per partition under appropriate conditions; a consumer group with multiple members does not create global ordering across all partitions. Rebalance tests need visibility into partition assignments and keys/partitions of observed records.

### 8.3. Do Not Let Fixtures "Leak" Outside the Test

Data committed after HTTP/Kafka listeners is not rolled back by test-managed `@Transactional` on the JUnit thread. Clean up by `orderId`, `eventId`, topic/group ownership, or disposable containers, and **wait for consumers to go quiescent** before deleting rows. Never `TRUNCATE` a shared database during parallel runs.

## 9. Observing Consumer Readiness and Committed State

Tests should not rely on `Thread.sleep(2000)` before publishing. A readiness oracle can inspect Kafka listener container assignments:

```java
@Autowired
KafkaListenerEndpointRegistry listenerRegistry;

void awaitPartitionAssignment(String listenerId) {
    MessageListenerContainer container =
        listenerRegistry.getListenerContainer(listenerId);

    assertThat(container).isNotNull();
    await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            assertThat(container.isRunning()).isTrue();
            assertThat(
                container.getAssignedPartitions()
            ).isNotEmpty();
        });
}
```

The `getAssignedPartitions()` API applies to compatible container implementations/versions; for concurrent containers or different Spring Kafka versions, you may need `ConsumerPartitionAssignedEvent`, child-container inspection, or `ContainerTestUtils.waitForAssignment` in test support. What matters is proving **real partition assignment**, not merely that a Spring bean was created.

### 9.1. Asserting Business Commits from an Independent Connection

```java
void awaitOneCommittedEffect(String eventId) {
    await()
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() ->
            assertThat(
                jdbc.queryForObject(
                    """
                    SELECT count(*)
                    FROM processed_events
                    WHERE event_id = ?
                    """,
                    Integer.class,
                    eventId
                )
            ).isEqualTo(1)
        );
}
```

`processed_events` is an illustrative schema, and `jdbc` points to the **real PostgreSQL Testcontainer**. This method proves the row exists and is visible to the reader; if the test reader sits inside an old `REPEATABLE READ` snapshot or uncommitted transaction, it may observe stale data. Use `READ COMMITTED`/fresh transactions per contract when polling.

**Reminder:** `count(*)=1` in `processed_events` does not automatically prove the Order is `CONFIRMED` or Inventory created only one reservation. Full-flow tests require additional assertions on those real resources.

### 9.2. Never Confuse Delivery Counts with Business Processing

In a test, you can use a test-only probe recording `eventId` every time the listener actually receives an event, a DB ledger with unique `eventId` to count processed-once, and a WireMock request journal to count Inventory HTTP calls. Observation table:

| Measurement | Example Result | Interpretation |
| --- | ---: | --- |
| Consumer deliveries | 2 | Event was likely redelivered |
| Handler calls | 2 | Listener entered handler twice |
| Inbox processed row | 1 | DB deduplication succeeded |
| Inventory HTTP requests | 1 or 2 | Depends on checkpoint/idempotency |
| Inventory committed reservations | 1 | Provider-side idempotency succeeded |

**Pick data sources matching the exact boundary**: a Mockito probe on the handler measures invocations, not committed database state.

## 10. Baseline: Kafka Consumer Succeeds Before Faults Are Injected

Before disconnecting the broker or restarting listeners, prove the system works when healthy:

```java
@Test
void givenHealthyBroker_whenPublishing_thenOrderBecomesConfirmed()
        throws Exception {
    OrderEventFixture fixture = OrderEventFixture.fresh();
    arrangeCommittedPendingOrder(fixture);
    stubInventorySuccess(fixture);
    awaitPartitionAssignment("reservation-listener");

    kafkaTemplate
        .send(
            topic,
            fixture.orderId(),
            jsonEvent(fixture)
        )
        .get(10, TimeUnit.SECONDS);

    await()
        .atMost(Duration.ofSeconds(20))
        .untilAsserted(() -> {
            assertThat(
                readCommittedOrderStatus(fixture.orderId())
            ).isEqualTo("CONFIRMED");

            assertThat(
                countProcessedEvents(fixture.eventId())
            ).isEqualTo(1);
        });

    verifyInventoryRequestsUseOperationKey(fixture);
}
```

`kafkaTemplate`, `topic`, `arrangeCommittedPendingOrder`, `stubInventorySuccess`, and readers are **illustrative test-infrastructure/domain helpers** that must be backed by real beans/migrations and an Inventory HTTP stub. This test verifies events flowing from Kafka into the consumer and business effects committing; it **does not prove** broker failover or consumer restart since no fault occurred.

### 10.1. Producer Ack Differs from Consumer Completion

`KafkaTemplate.send(...).get(...)` succeeds per broker ack configuration, yet the consumer may not have received or committed yet. Use `await()` on committed business state for the final result rather than treating producer ack as the end of a full-flow test.

### 10.2. Diagnose the Baseline Before Injecting Faults

If the baseline already fails, check serializers, topic, group, partition assignment, database migrations, Inventory stub URL, `@KafkaListener` auto-startup, and required tokens/configs. A disconnect test cannot localize faults if the happy path has not verified readiness and event correlation first.

## 11. Listener Lifecycle: Stop/Start Is Not Killing a Process

In Spring Kafka, `KafkaListenerEndpointRegistry` lets you look up listener containers by `id` and manage their lifecycle. A test can stop and start a listener:

```java
@Autowired KafkaListenerEndpointRegistry registry;

void restartListenerGracefully(String listenerId) {
    MessageListenerContainer container =
        Objects.requireNonNull(
            registry.getListenerContainer(listenerId)
        );

    container.stop();
    await()
        .atMost(Duration.ofSeconds(15))
        .untilAsserted(() ->
            assertThat(container.isRunning()).isFalse()
        );

    container.start();
    awaitPartitionAssignment(listenerId);
}
```

This is a **graceful listener lifecycle**, not an accurate simulation of a JVM `SIGKILL`:

- `stop()` may wait for/finish in-flight processing, commit offsets per container config, and leave the consumer group cleanly.
- An abruptly killed consumer process may not finish those graceful steps.
- When trying to induce a failure **before offset commit**, calling `stop()` may miss the target failure window.

Therefore, separate two test names:

1. `givenListenerStopped_whenBrokerHasEvents_thenRestartConsumesBacklog`: tests **normal** restart and backlog draining.
2. `givenConsumerCrashesAfterDbCommitBeforeOffsetCommit_thenRedeliveryIsIdempotent`: tests the crash window using **a process/fault injection able to control the commit boundary**.

### 11.1. Pause/Resume Is Not Equivalent to Stop/Start

Spring Kafka container `pause()` typically tells the consumer to pause record delivery while maintaining poll/heartbeat loops to stay in the group depending on implementation. `stop()` leaves/closes the listener container, potentially triggering a rebalance. To simulate "consumer paused processing temporarily", `pause` fits better; to simulate "consumer process does not exist", `pause` is insufficient.

### 11.2. Boundary Between Application and Broker

Stopping a listener inside the same JVM keeps beans, connection pools, static caches, and JVM memory intact. A **real process restart** creates a fresh consumer instance, losing any local dedupe cache state. To prove inbox/offset durability, include at least one scenario with an independent consumer process/container or controlled context lifecycle restart.

## 12. Testing Backlog Consumption After Consumer Stop and Restart

This is a simple yet valuable test: the consumer **is not running when the event is published**, then restarts and must process the event from Kafka.

### 12.1. Explicit Offset Policy

For a group without a committed offset yet, `auto.offset.reset=earliest` lets it read existing records when the group starts. For a group that already has an offset, Kafka honors that committed offset; `earliest` does not replay from the start on every restart.

```yaml
spring:
  kafka:
    consumer:
      enable-auto-commit: false
      auto-offset-reset: earliest
```

This is an **illustrative** config for a test listener with container-managed offset commits. `enable-auto-commit=false` alone does not dictate exact commit timing: Spring Kafka container `AckMode`, retry/error handler, and listener lifecycle still govern behavior. Avoid reusing a group with stale offsets from earlier runs when testing backlog consumption.

### 12.2. JUnit Test at the Listener Boundary

```java
@Test
void givenStoppedConsumer_whenPublishing_thenRestartProcessesBacklog()
        throws Exception {
    MessageListenerContainer listener =
        Objects.requireNonNull(
            registry.getListenerContainer("reservation-listener")
        );
    listener.stop();
    await()
        .atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
            assertThat(listener.isRunning()).isFalse()
        );

    OrderEventFixture event = OrderEventFixture.fresh();
    arrangeCommittedPendingOrder(event);
    stubInventorySuccess(event);

    kafkaTemplate
        .send(topic, event.orderId(), jsonEvent(event))
        .get(10, TimeUnit.SECONDS);

    // Broker retains the record; business consumer is stopped.
    assertThat(countProcessedEvents(event.eventId()))
        .isZero();

    listener.start();
    awaitPartitionAssignment("reservation-listener");
    awaitOneCommittedEffect(event.eventId());
    assertThat(readCommittedOrderStatus(event.orderId()))
        .isEqualTo("CONFIRMED");
}
```

The helpers are test-fixture examples. If other listeners in the same group remain running and hold the partition containing the event, the event may be processed even while one listener container is stopped; tests must control **all relevant members/assignments**. Also, while the broker is alive and the consumer is stopped, `kafkaTemplate.send().get()` is a producer ack independent of the consumer.

### 12.3. Cleanup When the Test Fails

Do not leave the listener stopped if an assertion throws before `listener.start()`. Use `try/finally` to restore the listener, or isolate suites with dedicated containers/contexts and lifecycle cleanup. If restarting fails, report the failure rather than swallowing the exception; a stopped listener can cause many subsequent tests to time out.

## 13. Crash After DB Commit Before Offset Commit: The Most Important Test

A representative failure window:

```mermaid
sequenceDiagram
    participant K as Kafka
    participant C1 as Consumer instance A
    participant DB as PostgreSQL
    participant C2 as Consumer instance B
    K->>C1: Deliver event E at offset 27
    C1->>DB: BEGIN / update Order + inbox E
    DB-->>C1: COMMIT successful
    Note over C1: Checkpoint: DB committed, offset not committed
    C1--xK: Process crash / connection closed
    Note over K: Group committed offset still before E
    C2->>K: Join same group, receive partition
    K->>C2: Redeliver event E
    C2->>DB: Detect event E already processed
    C2->>K: Ack/commit offset after dedupe
```

### 13.1. Conditions to Reproduce Accurately

- Group has a committed offset **before event E**.
- Consumer A polled E, processed it, and **the DB transaction finished committing**.
- No offset commit covers E yet.
- Consumer A undergoes a **real crash/kill** or fault injected before acknowledgment (not merely graceful `stop()`, which might auto-commit).
- Consumer B starts with the **same group ID** and receives the partition holding E.
- The DB retains the committed row/inbox entry for E across restarts.

If you change the group ID on restart, Kafka creates a new group and may replay records per reset policy; that is a **different replay test**, not proof of same-group recovery after a crash.

### 13.2. Use a Checkpoint at the Commit Boundary, Not Sleep

Inside the worker process under test, you can design a test-only hook:

```java
void handleWithControlledCheckpoint(
        OrderCreated event,
        Acknowledgment acknowledgment) {
    // Business method runs through Spring proxy/TransactionTemplate.
    reservationProcessor.processAndCommit(event);

    checkpoint.signal("db-committed", event.eventId());
    checkpoint.awaitPermission("allow-offset-ack", event.eventId());

    acknowledgment.acknowledge();
}
```

`checkpoint` is a **conditional test seam enabled only in test environments**, not a built-in Spring API. The hook must run **after the transaction has truly committed**, e.g., a `@Transactional` service invoked through a proxy returning post-commit or a completed `TransactionTemplate.execute(...)`. Placing the hook right after `repository.saveAndFlush()` **inside the same transaction** only proves flush, not commit.

### 13.3. Crashing a Worker Differs from Stopping a Listener

A reliable setup uses a **separate consumer process/container**, while JUnit orchestrates from another process:

1. Start test Kafka/PostgreSQL, seed event E and a baseline committed group offset.
2. Start consumer A with the same group and manual ack semantics.
3. Wait for checkpoint `db-committed:E` from consumer A.
4. Verify the group's committed offset has not passed E, via Admin/consumer offset inspection where possible.
5. Kill consumer A **ungracefully**; the barrier is never released to ack.
6. Start consumer B with the same group/config and DB.
7. Wait for partition assignment and redelivery of E to B.
8. Assert one inbox row / one Order effect; Inventory did not create a duplicate reservation.
9. Wait for committed offset after successful processing—do not end the test at "listener called twice".

Depending on the runtime, killing a container/process may trigger timeouts/rebalances taking several seconds; use readiness/assignment events and an overall deadline. Never kill the JVM running **JUnit itself** if it must finish assertions.

### 13.4. What Is a Valid Conclusion?

If probes show consumer A processed E, B received E again, and the DB still holds **one** business effect, the test proves **handler idempotency across redelivery in that failure window**. It does not automatically prove external provider idempotency if Inventory was not measured. Add a provider ledger/request journal if the operation makes HTTP writes.

## 14. Designing an Idempotent Consumer with a PostgreSQL Inbox / Processed-Event Ledger

A minimal ledger can key uniquely on consumer and event:

```sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Key `(consumer_name, event_id)` lets **different** business consumers process the same event independently while the same consumer deduplicates redeliveries. In multi-tenant systems, check whether `eventId` is globally unique per contract or whether `tenant_id`/producer identity must join the unique key.

### 14.1. Testing Atomicity of Inbox + Business Update

```java
@Service
class OrderEventProcessor {
    private final JdbcTemplate jdbc;

    OrderEventProcessor(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void processAndCommit(OrderCreated event) {
        int inserted = jdbc.update(
            """
            INSERT INTO processed_events(consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT DO NOTHING
            """,
            "reservation-consumer",
            event.eventId()
        );

        if (inserted == 0) {
            return; // Already processed this business operation.
        }

        jdbc.update(
            """
            UPDATE orders
            SET status = 'CONFIRMED'
            WHERE order_id = ?
            """,
            UUID.fromString(event.orderId())
        );
    }
}
```

This is a **PostgreSQL-transaction-focused example**. It assumes `orders.order_id` is a UUID, `processed_events` shares the datasource/transaction manager, the event is valid, and the order row already exists. In production, verify affected row counts, tenant/authorization, valid state transitions, and error handling; never commit the inbox marker if the business operation did not actually complete.

**Atomicity:** `INSERT processed_events` and `UPDATE orders` run in the **same DB transaction** when `@Transactional` is invoked via Spring proxy. If the update throws, the inbox insert rolls back with the transaction so redeliveries can retry. Use PostgreSQL Testcontainers to verify real unique constraints/transactions rather than Mockito verification alone.

### 14.2. Concurrent Duplicate Deliveries

Two workers can receive the same event nearly simultaneously (e.g., replay/group restart or duplicate producer records). PostgreSQL unique constraints serialize/resolve insert conflicts according to isolation level. Tests must run concurrent handlers against a real DB and assert:

- One succeeds with the business transition.
- Duplicates produce no new effect.
- Transactions waiting on unique-constraint locks have sensible timeouts/backoff.
- If one worker fails and rolls back, another worker still gets a chance to process; never let the `processed` marker commit before business completion.

### 14.3. Inbox Does Not Protect HTTP Effects Occurring Before the DB Marker

If `processAndCommit` **calls Inventory HTTP before writing/committing the inbox**, Inventory may commit a reservation while the DB transaction rolls back or drops connection, causing retries to call Inventory again. The inbox only protects effects committed **inside the same PostgreSQL transaction**. External side effects require **provider idempotency keys**, durable reservation workflow state/outboxes, or reconciliation; never describe a SQL inbox as a global distributed transaction.

### 14.4. Ensuring Markers Are Not Written "Processed" Too Early

Anti-pattern:

```text
INSERT processed_events(E) COMMIT
CALL Inventory (timeout/fail)
UPDATE orders status (never executes)
```

When Kafka redelivers E, the consumer sees the marker and skips it even though business work never finished. Solution: atomic marker + local business state **only after proper completion**, or a `PENDING/IN_PROGRESS/COMPLETED/RETRYABLE` state machine with lease/recovery semantics—never use a naive boolean "processed" flag blindly.

## 15. Manual Acknowledgment in Spring Kafka: Checking the Right Milestone

When wanting explicit post-commit ack control, configure a container factory with `AckMode.MANUAL_IMMEDIATE` or `MANUAL` per required semantics, with `enable.auto.commit=false`.

```java
@Bean
ConcurrentKafkaListenerContainerFactory<String, String>
manualAckKafkaListenerContainerFactory(
        ConsumerFactory<String, String> consumerFactory) {
    var factory =
        new ConcurrentKafkaListenerContainerFactory<String, String>();
    factory.setConsumerFactory(consumerFactory);
    factory.getContainerProperties().setAckMode(
        ContainerProperties.AckMode.MANUAL_IMMEDIATE
    );
    return factory;
}
```

And the listener:

```java
@KafkaListener(
    id = "reservation-listener",
    topics = "${app.kafka.orders-topic}",
    groupId = "${app.kafka.reservation-group}",
    containerFactory = "manualAckKafkaListenerContainerFactory"
)
public void onMessage(
        ConsumerRecord<String, String> record,
        Acknowledgment ack) {
    OrderCreated event = decodeAndValidate(record.value());
    processor.processAndCommit(event); // DB transaction completed.
    ack.acknowledge();
}
```

`@KafkaListener` here uses test config's Spring placeholders `app.kafka.orders-topic` and `app.kafka.reservation-group`. Imports/APIs match the Spring Kafka version; `processor` and `decodeAndValidate` are illustrative collaborators.

**Semantics note:** `MANUAL_IMMEDIATE` can commit immediately when `acknowledge()` runs on the consumer thread, yet synchronicity and commit outcomes depend on `syncCommits`, broker availability, and configuration. `MANUAL` may batch acks/commits per container mechanics. To prove an offset committed, query the committed group offset after event processing rather than only spying on `ack.acknowledge()`.

### 15.1. Do Not Mix Auto-Commit and Manual Ack Arbitrarily

If `enable.auto.commit=true`, broker offsets can commit on the Kafka client's timer unrelated to business transactions, making "DB commit before ack" checkpoints unreliable. In Spring Kafka containers, defaults and behavior vary across Kafka versions; tests should assert **effective consumer properties and ack mode** in the running context.

### 15.2. Error Handlers Can Advance Offsets Unexpectedly

`DefaultErrorHandler`, retry/recoverers, DLT recoverers, and `ackAfterHandle`/`commitRecovered` can decide whether offsets count as recovered after errors. If a test expects redelivery after restart, verify error handler and retry policies. Simply throwing an exception from `@KafkaListener` **does not guarantee** an event stays at an uncommitted offset forever.

### 15.3. Offsets Are Partition-Scoped

Kafka stores offsets by `(group, topic, partition)`. Committing `offset n+1` indicates the next position to read per semantics; it does not acknowledge a global message ID. When observing consumer restarts, log topic, partition, record offset, and group ID—not only `eventId`.

## 16. Testing Consumer Restarts After Offset Commit

Once the handler succeeds and the offset commits, restarting the same group normally **does not redeliver** the confirmed record unless `seek`/offset reset/replay is triggered per policy:

1. Publish event E and wait for business completion.
2. Observe the group/partition committed offset has surpassed E.
3. Stop and restart the consumer per lifecycle test.
4. Wait for assignment.
5. Verify E is not reprocessed during normal restart.
6. Publish a new event F and confirm the listener keeps functioning.

Item (5) is a negative condition hard to prove with a short `sleep` alone; assert **committed offset before/after restart** and consumer assignment, then publish **sentinel event F** to prove the consumer is live and advancing without reprocessing E. Use a delivery-count probe with a defined observation window, rather than claiming "E can never be redelivered under any future circumstance".

### 16.1. Do Not Call `seekToBeginning()` a Normal Restart

If a test restarts with `seekToBeginning()`, deletes committed group offsets, or changes the group ID, Kafka replays record E by design. That is a **replay/backfill** test, which consumer idempotency must still withstand—but it should not be misrepresented as a normal consumer restart losing offsets.

### 16.2. Graceful Shutdown Can Finish In-Flight Records

In Spring Kafka, `stop()` is typically a graceful lifecycle operation. To test **crashes before offset commit**, use a worker process/kill checkpoint or explicit fault policy. To test **graceful shutdown**, assert the listener finishes/stops within shutdown timeout without dropping mid-flight messages, per container configuration.

## 17. Broker Disconnect While Producer Is Sending: Uncertain Acknowledgement

Kafka producers send records asynchronously. There are at least three distinct outcomes:

- **Cannot connect to broker before sending:** the broker likely has not received the record.
- **Record reached the broker yet acknowledgement was lost:** the producer may get an error/timeout even though the record is in the log.
- **Producer receives success ack:** confirmed per `acks`/cluster configuration; does not mean the consumer processed it or PostgreSQL committed.

```mermaid
sequenceDiagram
    participant P as Kafka producer
    participant K as Kafka broker
    participant C as Consumer
    P->>K: Produce event E
    K->>K: Append record E
    Note over P,K: Ack lost due to network reset
    P--xK: Timeout / request failed
    P->>K: Producer retries per config
    K-->>P: Eventual ack
    K->>C: E may be delivered
```

### 17.1. Different Timeout/Ack Configurations

| Property or API | Control Layer | Must Not Be Inferred |
| --- | --- | --- |
| `acks=all` | Broker confirmation per ISR/replication policy | Consumer committed |
| `enable.idempotence=true` | Kafka producer protocol deduplication within scope | HTTP Inventory is exactly-once |
| `request.timeout.ms` | Wait for response to a single produce request | Total retry budget always equals this value |
| `delivery.timeout.ms` | Delivery upper bound per producer configuration | Record does not exist if the future fails |
| `max.block.ms` | Blocking when metadata/buffer space is constrained | Broker did not receive an earlier record |
| `KafkaTemplate.send(...)` | Future for asynchronous send | Message is already persisted |
| `future.get(5, SECONDS)` | Bound on how long **caller waits on the future** | Cancels producer send or rolls back broker write |

Constraints among `delivery.timeout.ms`, `request.timeout.ms`, `linger.ms`, and retries vary by Kafka client version; tests should verify effective settings. Never lower `delivery.timeout.ms` too aggressively just for fast CI and accidentally create behavior diverging from production.

### 17.2. Testing Producer Recovery with Testcontainers

A scenario:

1. Configure producer against a real test broker with `eventId=E`.
2. Make the broker unreachable via a proxy on the real network path **before sending**.
3. Attempt `send` and await the outcome with a deadline; assert right error/retention retry policy.
4. Restore the network; have the producer resend (or outbox publisher retry) with the same logical event ID.
5. Use an inspection Kafka consumer in a separate group to inspect event E and any records present.
6. Use the business consumer with inbox dedup and assert **one committed effect** even if E appeared multiple times.

Notably, **broker log append count** does not always equal `send` invocation counts; producer retries can be deduplicated by Kafka's idempotence protocol. For network faults after append/before ack, tests must precisely control the ack boundary to validly call it a "lost acknowledgement" test, rather than simply stopping the broker and guessing which window broke.

### 17.3. Outbox Protects Publish Intent, Not Every Duplicate

If Order committed `orders` + `outbox` while Kafka is down, the publisher keeps the event retryable. When the broker returns, the publisher sends and marks published per delivery policy. The window where **Kafka acked while updating the DB `published` marker failed** can cause a resend after restart. Hence `eventId` and consumer dedup must align; never claim outbox gives end-to-end exactly-once.

## 18. Broker Disconnect While Consumer Is Running: Testing Reconnect and Backlog

Brief broker outages typically generate network/reconnect logs in the Kafka client and can impact `poll`, offset commits, or group coordinator interactions. If the consumer JVM stays alive, the client can automatically reconnect once the broker returns, **without restarting the listener**.

### 18.1. Broker Unreachable → Healthy Scenario

```text
Given:
  Kafka broker healthy, topic/group ready.
  Consumer has received partition assignment.
  Event E1 already processed successfully.

When:
  Cut consumer -> broker TCP path (dedicated fault proxy).
  Emit event E2 via an alternate producer path or pending outbox.
  Verify consumer cannot read E2 during the outage window.
  Restore broker connectivity.

Then:
  Consumer reconnects/rejoins group.
  E2 is received and processed within deadline.
  DB/inbox has only one business effect for E2.
  Connection errors do not cause duplicate processing beyond policy.
```

**Topology note:** if the same proxy blocks both producer and consumer, the producer may **fail to send E2 to the broker** during the outage; in that case keep E2 in the outbox or publish after recovery. Never assert "consumer dropped the event" when the producer itself could not publish.

### 18.2. What Does the Test Want to Verify?

| Question | Appropriate Oracle |
| --- | --- |
| Did the client genuinely lose broker connectivity? | Proxy state, client metrics/logs, failed poll/commit/connect |
| Did the broker retain E2 during the outage? | Admin/inspection consumer over a healthy path |
| Did the consumer reconnect successfully? | Partition assignment/rejoin, consumed sentinel |
| Was the backlog processed? | Committed business rows, inbox entries |
| Were offsets committed? | Admin group offset inspection |
| Were there no duplicate effects? | Unique ledger/provider state, not merely handler counts |

### 18.3. Do Not Confuse Reconnect with Restart

A consumer can cycle through disconnects/reconnects repeatedly on flaky networks. If a test simply restarts the Spring context afterward and sees E2 processed, it proves **fresh startup works**, not that a live running client can reconnect. Include at least one recovery test **keeping the same consumer process/JVM alive**.

### 18.4. A Single Broker Does Not Measure Failover

Stopping and starting a standalone Kafka Testcontainer may change its mapped port or reset broker storage depending on lifecycle setup. That test differs from one node in a multi-broker cluster dying while partition leadership fails over to another node. Never use single-broker stop/start results to claim cluster failover/ISR durability is verified.

## 19. Toxiproxy: Injecting Kafka Connection Faults Without Missing the Network Path

Toxiproxy can inject latency, timeouts, packet loss, bandwidth limits, or connection cuts between an application and a dependency. With Kafka, setup is trickier than HTTP: the bootstrap server is only a **discovery endpoint**; the client receives `advertised.listeners`/metadata and may connect **directly** to the broker's advertised address, bypassing the proxy.

```mermaid
flowchart LR
    C["Kafka consumer"] --> PX["Toxiproxy"]
    PX --> B["Kafka broker"]
    C -.->|"Bypassed if metadata points directly to broker address"| B
```

### 19.1. Conditions for Faults to Take Effect

- Consumer/producer are configured to use the **proxied endpoint**, not the broker's direct endpoint.
- Broker metadata advertises an endpoint reachable by the client **through the proxy** or uses an appropriate Kafka-aware network setup.
- The proxy cuts only the target client's connection, not mistakenly blocking `AdminClient`/producers still setting up fixtures.
- Metrics/connection evidence confirm real traffic traverses the proxy.
- Tests use a dedicated fault proxy or clear ownership without blocking brokers serving other tests.

In multi-broker topologies with multiple leaders/partitions, a single proxy in front of bootstrap cannot fault every broker connection. Configure proxies/advertised listeners per topology or inject faults in the right network namespace. This is a **common false-pass bug in fault tests**: the proxy is severed, yet the consumer keeps reading normally because it bypassed it.

### 19.2. Do Not Rely Solely on `KafkaContainer.stop(); start()` for Reconnect Tests

Stopping a container can lose broker state or alter endpoints depending on lifecycle. To test brief network outages while keeping record durability, proxies/controlled network partitions are usually more realistic. To test broker process crashes, use a container/cluster setup supporting restarts with persistent volumes and stable advertised endpoints; verify broker readiness before awaiting consumer recovery.

### 19.3. Network Resets Can Leave Commit Outcomes Uncertain

An offset commit request may reach the broker while its response ack drops. The consumer logs a commit failure/timeout even though the committed offset advanced. Tests must distinguish **client errors** from **actual stored group offsets**. Read committed offsets from an independent `AdminClient`/inspection connection after recovery rather than relying solely on error callbacks.

## 20. Consumer Group Rebalance and In-Flight Records

A rebalance happens when group membership or partition ownership changes (e.g., adding a consumer, crashing a member, session timeout, poll-interval violation). This is distinct from a "dead broker".

### 20.1. Two-Consumer Partition Ownership Scenario

```text
Topic: order.created, 2 partitions
Group: reservation-it

Before:
  Consumer A owns partition 0
  Consumer B owns partition 1

During:
  A crashes while processing offset 27 on partition 0.
  Group detects loss and reassigns partition 0.

After:
  B may own partitions 0 and 1.
  B resumes partition 0 from committed offset.
  E at 27 may be processed again if uncommitted.
```

Actual partition assignment depends on the assignor (`range`/`cooperative-sticky`, static membership, Kafka version) and member/partition counts. Never hardcode "consumer B definitely gets partition 0" when groups have multiple members or different assignors; wait for assignment events and inspect actual ownership.

### 20.2. `session.timeout.ms` and `max.poll.interval.ms` Measure Two Different Issues

| Configuration | Scope | Common Symptom |
| --- | --- | --- |
| `session.timeout.ms` | Broker/coordinator checks member liveness via heartbeats | Member evicted when heartbeats stop |
| `heartbeat.interval.ms` | Heartbeat cadence (per client/group protocol) | Affects membership-detection speed |
| `max.poll.interval.ms` | Maximum gap between consumer `poll` calls | Slow/blocking processing can trigger group rebalance |
| `max.poll.records` | Max records returned per poll | Affects batch processing time |

Rebalance timing and behavior vary with group protocol and consumer client version; **never crank session timeout ultra-low** to "simulate crashes" if it really causes flaky group joins in CI. Use controlled process kills or member join/leave and wait for assignment.

### 20.3. Cooperative vs Eager Rebalance

With cooperative rebalancing, partitions may be revoked/assigned in multiple steps to reduce disruption; with eager rebalancing, ownership shifts more broadly. Tests should observe actual events/callbacks and ensure handlers write zero duplicate side effects, rather than asserting one fixed callback sequence across every Kafka version.

### 20.4. `onPartitionsRevoked` Is Not a Remote Rollback Mechanism

If a consumer already called Inventory and its partition is revoked, the callback cannot automatically undo the provider reservation. You can use callbacks to commit/flush state or stop new work per policy, yet business recovery still requires idempotency/compensation. Never treat `onPartitionsRevoked` as meaning E was never processed.

## 21. Poison Messages, Retries, and Dead Letter Topics/Queues After Restart

An event with invalid JSON, incompatible schema, or domain-contract violations can cause the consumer to fail repeatedly. If after restarting at the same offset it still fails, the listener can get trapped in a **poison-pill loop**, blocking the backlog behind that event.

### 21.1. Classifying Errors and Picking Behavior

| Error | Typical Action | What Tests Must Verify |
| --- | --- | --- |
| Broker temporarily unavailable | Reconnect/backoff | Do not send valid business events to DLT merely for broker outages |
| Transient PostgreSQL connection | Retry within budget | Do not commit offsets prematurely |
| Inventory HTTP 503 | Retry/delay/durable recovery | Stable idempotency key |
| Invalid JSON/schema | Never retry infinitely | Error handling/deserialization recovery or DLT |
| Unknown required event type | Reject/quarantine per contract | Do not silently drop without audit |
| Data violates domain invariant | Fail/park/review or reject per contract | No bogus business effects created |
| Unauthorized Kafka principal/ACL | Fail config, alert | Do not treat as transient forever |

### 21.2. Illustrative Spring Kafka Error Handler and DLT

```java
@Bean
DefaultErrorHandler orderErrorHandler(
        KafkaTemplate<Object, Object> template) {
    DeadLetterPublishingRecoverer recoverer =
        new DeadLetterPublishingRecoverer(
            template,
            (record, error) -> new TopicPartition(
                record.topic() + ".DLT",
                record.partition()
            )
        );

    DefaultErrorHandler handler = new DefaultErrorHandler(
        recoverer,
        new FixedBackOff(200L, 2L)
    );
    handler.addNotRetryableExceptions(
        InvalidOrderEventException.class
    );
    return handler;
}
```

This illustrative template uses compatible Spring Kafka / Spring Framework versions. `FixedBackOff(200L, 2L)` in Spring backoff specifies a 200 ms interval and at most **two backoff/retry executions** per API semantics; actual listener retries may depend on error handler/record processing. `<topic>.DLT` must be provisioned with compatible partition counts, serializers, and partitioner; if the DLT lacks the matching partition index, the recoverer itself can fail.

**Important:** deserialization errors can occur **before the listener method is invoked**. You need `ErrorHandlingDeserializer`/an appropriate container error handler to route poison bytes to the DLT; a `try/catch` inside the listener never sees a record rejected by the deserializer on the poll path.

### 21.3. Offsets After Recovering to a DLT

When an error handler successfully "recovers", the container can advance the offset per `ackAfterHandle`, manual-ack, and `commitRecovered` policies. DLT publishing can also fail if the broker is down; if the offset advances **before the DLT write succeeds** per contract, the message can be lost. A DLT integration test must assert all of:

1. The failing record appears on the DLT with valid correlation metadata.
2. The business group's committed offset advances per recovery policy.
3. A valid record **after the poison event** gets processed.
4. No Order/Inventory effect is created for the poison event.

### 21.4. DLT Is Not Permanent Error Erasure

A DLT is a quarantine/post-mortem channel; it needs an owner, alerts, retention, schemas, ACLs, replay policies, idempotency, and sensitive-data rules. Seeing a DLT record exist does not mean the issue is resolved. When replaying from DLT, `eventId`/operation keys must be preserved or transformed under an explicit contract to avoid duplicate effects.

## 22. Kafka Transactions and the Limits of "Exactly-Once"

A **consume Kafka → transform → produce Kafka** pipeline can use Kafka transactions, a transactional producer, and offsets inside the same Kafka transaction. When configured right, downstream consumers using `isolation.level=read_committed` see only committed transactional records, and offsets are committed to the transaction per framework semantics.

```mermaid
sequenceDiagram
    participant K as Kafka input topic
    participant C as Stream consumer
    participant T as Kafka transaction
    participant O as Kafka output topic
    K->>C: Read record E
    C->>T: Begin Kafka transaction
    C->>O: Produce derived event F
    C->>T: Send consumed offset to transaction
    T-->>O: Commit Kafka writes + offset
```

That is **atomicity within the Kafka domain** per configuration. Never extrapolate it to a system with PostgreSQL/Inventory lacking an additional coordination protocol:

```text
Kafka offset + Kafka output topic  -> can sit inside a Kafka transaction
PostgreSQL orders / inbox          -> separate DB transaction
Inventory HTTP reservation         -> separate remote side effect
```

### 22.1. Two Failure Windows in the DB + Kafka Model

| Order | If Crash Between Commits | Risk |
| --- | --- | --- |
| PostgreSQL commits then Kafka offset commits | Event may redeliver | Duplicate processing without inbox/idempotency |
| Kafka offset commits then PostgreSQL commits | Event may not redeliver despite uncommitted DB | Lost business effect |

Frameworks can order commits across transaction managers, yet **do not automatically create distributed two-phase commits** across all dependencies. Tests should deliberately inject failures in both windows rather than merely asserting `@Transactional` is present.

### 22.2. Real Configuration Checks Required

For Kafka transactions/EOS, tests must verify relevant factors:

- Producer transactional ID/prefix, idempotence, Kafka client/broker compatibility.
- Container transaction manager and listener factory actually using transactions.
- Offsets sent/committed along the expected transactional processing path.
- Consumers reading transactional topics with `read_committed` when required by contract.
- Aborted transactions are never read as committed output.
- Never share a fixed `transactional.id` across multiple concurrent producer instances, which causes unintended fencing.

A test checking only one output record on a happy path does not prove transaction abort/recovery. Inject a failure after produce before transaction commit, assert the output is invisible to `read_committed` consumers, and confirm the input reprocesses per protocol with zero duplicate business effects.

### 22.3. Kafka Streams Differs from Custom `@KafkaListener`

Kafka Streams has its own processing guarantees and state stores; a custom `@KafkaListener` consumer making JDBC writes, HTTP calls, and manual acks **does not automatically inherit Kafka Streams' full exactly-once guarantees**. When changing designs, verify the exact framework, transactional IDs, state-store changelogs, and boundaries.

## 23. RabbitMQ/AMQP: Unacked Deliveries When Channels or Connections Drop

With RabbitMQ/AMQP 0-9-1, a consumer receives messages from a queue and can:

- `basicAck(deliveryTag, false)`: confirm delivery was processed.
- `basicNack(deliveryTag, false, true)`: reject and request requeue (per policy).
- `basicReject(deliveryTag, false)`: reject without requeue, possibly routing to DLX per config.
- Use protocol-level auto-ack mode, where the broker may consider delivery complete before business commits.

When a **consumer channel/connection closes** with deliveries still unacked, the broker typically requeues them for another consumer. That is not a Kafka offset; `deliveryTag` is scoped to the **channel** and cannot serve as an event ID/idempotency key across reconnects.

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant A as Consumer A
    participant DB as PostgreSQL
    participant B as Consumer B
    R->>A: Deliver message M (tag=42)
    A->>DB: Commit business effect of M
    Note over A,R: A loses connection before basicAck
    R->>R: Requeue unacked M
    R->>B: Redeliver M (new tag)
    B->>DB: Deduplicate by stable messageId
    B->>R: basicAck(new delivery tag)
```

### 23.1. RabbitMQ Testcontainers

```java
@Testcontainers
@SpringBootTest
class RabbitConsumerRestartIT {

    @Container
    static final RabbitMQContainer RABBIT =
        new RabbitMQContainer(
            DockerImageName.parse(
                "rabbitmq:3.13-management-alpine"
            )
        );

    @DynamicPropertySource
    static void rabbit(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", RABBIT::getHost);
        registry.add(
            "spring.rabbitmq.port",
            RABBIT::getAmqpPort
        );
        registry.add(
            "spring.rabbitmq.username",
            RABBIT::getAdminUsername
        );
        registry.add(
            "spring.rabbitmq.password",
            RABBIT::getAdminPassword
        );
    }
}
```

This skeleton uses a compatible version of the Testcontainers RabbitMQ module. Credential APIs may differ across versions, and the disposable container's admin account is not equivalent to production-like ACLs. When permissions must be tested, provision a dedicated application principal, scoped exchanges/queues/vhost, and positive/negative ACL cases.

### 23.2. Manual Acknowledgment in Spring AMQP

```java
@RabbitListener(
    queues = "${app.amqp.orders-queue}",
    ackMode = "MANUAL"
)
public void handle(
        OrderCreated event,
        Channel channel,
        @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
        throws IOException {
    processor.processAndCommit(event);
    channel.basicAck(deliveryTag, false);
}
```

This template assumes the listener receives a successfully deserialized DTO, queue/binding are provisioned, and `processor.processAndCommit` finishes the DB transaction. On processing failure, configure intentional nack/reject/retry/DLX and exception handlers. Never call `basicAck` in a `finally` block if the business transaction has not succeeded.

### 23.3. Testing Connection Loss at the Exact Moment

1. Publish message M with a unique composite `messageId`/operation key.
2. Consumer A receives M, commits DB effects, and pauses at a checkpoint **before `basicAck`**.
3. Close/kill the channel or consumer process without sending ack.
4. Wait for the RabbitMQ broker to requeue/redeliver M per queue settings.
5. Consumer B (same queue) receives M, checks the inbox, and creates no duplicate.
6. Ack M with the **new `deliveryTag`** on channel B.
7. Assert the queue holds zero unacked/ready deliveries for M after recovery per contract.

With a large `prefetch` or multiple concurrent messages, the broker may requeue multiple deliveries on channel close; use dedicated queues/test scopes, control prefetch, and filter by message IDs to avoid wrong assertions.

### 23.4. RabbitMQ Publisher Confirms Differ from Consumer Ack

Broker publisher confirms prove the broker accepted the publish per settings; consumer `basicAck` confirms **delivery to one consumer**. Losing a publisher confirm can trigger producer republish even though the message was already enqueued. Use stable message IDs/dedup and never treat publisher confirm success as proof the handler's DB committed.

### 23.5. DLX, TTL, and Infinite Requeues

Unconditional `basicNack(requeue=true)` can create a hot loop on poison messages. Dead-letter policies, TTL retry queues, max redeliveries/headers, or Spring AMQP retry/recoverers must be explicitly designed. Tests verify poison messages reach the DLQ per policy and subsequent valid messages still process—not merely that the consumer threw an exception.

## 24. Inventory HTTP After Broker Restart: Duplicate Requests vs Duplicate Reservations

A consumer may call `POST /reservations` before writing the processed marker to PostgreSQL. When the broker disconnects or the consumer restarts right then, the next attempt may call HTTP again. Two counts differ:

\[
\text{HTTP requests received by Inventory} \ge
\text{Inventory business reservations committed}
\]

Under an idempotent contract, request count can be 2–3 while only one reservation is created. A stateless HTTP stub returning success twice **does not prove the provider** deduplicates; you need a stateful test provider or real Inventory implementation + test DB.

### 24.1. Keeping the Operation Key Stable Across Kafka Redeliveries

```java
record ReservationRequest(
    String orderId, String sku, int quantity
) {}

void reserveFor(OrderCreated event) {
    String key = event.reservationOperationKey();
    inventoryRestClient.post()
        .uri("/reservations")
        .header("Idempotency-Key", key)
        .body(new ReservationRequest(
            event.orderId(), event.sku(), event.quantity()
        ))
        .retrieve()
        .toBodilessEntity();
}
```

`inventoryRestClient` is a `RestClient` configured with the test base URL, and DTOs are illustrative domain types. Never generate `UUID.randomUUID()` **inside each attempt** as the idempotency key. Operation keys may need `tenantId`, request version, and reservation sequence to avoid accidentally deduplicating distinct valid operations.

### 24.2. Testing "Provider Committed, Consumer Crashed"

| Step | Action | Observation |
| --- | --- | --- |
| 1 | Publish E; Consumer A calls Inventory with key K | WireMock/provider journal receives request |
| 2 | Provider writes one reservation and commits | Provider ledger `count(K) = 1` |
| 3 | Fault drops response; consumer does not commit DB/offset | Client timeout / unknown outcome |
| 4 | Consumer A crashes; B starts in same group | E redelivered |
| 5 | B calls Inventory again with key K | Two HTTP requests carry the same K |
| 6 | Provider returns prior result per idempotency | Provider ledger still `count(K) = 1` |
| 7 | B commits Order/inbox and then offset | Committed business state is right |

With only a stateless WireMock scenario and no provider ledger, steps (2) and (6) remain **assumptions** rather than integration evidence. Build a small stateful test provider and verify it, or run the real Inventory service against a test database.

### 24.3. Never Hold PostgreSQL Transactions Open Waiting on Remote Inventory

Calling Inventory inside a long DB transaction holds locks and connections if the remote server times out. Consider a `PENDING_RESERVATION`/durable-intent workflow, idempotency keys, and separate status commits per business contract. Tests should assert transitions and consequences of mid-step crashes instead of assuming one `@Transactional` wrapping HTTP is safe.

## 25. Fault Injection Must Hit the Exact Window, Not Just the Endpoint

```mermaid
flowchart TD
    A["Choose fault"] --> B{"Which milestone to prove?"}
    B --> C["Producer before/after broker append"]
    B --> D["Consumer before/after DB commit"]
    B --> E["Consumer before/after offset ack"]
    B --> F["Inventory before/after provider commit"]
    C --> G["Checkpoint / proxy / broker instrumentation"]
    D --> G
    E --> G
    F --> G
    G --> H["Inject fault and inspect committed state"]
```

Tools play distinct roles:

| Tool | Creates / Controls | Evidence It Does Not Automatically Provide |
| --- | --- | --- |
| WireMock/HTTP test server | HTTP 503, delays, drops/resets within stub capabilities | Kafka broker acked record |
| Kafka Testcontainers | Real Kafka client/broker semantics | Network outages unless faults injected |
| RabbitMQ Testcontainers | Real queues/channels, ack/requeue | PostgreSQL exactly-once |
| Toxiproxy | TCP latency/cuts between client and dependency | Faults on Kafka path if advertised endpoints bypass |
| Process/container kill | Real consumer crash | Exact crash between DB/offset without checkpoints |
| Test-only latch/barrier | Pauses at "DB committed, unacked" | Inherent distributed atomicity |
| Independent `JdbcTemplate` reader | Committed PostgreSQL state | HTTP provider effects unless queried |
| Kafka `AdminClient` | Group offsets/metadata | Listener business completion |

### 25.1. Example Bounded Checkpoint

```java
final class ProcessingCheckpoint {
    final CountDownLatch dbCommitted = new CountDownLatch(1);
    final CountDownLatch allowAck = new CountDownLatch(1);

    void afterCommitBeforeAck() throws InterruptedException {
        dbCommitted.countDown();
        if (!allowAck.await(20, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "No permission to acknowledge event"
            );
        }
    }
}
```

If the checkpoint lives in **a separate process**, the JUnit controller needs a signaling channel (test HTTP endpoint, file/event IPC, test gRPC control, etc.) rather than sharing a JVM `CountDownLatch`. In same-process adapter tests, latches help timing yet **do not simulate killing the entire consumer JVM**.

### 25.2. Wait for the Checkpoint, Then Cut Connectivity

Never do:

```text
send(event)
sleep(400ms)
kill(consumer)
```

because under CI load, the kill can land before the consumer polls or after the offset commits. Instead:

```text
send(event)
wait until consumer checkpoint("db-committed-before-ack", eventId)
assert offset not advanced
kill consumer without graceful ack
start replacement same group
await assignment and redelivery
assert committed business state exactly once
```

If you cannot place a checkpoint at that exact spot, honestly scope the test as **random crash/recovery robustness** rather than claiming it reproduced a specific commit window.

### 25.3. Always Release Barriers During Teardown

Use `try/finally` to release test latches or terminate test workers cleanly if assertions fail. Never leave a worker blocked forever and let subsequent tests run on the same broker/group. On intentional kills, ensure the JUnit controller remains alive and network resources belong exclusively to the test.

## 26. Diagnosing Failing Broker-Disconnect / Consumer-Restart Tests

```mermaid
flowchart TD
    A["Expected post-fault result missing"] --> B{"Did producer get broker ack / event persisted?"}
    B -->|No/unclear| P["Outbox, producer future, Kafka broker connectivity, topic"]
    B -->|Yes| C{"Does consumer have assignment and see event?"}
    C -->|No| G["Group ID, committed offset, reset policy, ACLs, readiness"]
    C -->|Yes| D{"Did handler run and DB commit?"}
    D -->|No| DB["Exception, transaction rollback, retry/error handler, deadlock"]
    D -->|Yes| E{"Did offset commit at right time?"}
    E -->|No| ACK["Ack mode, broker connectivity, redelivery, rebalance"]
    E -->|Yes| F{"Are non-DB side effects right?"}
    F -->|No| INV["Inventory idempotency, timeout, operation key"]
    F -->|Yes| OK["PASS within verified boundaries"]
```

### Scenario A: Producer Send Succeeds, Consumer Never Receives

Check topic/partition, group ID, `auto.offset.reset`, committed group offset, listener `autoStartup`, assignment, and consumer deserialization. If the test publishes before a new group receives assignments with `latest`, records can precede the group's starting position. Do not hastily change `auto.offset.reset` in production; fix test fixtures/readiness.

### Scenario B: Consumer Restart Receives the Event Twice

This can be **correct** at-least-once behavior when the offset had not committed. Questions to ask:

- Did the DB commit one or two effects?
- Did the inbox unique key prevent a second processing?
- Was Inventory reserved twice, or did it receive two requests with one effect?
- Do group/partition/offset match the earlier delivery?

If business effects equal one, do not treat `delivery_count = 2` as a business bug. If an application contract promises zero redeliveries ever, check whether that reflects a mistaken assumption about Kafka semantics.

### Scenario C: Test Stops Listener, Yet Backlog Still Drains

Another consumer member in the same group may be running, or the stopped listener finished a batch already polled. Check **all consumer members** and partition ownership, not just the first container in the registry. For single-consumer tests, start strictly one member or isolate group/test topics.

### Scenario D: Test Kills Consumer, Yet Event Does Not Redeliver

Check whether the committed offset already passed the event **before the kill**, check error-handler/auto-commit settings, verify consumer B uses the **exact same group ID**, check retention, and check whether B received assignment. If the offset already committed, a subsequent crash does not cause replay by default. If consumer B uses a different group with `auto.offset.reset=latest`, it may skip older events as well.

### Scenario E: Toxiproxy Cuts Connection, Yet Consumer Keeps Processing

The Kafka client may have read the advertised broker endpoint and connected **bypassing the proxy**. Inspect topology, metadata, client connection metrics, and proxy traffic; never claim a client is resilient just because it kept reading events while the proxy sat outside the data path.

### Scenario F: After Broker Recovery, Spring Listener Stays Inactive

Check listener container `isRunning`, Kafka group membership, partition assignment, bootstrap/advertised listeners, authentication/ACLs, and whether the consumer error handler stopped on a fatal error. An `AuthorizationException` or invalid credentials cannot be healed by infinite reconnects; that is a security/config failure.

### Scenario G: DLT Has the Event, Yet Offsets Keep Returning to the Poison Record

DLT publish may be failing, or the recovered offset is not committing per `ackAfterHandle`/ack mode. Inspect `DeadLetterPublishingRecoverer`, DLT partitions, serializers, producer acks, and group committed offsets. Do not simply raise retry counts on permanently invalid schemas.

### Scenario H: DB Has Two Processed Rows for the Same `eventId`

Check whether the unique key covers the right consumer/tenant ID, whether `eventId` mutated across retries, whether transactions hit the same datasource/schema, and whether migrations applied. If deduplicating only with an in-memory `Set<String>`, process restarts lose state; a durable ledger is required.

### Scenario I: Redis Cache/Session Shows Stale State After Restart

The consumer may have updated PostgreSQL while post-commit Redis invalidation failed during broker/worker restart. Read **committed PostgreSQL** before concluding the event was lost, then check cache consistency policies, TTLs/retries, or durable invalidation intents; do not equate cache misses/stale cache with unprocessed events.

### Scenario J: Passes Alone in CI, Times Out in Full Suite

Common causes: Testcontainers lifecycle misaligned with Spring context caching; shared topics/groups and late messages; unreset WireMock request journals; background listeners still running during DB cleanup; overloaded Kafka broker/image startups; unreleased latches; destructively stopped shared brokers. Inspect ownership/lifecycle before merely inflating timeouts.

## 27. Observability: Measure at Broker, Consumer, DB, and Provider

A useful diagnostic record for tests:

```text
testRunId             = it-24e9
eventId               = evt-24e9
orderId               = ord-24e9
topic                 = order.created.it
partition             = 1
recordOffset          = 27
consumerGroup         = reservation-it-24e9
consumerInstance      = worker-b
deliveryAttempt       = 2
groupCommittedOffset  = 28
businessDbCommitted   = true
inboxEffectCount      = 1
inventoryRequestCount = 2
inventoryEffectCount  = 1
failurePhase          = after_db_commit_before_offset_ack
finalOrderStatus      = CONFIRMED
```

These values are **an illustrative scenario**. `groupCommittedOffset=28` means the next checkpoint on that partition after record offset 27—not event ID 28. In production logs, never emit raw PII, bearer tokens, Kafka SASL passwords, or sensitive payload fields; dynamic IDs should likewise stay out of high-cardinality metric labels.

### 27.1. Measurements and Evidence Sources

| Measurement | Source |
| --- | --- |
| Producer send invoked | Test adapter/producer interceptor |
| Producer acknowledged | Kafka future/callback, `RecordMetadata` |
| Record exists at broker | Inspection consumer/Admin/valid record scan |
| Listener started | Spring container state |
| Partition assigned | Assignment callback/container introspection |
| Event delivery count | Consumer test probe keyed by `eventId` |
| Committed offset | Kafka `AdminClient`/independent consumer group offset inspection |
| Business effect committed | Independent PostgreSQL reader transaction |
| Provider HTTP requests | WireMock/provider access log |
| Provider reservation committed | Provider ledger/test database |
| Broker disconnect/reconnect | Fault proxy + Kafka client/broker connection metrics |

Not every measurement can be collected in every single test; choose by scope. For example, broker connection metrics show client disconnects yet do not prove records committed.

### 27.2. Offset Inspection via `AdminClient`

A common method to verify group offsets per `TopicPartition`:

```java
TopicPartition tp = new TopicPartition(topic, partition);
try (AdminClient admin = AdminClient.create(
        Map.of(
            AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafkaBootstrapServers
        ))) {
    Map<TopicPartition, OffsetAndMetadata> offsets = admin
        .listConsumerGroupOffsets(groupId)
        .partitionsToOffsetAndMetadata()
        .get(10, TimeUnit.SECONDS);

    OffsetAndMetadata committed = offsets.get(tp);
    assertThat(committed).isNotNull();
    assertThat(committed.offset())
        .isGreaterThan(eventRecordOffset);
}
```

This is a standard Kafka `AdminClient` API pattern that must match your Kafka client version since overloads may differ. Creating an `AdminClient` uses a separate connection to the same broker; if the broker is down, querying offsets will fail until connectivity recovers. Across multiple partitions, never compare an offset from one partition against a record on another partition.

### 27.3. Never Treat Absence Assertions as Absolute Proof

For example, "no DLT event within 300 ms" does not prove one will never arrive. To assert the absence of unwanted side effects, require a **terminal/quiescent checkpoint**, database invariants, and confirmation that the consumer processed a sentinel record after the target event, or an explicitly defined observation window. Bounded polling works well for eventual presence; proving absence under concurrency needs extra synchronization/lifecycle evidence.

## 28. CI Isolation: Never Let Outage Tests Break the Whole Suite

A test actively disconnecting brokers, killing consumers, or closing channels **cannot casually share infrastructure**.

| Shared State | Common Bug | Mitigation |
| --- | --- | --- |
| Kafka topic/group | Other tests' events consumed or rebalanced | Dedicated topic/group or controlled IDs and assignments |
| Test broker container | One test stops the suite's shared broker | Dedicated disposable broker for destructive tests |
| Spring listener registry | Listener left stopped after failed test | Restore in `try/finally` or isolate context |
| Toxiproxy | Toxic left active or proxy address bypassed | Dedicated proxy, verify routing, clean up |
| PostgreSQL orders/inbox | Test B deletes A's rows | Unique IDs, ownership-based cleanup |
| Inventory WireMock | Request counts collide across scenarios | Per-test server, reset when non-concurrent |
| RabbitMQ queues | Unacked redelivery from earlier test | Dedicated queue/vhost, drain/recovery policy |
| Kafka producer transactional IDs | Unexpected producer fencing across workers | Unique prefix per producer/session |
| Cached `ApplicationContext` | Clients point to stopped containers | Align container/context lifetimes |
| Background retries | Late processing after teardown | Quiescence checkpoints and resource ownership |

### 28.1. Cleanup Principles

1. Stop generating new events or requests for the test's operation.
2. Wait for consumer/HTTP retry workers to reach terminal/quiescent state, or terminate isolated processes.
3. Restore network proxy toxics; verify healthy endpoints if shared by the suite.
4. Restore listener state only when intentionally shared.
5. Clean up rows/cache keys/topics/queues owned **solely by this test**.
6. Stop/dispose test-created containers without deleting parallel tests' resources.

When each class runs its own disposable broker/container, destroying the environment after the class replaces per-topic cleanup. However, if a Spring context cache or listening process outlives the container, ensure stale clients are never reused.

### 28.2. Intentional Parallelism

Tests that merely publish/consume distinct event IDs on a shared topic can run in parallel if listener fixtures and cleanup preserve isolation. Tests that **stop brokers** or **reset whole group/topic/producer state** should run in dedicated containers or sequentially in the suite. Never plaster `@DirtiesContext` everywhere to "fix" shared state: it inflates startup costs and does not wipe broker data.

### 28.3. Resource Budgets and Timeouts

- Docker image/broker startup readiness gets its own deadline.
- Consumer group assignment/rejoin uses bounded waits (never demand exactly 100 ms).
- Kafka producer futures use diagnostic timeouts.
- Business outcome polling uses deadlines aligned with contract/CI load.
- Test-wide JUnit `@Timeout` is a guardrail, **not a broker/client delivery timeout**.
- Never reuse one tiny timeout across TLS handshakes, group joins, DB commits, and HTTP reserves.
- Log state **at failure time**: topic, group, partition, offset, broker availability, listener state, and committed DB effects.

### 28.4. Security on Test Brokers

Default Kafka Testcontainers may disable SASL/ACLs, so reconnect tests normally **do not test authentication**. When security is in scope, spin up a test broker with SASL/TLS/ACLs enabled and test the right principals. Rejected connections from `TopicAuthorizationException` or invalid SASL credentials differ from temporary broker outages; infinite reconnects will not fix permissions.

### 28.5. Never Inject Faults Against Production or Shared Staging Unintentionally

Always point Kafka/DB/proxies and Inventory at permitted test environments. Never kill brokers, flush topics, or delete consumer groups on shared staging without explicit permission and scope. For destructive full-flow tests, prefer disposable Testcontainers and synthetic IDs/credentials rather than reading production secrets.

## 29. Broker-Disconnect and Consumer-Restart Test Matrix

The matrix below describes **Given–When–Then** scenarios with clear measurement boundaries. They do not all belong in one class or full-flow test.

| ID | Given | When | Then / Evidence |
| --- | --- | --- | --- |
| `MSG01` | Kafka healthy, listener assigned | Publish event E | Producer ack, consumer DB effect once |
| `MSG02` | Consumer stopped, broker healthy | Publish E then start listener | Backlog E gets processed |
| `MSG03` | Fresh consumer, group has no offset | Publish before assignment with `earliest` | E read per reset policy |
| `MSG04` | Group has committed offset | Restart same group | Resumes from committed offset; acked records not replayed outside policy |
| `MSG05` | E polled, unprocessed/unacked | Kill consumer | E redelivered after same-group restart |
| `MSG06` | DB transaction running | Crash before DB commit | Rolls back / no processed marker |
| `MSG07` | DB committed E, offset uncommitted | Crash consumer | E redelivered, one business effect |
| `MSG08` | DB committed E and offset committed | Graceful restart | E not reprocessed on normal restart |
| `MSG09` | Inbox unique constraint | Send duplicate E concurrently | One committed marker + business mutation |
| `MSG10` | Inbox inserted, business update fails | Roll back DB transaction | No orphan processed marker |
| `MSG11` | Inventory effect committed, response lost | Consumer restarts | Stable key, one provider reservation |
| `MSG12` | Same event E redelivered | Retry Inventory with different key | Test catches duplicate-risk bug |
| `MSG13` | Producer send pending | Broker unreachable before send | Bounded error/retry; outbox stays retryable |
| `MSG14` | Broker appended E, ack lost | Producer retries | Stable `eventId`, no duplicate business effect |
| `MSG15` | Kafka outage, consumer JVM alive | Connectivity restored | Consumer reconnects, backlog drains |
| `MSG16` | Kafka outage, consumer stopped | Broker recovers then restart | Listener assigned, flow resumes |
| `MSG17` | Toxiproxy cuts Kafka | Consumer still reads | Test catches proxy bypass from misrouting |
| `MSG18` | Group A has 2 consumers | Kill consumer owning partition | Partition reassigned, event idempotent |
| `MSG19` | Processing exceeds poll interval | Consumer group impacted | Rebalance detected, in-flight handled per policy |
| `MSG20` | Multi-partition topic | Restart/rebalance | Per-partition ordering only is preserved |
| `MSG21` | Poison JSON record | Consumer polls | `ErrorHandlingDeserializer`/DLT per policy |
| `MSG22` | Poison message between E1 and E2 | Handler errors/recovers | E2 still gets processed |
| `MSG23` | DLT topic not provisioned right | Recover poison record | Test catches DLT publish failure |
| `MSG24` | DLT recovery succeeds | Consumer commits offset | DLT + group offset state match |
| `MSG25` | Kafka transactional output | Abort transaction after send | `read_committed` never sees aborted output |
| `MSG26` | Overlapping same transactional ID | New producer fences old producer | Fencing handled per policy |
| `AMQP01` | RabbitMQ queue holds M, manual ack | Business commits then channel closes | M requeued/redelivered, one effect |
| `AMQP02` | RabbitMQ auto-ack consumer | Crash after delivery before DB commit | Test demonstrates lost-effect risk |
| `AMQP03` | Unacked M on channel A | Consumer B reconnects | New delivery tag, acked on right channel |
| `AMQP04` | Poison message | `basicNack`/DLX per policy | DLT/DLQ and consumer progress right |
| `AMQP05` | Publisher confirm lost | Retry publishing M | Stable message ID, business deduplication |
| `HTTP01` | Inventory HTTP 503 → 201 | Kafka consumer retries HTTP | Request count/operation key right |
| `HTTP02` | Inventory HTTP timeout after commit | Kafka redelivery | One provider effect, Order eventually consistent |
| `DB01` | PostgreSQL connection lost before commit | Consumer handles E | No false processed marker committed |
| `DB02` | PostgreSQL commit succeeded, ack pending | Consumer crashes | DB effect survives, Kafka replay tolerated |
| `CI01` | Two parallel tests with isolated IDs/groups | One test stops its own broker | Other test remains unaffected |
| `CI02` | Cached Spring context | Previous class's Kafka Testcontainer stops | Does not reuse stale bootstrap endpoint |
| `CI03` | Fault proxy enabled | Test fails mid-scenario | Teardown resets toxics/closes connections |
| `CI04` | Background consumer still retrying | Test cleanup | Does not delete other test rows or cause late effects |
| `CI05` | Broker security enabled | Principal lacks Kafka ACL | Authorization failure distinguished from disconnect |

### 29.1. Organizing a Right-Sized Test Suite

- **Policy/unit:** generation of stable `eventId`/operation keys, retry decisions, state machines.
- **PostgreSQL IT:** inbox unique constraints, transaction rollbacks, concurrent duplicates.
- **Kafka IT:** producer acks, listener restarts, offsets, group assignments, rebalances.
- **RabbitMQ IT:** manual acks, channel-close redeliveries, queue DLX.
- **Full-flow critical:** DB + Kafka + stateful Inventory HTTP provider, testing crash windows with checkpoints.
- **Network faults:** Kafka client through proxy, reconnect/recovery keeping process alive.
- **CI resilience:** parallel classes with ownership and container lifecycles.

Do not run a slow full-flow test for every JSON/validation bug; equally, do not use a helper unit test to claim real broker disconnects are handled.

## 30. Ordered Hands-On Exercises and Acceptance Criteria

### Exercise A — Baseline Kafka Testcontainer and Consumer Group

1. Start Kafka Testcontainer with topic `order-created-it-<runId>` and group `reservation-it-<runId>`.
2. Run a real Spring Boot listener and await partition assignment.
3. Insert a `PENDING` Order in PostgreSQL Testcontainer.
4. Publish `order.created` with `eventId`, `orderId`, and operation key.
5. Assert producer ack via metadata, listener receipt, and DB order transitioning to `CONFIRMED`.
6. Record topic, partition, offset, and post-processing committed group offset.

**Acceptance:** one business effect committed; producer ack and consumer commit proven separately; test does not rely on `Thread.sleep`.

### Exercise B — Listener Stop/Start and Backlog

1. Run baseline, keeping topic/group intact.
2. Stop **all listener instances in the group** within test scope; verify no consumer member remains on E's partition.
3. Publish E2 while the listener is stopped; producer still acks.
4. Restart the listener and await assignment.
5. Assert E2 is eventually processed and committed DB state is right.
6. Re-run with another member still active; explain why the outcome changes.

**Acceptance:** clearly distinguishes graceful restart vs member replacement, never confusing them with an offset-window crash.

### Exercise C — Crash After DB Commit Before Offset Commit

Use a Spring Kafka manual-acknowledgment listener and a separate consumer process/container:

1. Seed the group's committed offset prior to E; start consumer A and await assignment.
2. Listener A receives E and calls `OrderEventProcessor.processAndCommit(E)`.
3. Signal checkpoint **after commit** yet before `ack.acknowledge()`.
4. From the JUnit controller, query a fresh PostgreSQL reader to confirm processed marker E committed.
5. Inspect the group's committed offset—confirm it **has not surpassed** E.
6. Kill process A ungracefully.
7. Start consumer B in the same group and await redelivery of E.
8. Assert handler B receives E while the DB holds only one committed business effect.
9. Assert the offset advances after B finishes.

**Acceptance:** explicit evidence of all three milestones—**DB committed / offset uncommitted / redelivery**—not merely "invoked listener twice".

### Exercise D — Two Consumers and Rebalance

1. Create a multi-partition topic and two consumer members in the same group.
2. Record actual assignment; publish an event to a partition owned by consumer A.
3. Pause A inside processing at a checkpoint, then stop/kill A per the failure type under study.
4. Wait for rebalance; verify the surviving member or replacement receives the partition.
5. Verify processing/offsets against committed positions and inbox deduplication.
6. Append a new record to the same partition; verify ordering per contract if required by logic.

**Acceptance:** never hardcode assignments by consumer name; test cases do not depend on a fixed callback order.

### Exercise E — Broker Disconnect Followed by Recovery

1. Use a Kafka container with a topology compatible with fault proxies/advertised listeners.
2. Prove the application connects **through the proxy** without bypassing it.
3. Publish E1 while healthy; observe ack and successful processing.
4. Inject a fault cutting the consumer-to-broker path (keeping an alternate producer path if needed).
5. Publish E2 over the healthy broker path or leave it pending in the outbox.
6. Restore the proxy; await consumer reconnect/reassignment.
7. Assert E2 processes within deadline and committed DB state is right.
8. Restore the fault proxy in `finally` to avoid affecting subsequent tests.

**Acceptance:** test proves reconnect of the **same running consumer** and backlog recovery, not merely starting a new process.

### Exercise F — Poison-Pill and DLT

1. Create compatible topic + `.DLT`; configure `ErrorHandlingDeserializer` when needed.
2. Publish valid event E1, invalid JSON record X, and valid event E2.
3. Configure `DefaultErrorHandler` with a finite retry budget and DLT recoverer.
4. Assert X enters the DLT the expected number of times per contract without creating DB effects.
5. Assert E2 still processes and committed offset advances after recovery.
6. Make broker/DLT unavailable during recovery and verify policy prevents premature offset advancement.

**Acceptance:** no infinite poison-loop and no "skipping" failing records before DLT publish finishes per contract.

### Exercise G — RabbitMQ Channel Crash Before `basicAck`

1. Stand up a RabbitMQ Testcontainer, dedicated queue, and manual-ack consumer.
2. Publish M with a stable message ID.
3. Consumer A commits a Postgres row and pauses at a checkpoint before `basicAck`.
4. Close the channel or kill consumer A.
5. Consumer B receives redelivery, checks `redelivered` flag if appropriate, and **does not** reuse the old delivery tag.
6. Assert one business effect and ack with the new channel/tag.
7. Compare against auto-ack or `basicNack(requeue=false)` per policy.

**Acceptance:** clearly distinguishes AMQP delivery acknowledgments from Kafka group offsets.

### Exercise H — Inventory Reserved, Yet Response Lost

1. Run a stateful Inventory test provider backed by a reservations table.
2. Consumer sends request with key K; provider commits reservation once.
3. Test proxy drops the HTTP response after commit.
4. Consumer fails/restarts or Kafka redelivers the event.
5. Retry request reuses K; provider returns a duplicate-safe result per contract.
6. Assert provider ledger has one reservation and Order committed `CONFIRMED`.

**Acceptance:** never treat HTTP request counts as proof of a single business effect; verify provider implementation/state.

### Self-Check Questions

1. How do Kafka producer ack and consumer offset commit differ?
2. Why can a consumer receive the same event again after PostgreSQL already committed?
3. Why can committing consumer offsets before DB commits lose business effects?
4. Does a `@KafkaListener` finishing an event guarantee the committed group offset already advanced?
5. How do `AckMode.MANUAL_IMMEDIATE` and `enable.auto.commit` affect failure windows?
6. Does `auto.offset.reset=earliest` make a group with existing committed offsets replay from the start?
7. Why does `listener.stop()` not prove crashing a process before ack?
8. Is using a new group to reread messages testing a same-group restart?
9. When does the same event require an inbox unique constraint?
10. Why must processed markers commit alongside business mutations when used for deduplication?
11. Can the inbox alone prevent duplicate Inventory HTTP reservations?
12. Does Kafka producer `enable.idempotence` solve PostgreSQL exactly-once?
13. Why does a producer future timeout not prove the broker failed to append the event?
14. Why might a proxy cutting only the bootstrap endpoint fail to affect a running Kafka client?
15. How do `max.poll.interval.ms` and session heartbeat timeout differ?
16. Where must poison events failing deserialization before `@KafkaListener` be handled?
17. Why must DLT publishing and business group offsets be inspected together?
18. To what scope does a RabbitMQ `basicAck` delivery tag belong?
19. Why can RabbitMQ unacked messages be redelivered after a channel closes?
20. When CI runs in parallel, which shared resources are dangerous to stop or reset?

## 31. Pre-Merge Checklist for Broker-Disconnect / Consumer-Restart Tests

### 31.1. Message Contract and Identity

- [ ] Topics/partitions/groups/queues and event IDs are explicit; no vague names in assertions.
- [ ] Event schemas are versioned, producer/consumer serializers match, and valid failure modes are tested.
- [ ] `eventId` stays unchanged across Kafka redeliveries or producer retries of the same event.
- [ ] Inventory/idempotency operation keys stay unchanged across all HTTP attempts and consumer restarts.
- [ ] Consumers have happy-path tests through a real broker before fault injection.
- [ ] Kafka producer acks are never treated as proof of consumer processing.

### 31.2. Kafka Offsets and Listener Lifecycle

- [ ] Consumer group ID stays stable when testing **same-group restarts**; change group ID only when intentionally testing replays/new groups.
- [ ] `auto.offset.reset` is understood rightly: applies only when no committed offset exists or offsets are invalid per policy.
- [ ] Topics are created before publishing; listeners received partition assignments.
- [ ] `enable.auto.commit`, Spring Kafka `AckMode`, `syncCommits`, and error handlers fit the test.
- [ ] Committed group offsets are checked on the exact topic/partition rather than only spying `ack.acknowledge()`.
- [ ] Graceful `listener.stop()/start()` is distinguished from ungraceful process crashes.
- [ ] Crash tests use a checkpoint confirming **DB commit finished, offset uncommitted**.
- [ ] Tests recover consumers with the same group/partitions and prove redelivery when expected.
- [ ] Post-offset-commit tests do not mistake replays caused by `seek`/reset/new groups.
- [ ] Group rebalances are observed via actual assignments rather than hardcoding callback order or consumer owners.

### 31.3. Database and Business Effects

- [ ] PostgreSQL Testcontainers run real schemas/migrations/unique constraints.
- [ ] Inbox/processed-event markers commit alongside business updates or use a durable recoverable state machine.
- [ ] Concurrent duplicate events never create two committed business effects.
- [ ] Readers checking committed state use independent transactions/connections rather than stale JPA persistence contexts.
- [ ] `@Transactional` on the JUnit thread is not assumed to roll back Kafka listener or HTTP server threads.
- [ ] Inventory HTTP timeouts are not treated as proof the provider failed to create a reservation.
- [ ] When producer/consumer recovery retries, external provider idempotency is verified via committed provider ledgers when in scope.
- [ ] Offset acknowledgments are never confirmed as success before durable business processing satisfies the contract.
- [ ] Kafka transactions/EOS are claimed only within configured Kafka scope, never applied to PostgreSQL + HTTP.

### 31.4. Broker Outages and Networking

- [ ] Broker disconnect tests use Kafka Testcontainers/fault proxies or appropriate test clusters rather than mocked exceptions.
- [ ] Toxiproxy sits truly in the Kafka data path; advertised listeners do not bypass the proxy.
- [ ] Broker unavailability is never confused with SASL/ACL/certificate/serialization errors.
- [ ] At least one test checks client reconnect **keeping the same process**, alongside process restart tests as needed.
- [ ] Post-recovery broker readiness and consumer partition assignments use bounded waits.
- [ ] Uncertain producer acks are reconciled via `eventId`/consumer state rather than assuming rollback from timeouts.
- [ ] Multi-broker failover tests use multi-broker topologies; standalone brokers are never passed off as replica failover tests.
- [ ] Test timeouts/backoffs use appropriate deadlines without guessing races via `Thread.sleep`.

### 31.5. Poison Messages, DLT, and RabbitMQ

- [ ] Error handlers/retry budgets are finite and separate transient vs permanent failures.
- [ ] Pre-listener deserialization errors are handled via matching converters/`ErrorHandlingDeserializer`.
- [ ] DLT topics/partitions/serializers/ACLs exist and are asserted with proper broker acknowledgments.
- [ ] After DLT recovery, offsets advance per policy and subsequent valid messages process.
- [ ] RabbitMQ consumer ack modes are appropriate; redelivery of unacked deliveries after channel close is tested.
- [ ] RabbitMQ delivery tags are never used as business idempotency keys.
- [ ] AMQP publisher confirms and consumer `basicAck` are distinguished.
- [ ] Avoid hot loops of `basicNack(requeue=true)` on poison messages; enforce DLQ/retry policies.

### 31.6. CI Isolation, Cleanup, and Reporting

- [ ] Each test/worker owns dedicated `eventId`, `operationId`, `orderId`, and namespaces/owners.
- [ ] Destructive fault tests never stop shared brokers/consumers used by parallel tests.
- [ ] Spring context cache and Testcontainers lifecycles align, never holding stopped endpoints.
- [ ] Never reset shared WireMock scenarios/groups/topics while other tests use them.
- [ ] Fault proxy toxics/barriers are reset/released in `finally` on test failures.
- [ ] Background workers are quiescent or belong to disposable resources before data cleanup.
- [ ] Never `TRUNCATE`/delete other tests' rows; clean up by exact IDs or disposable DBs.
- [ ] CI diagnostics include `eventId`, topic/partition/offset, group, delivery count, committed DB/provider state, and failure phase.
- [ ] Logs/artifacts exclude bearer tokens, SASL secrets, PII, or sensitive payloads.
- [ ] Test failures clearly identify broker/transport, deserialization, authorization, offset, DB commit, or provider side effects.
- [ ] Reports never promise "exactly once end-to-end" without evidence across every dependency.

## 32. Summary

**Testing broker disconnects or consumer restarts** is more than stopping a Kafka container, restarting a listener, and seeing an event processed. A valuable integration test pinpoints **where the failure happened along the chain publish → broker ack → poll/delivery → business processing → PostgreSQL commit → Kafka offset commit**, because each failure window yields different recovery behavior and risks of duplication or lost effects.

With **Kafka**, broker outages can be handled by live client reconnects while the consumer JVM stays up; consumer crashes can cause uncommitted-offset records to redeliver; group rebalances reassign partition ownership; and poison events need policy-driven error handling/DLT. `listener.stop()` is a graceful lifecycle operation, not a substitute for checkpoint + process kill when targeting a crash **after DB commit, before offset commit**. Kafka producer idempotence/transactions help within matching Kafka boundaries, yet do not turn PostgreSQL and Inventory HTTP into a distributed ACID transaction.

With **RabbitMQ**, focus centers on `basicAck`/`basicNack`, channels, prefetch, and unacknowledged deliveries requeued upon connection loss; it does not use Kafka group offsets. Regardless of protocol, **inbox/processed-event ledgers**, unique business keys, stable external operation keys, and provider idempotency enable safe redelivery handling. Measure **message deliveries, producer acknowledgements, committed offsets, database effects, and provider reservations** separately.

For the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, combine **JUnit 5, Spring TestContext, Kafka/RabbitMQ/PostgreSQL Testcontainers, Toxiproxy, Inventory HTTP stubs or stateful test providers, deterministic checkpoints, and bounded polling**. In CI, isolate topics/groups/rows/connections, avoid destructive impacts on shared brokers, and clean up workers/fault state by ownership. The strongest conclusion is: **after a broker disconnect or consumer restart at the verified milestone, the system recovers, drops zero committed business operations, creates zero duplicate business effects, and leaves durable state matching the contract**.
