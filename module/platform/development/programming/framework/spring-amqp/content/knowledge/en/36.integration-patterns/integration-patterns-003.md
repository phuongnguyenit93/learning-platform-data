# Routing Keys by Event Type, Version, or Customer

## 1. Why Are Routing Keys Part of the Integration Contract?

In a **Spring AMQP** application with **RabbitMQ**, a producer sends messages via `RabbitTemplate` to an **exchange**. The exchange matches the message's **routing key** against **bindings** to route the message into one or more **queues**; consumers process messages using `@RabbitListener`. When a system only has an `order.created` event, a simple routing key suffices. However, a system with many services, multiple contract versions, and multiple customer tiers needs structured naming so that:

- The Accounting service receives only **order paid** events, not every order mutation.
- Old and new consumers receive only the **schema version** they can decode.
- A separate business flow processes the **enterprise** customer tier or partitioned tenants.
- New event types can be added without modifying every producer/consumer.
- You can observe where messages go, why some are unroutable, and recover safely via retries/DLQs.

This is the **routing-key integration pattern**: encoding the information *needed for routing* into a key with a stable convention, instead of making producers know the queue names of every consumer.

~~~text
                  Order Service
                 RabbitTemplate
                       |
       routingKey=orders.paid.v1.enterprise
                       |
                       v
               TopicExchange
              orders.events.x
                 /    |     \
                /     |      \
               v      v       v
         billing.v1  audit   enterprise
           queue     queue      queue
              |        |          |
              v        v          v
       @RabbitListener ...     @RabbitListener
~~~

In this diagram, **each queue gets a logical copy of a single publish when its binding matches**. If two different bindings on the *same queue* both match, RabbitMQ does not create two copies of the same publish in that queue. That differs from a message being republished or redelivered due to an ACK failure.

**After this lesson**, you will be able to:

1. Choose between `direct` and `topic` exchanges for event routing.
2. Design routing keys by **event type, version, and customer tier** in a controlled manner.
3. Use `*` and `#` properly with segment counts in a topic exchange.
4. Declare exchanges, queues, and bindings in Spring AMQP; publish with `RabbitTemplate` and consume with `@RabbitListener`.
5. Separate **routing** requirements from **tenant security**; manage schema evolution and v1/v2 rollouts.
6. Test routing, publisher confirms/returns, DLQs, idempotency, and operational observability.

## 2. Foundations: Routing Key, Binding Key, and Exchange Type

### 2.1. Routing Keys Live on Messages; Binding Keys Live on Topology

| Component | Example | Who configures it |
| --- | --- | --- |
| **Exchange** | `orders.events.x` | Topology owner / infrastructure team. |
| **Exchange type** | `topic` | How the broker matches routing keys. |
| **Publish routing key** | `orders.paid.v1.enterprise` | Producer, per the event contract. |
| **Binding key/pattern** | `orders.paid.v1.*` | Consumer / topology owner. |
| **Queue** | `billing.order-paid.v1.q` | Broker resource holding messages waiting to be processed. |
| **Consumer** | `@RabbitListener(queues=...)` | Service consuming a specific queue. |

When publishing:

~~~java
rabbitTemplate.convertAndSend(
        "orders.events.x",
        "orders.paid.v1.enterprise",
        payload);
~~~

The producer **does not specify a queue**. The broker inspects exchange `orders.events.x`, finds matching bindings, and places the message into queues. With no matching binding, the publish can be **unroutable**; it will not automatically fall back to a queue whose name looks similar to the routing key.

### 2.2. Direct, Topic, and Fanout: Picking the Right Tool

| Exchange type | How routing keys are used | Best suited when |
| --- | --- | --- |
| **Direct** | **Exact** string match between routing key and binding key. | A small set of event types, no wildcards needed. |
| **Topic** | Matches `.`-separated segments against `*` or `#` patterns. | Filtering by event type, version, audience/tenant via a multi-segment convention. |
| **Fanout** | Ignores routing key. | Broadcasting the same event to every bound queue without filtering. |
| **Headers** | Matches headers against exchange binding arguments. | Routing depends on attributes awkward to encode in a topic string; weigh portability and complexity. |

RabbitMQ has a **default exchange** named `""`, a special direct exchange that automatically binds every queue by its queue name. For example, `rabbitTemplate.convertAndSend("", "billing.q", payload)` sends directly to `billing.q`. This is handy for point-to-point messaging, but couples the producer to the target queue name; it does not replace an **event topic exchange** serving multiple independent consumers.

**Common confusion:** a binding `orders.*.v1.*` on a **DirectExchange** is a literal string containing `*`, *not* a wildcard. You must use a **TopicExchange** for wildcard semantics.

### 2.3. RabbitMQ Topic Exchange Wildcard Syntax

A routing key is a string of **words/segments** separated by dots `.`. The two wildcards have meaning only in **binding patterns**:

- `*` matches **exactly one segment**.
- `#` matches **zero or more segments**.

Examples:

| Binding key | Routing key | Matches? | Explanation |
| --- | --- | --- | --- |
| `orders.paid.v1.*` | `orders.paid.v1.enterprise` | **Yes** | `*` matches the single word `enterprise`. |
| `orders.paid.v1.*` | `orders.paid.v1` | **No** | Missing the final segment. |
| `orders.*.v1.enterprise` | `orders.created.v1.enterprise` | **Yes** | `*` matches `created`. |
| `orders.*.v1.enterprise` | `orders.paid.v2.enterprise` | **No** | Different version. |
| `orders.paid.*.enterprise` | `orders.paid.v2.enterprise` | **Yes** | Receives both v1 and v2 if the consumer supports them. |
| `orders.#` | `orders.paid.v1.enterprise` | **Yes** | `#` matches the remaining three segments. |
| `orders.#` | `orders` | **Yes** | `#` can also match **0** segments. |
| `orders.paid.v1.*` | `orders.paid.v1.tenant.t_acme` | **No** | Four-segment pattern, five-segment key. |
| `orders.*.v1.tenant.*` | `orders.created.v1.tenant.t_acme` | **Yes** | Five-segment pattern. |

Never put `*` or `#` inside a producer-generated routing key as a way to "send to everyone." Producers send **concrete routing keys**; wildcards belong in **consumer bindings**. If you want to broadcast, bind the appropriate queues or use a fanout exchange.

**Protocol limit:** AMQP 0-9-1 routing keys are `shortstr`, limited to **255 bytes**, not 255 Unicode characters. Design short, stable, easily validated segments. Avoid dots inside a segment, empty segments, raw user-supplied values, and characters outside the contract.

## 3. Recommended Routing Key Convention for Events

For our order event family, we choose **exactly four segments**:

~~~text
<aggregate>.<action>.<schema-version>.<audience>

orders.created.v1.standard
orders.created.v1.enterprise
orders.paid.v1.standard
orders.paid.v1.enterprise
orders.cancelled.v2.enterprise
~~~

| Segment | Meaning | Recommended values |
| --- | --- | --- |
| `aggregate` | Business domain/event scope. | `orders`, `payments`, `shipments` per registry. |
| `action` | State transition / business verb. | `created`, `paid`, `cancelled`, `refunded`; typically **past-tense** facts. |
| `schema-version` | Payload contract version for that event. | `v1`, `v2`; changes when contract evolves per versioning rules. |
| `audience` | Customer tier / general processing lane. | `standard`, `enterprise`, `internal`; **not a secret customer ID**. |

In this design:

- `orders.paid` is the stable **event type**.
- `v1` is the **event schema version**, **not** the service release version, Java runtime version, or RabbitMQ version.
- `enterprise` is the **routing/processing tier**, not proof that the sender belongs to enterprise.

Allowed values must live in a **governed registry/contract**. Do not let every producer invent `order-paid`, `orders.payment.success`, and `paidOrder` for the same event; that creates subtle incompatibilities.

### 3.1. Why Keep the Segment Count Fixed?

A pattern like `orders.*.v1.*` works cleanly when routing keys have four segments. If a producer appends `region` at the end:

~~~text
orders.paid.v1.enterprise.apac   // 5 segments
~~~

It **no longer matches** the binding `orders.*.v1.*`. This is a **topology breaking change**, even if the JSON body is unchanged. When a new routing dimension is needed, you must:

1. Design a new contract and declare matching bindings before emitting.
2. Or keep the four-segment routing key and put region in the payload/headers if consumers can filter it.
3. Or use another exchange/routing scheme with a controlled migration.

Never add or omit optional segments without explicit rules. With topic routing, **the shape of the routing key is part of the integration API**.

### 3.2. Information That Should Not Go Into the Key

**Never include** emails, phone numbers, account numbers, card numbers, addresses, tokens, URLs containing secrets, or raw payloads in routing keys. Brokers/operators and Management, tracing, policy, and DLQ tools can all inspect the key. Also avoid using `orderId` or `eventId` as default routing segments: they have very high cardinality, do not help group-subscribed queues, and bloat topology.

If per-customer routing is required, use an allocated, bounded **opaque tenant routing alias** combined with proper ACLs (section 7). Payload encryption does not hide the routing key.

## 4. Designing Bindings by Subscriber

A producer emits:

~~~text
orders.paid.v1.enterprise
~~~

Consumers that may want to receive it:

| Consumer/queue | Binding | Receives the publish above? |
| --- | --- | --- |
| Billing v1 | `orders.paid.v1.*` | Yes. |
| Enterprise workflow v1 | `orders.*.v1.enterprise` | Yes. |
| Audit all orders | `orders.#` | Yes. |
| Billing v2 | `orders.paid.v2.*` | No. |
| Created-only v1 | `orders.created.v1.*` | No. |

Main advantage: **the producer does not need to know** who is subscribed. When Billing later wants `orders.refunded.v1.enterprise`, the Billing team can add a binding without forcing the producer to target a new queue directly.

Notes:

- Multiple **different queues** match → one publish is delivered to each matching queue.
- One **queue** has multiple matching bindings → does not create two copies merely because two bindings matched.
- One queue has **multiple consumers** → competing consumers; each delivery typically goes to only one consumer in that group.
- Need two services to process independently → use **two queues**, not two listeners reading one queue expecting a broadcast.

### 4.1. Do Not Use `#` Indiscriminately

Binding `orders.#` fits intentional auditing, but can pull in events, versions, and audiences a consumer does not understand. It increases memory/disk usage from excessive queuing, raises cross-tier data exposure risks, and can slow down consumers with unexpected payloads.

For a consumer supporting only v1, bind `orders.paid.v1.*` instead of `orders.paid.#`. An audit consumer genuinely ingesting everything must handle schema evolution, access control, and the resulting load.

### 4.2. Bindings Belong to the Consumer Contract

A well-behaved consumer **explicitly declares** which event types and schema versions it supports. Put these rules into configuration files, IaC/topology declarations, or contract tests. Do not let producers hardcode consumer queue lists. With RabbitMQ, adding a new binding only updates exchange/queue topology; existing queues keep holding their pending messages.

## 5. Spring AMQP Example: TopicExchange and Contract Queues

The following examples use **Java 17+, Spring Boot 3.x, Spring AMQP 3.x**, and RabbitMQ AMQP 0-9-1. Starter/module names or JSON converters may differ in Spring Boot 4.x; the routing key, `TopicExchange`, `RabbitTemplate`, and `@RabbitListener` semantics remain analogous once you pick the matching version.

### 5.1. Maven

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The example uses Jackson `ObjectMapper`, typically available via Spring Boot JSON/Web dependencies; if you only include the AMQP starter without Jackson Databind, add a BOM-compatible Jackson 2 dependency. Do not misuse a `MessageConverter` without aligning content types and type mapping with consumers.

### 5.2. Declaring the Topology

~~~java
// OrderEventTopology.java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderEventTopology {
    public static final String EVENTS_X = "orders.events.x";
    public static final String BILLING_V1_Q = "billing.order-paid.v1.q";
    public static final String BILLING_V2_Q = "billing.order-paid.v2.q";
    public static final String ENTERPRISE_V1_Q = "enterprise.orders.v1.q";
    public static final String AUDIT_Q = "orders.audit.q";
    public static final String DLX = "orders.dead.x";
    public static final String DLQ = "orders.billing.dead.q";

    @Bean
    Declarables orderEventDeclarables() {
        TopicExchange events = new TopicExchange(EVENTS_X, true, false);
        DirectExchange dead = new DirectExchange(DLX, true, false);

        Queue billingV1 = QueueBuilder.durable(BILLING_V1_Q)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("billing.failed")
                .build();
        Queue billingV2 = QueueBuilder.durable(BILLING_V2_Q)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("billing.failed")
                .build();
        Queue enterprise = QueueBuilder.durable(ENTERPRISE_V1_Q).build();
        Queue audit = QueueBuilder.durable(AUDIT_Q).build();
        Queue deadQueue = QueueBuilder.durable(DLQ).build();

        Binding b1 = BindingBuilder.bind(billingV1)
                .to(events).with("orders.paid.v1.*");
        Binding b2 = BindingBuilder.bind(billingV2)
                .to(events).with("orders.paid.v2.*");
        Binding b3 = BindingBuilder.bind(enterprise)
                .to(events).with("orders.*.v1.enterprise");
        Binding b4 = BindingBuilder.bind(audit)
                .to(events).with("orders.#");
        Binding dlqBinding = BindingBuilder.bind(deadQueue)
                .to(dead).with("billing.failed");

        return new Declarables(
                events, dead,
                billingV1, billingV2, enterprise, audit, deadQueue,
                b1, b2, b3, b4, dlqBinding);
    }
}
~~~

In this topology:

- Billing v1 receives only `orders.paid.v1.*`.
- Billing v2 receives only `orders.paid.v2.*`.
- The Enterprise v1 lane receives all order actions with `audience=enterprise`.
- Audit receives `orders.#`, including **both v1 and v2**, so it must ensure proper access permissions and schema support.
- The two billing queues have a DLX configured; on reject without requeue, the broker can dead-letter to `orders.billing.dead.q`. The other two queues **do not have a DLX** in this example and need dedicated error policies if used in production.

`Declarables` are resources that `RabbitAdmin` can declare at startup; it does not mean the broker deletes or overwrites existing exchanges/queues with different arguments. In production, topology and DLX/TTL are commonly managed via IaC/RabbitMQ policies. Changing arguments on an existing queue can raise `PRECONDITION_FAILED`, requiring a controlled migration.

**Name reminder:** `orders.events.x` is a **TopicExchange**, not fanout. A binding `orders.paid.v1.*` will not match `orders.paid.v1.tenant.t_acme` because that routing key has an extra segment.

## 6. Producer: Validated Routing Key Builder and Publishing

### 6.1. Never Concatenate Routing Keys from Arbitrary Input

Routing keys must be governed by the **business contract**. Example with an approved set of events:

~~~java
// OrderRoutingKey.java
import java.util.Set;

public final class OrderRoutingKey {
    private static final Set<String> TYPES = Set.of(
            "orders.created", "orders.paid", "orders.cancelled");
    private static final Set<String> AUDIENCES = Set.of(
            "standard", "enterprise", "internal");
    private static final Set<Integer> VERSIONS = Set.of(1, 2);

    private OrderRoutingKey() {
    }

    public static String of(String eventType, int schemaVersion,
                            String audience) {
        if (!TYPES.contains(eventType)) {
            throw new IllegalArgumentException("Unsupported event type");
        }
        if (!VERSIONS.contains(schemaVersion)) {
            throw new IllegalArgumentException("Unsupported schema version");
        }
        if (!AUDIENCES.contains(audience)) {
            throw new IllegalArgumentException("Unsupported audience");
        }
        return eventType + ".v" + schemaVersion + "." + audience;
    }
}
~~~

`OrderRoutingKey.of("orders.paid", 1, "enterprise")` produces `orders.paid.v1.enterprise`. If receiving an audience string from an untrusted API, **derive the authorized tier from a trusted business context** before calling this builder. Being in an allowlist does not mean the caller is authorized to pick it.

### 6.2. Keeping Payload Event Type/Version Aligned with the Routing Key

~~~java
// OrderEvent.java
public record OrderEvent(
        String eventId,
        String eventType,
        int schemaVersion,
        String audience,
        String orderId,
        long occurredAtEpochMillis) {
}
~~~

Distinguish clearly:

- **Routing key** tells the broker which queues to pick.
- **Message body** is the business data contract. `eventType` and `schemaVersion` must match the route.
- **AMQP headers/properties** such as `messageId`, `correlationId`, and `contentType` aid correlation and conversion, but can be spoofed by an untrusted producer.

If payloads must be hidden from the broker, encrypt the body at the application layer. The routing key remains **unencrypted** and must never hold secrets. If contract tampering between untrusted services is in scope, consider signatures/MACs per your security policy; merely comparing JSON fields is not cryptographic authentication.

### 6.3. Sending with RabbitTemplate

~~~java
// OrderEventPublisher.java
import java.util.Objects;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper objectMapper;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate,
                               ObjectMapper objectMapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.objectMapper = objectMapper;
    }

    public CorrelationData publish(OrderEvent event)
            throws JsonProcessingException {
        Objects.requireNonNull(event);
        Objects.requireNonNull(event.eventId());
        Objects.requireNonNull(event.orderId());

        String routingKey = OrderRoutingKey.of(
                event.eventType(), event.schemaVersion(), event.audience());

        MessageProperties properties = new MessageProperties();
        properties.setContentType("application/json");
        properties.setMessageId(event.eventId());
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        properties.setHeader("eventType", event.eventType());
        properties.setHeader("schemaVersion", event.schemaVersion());
        properties.setHeader("audience", event.audience());

        byte[] json = objectMapper.writeValueAsBytes(event);
        Message message = new Message(json, properties);

        CorrelationData correlation = new CorrelationData(event.eventId());
        rabbitTemplate.send(
                OrderEventTopology.EVENTS_X, routingKey,
                message, correlation);
        return correlation;
    }
}
~~~

In this example, the producer **does not know queue names**. It only knows the event contract, exchange, and routing key. `OrderEventPublisher.publish` returns `CorrelationData` so callers can track publisher confirms when enabled; **it does not mean the broker has already confirmed the message** when the method returns.

Note that `ObjectMapper` is provided by Spring Boot in a compatible Jackson 2 setup. If migrating to Spring Boot 4 / Jackson 3, update imports/converters per your BOM. Sending the body as a `Message` with `byte[]` makes the content type explicit and avoids default converter ambiguity.

## 7. Consumer: Binding Schemas to Queues and Validating Received Messages

A queue bound to `orders.paid.v1.*` should only receive **orders.paid schema v1**. The broker enforces classification by routing key; however, the consumer still needs to validate the data, because a buggy or untrusted producer could publish a **v2 body** under a `v1` routing key.

~~~java
// BillingOrderPaidV1Listener.java
import java.io.IOException;
import java.util.Objects;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderPaidV1Listener {
    private final ObjectMapper objectMapper;
    private final BillingService billingService;

    public BillingOrderPaidV1Listener(ObjectMapper objectMapper,
                                      BillingService billingService) {
        this.objectMapper = objectMapper;
        this.billingService = billingService;
    }

    @RabbitListener(queues = OrderEventTopology.BILLING_V1_Q)
    public void onOrderPaid(Message message) throws IOException {
        String actualRoutingKey = message.getMessageProperties()
                .getReceivedRoutingKey();
        OrderEvent event;
        try {
            event = objectMapper.readValue(
                    message.getBody(), OrderEvent.class);
        } catch (IOException malformed) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid order event JSON", malformed);
        }

        if (!"orders.paid".equals(event.eventType())
                || event.schemaVersion() != 1) {
            throw new AmqpRejectAndDontRequeueException(
                    "Unsupported event contract for billing v1");
        }

        String expectedKey;
        try {
            expectedKey = OrderRoutingKey.of(
                    event.eventType(), event.schemaVersion(), event.audience());
        } catch (IllegalArgumentException unsupported) {
            throw new AmqpRejectAndDontRequeueException(
                    "Unsupported routing key fields", unsupported);
        }
        if (!expectedKey.equals(actualRoutingKey)
                || !Objects.equals(
                        event.eventId(),
                        message.getMessageProperties().getMessageId())) {
            throw new AmqpRejectAndDontRequeueException(
                    "Routing key, headers or eventId mismatch");
        }

        // acceptOnce writes inbox(eventId) + business state in one DB transaction.
        billingService.acceptOnce(event.eventId(), event.orderId());
    }
}
~~~

`BillingService` is an application service you implement yourself, not a built-in Spring AMQP class. It should use a database transaction with a **unique constraint on event ID or business operation ID** to prevent duplicate processing when the broker redelivers.

**On errors:** `AmqpRejectAndDontRequeueException` causes the container to reject without requeuing; when the queue has a properly configured DLX, the broker can route the delivery to the DLQ. For transient database errors, do not turn every exception into an immediate permanent reject: use bounded retries/backoff plus a DLQ. If `@Transactional`, a transaction manager, or manual ACK is involved, inspect container configuration because actual outcomes depend on exception/rollback handling.

**On security:** comparing `actualRoutingKey` against JSON only catches **inconsistency**; it does not stop an authorized producer from forging a structurally valid event. Consumers must rely on trusted identities/permissions and, if the threat model requires it, signatures or MACs.

### 7.1. Queues Tie to Event Versions, Not Application Release Versions

A Billing service release `2.5.0` may support both `orders.paid.v1` and `orders.paid.v2`. Conversely, producer release `7.3.0` may still emit `orders.paid.v1` if the contract has not changed.

Do not invent routes like:

~~~text
orders.paid.payment-service-2.5.0.enterprise  // Inappropriate
~~~

Use **consumer-meaningful schema versions**:

~~~text
orders.paid.v1.enterprise
orders.paid.v2.enterprise
~~~

If v1 and v2 payloads differ significantly, build separate DTOs or decoders per version:

~~~text
billing.order-paid.v1.q --> V1 decoder / upcaster --> domain handler
billing.order-paid.v2.q --> V2 decoder             --> domain handler
~~~

Once normalized into an **internal domain command**, both versions can invoke the same idempotent business service.

## 8. Version Routing and Event Contract Evolution

### 8.1. Not Every Added Field Requires Bumping the Version

Establish clear compatibility rules:

| Event change | Can stay v1? | Considerations |
| --- | --- | --- |
| Adding an optional field; old consumers ignore unknown fields. | **Usually yes**. | Test whether real Jackson/converter settings actually ignore unknown fields. |
| Adding a mandatory field old consumers don't understand. | **Usually no**. | May require v2 or rolling out consumers first. |
| Renaming a field, changing its type, or changing currency units. | **Likely breaking**. | Use v2, an upcaster, or a compatible migration. |
| Changing `orders.paid` meaning to "awaiting payment." | **Never**. | Change event type/semantics; schema versions don't fix broken meaning. |
| Adding a new consumer supporting v1. | No version bump needed. | Add queue/binding and deploy consumer. |
| Bumping the service release version. | Not needed. | Event contracts are independent of app release versions. |

Never rely solely on Kafka/JSON/Java supporting optional fields to claim a change is backward-compatible. **Consumer contract tests** are what prove compatibility.

### 8.2. Three Rollout Strategies

**Strategy A — Single event type, upgrade consumers first:** if the change is compatible, keep emitting `v1`. Controlled schema/consumer expansion with minimal topology complexity.

**Strategy B — Versioned routing keys:** producer emits `orders.paid.v2.enterprise` for the v2 flow; v1 and v2 queues have separate bindings. Use when schemas are genuinely breaking or require gradual migration.

**Strategy C — Consumer-side upcasting:** the queue still receives old v1 events, while a consumer adapter transforms v1 into the new domain model before processing. Useful when replaying historical data; requires clear mapping rules and tests for missing/default fields.

### 8.3. Rolling Out v1 → v2 Without Dropping Events

A controlled process:

1. **Define v2** in the event registry, payload schema, and routing-key format.
2. **Provision the v2 queue, bindings**, and v2-capable consumers; verify permissions, retries, DLQ, and monitoring.
3. Run **contract tests** for v1/v2, including malformed JSON and required fields.
4. Switch the publisher to v2 on schedule, or **dual publish** temporarily when migration truly requires it.
5. Monitor v1/v2 event counts, queue backlogs, missing events, and consumer completion.
6. Wait for the v1 queue to drain and resolve related DLQ/outbox items before retiring v1.
7. Remove old bindings/queues **only after verifying** no consumer or rollback path still relies on v1.

**Special note on dual publishing:** if v1 and v2 representations describe **the same business event**, preserve a **stable business operation ID** so consumers catch duplicates if they receive both. If each version gets a different `eventId`, include a shared `logicalOperationId` field or equivalent. Avoid turning one business event into two side effects just to upgrade a schema.

~~~text
Business operation: payment-123-paid
          |
          +--> orders.paid.v1.enterprise  --> billing.v1.q
          |
          +--> orders.paid.v2.enterprise  --> billing.v2.q
                                            |
                                        old/new consumers
                                        idempotent by operation ID
~~~

**Dual publishing is not atomic** if you make two independent `RabbitTemplate.send` calls. Publishing v1 might succeed while v2 fails. If both streams are mandatory, use an outbox recording **two delivery intents** sharing the same business operation ID, each with its own status and confirmation, and reconcile afterward. When a new consumer reads both versions concurrently, prevent duplicate side effects.

### 8.4. When to Put Version Only in Headers, Not in the Key

Routing `orders.paid.enterprise` + header `schemaVersion=2` can suffice if **every consumer** on the queue can receive, classify, and translate both v1 and v2. However, RabbitMQ **topic exchanges do not filter by headers** with topic bindings; they cannot route v1 and v2 to separate queues based on `schemaVersion` in the body.

| Requirement | Usually suitable choice |
| --- | --- |
| V1 and v2 have separate consumers/queues to avoid misreading schemas | **Version in the routing key**. |
| Single consumer queue handles multiple schemas with an upcaster | Validated version in body/headers; route can omit version. |
| Version only reflects a code release with unchanged payload | Do not put code versions in the route. |
| Breaking schema change needing controlled rollback | V1/v2 routes + contract tests + migration. |

Do not bind `#` just to "automatically support every version" before consumers have matching decoders. Broader bindings do not magically make schemas compatible.

## 9. Routing by Customer Tier and Specific Tenant

### 9.1. Customer Tiers: Simple and Low Cardinality

If the requirement is "Enterprise workflow receives order events for the Enterprise tier," four-segment routing works cleanly:

~~~text
orders.created.v1.enterprise
orders.paid.v1.enterprise
orders.paid.v1.standard
~~~

Bindings:

~~~text
enterprise.orders.v1.q -> orders.*.v1.enterprise
standard.orders.v1.q   -> orders.*.v1.standard
~~~

Pros: relatively few bindings and queues; easy tier-based SLA management. Cons: **no per-customer isolation**—every tenant in the Enterprise tier can land in the same queue. Consumers must enforce tenant ID checks and authorization in business logic.

### 9.2. Tenant-Specific Routing: Intentional Fifth Segment

If certain tenants require dedicated queues (e.g., priority lanes or isolated downstream systems), define a **separate five-segment scheme**:

~~~text
<aggregate>.<action>.<version>.tenant.<tenant-routing-alias>

orders.paid.v1.tenant.t_acme
orders.created.v1.tenant.t_blue
~~~

Bindings:

~~~text
t_acme.orders.v1.q -> orders.*.v1.tenant.t_acme
t_blue.orders.v1.q -> orders.*.v1.tenant.t_blue
~~~

**Important caveats:**

- `t_acme` must be a **system-issued opaque alias**, not a raw tenant email or sensitive ID, and must contain no dots.
- The binding `orders.paid.v1.*` **does not match** five-segment keys; declare bindings for both schemes if supporting both concurrently.
- A binding `orders.*.v1.tenant.*` receives **all v1 tenants**, which is unsafe for a consumer authorized for only one tenant.
- Queue/binding counts grow with tenant count; thousands of tenants can make topology and resource overhead expensive.
- A producer authorized to publish to the topic exchange is not automatically blocked from picking `t_acme` just because it acts for another tenant. **Real authorization** is required.

### 9.3. Never Use Routing Keys as Security Boundaries

**Topic bindings only choose where messages go**; they do not verify that the sender represents the claimed tenant. If a producer can publish with key `orders.paid.v1.tenant.t_other`, it could inject messages into another tenant's lane unless proper safeguards exist.

Defense layers to consider:

1. **RabbitMQ user/vhost permissions** by role, using distinct service accounts/identities with least privilege on exchanges and queues.
2. **RabbitMQ topic authorisation**, where applicable, restricting publish/bind **routing keys** using regexes and an authorization backend. This regex syntax **differs** from topic binding `*`/`#` wildcards.
3. **Application-level tenant authorization** derived from trusted identity before publishing and inside consumers; never blindly trust `tenantId` in a payload or client-chosen route.
4. **Separate vhosts/clusters** when strict isolation of credentials, traffic, or compliance is needed; vhosts on the same cluster still share node resources.
5. **KMS/encryption** when payloads must stay opaque to the broker or other consumers; encrypting bodies still does not conceal routing keys.

**Caution on topic authorisation:** exact configuration depends on the RabbitMQ backend, standard permissions, and vhost. It is an **additional** layer—not a replacement for RabbitMQ configure/write/read permissions and application validation. Never treat regex `.*` as an example of "locking down"—that allows every routing key.

### 9.4. Choosing a Sensible Partitioning Level

| Need | Topology suggestion | Trade-off |
| --- | --- | --- |
| Thousands of small tenants with similar SLAs | Tier queues or shared queues; trusted tenant ID in payload. | Consumers must enforce multi-tenant authorization/fairness. |
| A few large tenants with dedicated load/SLAs | Dedicated queues or vhosts per tenant alias; explicit bindings. | More queues/connections/metrics, in exchange for easier throttling. |
| Compliance demands physical/resource separation | Dedicated vhost or cluster with scoped credentials/TLS/KMS. | Higher operational and deployment cost. |
| Consumer aggregates across all tenants | Tier binding or `orders.*.v1.tenant.*` for **authorized** consumers. | Broad permissions and higher data-leak risk if misdesigned. |

**Do not create a queue per tenant or binding per eventId** just because topic exchanges make it look easy. At scale, queue, binding, channel, monitoring, retention, and policy overhead becomes hard to manage; tenant grouping or a dedicated routing service is usually more sensible.

## 10. Publisher Confirms, Returns, and Unroutable Messages

With many bindings and patterns, a common risk is a producer emitting a routing key that **matches no queue**. This happens when:

- Typoing `orders.paid` as `order.paid`.
- Switching `v1` to `v2` before deploying v2 bindings/consumers.
- Adding a fifth `tenant` segment while consumers only bind a four-segment pattern.
- Using an unapproved audience or one with no active consumer.
- Publishing to the wrong exchange, vhost, or broker.

When publishing to an existing exchange that finds no route, the message can be **dropped** by default unless mandatory/alternate-exchange handling is configured. To detect this:

### 10.1. Enable Publisher Confirms and Returns

In Spring Boot 3.x:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

These settings serve distinct purposes:

| Signal | Meaning | Limitation |
| --- | --- | --- |
| **Publisher confirm ACK** | Broker confirmed the publish under publisher confirms. | Does not prove a consumer processed it, and **can ACK a returned publish**. |
| **Publisher confirm NACK** | Broker failed to handle the publish under confirm semantics. | Requires retry/investigation; not a consumer reject. |
| **Publisher return** | Mandatory message was unroutable per broker routing rules. | Not caused by consumer errors; DLQs happen later. |
| **Consumer ACK** | Delivery was acknowledged by the consumer/container. | Does not prove downstream async tasks completed. |

To avoid misreading `CorrelationData`:

~~~java
// Using CorrelationData returned from OrderEventPublisher.publish(...).
CorrelationData correlation = publisher.publish(event);

correlation.getFuture().whenComplete((confirm, error) -> {
    if (error != null || confirm == null) {
        // Outcome uncertain: needs safe reconciliation/retry.
        return;
    }
    if (!confirm.isAck()) {
        // Publisher NACK: log/metric cause and retry within budget.
        return;
    }
    if (correlation.getReturned() != null) {
        // Broker may ACK publish yet return it as UNROUTABLE.
        // Check exchange, key shape, bindings, and vhost.
        return;
    }
    // Publish confirmed by broker and not returned.
    // Does NOT yet prove business processing finished.
});
~~~

`getReturned()` applies when correlated confirms, returns, and mandatory are properly enabled. For custom `RabbitTemplate` beans, verify that Boot properties actually apply; manually constructed beans may need explicit `setMandatory(true)` and factory configuration. Callbacks can execute on another thread; outbox status updates require proper transactions/concurrency guards.

**Adding a missing binding later does not revive previously dropped publishes.** If zero loss is required, persist a **transactional outbox** at the producer and retry/reconcile after fixing topology. An alternate exchange can capture unroutable events, provided topology, permissions, and monitoring are explicitly designed; it does not replace contract governance.

### 10.2. RabbitTemplate Using Routing Keys by eventType/version

Illustrative call:

~~~java
OrderEvent event = new OrderEvent(
        "evt-order-123-paid",
        "orders.paid",
        1,
        "enterprise",
        "ORD-123",
        System.currentTimeMillis());

CorrelationData correlation = publisher.publish(event);
// Inspect confirm/return future before marking outbox PUBLISHED.
~~~

If a client asks "did it succeed?", your answer must distinguish **DB source commit**, **outbox persisted**, **broker accepted/routed**, and **consumer processed**. Never equate `RabbitTemplate.send()` returning with end-to-end business completion.

## 11. Retries, DLQs, and Routing Keys After Dead-Lettering

### 11.1. Don't Let a New Version Cause a Poison Loop

Suppose Billing v1 receives a v2 body because a publisher mistakenly sent it under a v1 key. The v1 listener fails to decode the payload or detects the wrong version. If the container always requeues, the exact same message loops endlessly, spiking CPU, filling logs, and blocking the queue.

Safe handling flow:

1. **Validate `eventType`/version/routing key** in the consumer.
2. Separate **invalid contract** (usually unrecoverable via immediate retry) from **transient DB/network errors**.
3. Retry transient errors with bounded budgets and backoff.
4. For invalid contracts, reject without requeuing into the **DLX/DLQ** if configured.
5. In the DLQ, preserve **`eventId`, actual type/version, and failure evidence** for investigation.
6. Once schema/topology is fixed, redrive carefully—do not reuse the DLQ routing key as the original business key.

In the example topology, messages rejected from the billing queue are dead-lettered to:

~~~text
Original publish:
  exchange     = orders.events.x
  routing key  = orders.paid.v1.enterprise

Billing queue:
  x-dead-letter-exchange    = orders.dead.x
  x-dead-letter-routing-key = billing.failed

DLQ:
  orders.billing.dead.q
~~~

Here the DLX is a **DirectExchange** using a new routing key `billing.failed`. This means **the message's routing key in the DLQ is no longer its original key**. Never build a replay tool that reads `getReceivedRoutingKey()` from the DLQ and republishes directly to `orders.events.x`, because it may be `billing.failed` and match no business binding.

To replay safely, reconstruct the original routing key reliably from the **validated event type/version/audience in the body**, or from original metadata persisted in the outbox/audit store. RabbitMQ includes an `x-death` header for dead-letter diagnostics, but do not treat an arbitrary header structure as the sole business contract, and never strip death history to loop infinitely.

### 11.2. Redrive Must Respect Version and Tenant Boundaries

An old message from `orders.paid.v1.tenant.t_acme` must never be arbitrarily rewritten to `orders.paid.v2.tenant.t_other` just because a script sees another queue is empty. Converting v1 to v2 requires a **valid upcaster/schema migration**, tenant verification, and an audit trail. If a tenant was deleted or permissions changed, check current business state before retrying.

**A message landing in the DLQ does not automatically mean no business work happened.** The consumer may have committed the DB and crashed before ACKing. Redrive must preserve the **business operation ID** so consumers stay idempotent.

### 11.3. Idempotency Anchors on Business Operations, Not Routing Keys

Two events sharing `orders.paid.v1.enterprise` is completely normal: they can be two different orders. A routing key **is not unique per message**. You need a durable `eventId` or `businessOperationId`:

~~~sql
-- PostgreSQL: consumer records marker by business event ID.
CREATE TABLE billing_event_inbox (
    consumer_name TEXT NOT NULL,
    event_id      TEXT NOT NULL,
    received_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

On message receipt, use a database transaction to **`insertIfAbsent(eventId)`** and apply side effects in the same transaction; if it already exists, apply no new side effects. When a producer retries after a confirm timeout, keep the same `eventId`—never generate a fresh event ID per publish attempt.

## 12. System Observability: Routing Keys Aid Debugging, Not Metric IDs

A useful observability setup answers: "Why didn't `orders.paid.v2.enterprise` reach Billing v2?"

### 12.1. Structured Logs

~~~json
{
  "event": "amqp.publish",
  "broker": "orders",
  "exchange": "orders.events.x",
  "routingKey": "orders.paid.v2.enterprise",
  "eventType": "orders.paid",
  "schemaVersion": 2,
  "audience": "enterprise",
  "eventId": "evt-order-123-paid",
  "publishOutcome": "returned",
  "reason": "NO_BINDING_FOR_VERSION",
  "traceId": "trace-example"
}
~~~

The JSON above is an **illustrative application log**, not raw RabbitMQ output. Distinguish `returned`, `nack`, `timeout`, `consumer_rejected`, and `dlq_redrive`; they happen at different stages. If payloads contain PII, never log raw bodies; if tenant aliases are sensitive, mask or use opaque keys.

### 12.2. Keep Metric Cardinality Low

| Metric | Useful labels | Avoid |
| --- | --- | --- |
| `app.amqp.publish.requests` | `event_type`, `schema_version`, `audience`, `broker` | Raw `eventId`. |
| `app.amqp.publish.returns` | `event_type`, `schema_version`, `reason_category` | Unbounded user-controlled raw routing keys. |
| `app.amqp.publisher.confirm_latency` | `broker`, `result` | Correlation ID / message ID. |
| `app.amqp.consumer.completed` | `listener`, `event_type`, `version` | Order ID. |
| `app.amqp.consumer.rejected` | `listener`, `error_category` | Stacktraces as labels. |
| `app.amqp.dlq.oldest_age` | `queue_group`, `broker` | Event ID or large sets of raw tenant IDs. |
| `app.amqp.business.completion_latency` | `event_type`, `audience` | Customer/email/address. |

Never use raw `routingKey` as a Prometheus/Micrometer tag if keys include **high-cardinality tenant aliases**. With our four-segment convention and bounded vocabularies, you can extract `eventType`, `version`, and `audience` as labels within a controlled cardinality budget.

### 12.3. CLI Commands to Inspect Bindings

On the RabbitMQ broker (with appropriate CLI permissions):

~~~bash
# Exchanges in vhost /orders.
rabbitmqctl list_exchanges -p /orders name type durable

# Inspect binding patterns between exchanges and queues.
rabbitmqctl list_bindings -p /orders source_name destination_name routing_key

# Queues and counts of ready / unacknowledged messages.
rabbitmqctl list_queues -p /orders name messages_ready messages_unacknowledged consumers
~~~

CLI options and columns may vary by version; run against the exact node and vhost the application connects to. RabbitMQ Management UI also displays exchange/queue bindings. When a message fails to reach a queue, verify **exchange type = topic**, key shape, version, bindings, queue existence, and permissions before blaming the listener.

## 13. Testing Routing Against a Real RabbitMQ

### 13.1. Unit Testing the Routing Key Builder

~~~java
// OrderRoutingKeyTest.java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderRoutingKeyTest {

    @Test
    void createsStableFourSegmentKey() {
        assertEquals(
                "orders.paid.v1.enterprise",
                OrderRoutingKey.of("orders.paid", 1, "enterprise"));
    }

    @Test
    void refusesUnknownEventVersionOrAudience() {
        assertThrows(IllegalArgumentException.class,
                () -> OrderRoutingKey.of("orders.deleted", 1, "enterprise"));
        assertThrows(IllegalArgumentException.class,
                () -> OrderRoutingKey.of("orders.paid", 99, "enterprise"));
        assertThrows(IllegalArgumentException.class,
                () -> OrderRoutingKey.of("orders.paid", 1, "unknown.tenant"));
    }
}
~~~

Unit tests on the builder catch convention bugs before messages hit the broker, but do not verify real topic exchange bindings. Never write a mock topic matcher using a naive `String.startsWith` and treat it as proof that RabbitMQ will route correctly; `*` and `#` have exact segment semantics.

### 13.2. Integration Testing with Testcontainers

With **Spring Boot 3.1+**, `spring-boot-testcontainers`, `org.testcontainers:rabbitmq`, and `org.testcontainers:junit-jupiter` (versions aligned via BOM), use `@ServiceConnection`. In an application declaring `OrderEventTopology` from section 5, add **two isolated test queues** with no `@RabbitListener` competing for messages:

~~~java
// TopicRoutingIntegrationTest.java - abbreviated imports.
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.AnonymousQueue;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest
@Import(TopicRoutingIntegrationTest.RoutingTestConfig.class)
class TopicRoutingIntegrationTest {

    @Container
    @ServiceConnection
    static RabbitMQContainer broker =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Autowired
    @Qualifier("routingTestV1Queue")
    Queue v1;

    @Autowired
    @Qualifier("routingTestV2Queue")
    Queue v2;

    @Test
    void routesVersionToDifferentQueues() {
        rabbitTemplate.convertAndSend(
                OrderEventTopology.EVENTS_X,
                "orders.paid.v1.enterprise",
                "event-v1");

        Message onlyV1 = rabbitTemplate.receive(v1.getName(), 5000);
        assertNotNull(onlyV1);
        assertNull(rabbitTemplate.receive(v2.getName(), 250));

        rabbitTemplate.convertAndSend(
                OrderEventTopology.EVENTS_X,
                "orders.paid.v2.standard",
                "event-v2");

        Message onlyV2 = rabbitTemplate.receive(v2.getName(), 5000);
        assertNotNull(onlyV2);
        assertNull(rabbitTemplate.receive(v1.getName(), 250));
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class RoutingTestConfig {
        @Bean("routingTestV1Queue")
        Queue routingTestV1Queue() {
            return new AnonymousQueue();
        }

        @Bean("routingTestV2Queue")
        Queue routingTestV2Queue() {
            return new AnonymousQueue();
        }

        @Bean
        Binding routingTestV1Binding(
                @Qualifier("routingTestV1Queue") Queue queue) {
            return BindingBuilder.bind(queue)
                    .to(new TopicExchange(OrderEventTopology.EVENTS_X,
                            true, false))
                    .with("orders.paid.v1.*");
        }

        @Bean
        Binding routingTestV2Binding(
                @Qualifier("routingTestV2Queue") Queue queue) {
            return BindingBuilder.bind(queue)
                    .to(new TopicExchange(OrderEventTopology.EVENTS_X,
                            true, false))
                    .with("orders.paid.v2.*");
        }
    }
}
~~~

**Run prerequisites:** requires a `@SpringBootApplication` discoverable by Spring Boot tests, `spring-boot-starter-amqp`, and the matching Testcontainers modules. `OrderEventTopology` declares `orders.events.x` with matching durability/type, and `RabbitAdmin` declares the two test queues/bindings. If the test app contains other listeners, make sure they do not consume **the two anonymous test queues**; production listeners can still listen on their own queues.

Never use `Thread.sleep()` to "wait for bindings"; instead ensure `RabbitAdmin` has declared topology before publishing and use a bounded `receive(queue, timeout)`. Note that this test only proves **routing to the two test queues**, not consumer business logic or publisher confirms—add separate assertions for reliability guarantees.

### 13.3. Mandatory Contract Test Matrix

| Scenario | Expected route | What to assert |
| --- | --- | --- |
| `orders.paid.v1.enterprise` | Billing v1, enterprise v1, audit. | Does not reach Billing v2. |
| `orders.paid.v2.standard` | Billing v2, audit. | Does not reach Billing v1 or enterprise v1. |
| `orders.created.v1.enterprise` | Enterprise v1, audit. | Does not reach Billing v1/v2 if subscribed only to `paid`. |
| `orders.paid.v1.tenant.t_acme` | Only queues with matching 5-segment bindings, plus audit `orders.#`. | Not accidentally matched by `orders.paid.v1.*`. |
| `orders.paid.v3.enterprise` | Audit; v1/v2 consumers do not receive it. | If v3 is not allowed yet, builder rejects before publish. |
| `payments.paid.v1.enterprise` | Matches no orders bindings. | Events from another domain never leak into orders queues. |
| New key with no binding | Returned/unroutable or routed to alternate exchange per topology. | Publisher never reports "business done" merely on confirm ACK. |
| Right route but wrong body version | Reaches queue by key, consumer rejects/quarantines. | Schema validation is never skipped. |
| Replay with same `eventId` | Routed as before. | Inbox prevents duplicate side effects. |

Re-run this topic test suite whenever adding event types/versions/audiences, renaming exchanges, introducing tenant schemes, or changing authorization policies. A **routing** change can break the system even while all JSON unit tests PASS.

## 14. Real-World Scenario: Rolling Out the Enterprise v2 Flow

Suppose currently:

~~~text
Order Service publishes:
  orders.paid.v1.standard
  orders.paid.v1.enterprise

Billing v1 queue:
  orders.paid.v1.*

Enterprise v1 queue:
  orders.*.v1.enterprise

Audit queue:
  orders.#
~~~

Now Enterprise requires a new `paymentMethodDetails` field and altered tax calculations. Replacing the v1 payload directly with v2 while keeping the v1 routing key could make legacy Billing misparse fields and write corrupt business state. A rollout plan:

**Phase 1 — Contract Design**

- Define the exact fields of `orders.paid.v2.enterprise`, backward/forward compatibility, and new business rules.
- Define `eventId` and `logicalOperationId` for cases where the producer temporarily emits v1 and v2 in parallel.
- Do not put sensitive payment details into the routing key. If payloads carry PII, apply application-layer encryption when broker-blind encryption is required.
- Agree on rollback: which version must remain readable on old data, and for how long.

**Phase 2 — Topology and Consumer Preparation**

- Provision queue `billing.order-paid.v2.q` and binding `orders.paid.v2.*`.
- V2 consumers use v2 DTOs/decoders; prevent v1 consumers from accidentally reading v2 payloads.
- Add bounded retries, DLQ, metrics per schema version, `eventId` logging, and publisher-return alerts.
- Verify ACLs by vhost/user/tenant. If only Enterprise may emit v2, enforce it in the producer allowlist and broker authorization where applicable.

**Phase 3 — Cutover**

- Test publishing `orders.paid.v2.enterprise` via the topic exchange; verify on a real broker that Billing v2 and Audit receive it while Billing v1 does not.
- When the v2 producer goes live, monitor both v1 and v2 queues. If dual publishing, share one operation ID and process duplicate-safely.
- Track end-to-end completion, not just `publisher confirm ACK`.

**Phase 4 — Cleanup**

- Wait for pending v1 events to finish processing or enter a verified recovery path.
- Check DLQs, outbox, backup/replay, and consumer rollback readiness before deleting v1 bindings.
- Update contract docs, dashboards, and tests so the new version has equal observability.

### 14.1. What If the Route Switches Before Consumers Are Ready?

~~~text
10:00  Producer turns on v2
10:01  orders.paid.v2.* binding not yet provisioned
10:02  Broker confirms ACK
10:02  Message returned due to no matching queue (if mandatory enabled)
10:03  Outbox must NOT mark as successfully processed
10:05  Deploy v2 binding
10:06  Retry with same eventId and correct routing key
~~~

Without mandatory returns or an alternate exchange, publishes can silently vanish from consumer pipelines undetected by the producer. **The safe sequence is provisioning consumers/topology first, then enabling v2 publishing**; if outcomes are ambiguous, outbox and idempotency anchor recovery.

### 14.2. What If a Customer Upgrades from Standard to Enterprise?

An event created before the tier change may carry `orders.paid.v1.standard`, yet by the time it is consumed the tenant is already in Enterprise. **The routing key reflects the context when the event was created per contract**, and does not mutate dynamically with the customer's latest state.

Applications must decide:

- Should processing follow the **audience at event time** or the current audience?
- If pending work must switch lanes, is there a dedicated **reclassification/replay** process with auditing?
- Can you prevent double effects if the same business operation is re-emitted under a different audience?

Never edit headers/bodies directly inside a live queue or republish the same event under a new routing key without checking side effects. Routing keys do not replace business rules for customer tier transitions.

## 15. Runbook: When Messages Do Not Reach the Expected Queue

### 15.1. Investigation Sequence

When a team reports "`orders.paid` events aren't reaching Billing":

1. **Identify `eventId`, `eventType`, version, audience/tenant alias**, publish timestamp, and broker/vhost—without exposing sensitive payloads.
2. **Check source outbox status**: was business data committed durably, and is the outbox pending/sending/published or uncertain?
3. **Verify which exchange (`orders.events.x`) and routing key `RabbitTemplate` actually sent**, rather than guessing from Java method names in logs.
4. **Inspect exchange type and bindings** via RabbitMQ Management/CLI. Binding `orders.paid.v1.*` will not match v2 or a key with an extra tenant segment.
5. **Inspect publisher confirms and returns**. ACK + return signals the broker processed the publish but could not route it to any expected queue.
6. **Check queue ready/unacked counts**, consumer count, connections, and resource alarms. Messages may be in the queue while consumers are slow or broken.
7. **Check listener errors, retries, and DLQ**. When a DLX rewrites the routing key, recover the original event contract from a trusted source before redriving.
8. **Reconcile business outcomes** by `eventId`/`logicalOperationId`; if the consumer already committed before losing ACK, never create duplicate effects.
9. **Fix root cause**: topology, schema mapping, permissions, producer key builder, or consumer logic. Perform bounded, audited replays.
10. **Close the incident only after end-to-end completion**, not merely when queue depth hits 0.

### 15.2. Quick Diagnosis Table

| Symptom | Likely cause | Action |
| --- | --- | --- |
| Exchange exists, no queue gets messages | Wrong key shape/version, missing binding, wrong vhost. | Compare published key against every binding; check returns. |
| Message enters Audit but skips Billing | Audit binds `orders.#`, Billing only v1. | Check version and consumer support. |
| Enterprise queue receives standard events | Overly broad binding (`orders.#`), producer set wrong audience. | Narrow bindings, enforce audience at producer, validate at consumer. |
| Consumer gets body version mismatching key | Producer builds route and payload from separate logic. | Use unified builder and single event contract; reject/quarantine. |
| No publisher return yet consumer sees nothing | Returns/mandatory disabled, alternate exchange, consumer error, wrong queue. | Check `RabbitTemplate` config, AE, queue state, confirms. |
| DLQ shows routing key `billing.failed` | DLX rewrote the routing key. | Recover original contract from payload/outbox; never blind-redrive. |
| One event processed twice | Retry after timeout, consumer crash after DB commit before ACK, dual publish. | Inbox/idempotency keyed by operation ID. |
| Too many per-tenant queues/bindings | Over-fragmented topology. | Evaluate grouping, shared queues, and resource budgets. |
| Separate vhosts still impact each other on broker OOM | Vhosts do not isolate node memory/CPU. | Capacity planning and cluster isolation per SLA. |
| Customer data leaked in routing key | Producer put email/sensitive ID in key. | Switch to opaque aliases/tiers, purge logs/retention, remediate exposure. |

## 16. Self-Guided Hands-On Lab

**Context:** an order processing system with Billing Service, Enterprise Service, and Audit Service. The producer emits `orders.created`, `orders.paid`, and `orders.cancelled`. Both v1 and v2 coexist during a transition period.

**Goal:** Consumers receive the exact event types, versions, and customer tiers without knowing the producer directly; misrouted messages are detectable and retries create no duplicate side effects.

### 16.1. Implementation Requirements

1. Create `TopicExchange("orders.events.x")`, queues `billing.v1`, `billing.v2`, `enterprise.v1`, `audit`, and bindings following the four-segment convention.
2. Write `OrderRoutingKey.of(...)` enforcing allowlists for event type, schema version, and audience; forbid arbitrary dotted values or sensitive data.
3. Use `RabbitTemplate` to publish v1 and v2 events; payloads carry `eventId`, `eventType`, `schemaVersion`, `audience`, `orderId`.
4. In `@RabbitListener`, cross-check body contract against the received routing key; reject mismatched versions or event types.
5. Enable publisher correlated confirms and mandatory returns. Deliberately publish a routing key with no binding and observe the **return**.
6. Add a tenant-specific consumer queue bound to `orders.*.v1.tenant.t_demo`, then verify it does not receive `tenant.t_other`.
7. Configure DLX/DLQ and emit a malformed JSON or mismatched-schema event; verify it **does not hot-loop** and triggers no business processing.
8. Add an inbox table with unique event ID; publish the same event twice and verify only **one side effect** occurs.
9. Simulate a v1 → v2 rollout: deploy new queues/bindings before the publisher, then switch publishing; document before/after checks.
10. Build a dashboard with `publish_return_total`, `routing_mismatch_total`, queue backlog, DLQ age, and business completion latency by event type/version/audience.

### 16.2. Self-Check Questions

**Question 1.** Does binding `orders.*.v1.enterprise` match `orders.paid.v1.enterprise`? Does it match `orders.paid.v2.enterprise`?

**Answer:** Yes for v1 because `*` matches segment `paid`; no for v2 because the version segment differs.

**Question 2.** Does binding `orders.paid.v1.*` match `orders.paid.v1.tenant.t_acme`?

**Answer:** No. `*` matches exactly one segment; five-segment keys require a matching five-segment binding such as `orders.paid.v1.tenant.*` or a specific tenant alias.

**Question 3.** Two bindings on the same queue both match a single publish. Does the queue get two copies?

**Answer:** Not simply because two bindings matched. In RabbitMQ, a publish is routed **once per matching queue**; duplicate publishes or redeliveries are separate causes of duplication.

**Question 4.** `RabbitTemplate` gets a publisher confirm ACK for a new v2 key, yet Billing sees no message. Can you conclude business processing succeeded?

**Answer:** No. The broker can ACK a publish that is **unroutable** and returned; you must verify mandatory returns, bindings, queues, consumers, and business outcomes.

**Question 5.** Should you put a customer's `email` in the routing key to easily create per-customer queues?

**Answer:** No. Routing keys are routinely exposed in brokers and operational tools. Use tiers or controlled opaque aliases; tenant isolation requires real ACLs and authorization.

**Question 6.** If v2 only adds an optional field, must you create a v2 route?

**Answer:** Not necessarily. If v1 consumers tolerate the change, you can keep the version under compatibility rules. Contract tests against the real converter are required to prove it.

**Question 7.** When dead-lettered from the Billing queue to a DLX with key `billing.failed`, can redrive republish with that same key to `orders.events.x`?

**Answer:** No. The DLQ key may have been rewritten; you must reconstruct the original event type/version/audience from trusted data and replay deliberately.

**Question 8.** Does routing key `orders.paid.v1.tenant.t_acme` alone guarantee a producer from another tenant cannot spoof `t_acme`?

**Answer:** No. Routing keys are routing metadata. You must combine identity, RabbitMQ permissions/topic authorization, tenant validation, and payload security per your threat model.

**Question 9.** Why can adding a `region` segment to a routing key be a breaking change?

**Answer:** Because topic patterns match by **segment count and position**; a four-segment binding `orders.*.v1.enterprise` will not match a five-segment key `orders.paid.v1.enterprise.apac`.

## 17. Pre-Production Design Checklist

- [ ] An **event routing registry** exists with clear aggregate/action/version/audience definitions and owners.
- [ ] Shape, segment count, character set, length, and allowlists are validated at the producer.
- [ ] Routing keys contain no PII, credentials, `eventId`, or sensitive raw tenant IDs.
- [ ] **TopicExchange** is used whenever wildcards are needed, avoiding DirectExchange confusion with `*`/`#`.
- [ ] Consumers subscribe strictly to supported event types/schema versions, avoiding unjustified broad `#` wildcards.
- [ ] Separate queues exist for each independent consumer; competing consumers are not confused with pub/sub.
- [ ] Compatibility rules, v1/v2 migration, upcasters, and rollback plans are defined.
- [ ] When dual publishing, a shared business operation ID/idempotency exists and both publish states are tracked.
- [ ] Tenant routing has ACLs and identity validation, never treating bindings as security boundaries.
- [ ] Governance covers topology, bindings, DLX/DLQ, and queue-argument migrations.
- [ ] Publisher confirms **and** returns/mandatory are monitored; an outbox exists when events cannot be lost.
- [ ] Consumers verify eventType/version/key/body and never process non-conforming messages.
- [ ] Bounded retries, DLQ/quarantine, and redrive avoid reusing rewritten DLX routing keys.
- [ ] Consumers are idempotent with durably persisted `eventId`/`logicalOperationId`.
- [ ] Dashboards sliced by **event type/version/audience** stay low-cardinality; logs retain controlled correlation IDs.
- [ ] Unit tests cover key builders and real-RabbitMQ integration tests cover bindings/wildcards/versions/tenants.
- [ ] End-to-end reconciliation verifies business source → outbox → broker → consumer → business outcome after rollout.

## 18. Summary

**Routing keys by event type, version, or customer** form an **integration contract** among producers, exchanges, and consumers in a Spring AMQP system. A convention such as `orders.paid.v1.enterprise` enables flexible routing on a **TopicExchange** using `*` and `#`, while keeping producers decoupled from queue names.

Good design keeps **segment counts fixed, separates schema versions from application release versions, governs event taxonomy**, manages v1/v2 lifecycles, and keeps sensitive data out of routing keys. When tenant-specific routing is needed, use aliases and real authorization—**routing is not authorization**.

Finally, **correct routing does not equal correct business execution**. This lesson pairs routing with **RabbitTemplate, @RabbitListener, publisher confirms/returns, retries, DLX/DLQ, idempotency, and reconciliation** so messages not only land in the right queue, but are processed reliably end to end.

### References

- [RabbitMQ – Topics tutorial (Spring AMQP)](https://www.rabbitmq.com/tutorials/tutorial-five-spring-amqp): topic exchanges, `*`/`#`, and Java/Spring patterns.
- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges): direct, topic, fanout, default exchange, and binding semantics.
- [RabbitMQ – AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts): exchange–binding–queue, routing, and acknowledgements.
- [RabbitMQ – Limits and Timeouts](https://www.rabbitmq.com/docs/limits): 255-byte routing key limit and broker limits.
- [RabbitMQ – Access Control and Topic Authorisation](https://www.rabbitmq.com/docs/access-control): user/vhost permissions and topic-level authorization.
- [RabbitMQ – Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): namespaces and vhost isolation.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publish confirmations and consumer acknowledgements.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, dead-letter routing keys, and `x-death`.
- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `TopicExchange`, queues, bindings, and `RabbitAdmin`.
- [Spring AMQP – RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `convertAndSend`/`send`, correlated confirms, and returns.
- [Spring AMQP – Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `@RabbitListener`, containers, ACK, and error handling.
