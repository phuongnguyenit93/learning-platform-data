# Event Replay and Controlling Duplicate Side Effects on External Systems with Spring AMQP

A system using RabbitMQ can routinely **redeliver messages** when a consumer crashes, a connection drops, or processing reports an error. Beyond automatic redelivery, operations teams may also **replay events** from a dead-letter queue (DLQ), an event store, or a historical data window to recover unfinished work.

Replaying is very useful for recovering data, yet it carries a major risk: **reprocessed events can trigger duplicate side effects on external systems**. For instance, an event requesting shipment creation is sent to a carrier API, the API creates the shipment, and the network drops before the consumer receives the response. RabbitMQ redelivers the event; if the consumer calls the API again unprotected, two shipments may be created for a single order.

In the **End-to-End Reliability** chapter of **SPRING_AMQP**, this lesson explains how to coordinate `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, acknowledgements, retries, dead-lettering, and observability for **safe replays**. The focus is on immutable event identifiers, idempotency at external system boundaries, durable processing state, and handling uncertain outcomes.

## 1. Distinguishing Delivery, Redelivery, Retry, and Replay

Related terms that are not synonymous:

| Term | Meaning | Example |
|---|---|---|
| **Delivery** | Broker dispatches a message to a consumer | RabbitMQ pushes a message from `shipping.requests` to `@RabbitListener` |
| **Redelivery** | Broker re-dispatches a previously unacknowledged message | Consumer crashes before ack; a new connection receives the message again |
| **Retry** | Re-attempting processing after failure, in app, listener container, or broker | Calling an API again after a transient error, with backoff |
| **Replay** | Deliberately feeding a stored or previously seen event back into processing | Replaying a DLQ record after fixing an API configuration |
| **Backfill** | Processing a historical event set to restore or rebuild state | Reading last week's events to populate missing data |

**Redelivery does not necessarily create a new business event.** Delivery tags and the `redelivered` flag belong to the transport delivery layer, not the business effect identity. If republished from a DLQ, the new physical message may carry a new `messageId` or broker metadata, yet the business event must preserve its original identity.

In at-least-once flows, assume a logical event **can be observed multiple times**. The practical goal is ensuring those repetitions produce no extra unintended business side effects.

## 2. Why Is "Once-Only" Hard When External APIs Are Involved?

Suppose a consumer receives an event:

```json
{
  "eventId": "evt-shipment-1042",
  "schemaVersion": 1,
  "orderId": "ORD-1042",
  "addressRef": "ADDR-08"
}
```

The consumer calls `POST /v1/shipments` on the carrier system. Typical failure timings:

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as @RabbitListener
    participant D as Inbox database
    participant P as Carrier API
    B->>C: Event evt-shipment-1042
    C->>D: Write PENDING intent
    C->>P: POST create shipment + Idempotency-Key
    P->>P: Create shipment SHIP-9001
    P--xC: Connection drops before receiving response
    Note over C,D: DONE not saved yet; external effect may have happened
    C-->>B: Processing failed; not acked as success
    B->>C: Retry / replay same eventId
    C->>P: POST again with same Idempotency-Key
    P-->>C: Return previous result SHIP-9001
    C->>D: Save DONE + externalId
    C-->>B: Ack after completion
```

No single shared ACID transaction spans **the consumer's database**, **RabbitMQ**, and **a third-party HTTP API**. Specifically:

- **Ack before calling the API:** the broker may consider the message finished while the create-shipment request was never sent.
- **Call API then ack:** crashing between the two steps can cause RabbitMQ to redeliver the message and call the API a second time.
- **Write DONE before calling the API:** can falsely record the effect as finished even though the API never received the request.
- **Write DONE after calling the API:** semantically cleaner, yet crashing right after the API succeeds still leaves an unknown-outcome window.

Therefore, **simply checking an "already processed events" table in the DB is not enough to prevent duplicate external side effects** if the API does not support idempotency or result lookups. Both sides of the communication boundary must be designed together.

## 3. Three Layers of Duplicate Side-Effect Protection

| Layer | Implementation | Protects against | Limitations |
|---|---|---|---|
| **Stable event identifier** | Immutable `eventId` or business key | Recognizing the same request across retries/replays | An ID alone does not prevent side effects |
| **Consumer inbox / processing ledger** | Status table `PENDING`, `DONE`, fingerprint, external reference | Skipping finished events, detecting altered payloads, crash recovery | Cannot alone guarantee the HTTP API does not execute twice |
| **Idempotency at external system** | `Idempotency-Key` header or unique business key accepted by provider | Multiple calls for one operation create only one logical effect | Depends on provider contract, TTL, key scope, and concurrent request handling |

Use **one stable idempotency key for the same business intent**. For example, `shipment:evt-shipment-1042` appears on the initial send, every retry, and every DLQ replay. Never generate a fresh UUID per API call, as the provider would treat each call as an independent request.

Conversely, when a user intentionally submits **a new shipment request**, issue a new business identifier. Never reuse the same key for two genuinely distinct actions.

### Distinguishing the IDs

| Field | Purpose | Preserved on replay? |
|---|---|---|
| `eventId` | Identifies the logical event to process | **Yes** |
| `orderId` | Identifies the business entity | Yes, though one order can emit multiple event types |
| `messageId` | AMQP message metadata | Not necessarily; do not rely on as sole idempotency key |
| Delivery tag | Used to ack/nack one delivery on a channel | **No** |
| `correlationId` | Matches request/reply or links traces | Context-dependent; does not replace `eventId` |
| `replayAttemptId` | Records an operational replay run | Fresh per replay; does not replace external effect key |
| `externalShipmentId` | Result identifier at the external API | Persist durably once known |

## 4. Designing a Safe Processing Flow

A practical processing flow when the external API **supports an idempotency key**:

```mermaid
flowchart TD
    A[Receive RabbitMQ message] --> V{Payload and eventId valid?}
    V -->|No| DLQ[Reject and route to DLQ]
    V -->|Yes| I[Register inbox PENDING and payload fingerprint]
    I --> H{eventId already exists?}
    H -->|DONE, same payload| ACK[Return so container acks]
    H -->|Different payload| DLQ
    H -->|PENDING, same payload| X[POST external API with stable idempotency key]
    X --> R{Reliable outcome returned?}
    R -->|Success| D[Save DONE and externalId]
    D --> ACK
    R -->|Error / unknown| E[Keep PENDING; retry or DLQ]
    E --> F[Investigate and replay with control]
    F --> A
```

Core rule: **the listener completes normally only when the business state is provably completed**. With `AcknowledgeMode.AUTO`, Spring AMQP acks when the listener method returns normally; if the method throws an exception, the container applies reject/requeue according to its configured error policy.

In practice, concurrent consumers may simultaneously see `PENDING`. The implementation example below relies on **the provider deduplicating concurrent requests sharing the same idempotency key**. If a provider lacks that guarantee, add a claim/lease mechanism, concurrency caps, and a reconciliation step before resending; a unique key in the inbox alone is insufficient.

## 5. Spring Boot Example: Creating a Shipment via an External API

Illustrative example with **Spring Boot 3.2+, Java 17+, RabbitMQ, and PostgreSQL**. The carrier API is a hypothetical API with this specification: accepts an `Idempotency-Key` header, where identical key and payload yield **one logical shipment** and allow retrieving the same result again. With real APIs, check the contract, key length limits, behavior under concurrent duplicate requests, and key retention duration.

### 5.1. Dependencies and configuration

With Gradle in a Spring Boot dependency-managed project:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
    implementation 'org.springframework.boot:spring-boot-starter-web'
    runtimeOnly 'org.postgresql:postgresql'
}
```

`spring-boot-starter-web` provides `RestClient` and Jackson here. If your project already uses another HTTP client, you can swap it while preserving the idempotency design.

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
  datasource:
    url: jdbc:postgresql://localhost:5432/shipping
    username: shipping_app
    password: local-development-only

carrier:
  base-url: http://localhost:8089
```

This is a local development configuration; never commit real passwords to a repository, and configure proper timeouts, TLS, and authentication when calling external APIs in production.

### 5.2. Creating a durable inbox

```sql
CREATE TABLE shipment_inbox (
    event_id          VARCHAR(120) PRIMARY KEY,
    payload_sha256    CHAR(64) NOT NULL,
    status            VARCHAR(20) NOT NULL
                      CHECK (status IN ('PENDING', 'DONE')),
    external_shipment_id VARCHAR(120),
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (
        (status = 'PENDING' AND external_shipment_id IS NULL)
        OR (status = 'DONE' AND external_shipment_id IS NOT NULL)
    )
);
```

Meaning:

- `event_id` is the unique key. Receiving the same event again accesses the same inbox row.
- `payload_sha256` catches cases where someone reuses an `eventId` while changing the external effect's payload. Compute the fingerprint from normalized business data using consistent rules.
- `PENDING` is written **before** calling the API; `DONE` and `external_shipment_id` are written only **after** receiving or reconciling a valid outcome.
- `updated_at` helps track stale events; it does not by itself tell whether an HTTP request was executed by the provider.

Keep the inbox table in a sufficiently durable DB with a retention policy matching the **maximum replay horizon**. Pruning dedup records too early can cause historical events to be treated as brand-new requests.

### 5.3. RabbitMQ topology and error handling

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class ShippingAmqpConfig {
    public static final String EXCHANGE = "shipping.events";
    public static final String REQUEST_QUEUE = "shipping.requests";
    public static final String REQUEST_KEY = "shipment.requested";
    public static final String DEAD_EXCHANGE = "shipping.dead";
    public static final String DEAD_QUEUE = "shipping.requests.dlq";
    public static final String DEAD_KEY = "shipment.failed";

    @Bean
    public DirectExchange shippingExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    public DirectExchange shippingDeadExchange() {
        return new DirectExchange(DEAD_EXCHANGE);
    }

    @Bean
    public Queue shippingQueue() {
        return QueueBuilder.durable(REQUEST_QUEUE)
                .deadLetterExchange(DEAD_EXCHANGE)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    public Queue shippingDeadQueue() {
        return QueueBuilder.durable(DEAD_QUEUE).build();
    }

    @Bean
    public Binding shippingBinding() {
        return BindingBuilder.bind(shippingQueue())
                .to(shippingExchange()).with(REQUEST_KEY);
    }

    @Bean
    public Binding shippingDeadBinding() {
        return BindingBuilder.bind(shippingDeadQueue())
                .to(shippingDeadExchange()).with(DEAD_KEY);
    }

    @Bean("shippingListenerFactory")
    public SimpleRabbitListenerContainerFactory shippingListenerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer configurer) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        // Example routes errors to DLQ for controlled investigation/replay.
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

This example prioritizes routing unhandled errors to the DLQ and **does not yet configure automatic retries**. In production systems, add bounded retries, backoff, delay queues, or a scheduler; define explicitly which error classes are retryable and avoid infinite requeue loops.

Queues are declared durable; still account for message persistence, broker durable storage, publisher confirms, and topology declarations to achieve the desired delivery guarantees.

### 5.4. Event contract and provider API

```java
// These records can be placed in separate Java files in the same package.
public record ShipmentRequested(
        String eventId, int schemaVersion, String orderId, String addressRef) {}

public record CarrierRequest(String orderId, String addressRef) {}

public record CarrierResponse(String shipmentId) {}
```

Hypothetical API:

```http
POST /v1/shipments
Content-Type: application/json
Idempotency-Key: shipment:evt-shipment-1042

{"orderId":"ORD-1042","addressRef":"ADDR-08"}
```

A provider adhering to the assumed contract uses the idempotency key to recognize duplicate intents and avoids creating another shipment on retries. **Not every API has these semantics**, and some APIs retain keys only for a limited window.

Create the HTTP client bean from environment config:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.web.client.RestClient;

@Configuration
public class CarrierClientConfig {
    @Bean("carrierRestClient")
    public RestClient carrierRestClient(
            RestClient.Builder builder, Environment environment) {
        return builder
                .baseUrl(environment.getRequiredProperty("carrier.base-url"))
                .build();
    }
}
```

### 5.5. Inbox processing and external side effects

The following code illustrates **one event leading to one logical shipment** when the provider enforces the idempotency key contract.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class ShipmentProcessor {
    private final JdbcTemplate jdbc;
    private final RestClient carrierClient;
    private final ObjectMapper mapper;

    public ShipmentProcessor(
            JdbcTemplate jdbc,
            @Qualifier("carrierRestClient") RestClient carrierClient,
            ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.carrierClient = carrierClient;
        this.mapper = mapper;
    }

    public void process(ShipmentRequested event) {
        validate(event);
        String fingerprint = fingerprint(event);

        // Record intent before calling external system; DB must commit this step.
        jdbc.update("""
            INSERT INTO shipment_inbox (event_id, payload_sha256, status)
            VALUES (?, ?, 'PENDING')
            ON CONFLICT (event_id) DO NOTHING
            """, event.eventId(), fingerprint);

        InboxRow row = load(event.eventId());
        if (!row.payloadSha256().equals(fingerprint)) {
            throw new IllegalStateException(
                    "Duplicate eventId with different payload: " + event.eventId());
        }
        if ("DONE".equals(row.status())) {
            return; // Event already completed; listener can ack.
        }

        // Stable key across all redeliveries, retries, and replays.
        CarrierResponse response = carrierClient.post()
                .uri("/v1/shipments")
                .header("Idempotency-Key", "shipment:" + event.eventId())
                .contentType(MediaType.APPLICATION_JSON)
                .body(new CarrierRequest(event.orderId(), event.addressRef()))
                .retrieve()
                .body(CarrierResponse.class);

        if (response == null || response.shipmentId() == null
                || response.shipmentId().isBlank()) {
            throw new IllegalStateException("No valid shipment creation result returned");
        }

        // One atomic UPDATE recording the verified outcome.
        int changed = jdbc.update("""
            UPDATE shipment_inbox
            SET status = 'DONE',
                external_shipment_id = ?,
                updated_at = now()
            WHERE event_id = ? AND payload_sha256 = ?
              AND (external_shipment_id IS NULL OR external_shipment_id = ?)
            """, response.shipmentId(), event.eventId(), fingerprint,
                response.shipmentId());

        if (changed != 1) {
            throw new IllegalStateException(
                    "Inconsistent inbox result: " + event.eventId());
        }
    }

    private InboxRow load(String eventId) {
        List<InboxRow> rows = jdbc.query("""
            SELECT payload_sha256, status FROM shipment_inbox
            WHERE event_id = ?
            """,
            (rs, index) -> new InboxRow(
                    rs.getString("payload_sha256"),
                    rs.getString("status")),
            eventId);
        if (rows.size() != 1) {
            throw new IllegalStateException("Inbox row not found: " + eventId);
        }
        return rows.get(0);
    }

    private String fingerprint(ShipmentRequested event) {
        try {
            byte[] data = mapper.writeValueAsBytes(event);
            return HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256").digest(data));
        } catch (JsonProcessingException | NoSuchAlgorithmException e) {
            throw new IllegalStateException("Failed to compute fingerprint", e);
        }
    }

    private void validate(ShipmentRequested event) {
        if (event == null || event.eventId() == null
                || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()
                || event.addressRef() == null || event.addressRef().isBlank()
                || event.schemaVersion() != 1) {
            throw new IllegalArgumentException(
                    "ShipmentRequested missing required fields or invalid schemaVersion");
        }
    }

    private record InboxRow(String payloadSha256, String status) {}
}
```

**Assumptions and limitations of this example:**

1. `JdbcTemplate` uses short independent auto-committed statements in normal mode. The `PENDING` row must commit before the HTTP call. **Do not wrap all of `process()` in a `@Transactional` spanning the network call**, because doing so holds transactions/locks open and leaves the intent uncommitted before a crash.
2. Concurrent invocations with the same `eventId` may all reach the provider while seeing `PENDING`. The example **relies on the provider deduplicating concurrently** via the idempotency key; this is not a local single-flight mechanism.
3. `payload_sha256` here is computed from the deserialized record re-serialized with the same Jackson/schema version. Multi-version systems must define stable canonicalization, handle schema evolution, and flag invalid payload mutations.
4. If a timeout strikes after the provider succeeded and before `UPDATE DONE`, the inbox remains `PENDING`. Replay calls again with the same key to retrieve the prior outcome, or runs **reconciliation** if it is uncertain whether the provider still retains the key.
5. If two requests with the same key return **two different `shipmentId`s**, that violates the assumed idempotency contract. Detect and investigate; a single `UPDATE` statement cannot undo an effect already created in an external system.
6. Configure **connect timeout, response timeout**, in-flight limits, authentication, and HTTP error classification for real clients; those infrastructure settings are omitted here to keep replay mechanics clear.

### 5.6. `@RabbitListener` acks only when processing genuinely finishes

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ShipmentListener {
    private final ShipmentProcessor processor;
    private final ObjectMapper mapper;

    public ShipmentListener(ShipmentProcessor processor, ObjectMapper mapper) {
        this.processor = processor;
        this.mapper = mapper;
    }

    @RabbitListener(
            queues = ShippingAmqpConfig.REQUEST_QUEUE,
            containerFactory = "shippingListenerFactory")
    public void handle(String json) throws JsonProcessingException {
        ShipmentRequested event =
                mapper.readValue(json, ShipmentRequested.class);
        processor.process(event);
        // Normal return => AUTO ack per container mechanism.
    }
}
```

The producer can publish JSON strings to exchange `shipping.events` with routing key `shipment.requested` via `RabbitTemplate.convertAndSend(...)`. To avoid losing events **before the consumer receives them**, the producer must also manage initial event persistence, publisher confirms, `mandatory`/returns where needed, and publish retry policies. Never infer that `convertAndSend()` returning normally means the broker or consumer succeeded.

In this listener configuration, throwing an exception prevents success acking; `defaultRequeueRejected=false` makes the message reject with `requeue=false` and route to the DLQ if the queue has a valid DLX configuration. The DLQ holds messages for follow-up per operational policy; a DLQ neither replays itself nor fixes business errors automatically.

## 6. Replaying Properly from a DLQ

A safe operational workflow includes:

1. **Identify root cause:** external API outage, missing data, schema mismatch, auth failure, timeout with unknown outcome, or code bug. Inspect retry history, listener errors, inbox status, and provider outcomes.
2. **Reconcile external effects:** for shipment-creation events, look up by `eventId`, idempotency key, `orderId`, or external reference if supported by the provider. This is especially critical if prior attempts timed out and the key's TTL expired.
3. **Select event subset:** filter by time range, error type, and schema version; define the reprocessing target. Never automatically replay the entire DLQ blindly before knowing the cause.
4. **Preserve identifying data:** reuse `eventId` and fields identifying the same business action. You may attach a `replayTicket`/`replayAttemptId` header for audit; never use that new header as the idempotency key.
5. **Bounded replay:** throttle rate, concurrency, and retry counts; monitor queue depth, API rate limits, external effect volume, and error rates.
6. **Verify completion:** check inbox `DONE`, valid external IDs, and metrics; close the recovery ticket. Only remove/ack originals from the DLQ under a procedure that ensures durable replay.

Illustrative replay utility **after events have been reviewed**; this method is an operational utility, not a `@RabbitListener` attached directly to the DLQ:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ShippingReplayPublisher {
    private final RabbitTemplate template;
    private final ObjectMapper mapper;

    public ShippingReplayPublisher(
            RabbitTemplate template, ObjectMapper mapper) {
        this.template = template;
        this.mapper = mapper;
    }

    public void replayApproved(String originalJson, String replayTicket)
            throws JsonProcessingException {
        ShipmentRequested event =
                mapper.readValue(originalJson, ShipmentRequested.class);
        if (event.eventId() == null || event.eventId().isBlank()
                || replayTicket == null || replayTicket.isBlank()) {
            throw new IllegalArgumentException("Missing eventId or replayTicket");
        }
        template.convertAndSend(
                ShippingAmqpConfig.EXCHANGE,
                ShippingAmqpConfig.REQUEST_KEY,
                originalJson,
                message -> {
                    message.getMessageProperties()
                            .setHeader("replayTicket", replayTicket);
                    return message;
                });
    }
}
```

**Limitations of this utility:** it illustrates preserving `eventId` when republishing. In real operations, original messages must be stored/read safely with authorization checks, quotas, and auditing; use publisher confirms and watch for unroutable messages before treating republishing as durably successful. Never ack/delete from the DLQ merely because the send method returned.

Broker headers like `x-death` can reflect prior dead-letter cycles, yet should not be used alone to count full retry lifecycles, especially when replays emit new messages. Operational history must be persisted separately.

## 7. When the Provider Does Not Support Idempotency Keys

This is the harder case: a legacy API creates a new shipment on every `POST`, or an email/SMS provider offers no way to query a previously executed request.

An inbox table still helps **reduce reprocessing**, yet cannot close the disconnect window between "API created the effect" and "consumer wrote DONE." There is no general way to guarantee an external effect runs once when the provider supports neither deduplication, result lookup, nor a shared transaction protocol.

In such cases, reinforce with:

- **Unique business keys at the provider** if the API supports them—e.g., `orderId` as an external reference where the provider rejects creating two shipments with the same reference.
- **Inbox claim/lease mechanisms** so one worker processes at a time; use conditional updates or locks to block two consumers from starting simultaneously. Leases do not completely eliminate two workers calling the API if an operation is slow and the lease expires.
- **`UNCERTAIN` state:** after a timeout or disconnect, record that the outcome is unknown instead of assuming failure. Pause automatic retries of dangerous actions until reconciled.
- **Reconciliation:** query by order/reference or provider reports; if confirmed executed, save the external ID and complete the inbox. Only consider resending if the provider confirms it was never processed.
- **Manual workflows / compensation:** for unqueryable APIs, accept the guarantee limits, add human verification steps, and define compensation when duplicates slip through.

Suggested state model:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Persist intent durably
    PENDING --> IN_FLIGHT: Claim and start API call
    IN_FLIGHT --> DONE: Verified executed
    IN_FLIGHT --> UNCERTAIN: Timeout or disconnect
    UNCERTAIN --> DONE: Reconciliation sees effect occurred
    UNCERTAIN --> PENDING: Reconciliation confirms not yet occurred
    IN_FLIGHT --> FAILED: Verifiable permanent error
    FAILED --> PENDING: Fix root cause and approve replay
```

This diagram shows an **extended design option**, not the two-state `shipment_inbox` table in the code example. Implementing it requires additional schema columns, transition rules, claim tokens, lease expiry, timeouts, and dedicated recovery workflows.

When applying "exactly once" to external APIs lacking identifiers or lookups, state the exact **guarantee boundaries** and indistinguishable states instead of promising a nonexistent cross-system transaction.

## 8. How Retry, Ack, Dead-Letter, and Publisher Confirms Coordinate

| Stage | Spring AMQP / RabbitMQ mechanism | What must be ensured |
|---|---|---|
| Producer creates event | DB transaction + outbox when sharing commit with data | No lost events if service crashes between DB commit and publish |
| Publish to exchange | `RabbitTemplate`, publisher confirms, `mandatory`/returns where appropriate | Track broker acceptance of publish and routing capability |
| Queue stores message | Durable queue, message persistence, broker config | Storage durability aligned with failure model; never equate durable queue with every durability condition |
| Consumer reads message | `@RabbitListener`, ack mode `AUTO` or `MANUAL` | Never ack success before completing business effect |
| External effect | Stable `Idempotency-Key`, inbox, provider response | Retries/replays do not create unintended duplicate effects |
| Failure handling | Bounded retries, backoff, DLX/DLQ | No infinite retries, no dropping failed event trails |
| Replay | Operator/workflow replay with audit | Preserve `eventId`, reconcile before retrying risky effects |

**Publisher confirm and consumer ack confirm two different things.** Publisher confirm applies only to the broker handling a publish; consumer ack confirms a delivery per consumer policy. Neither mechanism alone guarantees an external system is affected only once.

When retrying HTTP calls:

- Potentially transient errors like `429`, certain `5xx` responses, or timeouts need backoff, jitter, and `Retry-After` if supplied by the provider.
- Contract errors like bad payloads or missing credentials usually require fixing the root cause before replaying. Never retry all `4xx` responses infinitely.
- Timeout after sending a request is an **unknown state**: the provider may have executed it. Retry automatically only while the idempotency contract remains valid; otherwise reconcile first.
- Cap total attempt counts and time budgets; when routing to a DLQ, preserve full data for later handling.

If an event is replayed weeks later while the provider only retains `Idempotency-Key` for a few hours, the same key **no longer guarantees** the provider recognizes the old request. Inbox retention, replay windows, and provider-side idempotency TTLs must be designed in alignment.

## 9. Replaying Historical Events Can Trigger Unintended Mutations

Replays do not happen only on failed messages. Sometimes you need to re-read every `ShipmentRequested` from last month to rebuild a read model. If you reuse the same `@RabbitListener` that both updates read tables and calls the carrier API, replaying for report recovery can generate new shipments at the carrier.

Two ways to avoid this:

1. **Separate projection handlers from side-effect handlers:** listeners or pipelines rebuilding reports only mutate internal state without calling external APIs. Event contracts and side-effect permissions are cleanly separated.
2. **Distinguish replay contexts:** a consumer must know whether it is performing a read-model backfill or recovering an unfinished shipment creation task. Never use an `isReplay` flag to bypass idempotency checks; base decisions on business semantics and durable state.

In particular, event schemas evolve over time. Before replaying old events, verify:

- Can current consumers read old `schemaVersion` payloads, and does data conversion preserve business meaning?
- Have reference data (addresses, SKUs, prices) changed such that the same event would produce a different effect today?
- If the original command meant "create shipment at time T," is executing it months later still valid?
- Do you need **dry-run** mode, event filtering, or batch approvals before resending?

For costly or irreversible actions, prioritize reconciliation and planning before running bulk replays.

## 10. End-to-End Observability and Auditing

A message often traverses multiple systems: producer, RabbitMQ, consumer, inbox database, external API, and possibly DLQ/replay services. Data needed to explain an incident:

| Data | Question answered |
|---|---|
| `eventId`, `orderId`, `schemaVersion` | Which logical event is this, and under which data contract? |
| `messageId`, routing key, exchange, consumer queue | Which path did the message take through publish and routing? |
| Inbox `status`, `payload_sha256`, `external_shipment_id` | How far did processing get; was an ID reused with altered content? |
| Idempotency key, HTTP status, external reference | What request may the external system have executed? |
| Retry count, error type, `replayTicket` | Why was the event reprocessed, and who triggered replay? |
| Step timestamps, durations, trace ID | How was time spent across broker, DB, and provider? |

Useful metrics: queue depth, unacked messages, DLQ depth, age of oldest failed message, skipped duplicate rate, abnormally stale `PENDING` inbox count, `DONE` rate, HTTP timeouts/`429`/`5xx`, `UNCERTAIN` cases awaiting reconciliation, latency to `DONE`, and successful replay counts.

**Never log raw payloads, addresses, tokens, or sensitive data carelessly**. Log IDs and error types, apply masking/redaction, and protect audit logs since they often touch customer and business data.

## 11. Integration Testing Matrix

Unit tests for `ShipmentProcessor` can mock repositories and APIs, yet integration tests against RabbitMQ, PostgreSQL, and an HTTP test server are essential to validate real boundaries.

| Scenario | What to verify |
|---|---|
| New event processed successfully | One inbox `DONE`, one `externalShipmentId`, listener acks |
| Same event sent twice sequentially | Second attempt skipped by inbox, API does not create a new shipment |
| Two consumers process same `eventId` concurrently | Provider with same idempotency key creates only one logical effect |
| API creates shipment then client times out | Inbox stays `PENDING`; replay recovers prior result or triggers reconciliation |
| App crashes after API succeeds before writing DONE | Redelivery/replay does not create a second shipment |
| DONE saved successfully then RabbitMQ ack lost | Message redelivered; consumer sees DONE and skips calling provider |
| Duplicate `eventId` with different payload | Violation detected; never silently reuse prior shipment |
| API returns unrecoverable error | Message follows reject policy to DLQ for investigation |
| Replay after provider idempotency TTL expires | Does not assume key is still valid; requires reconciliation |
| Backfill rebuilding read model | Produces zero extra external side effects |
| Publisher disconnects before receiving confirm | Proper resend mechanism with consumer deduplication |

**Example failure trace:** if the API creates a shipment and the consumer crashes right before writing `DONE`, expected behavior on restart is receiving the same `eventId`, reading `PENDING` from the inbox, resending with the same idempotency key, and receiving the existing shipment result. If the provider lacks a strong idempotency contract, tests must show the task flagged for reconciliation instead of recklessly re-executing.

## 12. Common Misconceptions

**"RabbitMQ has acks so it never processes duplicates."** False. A message whose side effect already ran before acking can still be redelivered.

**"A unique constraint on `eventId` in the inbox alone keeps external APIs safe."** Not enough. Failures between HTTP success and writing DONE, or two concurrent workers, can still invoke the API multiple times.

**"Generate a new `eventId` on replay to make tracking easier."** That breaks deduplication. Keep the old `eventId` for the same intent and create a separate `replayAttemptId` for auditing.

**"Having `Idempotency-Key` means you can replay at any time."** Depends on provider TTL and semantics. Once retention expires, reconciliation is required.

**"A timeout means the provider did not execute the command."** Cannot be assumed. The effect may have occurred while the client missed the response.

**"Enabling publisher confirms guarantees the consumer and external API succeeded."** Confirm only confirms one stage of publishing; you still must handle consumer acks, business state, and external effects.

### Self-Check Questions

1. Distinguish redelivery from manual replay. Why must both preserve a stable logical `eventId`?
2. Why does writing inbox `DONE` before calling an API risk losing the effect, while writing `DONE` after calling the API risks repeating the effect?
3. If an HTTP request times out after the provider created the shipment, what must the consumer do when receiving the same event again?
4. How do a PostgreSQL unique constraint and a provider-side `Idempotency-Key` solve different problems?
5. When the idempotency key's TTL has expired, how should an old event in the DLQ be handled?
6. Why must replays for rebuilding read models be separated from handlers that trigger external side effects?

**Key takeaway:** RabbitMQ and Spring AMQP deliver and replay messages reliably, yet **end-to-end correctness lives at the boundary of business side effects**. Keep event identifiers immutable, persist a durable inbox, enforce idempotency per external system contracts, ack after completion, classify retries/DLQs, and reconcile uncertain states. When a provider supports neither deduplication nor result lookup, acknowledge the guarantee limits and design controlled recovery workflows.
