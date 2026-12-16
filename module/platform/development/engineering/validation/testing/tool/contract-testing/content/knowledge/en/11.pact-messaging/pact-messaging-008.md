# Limits of Guarantees on Ordering, Retries, Acknowledgements, and Delivery

**Pact message contract testing** helps a message emitter (*message producer*) and a message receiver (*message consumer*) agree on **message contents and metadata**. For example, `billing-service` can confirm it decodes and processes `OrderCreated` events emitted by `order-service`, while `order-service` is verified to generate events compatible with that contract.

However, a message contract is **not** a test of Kafka, RabbitMQ, or real-world delivery infrastructure behavior. It does not prove messages arrive in order, how many times they are retried, when they are acknowledged, whether they are redelivered or lost during failures, or whether business effects apply exactly once.

This lesson belongs to the **Pact Messaging** chapter of the Java/Spring contract testing curriculum with Pact, Pact Broker, and Spring Cloud Contract. The goal is understanding **what Pact protects and what it does not**, then designing supplementary test layers and application mechanisms for ordering, retries, acknowledgements, and delivery semantics in asynchronous systems.

## 1. Context: A Schema-Valid Event Can Still Lead to Wrong Outcomes

Suppose after an order is created, `order-service` emits an event to topic `order-events`. `billing-service` reads the event to create an invoice:

```mermaid
flowchart LR
    A[order-service] -->|OrderCreated| B[(Kafka topic)]
    B -->|poll / deliver| C[billing-service]
    C --> D[(Billing database)]
    C -->|commit offset / ack when appropriate| B
```

Example event:

```json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "orderId": "O-700",
  "aggregateVersion": 12,
  "amount": 125000,
  "currency": "VND"
}
```

Suppose the message has metadata `contentType = application/json` and Kafka record key `O-700`. The consumer reads `eventId` to identify the event, `orderId` to locate the order, `amount`/`currency` to generate the invoice, and `aggregateVersion` to recognize the order's state version.

A Pact message contract can help catch:

- The producer renaming `orderId` to `id` without the consumer knowing how to read it.
- `amount` changing from a number to a string, breaking type conversion.
- `eventType` switching to a value outside the consumer-supported set.
- Consumer-relied metadata changing, provided it was declared in the contract.

Yet a structurally perfect event can still be **delivered twice**, arrive **after a newer event**, be processed by a consumer that **crashes before committing its offset**, or be acknowledged **too early** before writing to the database. Pact does not catch these bugs automatically.

## 2. Four Groups of Guarantees to Separate from Message Contracts

| Topic | Question the system must answer | Does a Pact message contract verify this automatically? |
|---|---|---|
| **Message content** | Are body, types, formats, and metadata compatible across producer/consumer? | **Yes, within declared interactions, matchers, and metadata** |
| **Ordering** | Are events A and B observed/processed in the required order? | **No** |
| **Retries and redelivery** | When processing fails, when/how many times does it retry and can duplicates occur? | **No** |
| **Acknowledgement** | Is offset/ack confirmed before or after processing, and what happens on error? | **No** |
| **Delivery guarantees** | Can events be lost, duplicated, or cause repeated business effects? | **No** |

Pact can check **values of fields related to ordering/dedup**, such as whether `eventId` and `aggregateVersion` have the right types. Yet **a field existing** does not mean the broker preserved order or the consumer handled duplicates properly. That is the difference between a *data agreement* and a *distributed execution agreement*.

## 3. How Is a Pact Message Interaction Executed?

In a Pact **asynchronous message** test setup:

1. The consumer team declares the event it expects to receive: contents, metadata, and matching rules.
2. Consumer tests build a **sample message per Pact** and pass it into the consumer's **real message-handling code** to verify decoding/processing. No real Kafka/RabbitMQ broker is needed here.
3. The Pact is generated and can be published to Pact Broker under the consumer version.
4. Provider verification calls the producer's **real message-generation path** to obtain body/metadata, then compares against the Pact.
5. Provider verification results can be published tagged with the provider version.

```mermaid
flowchart TD
    A[Consumer Pact test: sample message + real handler]
    B[Pact file with body, metadata, matching rules]
    C[Pact Broker]
    D[Provider verification: generate real message]
    E[Compare message against Pact]
    F[Other tests: broker / offset / ack / retry]
    A --> B --> C --> D --> E
    D -. does not replace .-> F
```

This model **differs from HTTP provider verification**: there is not necessarily an HTTP target for Pact to send requests to; the verifier can invoke a configured message-creation method or message provider supported by Pact JVM. Tests still must exercise **real producer/consumer code at the payload creation or handling boundary**, rather than hand-crafting compatible JSON and treating that as proof the production application works.

### Pact Java DSL Example for an Asynchronous Message

Definition skeleton in Pact JVM using `MessagePactBuilder`:

```java
@Pact(consumer = "billing-service", provider = "order-service")
MessagePact orderCreatedPact(MessagePactBuilder builder) {
    return builder
        .expectsToReceive("an OrderCreated message")
        .withContent(new PactDslJsonBody()
            .stringType("eventId", "evt-1001")
            .stringValue("eventType", "OrderCreated")
            .integerType("schemaVersion", 2)
            .stringType("orderId", "O-700")
            .integerType("aggregateVersion", 12)
            .integerType("amount", 125000)
            .stringValue("currency", "VND"))
        .withMetadata(Map.of("contentType", "application/json"))
        .toPact();
}
```

This is an **illustrative Java DSL example**; it must be placed in a consumer test with Pact message/JUnit integration, adding matching imports and dependencies. Module names, annotations, metadata structures, and APIs can differ depending on **Pact JVM version, Pact specification (V3/V4), and message interaction type**. The snippet describes **one message**, does not start Kafka, and does not create an ordered multi-event test.

In the snippet:

- `stringType("eventId", ...)` allows IDs different from the sample while requiring string type; if ID format is part of the agreement, declare a stronger matcher.
- `stringValue("eventType", "OrderCreated")` locks the fixed value the consumer branches on.
- `integerType("aggregateVersion", 12)` only requires integer type; **it does not prove versions arrive in order 11 → 12 → 13**.
- `contentType` is Pact metadata in this example; actual Kafka/RabbitMQ header names may be mapped by serializers/adapters. Pact does not verify that mapping on a broker automatically.

A separate test can verify the consumer handler decodes the sample event and calls the business service properly, yet that does not prove the listener subscribed to the topic, committed offsets, or handled redelivery as expected.

## 4. First Limit: Pact Does Not Guarantee Event Ordering

Suppose `order-service` emits in business order:

```text
OrderCreated  (orderId=O-700, aggregateVersion=12)
OrderPaid     (orderId=O-700, aggregateVersion=13)
OrderCancelled(orderId=O-700, aggregateVersion=14)
```

If the consumer receives `OrderCancelled` before `OrderCreated`, processing can fail or revert database state to an older value. All three Pact message contracts can **PASS individually** because each event matches its schema, with **no proof of ordering across events**.

### Kafka: Ordering Is Primarily Per Partition

Kafka stores records in offset order **within a single partition**. There is no guaranteed global order across multiple partitions. To send events of the **same order** into the same partition, producers commonly use `orderId` as the **record key** with consistent partitioning config. Even then:

- Two different orders in different partitions share no common observable order.
- Multiple consumers in the same group process different partitions in parallel; database write times can differ from record arrival order.
- If the application hands messages off to a thread pool or processes asynchronously after `poll`, completion order can invert even when records are polled sequentially.
- Changing partition count or partitioning strategy can alter how new events distribute; do not treat keys alone as a permanent guarantee across all history.
- Producer/consumer retries, reprocessing, or routing to retry topics can change **business processing order**.

### RabbitMQ: Account for Queues, Competing Consumers, and Requeues

RabbitMQ preserves order while messages sit in a queue under specific conditions, yet multiple consumers, `prefetch`, asynchronous acknowledgements, reject/requeue, priorities, or retry flows can make **completion order** differ from publish order. Never infer an absolute ordering guarantee merely from using a single queue.

### Protecting Ordering Logic at the Application Layer

If business logic requires state to advance strictly by version, you can check:

```java
record OrderEvent(
    String eventId,
    String orderId,
    long aggregateVersion,
    String eventType
) {}

void applyOrderEvent(OrderEvent event) {
    long currentVersion = orderProjection.currentVersion(event.orderId());

    if (event.aggregateVersion() <= currentVersion) {
        return; // Old or duplicate event already processed.
    }

    if (event.aggregateVersion() != currentVersion + 1) {
        throw new MissingPrecedingEventException(event.orderId());
    }

    orderProjection.apply(event);
}
```

This is **illustrative business pseudocode**, not a concurrency-safe implementation: real execution requires transactions and atomic compare-and-update/locking mechanisms so two workers never update a version concurrently. On version gaps, depending on business needs, buffer, retry, or resync snapshots; do not blindly throw forever without a recovery plan.

**Pact protects the schema of `aggregateVersion`; application/broker tests protect version-increment rules.**

## 5. Second Limit: Retries and Redelivery Are Outside the Message Contract

A consumer can handle errors in several ways:

1. Retry immediately during the same delivery up to a bounded count.
2. Throw an exception so the framework/broker redelivers the message.
3. Route to a retry topic/queue with backoff.
4. Move to a dead-letter topic/queue (DLT/DLQ) after allowed attempts or duration.
5. Halt or alert on unprocessable errors.

Pact **does not send messages through Kafka to trigger retries**, manage retry counters, or prove dead-lettering works. A passing Pact test only shows the handler understands one **payload shape** and the producer can generate that shape.

### Distinguishing Transient Failures from Unretryable Errors

| Failure | Example | Usually appropriate policy |
|---|---|---|
| **Transient** | Database disconnect, downstream API temporarily returns `503` | Bounded retries with backoff/jitter per policy |
| **Permanent / poison message** | Payload violates schema, unsupported enum, missing required data | Do not retry forever; log error, DLQ, and investigate |
| **Race / missing prerequisite** | `OrderPaid` arrives before `OrderCreated` | Buffer/retry or restore state per design |
| **Duplicate** | Event with already-processed `eventId` | Detect and skip duplicate effect; may mark handled |

**Retries do not mean once-only processing.** Retries improve tolerance for transient errors while simultaneously increasing the chance of **duplicate processing**. Consumers should be designed to be **idempotent** wherever messages can be redelivered.

An integration test must inject controlled failures and observe attempt counts, backoff delays, final states, and where failed messages end up. Never force contract tests to simulate an entire broker.

## 6. Third Limit: Acknowledgement Is Broker/Client Behavior

**Acknowledgement (ack)** tells the broker or client runtime that a message was accepted for processing at a given milestone. It does **not automatically mean** a business transaction committed successfully. Ack representation differs between Kafka and RabbitMQ:

| System | Mechanism involved | Point to understand |
|---|---|---|
| **Kafka consumer** | Consumer offset and offset commit timing | No per-message ack like RabbitMQ; offset commits mark partition consumption progress within a consumer group |
| **RabbitMQ consumer** | `basicAck`, `basicNack`, `basicReject`, requeue | Confirms or rejects delivery; timing and requeue behavior affect redelivery |
| **Kafka producer** | `acks` setting for broker record writes | **Differs** from consumer offset commits; producer `acks` does not prove consumer processing succeeded |

A common mistake is writing "Kafka ack succeeded" without clarifying whether that refers to **producer acknowledgement** or **consumer offset commit**.

### Both Operation Orders Carry Risk

```text
Scenario A: commit/ack first, write database second
  receive event -> commit offset/ack -> write DB
                                      X crash
  -> message may not be redelivered, business effect is lost

Scenario B: write database first, commit/ack second
  receive event -> commit DB -> commit offset/ack
                              X crash before ack
  -> message may be redelivered, effect risks being written twice
```

Typically, teams prefer **completing durable processing before confirming consumption progress** combined with idempotency mechanisms, though details depend on broker, transaction manager, listener configuration, and business requirements.

A Pact message interaction—even containing an `eventId` field—still **does not** test ack timing, offset commits, consumer group rebalances, or crashes between these two steps.

## 7. Fourth Limit: At-Most-Once, At-Least-Once, Exactly-Once

Three terms easily oversold:

| Phrasing | High-level meaning | Risks / conditions to note |
|---|---|---|
| **At-most-once** | A delivery is processed no more than once under the defined model | Can lose messages when confirming progress before processing |
| **At-least-once** | Messages may be redelivered to improve chance of successful processing | Can receive duplicates; requires idempotency |
| **Exactly-once** | Effects or processing are guaranteed once **within a defined mechanism's scope** | Does not automatically cover external DBs, emails, payments, or all side effects |

For example, Kafka provides idempotent producers and transactions for stronger processing guarantees **within Kafka's supported scope** (particularly coordinated read-process-write across topics and offsets under proper configuration). That **does not automatically ensure** a charge in an external non-Kafka database occurs only once. Additional transaction/sync mechanisms, idempotency keys, and side-effect monitoring are needed.

Concepts to distinguish:

- **Exactly-once delivery:** statement about how many times a message is delivered; must define exact boundaries and feasibility.
- **Exactly-once processing effect:** business side effects apply once even if a message is delivered multiple times; achievable within controlled resources via proper dedup/transactions.
- **Pact verification:** checks payload/metadata compatibility; **does not verify either of the two guarantees above**.

Never write in architecture docs that "Pact tests PASS so events are processed exactly once". Those are non-equivalent forms of evidence.

## 8. Spring Kafka Example: Ack After Processing, Dedup via eventId

When receiving `OrderCreated` events, a pragmatic design is:

1. Listener receives record and decodes using the consumer's **real serializer**.
2. Business service writes the event ID into a processed table and applies side effects **inside the same database transaction**.
3. Only after the service returns successfully (transaction committed) does the listener acknowledge/commit progress.
4. If the listener crashes after DB commit yet before ack, redelivery occurs; the saved event ID prevents creating a second invoice.

Structural Java/Spring example:

```java
record OrderCreatedEvent(
    String eventId,
    String eventType,
    int schemaVersion,
    String orderId,
    long aggregateVersion,
    long amount,
    String currency
) {}

@Component
class OrderCreatedListener {

    private final ObjectMapper mapper;
    private final BillingEventService billing;

    OrderCreatedListener(ObjectMapper mapper, BillingEventService billing) {
        this.mapper = mapper;
        this.billing = billing;
    }

    @KafkaListener(
        topics = "order-events",
        groupId = "billing-service")
    void onRecord(
            ConsumerRecord<String, String> record,
            Acknowledgment ack) throws Exception {

        OrderCreatedEvent event =
            mapper.readValue(record.value(), OrderCreatedEvent.class);

        billing.applyOnce(event);
        ack.acknowledge(); // After durable processing succeeds.
    }
}
```

This listener **assumes** the Spring Kafka container is configured with an appropriate manual acknowledgement mode (such as `AckMode.MANUAL` or `MANUAL_IMMEDIATE` per requirements) and an explicit error handler. Having an `Acknowledgment` parameter alone does not imply the ack mode; how and when offsets actually commit depend on container/broker settings.

Business service:

```java
@Service
class BillingEventService {

    private final ProcessedEventRepository processed;
    private final InvoiceRepository invoices;

    BillingEventService(
            ProcessedEventRepository processed,
            InvoiceRepository invoices) {
        this.processed = processed;
        this.invoices = invoices;
    }

    @Transactional
    public void applyOnce(OrderCreatedEvent event) {
        // insertIfAbsent is a project-built atomic/unique-key operation.
        boolean firstProcessing =
            processed.insertIfAbsent(event.eventId());

        if (!firstProcessing) {
            return; // Event already applied; do not create a second invoice.
        }

        invoices.insertForOrder(
            event.orderId(), event.amount(), event.currency());
    }
}
```

`ProcessedEventRepository.insertIfAbsent` and `InvoiceRepository.insertForOrder` are **illustrative project-defined methods**, not built-in Spring Data APIs. You need a **unique constraint** on event ID and a transaction wrapping both the dedup record and the invoice. Simply doing `existsById` followed by `save` as two separate steps **is unsafe when two workers process concurrently**. Handle insert-if-absent/unique-key violation semantics according to your database.

If two events with different IDs both request invoicing the same order, dedup by `eventId` **is insufficient** to prevent duplicate invoices. Business rules may require a unique key on `orderId` or a dedicated idempotency key. For effects outside the transaction (sending emails, calling payment APIs), add an outbox or suitable idempotency mechanism; local DB transactions do not automatically span external systems.

**Pact can verify `eventId`, `orderId`, and `amount` inside the message. It does not execute acks, transactions, or unique constraints in the code above.**

## 9. Why Do Retries Make Idempotency a Design Requirement?

Trace a realistic execution:

```text
t0: Kafka delivers evt-1001 to billing-service.
t1: Billing writes invoice and saves evt-1001 into processed_events table.
t2: Billing crashes before committing consumer offset.
t3: After restart/rebalance, Kafka redelivers evt-1001.
t4: Billing sees evt-1001 already handled -> skips invoice creation.
t5: Billing commits offset successfully.
```

Receiving twice is completely normal under **at-least-once** semantics. The practical goal is not forbidding broker redelivery, but making **business effects** safe under redelivery.

An integration test must simulate **crash/redelivery states** or at least pass the same message twice through the listener/handler against real storage, asserting only one invoice exists. A Pact test handling one sample event once is insufficient to establish that.

For irreversible actions like payments, idempotency is also needed in the receiving downstream system (e.g., payment providers supporting idempotency keys), not just in the consumer's database. If an email is sent after DB commit yet before offset commit, redelivery could send the email again unless email sending also uses dedup/outbox.

## 10. How to Test Ordering, Retries, and Acks?

Supplementary test layers for Pact should be chosen by risk:

| Goal | Appropriate test | Evidence to observe |
|---|---|---|
| Body and metadata match consumer | **Pact message consumer/provider tests** | Real handler/producer processes/creates contract-compliant messages |
| Serializer, topic, key, headers, and binding | **Integration test with real test broker** | Records sent/received on right topic/queue with keys/headers and encoding |
| Event ordering within an aggregate | **Integration/scenario test** with same key/partition | Final state right, versions never inverted under expected conditions |
| Redelivery after transient failure | **Integration test** with controlled handler failure | Retries/backoff, attempt counts, and eventual success |
| Poison messages and dead-lettering | **Integration test** with unprocessable payload | Message lands in DLT/DLQ per policy, without infinite retries |
| Ack before/after commit | **Failure-injection test** or transaction test | No lost effects or duplicate effects when crashing at boundaries |
| Idempotency | **Concurrency/integration test** with real storage | Repeated event processing writes business effect only once |
| Producer never drops events on DB commit | **Outbox/integration test** | Events durably saved and relay can retry |
| Cross-service end-to-end behavior | **Scoped end-to-end test** | Messages traverse broker and systems reach right business outcome |

**Testcontainers** can run Kafka/RabbitMQ and databases dedicated to Spring test suites. `EmbeddedKafka` can also fit certain goals, yet does not fully replicate multi-broker/partition production characteristics when the application depends on them. Never use production or shared staging brokers to inject failures or kill processes.

### An Integration Scenario Matrix to Have

Suppose the consumer processes `OrderCreated`:

```text
CASE 1: Receive evt-1001 once
  -> create exactly 1 invoice and confirm progress.

CASE 2: Receive evt-1001 again
  -> do not create a second invoice.

CASE 3: Receive version 14 before version 13 of same order
  -> do not overwrite newer state with older state; handle gap per policy.

CASE 4: DB fails transiently then recovers
  -> retry per config, eventually succeed, no lost effect.

CASE 5: Schema-invalid payload cannot deserialize
  -> log error / route to DLT per policy, avoid infinite retry.

CASE 6: Crash after DB commit yet before offset commit
  -> message may redeliver, DB has no duplicate invoice.
```

This is a **scenario outline**, not executed steps. When implementing in CI, define clear observation boundaries (record counts, offsets, DB state, DLT, attempt counts) and retry timeouts to prevent test flakiness.

## 11. Producers Can Drop Events Even While Pact Message Contracts PASS

A failure mode exists even before messages reach the broker:

```text
order-service:
  1. Commit order successfully to database.
  2. Prepare to emit OrderCreated.
  3. Process crashes before sending to Kafka.
```

Pact can verify the `OrderCreated` factory method returns a valid payload, yet **does not prove the event is published after database commit**. If writing orders and sending events lack coordination, the system can end up with an order and no event for billing to process.

A common pattern to solve this is the **transactional outbox**:

1. Within one database transaction, write both the order and an event row to an `outbox` table.
2. A relay reads the outbox and publishes to the broker, retrying on failure.
3. Only mark/advance outbox progress durably after the broker acknowledges per configured level.
4. Consumers still apply idempotency/dedup because the relay can publish duplicates if it crashes between publishing and updating outbox progress.

An outbox improves consistency between the database and event emission, yet **does not guarantee consumers receive messages only once**. Pact likewise does not test transactional outboxes unless teams write dedicated tests for them.

## 12. Role of Pact Broker and CI/CD

In a Java/Spring workflow:

```text
Consumer CI
  -> run real handler with Pact-supplied sample messages
  -> generate Pact for payload/metadata
  -> publish under consumer version

Provider CI
  -> fetch relevant Pacts from Pact Broker
  -> invoke real producer code to build messages
  -> verify body/metadata against matchers
  -> publish verification result under provider version

Broker integration CI
  -> run Kafka/RabbitMQ tests + database tests
  -> verify keys/partitions, retries, acks/offsets, DLT, dedup, outbox

Deployment gate
  -> check message contract compatibility across versions
  -> alongside required integration/failure test results
```

**Pact Broker** stores contracts and verification results by version, supporting `can-i-deploy` when configured properly. It is **not a system tracking message ordering, offset commits, or DLQs**; a provider version passing Pact does not mean the broker delivers messages as expected in all failure scenarios.

A breaking change such as the producer turning `amount` into a string or dropping `eventId` can be caught by Pact if consumer contracts describe those fields. A regression causing a listener to ack too early or a producer to emit duplicate events **will not necessarily fail Pact**; integration tests and runtime telemetry are required to catch it.

### Comparison with Spring Cloud Contract

Spring Cloud Contract can also use contract DSLs to verify message contents and generate corresponding provider tests/stubs. Yet **structurally valid stub messages do not verify Kafka/RabbitMQ delivery, retries, or acknowledgement mechanics**. Whether using Pact or Spring Cloud Contract, test transport and business effects with tools/checks suited to real infrastructure.

## 13. Common Misconceptions and How to Correct Them

| False claim | Why is it wrong? | More accurate phrasing |
|---|---|---|
| "Pact message tests PASS so events arrive in order." | Each interaction tests a message, not delivery chains | "Pact verifies content; ordering is tested separately." |
| "Having `eventId` guarantees no duplicate processing." | An ID only enables detection; code must store/check atomically | "Consumer has dedup/idempotency proven by integration tests." |
| "Kafka `acks=all` means billing finished processing." | That is producer write acknowledgement at the broker | "Producer write ack differs from consumer processing/offset commit." |
| "Offset commit is invoice commit." | Offsets and databases are separate systems/transactions | "Verify commit boundaries alongside retry/dedup mechanisms." |
| "At-least-once means events are never lost." | Depends on retention, durability, policy, and producer–broker path | "Guarantee holds under specific config and failure model." |
| "Kafka's exactly-once applies to external payments too." | Kafka mechanics do not automatically span external side effects | "Exactly-once scope must be explicitly defined and tested." |
| "Retries always fix failures." | Poison messages retry forever; retries cause duplicates | "Classify errors, bound retries, and use DLT/DLQ." |
| "Pact Provider message verify means producer published to right topic." | Verifier may only call message-creation code | "Broker integration tests verify real topics, keys, and serializers." |
| "A consumer handler test proves acks ran." | Handler tests can bypass the listener container | "Acks/offsets must be tested with broker, listener, and runtime config." |

## 14. Designing Observability and Operations for What Pact Cannot See

To make runtime guarantees inspectable and monitorable, establish clear signals:

- **Event identity:** `eventId` stable across retries, `orderId` or aggregate key, explicit schema version.
- **Ordering signal:** meaningful `aggregateVersion` or sequence number; track gaps and stale events when consumers depend on order.
- **Retry signal:** attempt counts, error classes, total retry duration, and DLT message counts.
- **Ack/offset signal:** consumer lag, receive-to-commit latency, commit failures, rebalances, and redelivery counts.
- **Idempotency signal:** duplicate events detected, unique-key conflicts, or duplicate side-effect counts.
- **Producer reliability:** outbox relay lag, pending rows, publish failures, retries, and DLQ/alerts.

Logs and traces should carry correlation IDs or event IDs, while **never logging secrets, payment details, or sensitive payloads**. The goal is separating compatibility bugs (schema/message metadata) from operational bugs (retries, ordering, broker downtime) and business-effect bugs (double charges, missing invoices).

A Pact failure should be treated as a contract-change signal. A spike in consumer lag or DLT messages can happen **even when Pact PASSES** and requires separate alerting.

## 15. Checklist for Designing Message Contracts and Delivery Guarantees

- [ ] Pact checks fields and metadata the consumer actually uses; consumer/provider message tests run real code at event-handling/creation boundaries.
- [ ] Never interpret a single Pact message interaction as an ordering check across multiple events.
- [ ] Where per-aggregate ordering is needed, defined keys/partitions or sequence/version mechanisms.
- [ ] Consumers handle stale, duplicate, or missing prior events under explicit policy.
- [ ] Retries classify transient vs permanent failures, are bounded, and route poison messages properly.
- [ ] Kafka offset commits or RabbitMQ ack/nack mechanics are configured and tested appropriately.
- [ ] Analyzed crashes across the **DB commit ↔ ack/offset commit** boundary.
- [ ] Idempotency/dedup uses business keys and unique constraints/transactions safe under concurrent workers.
- [ ] Test broker integration scenarios cover topics/queues, keys, serializers, retries, DLT, and redelivery.
- [ ] Side effects outside the database use idempotency/outbox or equivalent safeguards as required.
- [ ] Any claim of at-most-once/at-least-once/exactly-once explicitly states **scope and preconditions**.
- [ ] Pact Broker tracks results by exact consumer/provider versions, while integration/failure tests are tracked separately in CI.
- [ ] Telemetry monitors lag, duplicates, retries, DLT, and outbox; never rely solely on Pact PASS status.

**Conclusion:** Pact message contracts primarily protect **the shape and meaning of data exchanged between two services**. Processing order, retries, acknowledgements, and delivery guarantees belong to brokers, listener/producer configs, transactions, and business code; any of these can break even while all Pact message tests stay green. A reliable Java/Spring contract testing strategy **combines Pact with broker integration tests, failure injection, idempotency, and runtime observability** to protect both compatibility and business effects in asynchronous systems.
