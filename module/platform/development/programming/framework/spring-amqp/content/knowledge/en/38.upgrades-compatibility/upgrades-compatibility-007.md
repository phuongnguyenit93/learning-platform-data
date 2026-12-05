# Keeping Exchange, Queue, Routing Key, and Event Schemas Compatible

> **Chapter:** Upgrades and Compatibility  
> **Module:** SPRING_AMQP — learn RabbitMQ integration with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; practice message routing, delivery confirmations, retries, dead-lettering, transactions, and system observability to build reliable asynchronous processing.
>
> **Scope:** Compatibility of **RabbitMQ AMQP 0-9-1 contracts and event schemas** across concurrently running service versions. Code examples illustrate **Spring Boot 3.5.x / Spring AMQP 3.2.x / Java 21**, with RabbitMQ 4.x broker. For Spring AMQP 4.x—especially Jackson components—cross-check the exact target version's APIs. Never assume all services can deploy at the same instant.

## 1. Why Upgrading Message-Driven Apps Is Harder Than Upgrading HTTP

A system can simultaneously have **producer v1**, **producer v2**, **consumer v1**, **consumer v2**, older messages sitting in queues, failed messages in the DLQ, and historical events replayed days later. During rolling updates, these states routinely coexist **at the same time**.

A change that looks like renaming a Java variable can be an external contract change:

- Renaming `orders.events.x` to `orders.v2.x` makes the new producer publish to an exchange lacking compatible bindings.
- Renaming queue `orders.created.q` to `orders.created.v2.q` can strand **ready/unacked messages** on the old queue.
- Changing routing key `order.created` to `order.created.v2` before adding the binding makes messages **unroutable**.
- Renaming JSON field `orderId` to `id` prevents legacy consumers from decoding it.
- Changing `x-queue-type=classic` to `quorum` under **the same queue name** causes `406 PRECONDITION_FAILED` declaration errors.
- Changing the Java package/class in the `__TypeId__` header breaks legacy consumer converters that cannot recognize the new type.

**Core principle:** Exchange names, queue names, routing keys, message headers, JSON fields, and business semantics are **contracts between deployables**, not mere implementation details inside source code.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Identify which topology/schema elements must remain stable when upgrading Spring AMQP.
2. Distinguish **backward-compatible**, **forward-compatible**, and **breaking** changes.
3. Build a producer v1/v2 × consumer v1/v2 matrix, including backlog messages and DLQ replays.
4. Apply **expand → migrate → contract** to exchanges, queues, bindings, and event schemas.
5. Understand why redeclaring a queue/exchange with the same name but different attributes fails, and choose policies or new queues appropriately.
6. Use `RabbitTemplate` with correlated publisher confirms/mandatory returns to detect routing risks without equating ACK with successful consumption.
7. Design JSON envelopes with `eventId`, `eventType`, `schemaVersion`, `aggregateId`, and stable encoding without relying on Java FQCNs.
8. Write contract/integration tests, migration smoke tests, rollback plans, and runbooks for `404`/`406`/unroutable or poison messages.

### 1.2. Running Scenario

**Order Service** publishes `OrderCreated` to direct exchange `orders.events.x` with routing key `order.created`. **Billing Projection** consumes from `billing.orders.created.q`; **Analytics Projection** uses a separate queue.

The new release wants to:

1. Add an optional `promotionCode` field to the event.
2. Change the routing key from `order.created` to `order.created.v2`.
3. Migrate Billing from a classic queue to a quorum queue for durability.
4. Rename a Java class and upgrade Spring AMQP.

You cannot bundle all four changes into a single commit and assume sequential deployment is safe. This lesson separates those boundaries and lays out a rollbackable migration.

## 2. Four Contract Layers That Must Stay Compatible

```mermaid
flowchart LR
    P1["Producer v1/v2"]
    X["Exchange name + type + durability"]
    B["Routing key + bindings"]
    Q["Queue name + type + arguments + vhost"]
    M["Body + headers + schema version"]
    C1["Consumer v1/v2"]
    D["Business DB + inbox/eventId"]
    P1 --> X --> B --> Q --> M --> C1 --> D
```

| Layer | What Must Be Verified | Incompatibility Symptoms |
|---|---|---|
| **Exchange** | Name, type (direct/topic/fanout/headers), durable/auto-delete, arguments, vhost | `406 inequivalent arg` on redeclare; producer publishes to wrong exchange |
| **Queue** | Name, type, durable, exclusive/auto-delete, x-arguments, lifecycle | `406 PRECONDITION_FAILED`, consumer waiting on nonexistent queue, backlog stuck on old queue |
| **Routing** | Routing key, binding destination, exchange-to-exchange routes, alternate exchange | Publisher returned/unroutable or messages routed to an **unintended queue** |
| **Event contract** | Content type, JSON fields/types, enums, timestamps, event ID, schema/version, headers | Deserialization failure, wrong silent defaults, rising DLQ, corrupted business DB writes |

**Vhost is part of the operational contract**: the same name `orders.events.x` in two vhosts represents two different exchanges. Changing `virtual-host` on a producer—even while keeping all names identical—publishes into a completely different topology.

### 2.1. Backward Compatibility vs. Forward Compatibility

Defined from the **consumer** perspective:

- **Backward compatibility:** **new** consumers can read and process **old** messages already sitting in queues/DLQs.
- **Forward compatibility:** **old** consumers can still read and accurately process **new** messages emitted by new producers during the overlap window.
- **Full compatibility during rollout:** both directions are safe across all versions actually coexisting.

Verify **business outcomes**, not merely "JSON parses cleanly". A v1 consumer ignoring a new field may still parse without error yet misbehave if the new field alters the meaning of an existing field.

### 2.2. Mandatory Compatibility Matrix

| Producer Emits | Consumer v1 | Consumer v2 | Purpose |
|---|---|---|---|
| **Producer v1 / event v1** | Must keep working | **Must** work when queues hold legacy data | Maintain active workload and backlog |
| **Producer v2 / event v2** | Must work **if v1 can still receive v2** | Must work | Verify forward compatibility during rolling rollout |
| **DLQ replay from last month** | Depends on retention/supported versions | Must have a migration/upcaster or quarantine | Prevent aged events from becoming poison |
| **Producer rolled back to v1 post-deploy** | Works | Must still accept v1 | Rollback does not break new consumers |

If the `producer v2 → consumer v1` row **cannot** pass, **separate the routes/queues or delay the producer switch** until every relevant consumer has upgraded. Never use a "deploy all at once" button as proof that no old instances remain.

## 3. Keeping Exchange Names and Types Stable

A RabbitMQ exchange is a named routing table within a vhost. Producers publish to an **exchange** and **routing key**; exchanges themselves do not store messages like queues do.

### 3.1. Elements Never to Change Arbitrarily

| Attribute | Initial Example | Risky Change | Recommended Approach |
|---|---|---|---|
| Name | `orders.events.x` | `orders.v2.x` | Create the new exchange first, set up bindings/bridges, migrate deliberately |
| Type | `direct` | `topic` with **same name** | Never redeclare with a different type; use a new exchange and migrate |
| Durable | `true` | `false` with same name | Never redeclare with mismatched properties; evaluate restarts and persistence |
| Auto-delete | `false` | `true` | Exchange may vanish once bindings/consumers drop depending on semantics |
| Alternate exchange | Policy/argument | Change fallback route | Test mandatory returns, destinations, and amplification effects |
| Vhost | `/orders-prod` | `/default` | Effectively switches to a different topology; provision and authorize separately |

A publisher calling `RabbitTemplate.convertAndSend()` without error does not prove the target exchange/bindings are valid; many publish failures surface via **channel exceptions**, publisher confirms, or async returns.

### 3.2. Stable Exchange/Binding Configuration Sample

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class StableOrderTopology {
    static final String EXCHANGE = "orders.events.x";
    static final String KEY_V1 = "order.created";
    static final String LEGACY_QUEUE = "billing.orders.created.q";

    @Bean
    Declarables stableOrderDeclarations() {
        DirectExchange exchange =
            new DirectExchange(EXCHANGE, true, false);
        Queue billing =
            QueueBuilder.durable(LEGACY_QUEUE).build();

        return new Declarables(
            exchange,
            billing,
            BindingBuilder.bind(billing).to(exchange).with(KEY_V1)
        );
    }
}
```

This illustrates the **initial topology**, not code to run alongside a manifest redeclaring the same queue name with a different type. In production, decide **who owns declarations**: Spring `RabbitAdmin`, definitions/IaC, or a controller/operator; avoid competing sources of truth.

### 3.3. Changing Exchange Names via Expand–Contract

If you genuinely need `orders.v2.x`:

1. **Expand:** Declare the new exchange and all destination bindings before any producer uses it.
2. **Prepare consumers:** Ensure new target queues have compatible consumers and downstream idempotency.
3. **Migrate:** Shift producers in a controlled manner; brief dual-publishing or bridging is possible, provided **duplicate physical messages** are accounted for.
4. **Observe:** Measure routing/returns, backlogs on old/new queues, and business outcomes.
5. **Contract:** Remove old bindings/exchanges only when no old producers remain, no events need replay on the old route, and the rollback window has closed.

**Never delete the old exchange the moment producer v2 runs:** an un-restarted v1 process, scheduled job, or outbox relay holding the old `exchange_name` may still publish to it.

## 4. Preserving Queue Names, Types, and Optional Arguments

A queue is both a **consumption endpoint** and a **message store**. Renaming a queue differs from renaming a listener method: the old queue may hold thousands of messages in `ready` or `unacked`.

### 4.1. Redeclaring Under the Same Name Is Not Migration

In RabbitMQ, when declaring an existing queue:

- Equivalent attributes → declaration leaves the queue untouched.
- Inequivalent attributes → the broker typically closes the **channel** with `406 PRECONDITION_FAILED`.
- Some checks, notably `x-queue-type`, can be **relaxed via broker/default queue type settings**; never treat such exceptions as an in-place queue type migration tool.

Suppose a queue already exists:

```java
Queue work = QueueBuilder.durable("billing.orders.created.q").build();
```

If another release declares:

```java
// ANTI-PATTERN if a classic queue with the same name already exists.
Queue work = QueueBuilder.durable("billing.orders.created.q")
    .quorum()
    .build();
```

**Do not expect RabbitMQ to convert data from classic to quorum automatically.** `x-queue-type` is fixed at queue creation; create a **new** queue name with the new type and plan how consumer/publisher traffic migrates to it.

### 4.2. Common Change Matrix

| Change | Risk Level | Upgrade Path |
|---|---|---|
| Add consumer replicas to the **same queue** | Typically topology-neutral | Verify concurrency, ordering, prefetch, and idempotency |
| Change queue name | **Breaking** if publishers/bindings/consumers are out of sync | New queue + bindings first, drain/cutover + rollback |
| Switch classic ↔ quorum/stream | **Breaking**; cannot alter queue type in place | New v2 queue of target type; separate data/traffic migration |
| Change durable/exclusive/autoDelete on same name | May trigger `406` or alter lifecycle unexpectedly | Create a new queue if truly needed; migrate carefully |
| Change `x-max-priority` | Usually immutable after declaration | New queue and re-evaluate ordering/priorities |
| Change TTL, DLX, queue length | Depends on optional arguments vs. policies | Prefer RabbitMQ **policies** where supported; verify precedence |
| Change hardcoded `x-dead-letter-exchange` in app | May cause declaration conflicts | Use policy/versioned queue migration; test full DLQ route |
| Delete old queue after shifting consumers | **Data loss** if ready/unacked messages remain | Drain or replay/reconcile before deleting |

RabbitMQ recommends **policies** for runtime-adjustable optional arguments. However, **client-provided x-arguments typically override user policies**; operator policies have their own precedence and can enforce upper bounds. Thus adding a policy might not override a TTL hardcoded in an old `QueueBuilder`. Never use policies to try changing `x-queue-type` or `x-max-priority`.

### 4.3. Two Different Queues Can Receive the Same Event

```mermaid
flowchart LR
    P["Producer: order.created"]
    X["orders.events.x (direct)"]
    Q1["billing.orders.created.q (classic)"]
    Q2["billing.orders.created.v2.q (quorum)"]
    C1["Billing consumer v1"]
    C2["Billing consumer v2"]
    P --> X
    X -->|binding order.created| Q1 --> C1
    X -->|binding order.created| Q2 --> C2
```

If **both queues** bind with the same routing key, **one publish can deliver a copy to each queue**. This is fan-out **across multiple bindings on a direct exchange**, not "v1 and v2 consumers competing on one queue". If both consumers execute the same side effect, you risk **double business processing**.

Choose one of these strategies:

- **Shadow:** Consumer v2 reads the new queue without committing business side effects, comparing metrics/outputs only, using isolated data or read-only checks.
- **Shared inbox/idempotency:** Both consumer versions may process the same `eventId`, protected by a shared DB transaction/idempotency key (test race conditions carefully).
- **Coordinated cutover:** Only one path is authorized to apply business effects at a time; traffic shift and backlog draining follow an explicit sequence.
- **Independent projections:** If the two queues serve distinct use cases, each logical consumer has its own inbox marker and separate side effects.

**Never deploy dual bindings unintentionally.** Depending on architecture, it is either a valid migration pattern or a business-duplication bug.

## 5. Routing Keys Are Routing Contracts, Not Arbitrary Strings

### 5.1. Direct, Topic, and Default Exchanges Differ

| Exchange Type | Matching Rule | Impact of Changing Key |
|---|---|---|
| **Direct** | Routing key equals binding key | Changing `order.created` → `order.created.v2` loses routes unless a new binding is added first |
| **Topic** | Patterns with `*` (one word) and `#` (0 or more words) delimited by `.` | A new key may match multiple patterns, not just the intended one |
| **Fanout** | Ignores routing key and broadcasts to all bindings | Changing routing key usually leaves routing intact, though consumer metadata/contracts may still care |
| **Default exchange** | Empty exchange name; queues implicitly bound by queue name | Changing queue name directly breaks routing keys targeting that queue |

On a topic exchange, pattern `order.*` matches `order.created` but **does not** match `order.created.v2` (three segments); `order.#` matches both. Never assume adding a suffix keeps all wildcard bindings matching.

### 5.2. Add New Bindings Before Switching Producer Keys

A migration path on **the same queue and compatible event format**:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class RoutingCompatibilityConfig {
    @Bean
    Declarables bothRoutingKeys(
        DirectExchange ordersExchange,
        Queue billingQueue
    ) {
        // These beans represent the existing exchange and queue.
        return new Declarables(
            BindingBuilder.bind(billingQueue).to(ordersExchange)
                .with("order.created"),
            BindingBuilder.bind(billingQueue).to(ordersExchange)
                .with("order.created.v2")
        );
    }
}
```

**Prerequisite:** Both keys must carry **payloads the same consumer can process accurately**. If the new key implies a v2 schema unsupported by old consumers, binding it to the old queue turns messages into poison. In that case, separate queues/consumers by schema or upgrade consumers first.

This snippet covers **binding compatibility** only, assuming `ordersExchange` and `billingQueue` beans already declare matching metadata. Do not recreate the exchange/queue with conflicting properties elsewhere in the project.

### 5.3. Three Phases When Changing Routing Keys

```text
Phase 0:
  Producer v1 --order.created--> [old binding] --> Queue Q

Phase 1: EXPAND routing
  Producer v1 --order.created-->    [old binding] --> Queue Q
  Producer v2 --order.created.v2--> [new binding] --> Queue Q

Phase 2: MIGRATE
  Producer v1 drains to 0; Q still accepts both keys.

Phase 3: CONTRACT
  Remove old binding only when no v1 publishers,
  pending/retrying old outbox rows, or old-key replays remain.
```

Keep **both bindings throughout the rollback window**. If v2 misbehaves and producers roll back to v1, messages with `order.created` must still reach the queue. Overlap duration should reflect **outbox retention, retry schedules, DLQ replay horizons, and legacy replica lifecycles**, not merely deployment duration.

## 6. Publisher Confirms and Returns: Protecting Migration Routing

Spring Boot 3.x configuration:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

With `mandatory=true`, RabbitMQ returns **unroutable** messages via `basic.return`. With correlated confirms, Spring's `CorrelationData` exposes a future carrying ACK/NACK and any returned message.

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class ConfirmedPublisher {
    private final RabbitTemplate rabbit;

    public ConfirmedPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void sendAndCheck(
        String exchange, String routingKey, Message message
    ) throws Exception {
        CorrelationData attempt =
            new CorrelationData(UUID.randomUUID().toString());
        rabbit.send(exchange, routingKey, message, attempt);

        CorrelationData.Confirm confirm =
            attempt.getFuture().get(10, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker did not confirm publish: " + confirm.getReason()
            );
        }
        if (attempt.getReturned() != null) {
            throw new IllegalStateException(
                "Unroutable publish: " +
                attempt.getReturned().getReplyText()
            );
        }
    }
}
```

The synchronous `get` is for clarity; production should manage bounded in-flight confirms and an **UNKNOWN** state on timeout/connection loss. If messages originate from DB transactions, use a transactional outbox to preserve publish intent and retry safely, **never generating a new `eventId` on retry**.

**Three limits to remember:**

1. The broker can send **`basic.return` followed by a publisher confirm ACK** for an unroutable message; ACK alone is insufficient if `getReturned() != null`.
2. **ACK + no return** does not prove a message reached **every intended queue** when an exchange has multiple bindings. It only confirms routing per current broker bindings; if a secondary queue lost its binding while the primary queue still matches, the message may **not be returned**. Verify topology and queue-specific canaries/audits.
3. Publisher confirms do not prove consumers deserialized or committed to DB; you still need listener/DB observability and idempotency.

For a **nonexistent** exchange, the broker may throw a channel-level error instead of `basic.return`; do not assume all routing failures arrive as returns.

## 7. Event Schemas: Compatibility at Wire and Business Levels

JSON enables non-Java services to read events, yet **JSON alone does not guarantee compatibility**. The contract must explicitly define required fields, optional fields, value types, units, enum policies, timestamp formats, and schema versions.

### 7.1. Event v1 and v2 Examples

**V1 — already stored in the queue:**

```json
{
  "eventId": "1ec1a6d9-33dd-4f6f-a24d-3c64008c96cf",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "aggregateId": "order-1001",
  "occurredAt": "2026-11-26T08:00:00Z",
  "payload": {
    "orderId": "order-1001",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
```

**V2 — adds an optional field while preserving existing field semantics:**

```json
{
  "eventId": "d292b48b-e31a-4610-828d-569774e817cf",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "aggregateId": "order-1002",
  "occurredAt": "2026-11-26T08:01:00Z",
  "payload": {
    "orderId": "order-1002",
    "amountMinor": 95000,
    "currency": "VND",
    "promotionCode": "NOVEMBER"
  }
}
```

In this example, `promotionCode` **must be optional** semantically for older consumers. If a discount alters the payable amount, `amountMinor` in v2 must still reflect the exact business meaning of the old contract; never silently change "pre-discount" to "post-discount" without versioning.

### 7.2. Common JSON Change Matrix

| Change | Old Consumer Reads New Message? | New Consumer Reads Old Message? | Advice |
|---|---|---|---|
| **Add optional field** | Yes **if** parser ignores unknown fields and business semantics stay unchanged | Yes if missing field has a valid default/nullable handling | Good expand step |
| Add new required field | Usually no, depending on parser | **No** if old backlog lacks the field | Support missing/default first; require later |
| Rename `orderId` → `id` | **No** if old consumer expects `orderId` | No if new consumer only reads `id` | Have new consumer read aliases; keep emitting old name during overlap |
| Remove field needed by old consumer | **No** | Possible | Only after old consumers and replay horizon are gone |
| `amountMinor` integer → string | Risk of misconversion or failure | Risky | Add a new field/versioned contract; never flip types silently |
| Currency minor → major units | Parses yet **wrong money** | Parses yet **wrong money** | Semantically breaking; use a new field/version |
| Enum adds `PARTIALLY_PAID` | Old consumer may throw on deserialization | New consumer still reads old values | Define unknown-enum strategy and test |
| Local timestamp → ISO-8601 UTC | May fail or shift timezones | Possible | Define instant/offset explicitly; support both temporarily |
| Event type `OrderCreated` → `OrderPlaced` | Old consumer may ignore or misroute | Needs explicit mapping | Versioned event type/route or migration |
| Java package/class renamed | JSON body stays intact | `__TypeId__` header may break | Use stable logical event types and converter mappings |

**Ignoring unknown fields does not always mean safe.** Sometimes a v2 field alters the mandatory business meaning of a transaction that v1 consumers cannot understand; in those cases, split the event type/version and ensure v1 never receives v2.

### 7.3. Schema Versioning Rules

- `schemaVersion` belongs to the **wire contract**, not the Spring Boot version or Java package version.
- A new version can be completely compatible (adding an optional field) or breaking; never infer safety from the version number alone.
- Assign ownership for event types and schema contracts; store canonical JSON examples, rules, and fingerprints/schema IDs if using a registry.
- With Avro/Protobuf/schema registries, configure an appropriate compatibility policy (backward/forward/full) and verify semantics; never treat schema checks as a replacement for integration tests.
- Consumers should know their **supported version range** and handle unsupported versions via a quarantine/reject policy rather than silently deserializing wrong objects.
- When semantics change fundamentally, prefer `OrderCreatedV2` or routing key `order.created.v2` with dedicated consumers over misleading "new field, same meaning" payloads.

## 8. Spring AMQP and Jackson: Do Not Let Class Names Become the Wire Contract

### 8.1. What Converters Put on the Wire

In Spring AMQP 3.x, `Jackson2JsonMessageConverter` is commonly used to serialize Java objects to JSON; it can attach type metadata such as `__TypeId__` in `MessageProperties`. On receipt, conversion relies on either the **inferred listener parameter type** or incoming type headers depending on parameter type and `TypePrecedence`.

If producer v1 sends:

```text
__TypeId__: com.example.orders.v1.OrderCreatedEvent
```

and v2 renames it to `com.example.messaging.events.OrderCreatedEvent`, consumers coupled to the old Java FQCN or restricting trusted packages can fail even when the JSON body is unchanged.

**Never use default Java class names as stable cross-service/cross-language event type IDs.** Instead, place `eventType=OrderCreated` and `schemaVersion` in the envelope, paired with a converter/type mapper that maps logical type IDs to local classes or parses bodies explicitly by schema.

### 8.2. Example Consumer Parsing an Envelope Independent of Java TypeId

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.support.AmqpRejectAndDontRequeueException;
import org.springframework.stereotype.Component;

@Component
public class CompatibleOrderListener {
    private final ObjectMapper mapper;
    private final OrderProjectionService projection;

    public CompatibleOrderListener(
        ObjectMapper mapper, OrderProjectionService projection
    ) {
        this.mapper = mapper;
        this.projection = projection;
    }

    @RabbitListener(
        id = "billing-order-projection",
        queues = "billing.orders.created.q"
    )
    public void onMessage(Message raw) {
        try {
            JsonNode envelope = mapper.readTree(raw.getBody());
            String type = envelope.path("eventType").asText();
            int version = envelope.path("schemaVersion").asInt(-1);

            if (!"OrderCreated".equals(type) ||
                (version != 1 && version != 2)) {
                throw new IllegalArgumentException("Unsupported contract");
            }
            UUID eventId = UUID.fromString(
                envelope.path("eventId").asText()
            );
            String orderId = envelope.path("payload")
                .path("orderId").asText();
            long amountMinor = envelope.path("payload")
                .path("amountMinor").asLong(-1);

            if (orderId.isBlank() || amountMinor < 0) {
                throw new IllegalArgumentException("Invalid payload");
            }
            // projection.applyOnce() validates, runs inside a DB transaction,
            // and checks inbox(eventId) to avoid duplicates on replay/dual route.
            projection.applyOnce(eventId, orderId, amountMinor);
        } catch (IOException | IllegalArgumentException malformed) {
            throw new AmqpRejectAndDontRequeueException(
                "OrderCreated schema mismatch", malformed
            );
        }
    }
}
```

`OrderProjectionService` is a separate business bean: DB transaction + inbox uniqueness, domain validation, and duplicate handling. The code above demonstrates **a v2 consumer reading both v1 and v2 envelopes**; it does not prove producer v2 is compatible with consumer v1 without separate v1 contract tests.

In production code, do not rely solely on `asLong(-1)` if you must distinguish numeric types from invalid strings; use strict JSON schema validation or DTO checks for critical fields. Never catch broad `RuntimeException` and convert transient DB failures into poison schema errors — DB errors belong on the retry path.

### 8.3. Using Old and New DTOs with Jackson

When messages have stable JSON payloads, Spring AMQP 3.x can use `Jackson2JsonMessageConverter` with inferred listener argument types. Example DTO accepting an added field while tolerating its absence:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonAlias;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderPayloadV2(
    String orderId,
    long amountMinor,
    String currency,
    @JsonAlias({"promoCode"}) String promotionCode
) {}
```

`@JsonIgnoreProperties(ignoreUnknown=true)` only tolerates incoming **unknown fields**; `@JsonAlias` allows deserializing the legacy name `promoCode`, **but does not automatically serialize both names** on output. If old consumers only understand `promoCode`, new producers must keep emitting that field during overlap or use a controlled route/schema transition.

In Spring AMQP 4.x, Jackson 2 converter APIs are deprecated in favor of Jackson 3 `JacksonJsonMessageConverter`. **This is a Java library change**, not a reason to alter the JSON wire contract; test type headers, trusted package rules, `ObjectMapper`/`JsonMapper` behavior, and content types when upgrading.

### 8.4. Content Type, Encoding, and Allowlists

- Send `contentType=application/json` (and consistent charset/encoding) so consumers decode reliably.
- Avoid Java native serialization (`application/x-java-serialized-object`) whenever interop or versioning is needed; class/package renames break it and widen the deserialization attack surface.
- Configure **narrow** trusted packages or explicit type mappings; **never enable `trustedPackages("*")` in production** just to bypass type-header errors.
- Save raw `body + headers` test fixtures; isolated DTO unit tests miss content-type and header bugs.
- If non-Java services (Node, Go, Python) participate, test end-to-end against wire JSON rather than relying on internal Jackson object shapes.

## 9. Schema Rollout Order: Consumers Before Producers

For a **compatible optional-field addition**:

```mermaid
sequenceDiagram
    participant V1 as Consumer v1
    participant V2 as Consumer v2
    participant P1 as Producer v1
    participant P2 as Producer v2
    participant Q as Queue
    Note over P1,Q: Phase 0: v1 events only
    P1->>Q: OrderCreated schema v1
    Q->>V1: Consume v1
    Note over V1,V2: Phase 1: deploy consumer v2 reading v1 + v2
    P1->>Q: OrderCreated schema v1
    Q->>V2: Consume v1
    Note over P1,P2: Phase 2: switch producer only when v1 consumers are safe
    P2->>Q: OrderCreated schema v2
    Q->>V2: Consume v2
    Note over V1,V2: Phase 3: retire v1 after rollback/replay horizon
```

**Two conditions:** Consumer v2 can read the v1 backlog, and producer v2 only emits v2 once *every consumer able to receive v2* has been upgraded or v2 goes to an isolated queue.

Deploying "consumers before producers" is a standard pattern, **not magic**: a v1 instance may still be alive during a rolling update; verify via actual deployment revisions, consumer tags, and queue metrics rather than trusting a green pipeline status alone.

### 9.1. Expand → Migrate → Contract Process

| Phase | Exchange/Queue/Routing | Message Schema | Exit Criteria |
|---|---|---|---|
| **EXPAND** | Create new destinations/bindings **without deleting old routes** | New consumers accept both v1 and v2; producers stay on v1 | Consumer v2 healthy; v1→v2 tests pass |
| **MIGRATE** | Shift producers/consumers incrementally; optional dual-bind/bridge by design | Producers emit v2 once safe; `eventId` stays stable | Zero unexpected returns; backlogs and side effects verified |
| **CONTRACT** | Drop old routes/queues after draining and closing rollback window | Retire v1 support only once legacy backlog/replay is gone | Evidence of zero v1 producers, legacy DLQs, or old outbox rows |

**Contract is strictly the final step.** If you strip compatibility code right after producer v2 deploys, a v1 message sitting in the DLQ will bounce back to the DLQ on replay, or new consumers will reject aged messages.

### 9.2. If You Need to Rename a Required Field

Suppose `customerId` will replace `buyerId`:

1. Upgrade consumer v2 to **read both `buyerId` and `customerId`**, validating they match if both appear.
2. Keep producers emitting `buyerId` while any consumer v1 exists; **dual-write both fields** consistently if permitted by contract.
3. Once consumer v1 is gone and the rollback window closes, producers may stop emitting `buyerId`.
4. Only after the backlog/DLQ replay horizon passes may consumer v2 remove code reading `buyerId`.

**Do not misinterpret `@JsonAlias` as a way to emit two fields on the wire.** Aliases apply primarily during deserialization. Dual-writing fields requires explicit serialization and contract testing.

## 10. Changing Queue Types: Concrete Migration Strategy

**Problem:** `billing.orders.created.q` is a classic queue. We want a quorum queue for Billing without losing backlog or duplicating business effects.

### 10.1. Designing New Names

```text
Old:
  orders.events.x --order.created--> billing.orders.created.q (classic)

New:
  orders.events.x --order.created--> billing.orders.created.v2.q (quorum)
```

Never call `queueDelete(old)` to recreate a queue of the same name while old data remains. A controlled process:

1. **Provision** `billing.orders.created.v2.q` as a durable quorum queue with verified DLX/retry/DLQ and bindings.
2. **Deploy** consumer v2 handling v1/v2 payloads with stable inbox/`eventId`; optionally run shadow mode without side effects prior to cutover.
3. **Select a cutover strategy**: drain old consumers while the new queue takes traffic (relying on idempotency during overlap), or briefly pause producers/bridges and switch routes at a checkpoint.
4. **Monitor** both queues: ready, unacked, consumer counts, DLQs, and committed business events.
5. **Reconcile** source/outbox event IDs against the processed inbox; check publisher ACKs + returns and audits.
6. **Retire** old consumers/bindings only when zero messages remain on the old path and rollback is accounted for.

### 10.2. Three Cutover Options and Trade-Offs

| Option | Pros | Risks to Manage |
|---|---|---|
| **Quiesce producers → drain old → switch binding → resume** | Easy to control ordering and duplicates, especially for pauseable jobs | Requires a brief pause window and stopping all unpaused producers/outbox relays |
| **Overlapping dual bindings old + new** | Zero producer pause required | One publish enters both queues; inbox must deduplicate and guard side effects |
| **Bridge/shovel old → new** | Explicit backlog transfer; keeps new consumers focused on one queue | Bridge must ACK old **only after** new publish confirms; retries can duplicate |

If producers cannot be paused, dual binding or bridging must be built with **idempotency, progress tracking, and failover**. There is no magical "rename queue with messages in place" feature.

### 10.3. Code Creating the New Queue — Without Touching the Old Queue

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class QuorumMigrationTopology {
    @Bean
    Declarables billingV2(
        DirectExchange ordersExchange
    ) {
        Queue newQueue = QueueBuilder
            .durable("billing.orders.created.v2.q")
            .quorum()
            .build();
        return new Declarables(
            newQueue,
            BindingBuilder.bind(newQueue).to(ordersExchange)
                .with("order.created")
        );
    }
}
```

This code only creates the **new queue and new binding** (assuming the existing exchange bean matches). Never apply this and let v2 consumers commit side effects alongside v1 without a deduplication strategy. For quorum queues, also size disk/capacity/replica policies and delivery/poison limits per broker version.

## 11. RabbitAdmin, Definitions, and Topology "Source of Truth"

### 11.1. Why RabbitAdmin Is Useful Yet Must Be Controlled

Spring AMQP's `RabbitAdmin` can automatically declare `Exchange`, `Queue`, and `Binding` beans on connection establishment and conditional listener recovery. While convenient in local/integration tests, in production this can cause:

- Replicas declaring the same queue with **different** metadata during rolling updates.
- v2 declaring optional arguments incompatible with v1, causing repeated `406` channel failures.
- Runtime apps requiring broader `configure` permissions than least privilege allows.
- Rolling back v1 code accidentally redeclaring queues with legacy assumptions.

For multi-service production topologies, pick **one management authority**: IaC/definitions/operator, or `RabbitAdmin` with explicitly scoped declaring admins. Never let two systems mutate the same properties independently.

### 11.2. Distinguishing Declaration from Migration

`RabbitAdmin.declareQueue()` is not an **alter queue** command: it declares a queue, checks property equivalence, and never converts queue types or migrates data. `ignoreDeclarationExceptions=true` only alters how Spring handles declaration exceptions; **it does not fix broken topology**. Never enable ignore flags just to "get through a deploy" while consumers lack valid queues.

With multiple `RabbitAdmin` beans across brokers/vhosts, use conditional declarations and `explicitDeclarationsOnly` (where applicable) so each topology bean declares only on the intended broker. RabbitMQ vhosts and Kubernetes namespaces are completely different concepts.

### 11.3. Versioning Definitions and Policies

Maintain **versioned declarative topology** inside a peer-reviewed infrastructure workflow, capturing:

- Exchange names/types/arguments, queue names/types/properties, bindings, and dead-letter routes.
- Users, vhosts, permissions, and resource policies per environment.
- Any legacy routes retained through the rollback window, alongside their retirement plan.
- Snapshot/diff tooling **before and after** deploys; never treat definitions exports as message data backups.

RabbitMQ definitions export/import covers configuration/topology; **it does not back up queued message backlogs**. Moving data requires separate replay, bridging, or verified backups.

## 12. Rollback Planning: Think Before Deploying

Rolling back an application **does not revert** schemas already written to queues, deleted bindings, altered queue types, or messages already routed down new paths.

### 12.1. Three Questions Before Every Release

1. If producer v2 emits new events and we must roll back to producer v1, **can consumer v1 still read v2 events** sitting in the queue?
2. If bindings moved to queue v2, do old producers or outbox relays still send events to the old exchange/key? Is the old path still provisioned?
3. If a queue/schema migration triggers side effects, could rolling back **re-run already-processed events**? Is inbox retention/idempotency sufficient?

### 12.2. Rollback Guidance by Changed Component

| Changed Component | Safer Rollback | Avoid |
|---|---|---|
| Producer code | Roll back image if consumers still accept v1 payloads | Removing old bindings too early |
| Consumer code | Keep consumer v2 accepting v1/v2, or roll back only when zero v2 messages remain | Deploying v1 onto a queue holding breaking v2 schemas |
| Routing key | Keep both old + new bindings through rollback window | Keeping only the new key because "deploy succeeded" |
| Queue name/type | Preserve old queue until drained and cutover is verified | Deleting/recreating a queue holding ready/unacked messages |
| JSON fields/schema | Temporarily maintain dual-read/dual-write compatibility | Deleting old fields as soon as v2 ships |
| DLX/retry topology | Keep routes needed by both old and new attempts | Forgetting pending retries/DLQs holding old headers/keys |
| Outbox rows | Relay understands legacy exchange/routing key/schema stored in rows | Updating only new producer code while forgetting old rows |

### 12.3. "Contract" Only After Sufficient Evidence

Removing old bindings or closing old queues requires:

- Zero remaining old producers (verified via deployments/metrics, including background jobs).
- Zero pending/in-flight/parked outbox rows referencing old exchanges or routing keys, or an audited migration of those rows.
- Zero remaining ready/unacked messages on the old queue; explicit handling policy for legacy DLQ/retry queues.
- Consumer v2 proven accurate in business processing and capable of replaying versions within retention.
- Approved rollback window expired or alternative rollback mechanism proven.

Never rely solely on **`queue depth=0`**: messages can sit unacked, in a DLQ, routed elsewhere, or still un-published in an outbox.

## 13. Compatibility Test Matrix

Tests should run **before deployment** using JUnit 5 / Testcontainers RabbitMQ plus a test database for business effects. Schema-only tests are insufficient if actual exchanges/bindings are wrong.

| Test | Setup | What to Verify |
|---|---|---|
| **T1 — v1 producer → v1 consumer** | Event v1, legacy queue | Baseline behavior preserved |
| **T2 — v1 producer → v2 consumer** | v1 backlog / DLQ inputs | Consumer v2 parses and applies cleanly |
| **T3 — v2 producer → v1 consumer** | Event with new optional field | Consumer v1 accepts it, or migration enforces route split |
| **T4 — v2 producer → v2 consumer** | New event | Schema, headers, and business outcomes match |
| **T5 — Unknown field** | Added `promotionCode` | Old parser succeeds if contract allows ignoring; money semantics unchanged |
| **T6 — Missing field** | v1 lacks `promotionCode` | New consumer applies valid default |
| **T7 — Rename/type change** | `orderId→id`, amount number→string | Test must **fail** if unsupported; no silent wrong results |
| **T8 — Unknown enum** | `PARTIALLY_PAID` sent to consumer v1 | Clear error/quarantine policy; no hot loop |
| **T9 — Legacy headers** | `__TypeId__` from Java package v1 | Converter/upcaster/mapping succeeds or raw JSON handles it |
| **T10 — Old routing key** | Publish `order.created` after consumer v2 deploys | Old binding still routes accurately |
| **T11 — New routing key** | Publish `order.created.v2` | New binding works before producer switch |
| **T12 — Missing binding** | Mandatory publish to unrouted key | Return triggers; never equate confirm ACK with routed |
| **T13 — One destination loses binding** | Remaining queue still matches | **No return necessarily occurs**; topology/canary detects it |
| **T14 — Queue redeclare mismatch** | v2 changes `x-queue-type` on same name | `406` caught in test; migration uses new queue |
| **T15 — Dual queue overlap** | Same event routed to Q1 and Q2 | No unintended **double business effects** |
| **T16 — DB commit then lost ACK** | Drop connection via fault hook | Redelivery causes zero duplicate side effects |
| **T17 — DLQ replay** | Aged v1 events and v2 error payloads | Compatible consumer or audited quarantine |
| **T18 — Rollback rehearsal** | Producer v2 → v1 while consumer v2 stays | v1 route and schema remain accepted |
| **T19 — Outbox old route** | Outbox row saved v1 exchange/key pre-deploy | Relay still publishes cleanly or safely migrates |
| **T20 — Queue drain** | Ready/unacked/retry/DLQ present at cutover | Old path never deleted before reconciliation |

### 13.1. Contract Tests from JSON Fixtures

Save sample JSON events representing **real external traffic** (v1, v2, minimal/maximal fields, malformed, unknown enums) in the project test suite and test producers/consumers against those exact fixtures.

```java
import static org.assertj.core.api.Assertions.assertThat;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class OrderSchemaCompatibilityTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void consumerV2ReadsV1WithoutPromotionCode() throws Exception {
        String oldJson = """
            {
              "eventId":"1ec1a6d9-33dd-4f6f-a24d-3c64008c96cf",
              "eventType":"OrderCreated",
              "schemaVersion":1,
              "aggregateId":"order-1001",
              "payload":{
                "orderId":"order-1001",
                "amountMinor":125000,
                "currency":"VND"
              }
            }
            """;

        JsonNode envelope = mapper.readTree(oldJson);
        JsonNode payload = envelope.path("payload");
        assertThat(envelope.path("schemaVersion").asInt()).isEqualTo(1);
        assertThat(payload.path("amountMinor").asLong())
            .isEqualTo(125000L);
        assertThat(payload.path("promotionCode").isMissingNode())
            .isTrue();
    }
}
```

**Scope note:** The test above verifies a JSON fixture has the expected structure, **not that the production listener** processes it cleanly. You still need tests covering converters, listener contracts, validation, and DB side effects—especially running consumer v1 against v2 messages before claiming forward compatibility.

### 13.2. Integration Tests Verifying Old and New Routes

In a `@SpringBootTest` with RabbitMQ Testcontainers provisioning the exchange, queue, and both bindings, test using distinct `eventId`s:

```java
// Integration test fragment:
String oldKey = "order.created";
String newKey = "order.created.v2";
String exchange = "orders.events.x";

rabbitTemplate.convertAndSend(exchange, oldKey, oldEnvelopeJson);
rabbitTemplate.convertAndSend(exchange, newKey, newEnvelopeJson);

// Wait for the test consumer to process both eventIds via Awaitility.
// Assert accurate DB projections and normal duplicate counters.
// Include publisher confirms/returns (not convertAndSend alone).
```

If multiple consumers share **the same queue**, a single event is not guaranteed to hit a specific consumer version. Use **per-consumer-version test fixtures** or isolate registrations/queues to exercise every v1/v2 pair rather than running both at once and hoping deliveries hit the target under test.

### 13.3. Inspecting Live Broker Topology

Reference commands (run only with authorized access on the target broker/vhost):

```bash
# Inspect exchange names/types/args and queues in the vhost.
rabbitmqctl list_exchanges -p /orders-prod \
  name type durable auto_delete

rabbitmqctl list_queues -p /orders-prod \
  name durable messages_ready messages_unacknowledged consumers

# List bindings to cross-check old and new routing keys.
rabbitmqctl list_bindings -p /orders-prod

# Inspect active policies.
rabbitmqctl list_policies -p /orders-prod
```

Column names and flags can vary by RabbitMQ version; check `rabbitmqctl help`. Queue lists are only **point-in-time snapshots**, not a substitute for tracking ready/unacked, ingress/delivery rates, and publisher returns over time.

## 14. Rolling Upgrade Dashboard and Alerts

| Metric / Signal | Meaning During Upgrade | When to Alert |
|---|---|---|
| `publisher.return` by exchange/routing key | Binding dropped or key changed too early | Returns > baseline on routes expected to match |
| Publisher confirm NACK/UNKNOWN | Broker/channel/network failed to confirm cleanly | Any new NACKs or growing UNKNOWN backlog |
| Queue ready/unacked by **old and new names** | Backlog stuck on one path | Old queue not draining or new queue spiking abnormally |
| Consumer counts, listener startup errors | Whether v1/v2 consumers hold active subscriptions | Drops to 0 or unexpected restart loops |
| `406 inequivalent arg` / `404 NOT_FOUND` | Topology declaration mismatch or missing resource | Any occurrence after deploy |
| JSON deserialization / unsupported version | Schema incompatibility | Rapid increase after producer switch |
| DLQ ingress/depth/age by `schemaVersion` | Poison events and replay gaps | Old events rejected by new consumers |
| Duplicate suppression / inbox conflicts | Dual binding/dual publish or redeliveries | Exceeds forecast or hints at double side effects |
| Business event processing lag | New consumers falling behind | Breaches SLO, even if broker queue depth looks low |
| Outbox pending/parked by route | Relay still holds old exchange/key | Old route removed while pending rows remain |
| Deployment revision / instance versions | How many v1 producers/consumers remain | Old instances still active before Contract phase |

Logs/traces should record `eventId`, `eventType`, `schemaVersion`, `exchange`, `routingKey`, `consumerVersion`, and `messageId`. Avoid using `eventId`/`orderId` as Prometheus labels due to high cardinality. Never log full bodies if messages contain personal data.

## 15. Incident Runbook During Upgrades

```mermaid
flowchart TD
    A["Producer/consumer errors after rollout"]
    B{"Broker channel 404/406 error?"}
    C["Cross-check queue/exchange types, properties, vhost, and declarations"]
    D{"Publisher return/unroutable?"}
    E["Cross-check routing keys + bindings + alternate exchange"]
    F{"Deserialization/schema error?"}
    G["Inspect content type, type headers, event schema version, and DTO"]
    H["Reconcile backlog, inbox, DLQ, and legacy outbox routes"]
    I["Keep old route; roll back producer or isolate consumer safely"]
    J["Rehearse contract tests, re-cutover under monitoring"]
    A --> B
    B -->|Yes| C --> H
    B -->|No| D
    D -->|Yes| E --> H
    D -->|No| F
    F -->|Yes| G --> H
    F -->|No| H
    H --> I --> J
```

### 15.1. `406 PRECONDITION_FAILED` After Deploy

**Symptom:** Listener container restarts repeatedly; broker reports `inequivalent arg 'x-queue-type'` or `durable`.  
**Action:** Stop redeclaring the existing queue with new arguments, determine the source of truth, and use a v2 queue + migration. **Never delete a queue holding messages**, and do not flip on `ignoreDeclarationExceptions` as a Band-Aid fix.

### 15.2. Producer Gets ACK Yet Billing Lacks Events

**Symptom:** High confirm ACK rate, while Billing projection lags or misses events.  
**Action:** Check `basic.return`, bindings to Billing's queue, vhost, DLQ, consumer readiness, and DB audits. If Analytics still receives events, **no return may fire**; verify each destination individually.

### 15.3. JSON Converter Errors After Package Rename

**Symptom:** `MessageConversionException`, unknown type ID, class not found, package not trusted.  
**Action:** Inspect raw body + headers, `Jackson2JsonMessageConverter`/Jackson version, inferred type vs. `__TypeId__`, and trusted package rules. Use logical event-type mappings or raw envelopes/versioned DTOs; **never** open `trustedPackages("*")` unconditionally.

### 15.4. DLQ Replay Breaks New Version

**Symptom:** Live queue works on new events, yet replaying old DLQs spikes `unsupported schemaVersion`.  
**Action:** Route to a consumer/upcaster supporting v1, or quarantine with audit and controlled migration. Never delete or overwrite original events just to make them parse; preserve `eventId` for idempotency.

### 15.5. Rollback Fails Because the Old Route Was Removed

**Symptom:** Producer v1 restarts and publishes to the old exchange/key, but the binding is gone; messages return or drop.  
**Action:** Restore the old binding **before** rolling back the producer, verify mandatory returns/consumer processing and pending outbox events; never merely revert the container image.

## 16. Complete Sample Release Plan

Suppose the final target is: Billing consumer v2 reading quorum queue `billing.orders.created.v2.q`, and producers emitting schema v2 + key `order.created.v2`. Proposed plan:

| Milestone | Action | Paths That Must Stay Operational | Transition Gate |
|---|---|---|---|
| **R0 — Baseline** | Snapshot topology, schemas, backlog, DLQ, outbox routes | P1 old key → Q1 → C1 | v1 tests green; rollback horizon known |
| **R1 — Expand schema** | Deploy C2 supporting v1+v2; leave producers unchanged | P1/Q1 still processing | C2 reads v1 fixtures/backlog cleanly |
| **R2 — Provision** | Create quorum Q2, new bindings, and dedicated DLQ; smoke test | Q1 untouched; Q2 shadow/test only | Zero `406`; topology verified |
| **R3 — Migrate data path** | Quiesce/bridge or dual-bind with inbox/canary | Both Q1 and Q2 monitored | Side effects match; zero loss/duplicates |
| **R4 — Switch producer** | Switch to key v2 + event v2 only when consumers are safe | New route active; old route kept for rollback | ACK/no return, Billing canary healthy, schema tests pass |
| **R5 — Stabilize** | Monitor 24h or per approved SLO + replay horizon | C2 stable, Q1 drained | Zero pending/old producers; DLQ/age healthy |
| **R6 — Contract** | Retire old bindings/queues/schema support per plan | New path standalone | Rollback window closed; data reconciled |

**"24h" is only an example**, not a universal rule; if max retry delay is 7 days or DLQ replay spans 30 days, the compatibility horizon must cover it or use a dedicated bridge/upcaster.

### 16.1. When Should Releases Be Split?

If a single release changes:

- exchange name,
- queue type,
- routing key,
- and JSON fields,

any production failure becomes hard to attribute. Split into separate releases with **independent checkpoints** and explicit contract tests per change. Never stack multiple breaking changes onto one event path behind a single rollback button.

### 16.2. When Is a Separate Versioned Route Required?

If v2 carries fundamentally different semantics—for example `amountMinor` shifting from amount due to pre-fee amount—**do not** push it onto the same key/queue reachable by v1 consumers just because the JSON parses. Use a new `eventType` or versioned route with contract-aware consumers plus data migration/reconciliation. Keeping event v1 intact and introducing a **new event type** is often safer than forcing one message to be both backward- and forward-compatible.

## 17. Case Study Exercises

### Scenario A — Changing Only the Routing Key

Producer v2 switches from `payment.completed` to `payment.settled` on a direct exchange. Legacy consumers bind `payment.completed`, while an analytics queue binds `payment.#` on its own topic exchange.

Identify which routes receive messages and which risk becoming unroutable. Write a plan to add new bindings before switching the producer and define criteria for removing old bindings. Explain why **publisher confirm ACK can still occur even when an intended destination misses the message**.

### Scenario B — Classic to Quorum Queue

`billing.orders.created.q` holds 50,000 ready messages and 300 unacked messages at deploy time. Version v2 redeclares the same name with `.quorum()`.

Explain the failure that occurs, how to pick a new queue name, drain/bridge options, where inbox `eventId` fits, and prerequisites before deleting the old queue. If rolling back mid-cutover, how do you prevent messages from entering a "dead route"?

### Scenario C — New Enum and Renamed Field

Consumer v1 only understands `status=PAID|FAILED` and field `buyerId`. Producer v2 adds `PARTIALLY_PAID` and renames to `customerId`.

Distinguish parsing issues from business-semantics issues. Build a v1/v2 matrix identifying where aliases, fallbacks, versioned routes, and unknown-value handling are required. When must v2 **never** be published into the old queue?

### Scenario D — Java Package Renamed While JSON Stays Identical

Producer v2 moves DTO `com.old.OrderEvent` to `com.new.OrderEvent`; consumers use Spring AMQP `Jackson2JsonMessageConverter` and inspect `__TypeId__`.

Present three options: preserving compatibility type mappings, using a stable logical type ID, or parsing raw versioned envelopes. Propose tests using raw message headers from v1 and v2 alongside a minimal trusted-packages policy.

### Self-Check Questions

1. Why is a queue name a data contract rather than just a string inside `@RabbitListener`?
2. Does RabbitMQ automatically convert a classic queue to a quorum queue when redeclared with the same name?
3. Which mismatched properties can cause `406 PRECONDITION_FAILED`?
4. Does `order.*` match `order.created.v2` on a topic exchange?
5. Why must new bindings be added before changing a producer's routing key?
6. What side-effect risk arises when a direct exchange routes to two queues?
7. Why can `basic.return` not prove that every intended queue received the message?
8. Is consumer v2 reading v1 backward compatibility or forward compatibility?
9. When adding an optional JSON field, what conditions can still make consumer v1 unsafe?
10. Does `@JsonAlias` automatically serialize both the old and new field names?
11. Why should Java FQCNs not be used as stable event type IDs?
12. Should `__TypeId__` headers from legacy messages be kept in test fixtures?
13. Why does rolling back producer v1 require keeping the old binding even when consumer v2 is running fine?
14. When may consumer v2 safely drop support for schema v1?
15. Why do pending outboxes and DLQ retention affect when old routes can be retired?
16. When should you create a new event type/version and separate queue rather than relying on "compatibility by ignoring unknown fields"?

## 18. Takeaways and References

In Spring AMQP, **exchanges, queues, bindings/routing keys, and event schemas form an operational contract with a lifecycle independent of Java code**. A rolling upgrade must tolerate coexisting v1/v2 producers and consumers, message backlogs, DLQ replays, and rollbacks. The safest pattern is **expand first, migrate with measurement, contract last**: keep legacy names/routes active, switch producers only once consumers are compatible, and never delete queues still holding data.

**Never equate declaration with migration**, never change queue types on the same name, never rely on publisher ACKs to prove every queue received a message, and never alter JSON field semantics merely because the parser still succeeds. Use event contracts with `eventId`, `schemaVersion`, stable content types, business idempotency/inbox tables, and a v1/v2 test matrix covering **topology + wire + business effects**.

**Official references (always cross-check against your exact deployed version):**

- RabbitMQ — Queues, Declaration and Property Equivalence: https://www.rabbitmq.com/docs/queues
- RabbitMQ — Exchanges and Bindings: https://www.rabbitmq.com/docs/exchanges
- RabbitMQ — Publishers, Routing, Mandatory Returns: https://www.rabbitmq.com/docs/publishers
- RabbitMQ — Consumer ACK and Publisher Confirms: https://www.rabbitmq.com/docs/confirms
- RabbitMQ — Policies vs Optional Queue Arguments: https://www.rabbitmq.com/docs/policies
- RabbitMQ — Definitions Import/Export: https://www.rabbitmq.com/docs/definitions
- RabbitMQ — Dead Letter Exchanges: https://www.rabbitmq.com/docs/dlx
- Spring AMQP 3.2 — Configuring the Broker, RabbitAdmin and Declarables: https://docs.spring.io/spring-amqp/reference/3.2/amqp/broker-configuration.html
- Spring AMQP 3.2 — Message Converters and Jackson2JsonMessageConverter: https://docs.spring.io/spring-amqp/reference/3.2/amqp/message-converters.html
- Spring AMQP — RabbitTemplate, Publisher Confirms and Returns: https://docs.spring.io/spring-amqp/reference/amqp/template.html
- Spring AMQP — Error Handling and Retry: https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html
- Spring AMQP 4.x — Jackson 3 Migration and JacksonJsonMessageConverter API: https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html
- Spring Boot — RabbitMQ and AMQP 0-9-1: https://docs.spring.io/spring-boot/reference/messaging/amqp.html
