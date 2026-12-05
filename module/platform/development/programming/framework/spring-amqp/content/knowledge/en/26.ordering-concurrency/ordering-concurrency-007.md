# Consistent Routing by Aggregate or Customer in Spring AMQP

## 1. Why Does Routing Directly Affect Processing Order?

In a system using **RabbitMQ and Spring AMQP**, messages about the same business entity often must be applied in order. For example, an order has the event sequence:

```text
Order O-1001
  version 1: CREATED
  version 2: PAID
  version 3: SHIPPED
```

If `SHIPPED` is processed before `PAID`, the final state may be wrong, outbound notifications may be invalid, or business validation may reject an otherwise valid event. Adding consumers to increase throughput makes interleaved execution even more likely.

One design approach is to **pick a stable partition key**, use it to route all related events to **the same queue in a fixed set of queues**, and give each queue a sequential processing pipeline. For example:

- `aggregateKey = "order:O-1001"`: preserves order among events of **the same order**.
- `customerKey = "customer:C-77"`: preserves order among events related to **the same customer**, even across different orders, provided all relevant events travel through that path.

This topic belongs to **Ordering and Concurrency** in the **SPRING_AMQP** module. We will combine `RabbitTemplate`, `@RabbitListener`, direct exchanges, queues, bindings, consumer acknowledgements, retries, dead-lettering, transactions, and observability to control ordering in an asynchronous processing system.

**Important note:** consistent routing provides **affinity** (messages with the same key go to the same path). It does not prove every message was **published in order**, does not prevent duplicates/redeliveries, and cannot create global order across all queues. For end-to-end safety, you also need **aggregate version/sequence, idempotency, and recovery rules for missing versions**.

## 2. "Order" Has at Least Four Layers

Distinguish each layer before claiming "RabbitMQ guarantees FIFO."

| Layer | Question | What Must Be Guaranteed |
|---|---|---|
| Business order | Did `PAID` actually occur after `CREATED`? | Event source assigns incrementing versions consistently with its transaction |
| Publish order | Did the broker receive `v1` before `v2`? | Producer/relay emits in sequence; avoid concurrent producers inverting turns |
| Delivery order | Did the consumer receive `v1` before `v2`? | Same queue, one active consumer per shard, accounting for requeue and failover |
| Application order | Did the database write `v1` before `v2`? | Sequential execution or version locking/comparison inside a transaction |

A RabbitMQ queue has an initial storage/delivery order per queue mechanics, yet actual observed order can be affected by **multiple publishers, multiple consumers, priority, redelivery/requeue, nack, async execution, and ACK timing**. A queue with multiple consumers does not guarantee *business completion* preserves delivery order: consumer B can process `v2` before consumer A commits `v1`.

Even a single consumer can break order if the listener does:

```java
@RabbitListener(queues = "orders.events")
public void onEvent(String json) {
    executor.execute(() -> applyToDatabase(json));
    // Returns immediately: worker for v2 may finish before worker for v1.
}
```

Under standard `AcknowledgeMode.AUTO`, a listener returning normally may trigger an ACK before the background job finishes. Adding a thread pool to "process faster" does not preserve application order.

### Three Frequently Conflated Goals

- **Queue FIFO:** the order in which the broker records and dispatches messages, scoped to a single queue and its conditions.
- **Per-key ordering:** for each key `K`, the application must apply `K:v1` before `K:v2`; different keys may run in parallel.
- **Global ordering:** all events across all keys are processed in one single total order, which is rarely needed and severely limits throughput.

In most domains, **per-key ordering** balances correctness and scalability far better than global ordering.

## 3. Choosing the Key: Aggregate or Customer?

The key **defines the serialization boundary**, so derive it from the business invariant rather than picking an arbitrary JSON field.

| Choice | Serialization Scope | Best Fit | Trade-off |
|---|---|---|---|
| `orderId` / `order:{id}` | All changes to the same order | Order lifecycle: create, pay, ship, cancel | Two orders for the same customer can run concurrently |
| `accountId` / `account:{id}` | All transactions affecting one account | Balances, limits, transactions with account-level rules | Large accounts become hot keys |
| `customerId` / `customer:{id}` | Operations needing customer-wide consistency | Loyalty points, customer-level limits, overlapping promos | All orders of one customer are serialized even when independent |
| `tenantId` | All data per tenant | Updates that must serialize at tenant level | Large tenants easily overload one shard |
| Random key / message ID | Each message takes its own path | Load distribution with no ordering needed | **Does not** preserve per-aggregate order |

### 3.1. Aggregate Key Is Usually the Right Default

In Domain-Driven Design, an *aggregate* is the unit holding invariants and consistency boundaries. If `Order` state depends only on events of that `Order` itself, choose `orderId` as the partition key:

```text
order:O-1001  -> shard 2: CREATED, PAID, SHIPPED
order:O-1002  -> shard 0: CREATED, CANCELLED
order:O-1003  -> shard 1: CREATED, PAID
```

Different orders can run in parallel. Each order still needs monotonically increasing versions and an idempotent consumer to tolerate redelivery.

### 3.2. Customer Key When the Invariant Truly Spans Aggregates

For instance, a customer has a limit on total vouchers redeemed. If orders `O-1001` and `O-1002` both deduct from `C-77`'s quota, routing by separate `orderId` values lets them run concurrently. When **every quota-changing command for a customer must serialize**, routing by `customerId` for that pipeline can make sense.

However, customer routing **only serializes messages that actually flow through that same pipeline**. If another path modifies the quota directly via HTTP/DB or uses another queue, there is no global serialization. Database safeguards like unique constraints, optimistic locking, or row locks must still protect the final invariant.

One customer can contain many aggregates. **A `customerId` routing key does not mean all orders share one `orderVersion` sequence.** If each order has its own version, the consumer must track `lastVersion` **per `orderId`**, even when routing by `customerId`. Only use one customer-level version counter if the source system genuinely defines and emits versions at the customer level.

### 3.3. Key Selection Rules

1. Write down the invariant to protect: "all mutations to the same order must apply in version order" or "all quota decisions for the same customer must be serialized."
2. Choose **the narrowest key** covering that invariant. Overly broad keys reduce concurrency and create hotspots.
3. Normalize keys consistently: e.g., `order:O-1001`, `customer:C-77`; avoid ambiguity across entities with overlapping raw IDs.
4. The key must **exist at publish time** and remain stable across retries, replicas, and deployments. Never pick a mutable value like email if the domain identifies customers by an immutable ID.
5. Every publisher on the same stream must use **the same routing function, shard count, and config version**. If Java and Python producers compute different hashes for the same key, they may route to different queues.

## 4. Model: Direct Exchange and Fixed Shard Queues

You can use one direct exchange and a set of `N` queues. The producer computes:

```text
partitionKey = "order:" + aggregateId
shardIndex   = floorMod(hash(partitionKey), N)
routingKey   = "shard." + shardIndex
```

Then publish via `RabbitTemplate` to exchange `orders.partitioned` with the resulting routing key. The exchange has one binding per shard:

```mermaid
flowchart LR
    A["Producer A<br/>order:O-1001"] --> H["hash(key) mod N"]
    B["Producer B<br/>order:O-1002"] --> H
    C["Producer C<br/>order:O-1001"] --> H
    H --> EX["Direct exchange<br/>orders.partitioned"]
    EX -->|"shard.0"| Q0["orders.shard.0"]
    EX -->|"shard.1"| Q1["orders.shard.1"]
    EX -->|"shard.2"| Q2["orders.shard.2"]
    EX -->|"shard.3"| Q3["orders.shard.3"]
    Q0 --> W0["1 active consumer"]
    Q1 --> W1["1 active consumer"]
    Q2 --> W2["1 active consumer"]
    Q3 --> W3["1 active consumer"]
```

In this example there are four shards. Two messages for `order:O-1001` always map to **the same shard** as long as key, algorithm, and `N` remain unchanged. Different keys can collide onto the same shard; that is normal. **You do not create one queue per aggregate.** Millions of aggregates can map onto a few dozen queues.

To truly process each queue sequentially, each shard needs one active consumer executing synchronously up to the completion boundary. You can set queue argument `x-single-active-consumer=true` so RabbitMQ selects **one active consumer per queue**, even when multiple app replicas subscribe. Other queues still get their own active consumers and run concurrently.

If a shard has multiple active consumers, or a listener hands work off to multiple threads without ordering, routing alone is not enough.

## 5. Configuring RabbitMQ Topology with Spring AMQP

The following examples use Java 17+, Spring Boot 3.x with `spring-boot-starter-amqp`, and a running RabbitMQ broker. The system sends JSON payloads as strings to stay focused on partitioning and version tracking. The code snippets are parts of one single application example; classes and beans belong in packages scanned by Spring.

### 5.1. Creating Four Queues and Bindings

```java
import java.util.ArrayList;
import java.util.List;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarable;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderPartitionTopology {
    public static final String EXCHANGE = "orders.partitioned";
    public static final String DEAD_EXCHANGE = "orders.partitioned.dlx";
    public static final String DEAD_ROUTING_KEY = "orders.failed";
    public static final int SHARDS = 4;

    public static String queueName(int shard) {
        return "orders.shard." + shard;
    }

    public static String routingKey(int shard) {
        return "shard." + shard;
    }

    @Bean
    Declarables orderPartitionDeclarables() {
        List<Declarable> declarations = new ArrayList<>();

        DirectExchange exchange = new DirectExchange(EXCHANGE, true, false);
        DirectExchange deadExchange =
                new DirectExchange(DEAD_EXCHANGE, true, false);
        Queue deadQueue =
                QueueBuilder.durable("orders.partitioned.dead").build();

        declarations.add(exchange);
        declarations.add(deadExchange);
        declarations.add(deadQueue);
        declarations.add(
                BindingBuilder.bind(deadQueue)
                        .to(deadExchange)
                        .with(DEAD_ROUTING_KEY)
        );

        for (int i = 0; i < SHARDS; i++) {
            Queue queue = QueueBuilder.durable(queueName(i))
                    .withArgument("x-single-active-consumer", true)
                    .deadLetterExchange(DEAD_EXCHANGE)
                    .deadLetterRoutingKey(DEAD_ROUTING_KEY)
                    .build();

            declarations.add(queue);
            declarations.add(
                    BindingBuilder.bind(queue)
                            .to(exchange)
                            .with(routingKey(i))
            );
        }

        return new Declarables(declarations);
    }
}
```

Key points:

- `DirectExchange` delivers routing key `shard.0` to the exact `shard.0` binding; RabbitMQ itself **does not compute any hash** in this setup.
- `QueueBuilder.durable(...)` creates durable queues; persistent messages and proper broker configuration are also needed to achieve durability goals.
- `x-single-active-consumer` elects one active consumer **per queue**; other replicas can register for failover. This mechanism does not control producer publish order.
- The DLX and dead queue capture messages rejected without requeue when wired properly. **It does not automatically solve a missing version (gap)**, because later versions may remain in the shard.
- `x-single-active-consumer` is a queue-declaration argument; if a queue with the same name already exists with incompatible settings, RabbitMQ may reject redeclaration. Use a topology migration strategy instead of changing arguments ad-hoc on a live queue.

You do not need a dedicated queue per customer. Dynamically creating millions of per-customer queues incurs high operational overhead without providing better ordering guarantees.

### 5.2. Using a Deterministic Shard Function

In a **Java-only producer** example, `String.hashCode()` suffices to demonstrate a repeatable mapping for identical strings. It is **not a mandatory choice for polyglot production systems**:

```java
public final class PartitionRouter {
    private PartitionRouter() {}

    public static int shardFor(String partitionKey) {
        if (partitionKey == null || partitionKey.isBlank()) {
            throw new IllegalArgumentException("partitionKey must not be blank");
        }

        return Math.floorMod(
                partitionKey.hashCode(),
                OrderPartitionTopology.SHARDS
        );
    }
}
```

`Math.floorMod` always returns an index from `0` to `N-1` even when the hash is negative; using raw `hash % N` can produce negative indices. This rule remains stable only when:

- Keys are normalized according to **the same rule**.
- The hash algorithm and seed stay unchanged across deployments.
- The shard count `N` stays fixed.
- All publishers follow the exact same routing contract.

Java's `String.hashCode()` is not automatically reproduced by default hashes in Python, JavaScript, or other languages. With polyglot producers, standardize a byte-level hash algorithm, UTF-8 encoding, seed, and fixed test vectors, or route through a shared producer service/SDK.

## 6. Producer: Same Key Must Share the Same Routing Key

### 6.1. Defining Events with ID and Version

```java
public record OrderStatusEvent(
        String eventId,
        String aggregateId,
        String customerId,
        long aggregateVersion,
        String status
) {
    public String aggregateKey() {
        return "order:" + aggregateId;
    }

    public String customerKey() {
        return "customer:" + customerId;
    }
}
```

`eventId` identifies a specific event and prevents duplicates; `aggregateVersion` is the update sequence **within that order**. For example, `O-1001` has versions 1, 2, 3; `O-1002` also has its own sequence 1, 2, 3. Even if you choose the customer key for routing, you must still validate versions against **`aggregateId`** because the sequence is defined at the order level.

### 6.2. Publishing to Shards

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class PartitionedOrderPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper objectMapper;

    public PartitionedOrderPublisher(
            RabbitTemplate rabbitTemplate,
            ObjectMapper objectMapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.objectMapper = objectMapper;
    }

    public void publishByAggregate(OrderStatusEvent event)
            throws JsonProcessingException {
        publish(event, event.aggregateKey());
    }

    public void publishByCustomer(OrderStatusEvent event)
            throws JsonProcessingException {
        publish(event, event.customerKey());
    }

    private void publish(OrderStatusEvent event, String partitionKey)
            throws JsonProcessingException {
        int shard = PartitionRouter.shardFor(partitionKey);
        String json = objectMapper.writeValueAsString(event);

        rabbitTemplate.convertAndSend(
                OrderPartitionTopology.EXCHANGE,
                OrderPartitionTopology.routingKey(shard),
                json,
                message -> {
                    message.getMessageProperties()
                            .setMessageId(event.eventId());
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    message.getMessageProperties()
                            .setHeader("partition-key", partitionKey);
                    message.getMessageProperties()
                            .setHeader("aggregate-version",
                                    event.aggregateVersion());
                    return message;
                }
        );
    }
}
```

Within a **message family**, choose **either** `publishByAggregate` or `publishByCustomer` and apply it consistently from producer to consumer. Never publish the same event stream sometimes by `orderId` and sometimes by `customerId`: they can land in different queues and lose order.

This sample demonstrates **routing** and does not yet implement publisher confirms. `convertAndSend` returning does not guarantee the broker accepted the message. For reliability requirements, enable `publisher-confirm-type=correlated`, `publisher-returns=true`, and `mandatory=true`; handle publisher ACK/NACK/return/timeouts, and keep `eventId` constant across retries. Combine with a **transactional outbox** if events originate alongside database changes.

### 6.3. Risk With Multiple Producers for the Same Aggregate

Suppose two instances concurrently handle data for `O-1001`:

```text
Producer A: creates v1, but publishes slowly
Producer B: creates v2, publishes fast

RabbitMQ receives v2 then v1 even though both hash to the same shard.
```

**A shard cannot reverse the order in which messages arrived at the broker.** Order must be established at the source: update the aggregate with monotonically increasing versions inside a transaction, persist to an outbox with the version, and relay in **per-aggregate version order**. Never let two relays publish versions of the same key concurrently without serialization. Using `ORDER BY created_at` on an outbox table alone is not enough when multiple workers run or transactions commit out of order.

If `v1`'s confirm times out and the producer retries after `v2` already published, `v1` can appear late or duplicated. Hence consumers must still validate versions even with an ordered relay.

## 7. Consumer: One Processing Stream per Queue

### 7.1. Configuring One Synchronous Consumer per Shard

With `SimpleRabbitListenerContainerFactory`, keep concurrency at 1 inside **each listener container**, and `prefetch=1` to limit unacknowledged deliveries at a time. We create a separate container per shard via four listener annotations.

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderedListenerConfig {

    @Bean("orderedShardFactory")
    SimpleRabbitListenerContainerFactory orderedShardFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        return factory;
    }
}
```

If a single `@RabbitListener` subscribes to **multiple queues within one container**, understand how the container allocates consumers and concurrency; this example uses **one listener container per queue** so the shard-to-worker mapping is explicit and verifiable.

### 7.2. Listener Calling the Service Synchronously in Order

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderedOrderListener {
    private final ObjectMapper mapper;
    private final OrderProjectionService service;

    public OrderedOrderListener(
            ObjectMapper mapper,
            OrderProjectionService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.shard.0",
            containerFactory = "orderedShardFactory")
    public void shard0(String json) throws JsonProcessingException {
        handle(json);
    }

    @RabbitListener(
            queues = "orders.shard.1",
            containerFactory = "orderedShardFactory")
    public void shard1(String json) throws JsonProcessingException {
        handle(json);
    }

    @RabbitListener(
            queues = "orders.shard.2",
            containerFactory = "orderedShardFactory")
    public void shard2(String json) throws JsonProcessingException {
        handle(json);
    }

    @RabbitListener(
            queues = "orders.shard.3",
            containerFactory = "orderedShardFactory")
    public void shard3(String json) throws JsonProcessingException {
        handle(json);
    }

    private void handle(String json) throws JsonProcessingException {
        OrderStatusEvent event =
                mapper.readValue(json, OrderStatusEvent.class);

        // Execute and commit before the callback returns normally.
        service.applyInVersionOrder(event);
    }
}
```

Each container serves one shard, and the application can run multiple replicas. Because queues have `x-single-active-consumer=true`, the broker picks one active consumer per queue while others stay on standby. One replica might own shard 0 while another owns shard 1. This is **automatic per-queue assignment**, with no guarantee that replicas receive equal shard counts.

When the synchronous callback returns after commit, `AcknowledgeMode.AUTO` lets the container ACK the delivery as successful. If the callback throws, the container applies its configured requeue/reject error policy.

**Never** replace `handle` with `CompletableFuture.runAsync(...)` and return `void`. That merely queues the task, returns early, allows premature ACKs, and lets workers complete out of order. If async execution is mandatory, use a **per-key serialized** scheduler and proper completion adapter, or persist the task and hand it off to another ordered pipeline.

### 7.3. Is Single-Active-Consumer Enough?

`x-single-active-consumer` solves **one active consumer at a time per queue**, but does not solve:

- Producers publishing out of order or routing the same key to two queues due to mismatched config.
- Side effects committed before a lost ACK causing redelivery.
- Retries/requeues and failover causing messages to reappear.
- Listeners spawning parallel background jobs that finish out of order.
- Missing/corrupt events sitting in a DLQ while later versions continue arriving.
- Other paths modifying the same data outside the keyed pipeline.

Therefore, **routing preserves affinity**, while **versioning + transactions + idempotency** protect business state.

## 8. Version Control and Idempotency in the Database

Suppose events for an order are numbered starting at 1, incrementing by 1. The consumer may apply version `v` only when the last committed version is `v-1`.

| Incoming Version | Last Applied | Decision |
|---|---:|---|
| `v=1` | 0 | Apply and update lastVersion=1 |
| `v=2` | 1 | Apply and update lastVersion=2 |
| `v=2` | 2 | Duplicate or redelivered event; skip side effect |
| `v=1` | 2 | Stale event; record metric, do not overwrite newer state |
| `v=4` | 2 | **Gap**: v3 missing; do not apply v4 immediately |

### 8.1. Example Schema (PostgreSQL)

```sql
CREATE TABLE order_projection (
    aggregate_id VARCHAR(120) PRIMARY KEY,
    status VARCHAR(30) NOT NULL DEFAULT 'UNKNOWN',
    last_version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE applied_order_events (
    event_id VARCHAR(120) PRIMARY KEY,
    aggregate_id VARCHAR(120) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (aggregate_id, aggregate_version)
);
```

`order_projection.last_version` is the **committed checkpoint**, and `applied_order_events` records applied event IDs. The unique constraint on `(aggregate_id, aggregate_version)` catches two distinct events attempting to claim the same position in the sequence.

### 8.2. Sequential Processing Service With Row Locking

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
    public void applyInVersionOrder(OrderStatusEvent event) {
        if (event.aggregateId() == null
                || event.aggregateId().isBlank()
                || event.eventId() == null
                || event.eventId().isBlank()
                || event.aggregateVersion() <= 0) {
            throw new IllegalArgumentException("Invalid event");
        }

        jdbc.update("""
            INSERT INTO order_projection (aggregate_id, status, last_version)
            VALUES (?, 'UNKNOWN', 0)
            ON CONFLICT (aggregate_id) DO NOTHING
            """, event.aggregateId());

        Long lastVersion = jdbc.queryForObject("""
            SELECT last_version
            FROM order_projection
            WHERE aggregate_id = ?
            FOR UPDATE
            """, Long.class, event.aggregateId());

        if (lastVersion == null) {
            throw new IllegalStateException("Missing checkpoint");
        }

        if (event.aggregateVersion() <= lastVersion) {
            // Already applied this or a newer version.
            // Production should emit metrics and reconcile IDs if suspicious.
            return;
        }

        long expected = lastVersion + 1;
        if (event.aggregateVersion() != expected) {
            throw new VersionGapException(expected,
                    event.aggregateVersion());
        }

        jdbc.update("""
            INSERT INTO applied_order_events
                (event_id, aggregate_id, aggregate_version)
            VALUES (?, ?, ?)
            """, event.eventId(), event.aggregateId(),
                    event.aggregateVersion());

        jdbc.update("""
            UPDATE order_projection
               SET status = ?, last_version = ?
             WHERE aggregate_id = ?
            """, event.status(), event.aggregateVersion(),
                    event.aggregateId());
    }
}

class VersionGapException extends RuntimeException {
    VersionGapException(long expected, long actual) {
        super("Missing version " + expected
                + " before receiving version " + actual);
    }
}
```

**Why is `FOR UPDATE` needed?** Two updates to the same aggregate can arrive from different consumers during failover, retries, or an external API call. Locking the row inside the transaction serializes checkpoint reads and writes, preventing version-check races. In PostgreSQL, `INSERT ... ON CONFLICT DO NOTHING` guarantees the row exists before locking; use equivalent syntax on other databases.

For versions less than or equal to the checkpoint, the example returns with no side effects to ACK duplicates/stale deliveries. In production, emit metrics, compare `eventId`/payload hashes if the same version arrives with a different payload, and alert on **contract violations** instead of silently treating every late arrival as valid.

This illustrative code **does not enforce** business state transitions—for example, forbidding `CANCELLED` to `SHIPPED`. Those invariants must also be checked within the same transaction. `applied_order_events` does not replace business validation.

### 8.3. Transaction and ACK Boundary

The proper flow in this example:

```text
RabbitMQ deliver
  -> @RabbitListener
  -> @Transactional service
  -> SELECT ... FOR UPDATE
  -> check version, apply, commit DB
  -> listener returns
  -> Spring listener container ACKs
```

If the consumer crashes **after DB commit but before ACK**, RabbitMQ can redeliver the same event. The checkpoint and event ID let the consumer recognize duplicates. If ACK occurs **before commit**, a crash can lose the event. RabbitMQ ACK and DB commit are **not atomic**: versioning and idempotency make this design safe under at-least-once delivery.

## 9. Missing Versions: You Cannot Simply Hot-Retry Forever

A difficult scenario:

```text
Applied:  order O-1001 v1
Received: order O-1001 v3
Missing:  order O-1001 v2
```

Perhaps `v2` was not published yet, is retrying, was dead-lettered, went to the wrong shard, or was lost by a producer bug. Applying `v3` immediately violates order. Continuously sending `NACK requeue=true` spins `v3` back immediately and wastes resources while `v2` still has not arrived.

Common strategies:

| Strategy | When to Use | What to Watch Out For |
|---|---|---|
| Bounded retry with backoff | `v2` is only briefly delayed | Avoid hot requeues; define what happens after retries exhaust |
| Durably persist `v3` to **parking/inbox** and ACK delivery after commit | Want the shard to keep serving other keys | ACK only after durable persistence; scheduler replays only when key's checkpoint reaches `v2` |
| Pause processing for the gapped key | Strict order protection required | Do not block a multi-key queue indefinitely; provide dashboards and reconciliation |
| Route failing event to DLQ and alert | Bad data or exceeded recovery threshold | DLQ does not fix the missing predecessor automatically; later versions must stay blocked |
| Reconcile from authoritative source | Can query event history or snapshots | Requires clear snapshot and version application rules |

**Never ACK `v3` as applied merely after logging "missing v2."** If parking is chosen, store `eventId`, `aggregateId`, `version`, payload, reason, retry timestamp, and status in durable storage with a worker that re-evaluates in order. ACKs can occur **after durable handoff of responsibility**, per consumer contract.

If `v2` was diverted to a DLQ, `v3` and `v4` may still sit in the shard. Operating a DLQ therefore requires understanding **version dependency chains** so later events are never replayed before earlier ones.

### 9.1. Poison Messages and Dead-Lettering

Suppose event `v2` has malformed JSON that fails deserialization. Having a DLX on the queue does not mean the broker automatically understands business errors. The consumer must throw so the container error handler and recoverer decide to reject/requeue, or explicitly NACK in `MANUAL` mode.

- `basicNack(tag, false, false)` / `AmqpRejectAndDontRequeueException` dead-letters the message **if** a DLX is configured with a valid route.
- `basicNack(tag, false, true)` requests a requeue **without adding delay or limits**. Unbounded use causes infinite loops.
- Spring's retry interceptor re-invokes the listener; idempotency is mandatory if partial side effects ran earlier.
- When retries exhaust, a recoverer returning normally may ACK the message without storing it for recovery. Pick a recovery strategy matching zero-loss requirements.

For strict ordering, sending a predecessor to the DLQ should **simultaneously mark the aggregate blocked** in operations or the state store so later versions cannot apply. Gap tracking is part of the business contract, not merely queue config.

## 10. Outbox and Publisher Confirms: Ordering Must Start at the Source

Consistent routing on the consumer cannot fix a producer emitting events out of order. For aggregate `O-1001`, a reliable design typically includes:

1. When updating the Order in the DB, increment `aggregateVersion` using optimistic or row locking.
2. Within **the same transaction**, write an outbox record containing `eventId`, `aggregateId`, `aggregateVersion`, and the standard partition key.
3. The relay publishes events in **per-aggregate version order**, ensuring no two parallel publishes overtake each other for the same key.
4. Use publisher confirms and returns to verify broker acceptance and routing; on timeout/NACK, mark uncertain status and retry safely.
5. Consumers use checkpoints + idempotency to survive duplicates, redeliveries, and out-of-order arrivals.

```mermaid
sequenceDiagram
    participant DB as Order DB + Outbox
    participant P as Ordered Relay
    participant B as RabbitMQ
    participant C as Shard Consumer
    participant S as Projection DB
    DB->>P: events v1, v2 per aggregate
    P->>B: publish v1 (eventId E1, shard 2)
    B-->>P: publisher confirm ACK
    P->>B: publish v2 (eventId E2, shard 2)
    B-->>P: publisher confirm ACK
    B->>C: deliver v1
    C->>S: apply v1 + commit
    C-->>B: consumer ACK v1
    B->>C: deliver v2
    C->>S: apply v2 + commit
    C-->>B: consumer ACK v2
```

This diagram shows the **happy path**. The relay must handle crashes between confirm ACK and outbox update; when that happens, an event may be republished. Keep **the same `eventId`** and ensure idempotent consumers.

**Warning on parallel relays:** two workers polling an outbox with `ORDER BY created_at` and `SKIP LOCKED` can claim `v1` and `v2` in separate transactions and publish them out of order. Enforce **per-aggregate** ownership/locking, one sequential relay per partition, or an equivalent coordinator. Consumer-side version gap rejection is the final safety net, not a license for upstream to emit out of order.

RabbitMQ `Publisher confirm ACK` proves the broker accepted the publish under confirm semantics, not that the projection applied it. Monitor consumer outcomes separately when business SLAs govern end-to-end processing.

## 11. Scaling: Adding Consumers Does Not Speed Up One Shard

Routing across `N` shards sets a concurrency ceiling at the messaging layer: with one active consumer per shard, at most `N` shards process concurrently under this design.

| Scale | Sample Setup | Impact |
|---|---|---|
| 1 shard, 1 active consumer | All keys share one queue | Simple, but low throughput; one failure can block many keys |
| 4 shards, 4 active consumers | Keys hash across 4 queues | Up to 4 independent pipelines, preserving per-key order under conditions |
| 16 shards, 4 replicas | Queues distribute across replicas | Each replica may own multiple shards; perfect balance is not guaranteed |
| 16 shards, 32 replicas | Only 1 active consumer per queue via SAC | Some replicas sit purely on standby; extra replicas do not increase active shards |
| 1 very hot customer | All events for that customer hit one shard | Adding shards cannot split that single hot key if strict per-key order is needed |

### 11.1. Hot Keys and Hash Skew

Some customers emit tens of thousands of events per minute while others emit nearly none. Hashing distributes **key count**, not **processing cost**. One hot key still stays on one shard and can build backlog even while other shards sit idle.

Valid mitigations:

- Reduce per-event processing time: batch DB work within safe boundaries, improve indexes, cache reads, eliminate redundant I/O.
- Trim work inside the transaction; offload non-ordered side effects to another pipeline **after** sequential state commits.
- Narrow key scope where invariants allow: switch from `customerId` to `orderId` for events that depend only on individual orders.
- Redesign invariants using optimistic concurrency/compare-and-swap or a dedicated keyed state processor.
- Set dedicated SLAs and alerts for hot keys; do not blindly add threads on the same key as a default "fix."

### 11.2. Changing Shard Count Is Not Just Editing a Constant and Deploying

With `hash(key) mod N`, changing `N=4` to `N=8` remaps most keys to different queues. While old and new producers coexist:

```text
Old producer: order:O-1001 -> shard 2
New producer: order:O-1001 -> shard 6
```

Two messages for the same aggregate can run concurrently on two different consumers. Even if all producers switch simultaneously, old messages still `Unacked` or queued in the old shard can execute **after** newer messages in the new shard.

Migration approaches:

1. **Freeze/throttle publishing** for migrating keys, drain old queues and in-flight work, then switch routing; coordinate configuration rollout carefully.
2. Use a **routing epoch/version** with a controlled key-to-shard table; during transition, only one path may apply versions for a given key.
3. Choose consistent hashing to minimize keys moving when adding/removing queues, while still handling **in-flight/drain** and version checks.
4. Use consumer checkpoints/versions to detect split-brain paths applying out of order and block invalid writes.

**Consistent hashing does not automatically guarantee ordering during rebalancing.** It only reduces how many keys relocate.

### 11.3. RabbitMQ Consistent-Hash Exchange

RabbitMQ has a **consistent hash exchange** plugin (`x-consistent-hash`). When enabled on the broker, the exchange hashes the routing key (or configured header) to choose a target queue along a hash ring using binding weights. Producers still provide a **stable partition key**.

Compared to direct exchange + `mod N` in this lesson, the plugin offloads mapping to the broker and aids distribution on topology changes. However:

- The plugin is **not enabled by default on every broker**; it must be installed and version-managed.
- Adding/removing queues or changing bindings still shifts some keys; drain/epoch procedures are still required for strict ordering.
- Never assume the plugin fixes out-of-order producers, redeliveries, or consumer parallelism.
- Measure actual load skew, especially with hot keys.

If your infrastructure restricts plugins or favors explicit topology control, a direct exchange with fixed shards is a clean place to start.

## 12. When Must You Use Database Locks Instead of Trusting the Queue?

Key-based routing typically governs only one messaging stream. The same aggregate can also be mutated via HTTP APIs, scheduled jobs, other streams, or another service's consumer. Distinguish clearly:

- **Queue serialization:** reduces contention and keeps a single processing chain within the RabbitMQ path.
- **Business data integrity:** DB unique constraints, optimistic locking, and transactions keep state valid across all write paths.

For example, two requests update a customer's limit via two sources: a RabbitMQ message and an HTTP endpoint. Even though the message is routed by `customerId`, the HTTP request can execute concurrently. If the limit must never be exceeded, DB transactions/locks are the final safeguard.

Long workflows calling external APIs cannot hold DB locks for seconds at a time. Use sagas/workflows and versioned intermediate states instead of trying to turn a single queue consumer into a system-wide distributed transaction.

## 13. Common Anti-Patterns

| Anti-Pattern | Why It Is Dangerous | Fix |
|---|---|---|
| Hashing `messageId` instead of aggregate/customer ID | Two events of the same aggregate hit different shards | Hash the domain invariant key |
| Producer A hashes `orderId`, Producer B hashes `customerId` | Same state stream no longer shares a route | Standardize contract and test routing |
| `concurrency=8` on one queue while expecting strict queue order | Multiple active consumers finish out of order | One active consumer/queue, split across shard queues |
| `void` listener spawning background job and returning | Early ACK, workers finish out of order | Process synchronously or use an async pipeline guaranteeing completion/serialization |
| Trusting FIFO queue and dropping version checks | Misses gaps, retries, duplicates, or inverted publishes | Version + idempotency + checkpoint |
| Changing `SHARDS` while old messages remain | Same key active in two queues simultaneously | Drain, routing epochs, controlled migration |
| Immediate NACK requeue for every error | Poison messages cause hot loops | Bounded retries, backoff, parking/DLQ |
| Dead-lettering v2 then applying v3 | Corrupts state order | Block aggregate until predecessor recovers |
| Using only an in-process mutex on one instance | Fails to lock other replicas | Shard/SAC plus DB constraints/transactions |
| Creating one queue per customer | Huge queue count hurts broker operations | Fixed `N` shard queues, hashing many keys per shard |

## 14. Observing and Testing the Routing Design

### 14.1. Recommended Metrics and Logs

When a consumer receives an event, structured logs or traces can include:

- `eventId`, `aggregateId`, `customerId` (if non-sensitive), `partitionKey`, `shardIndex`, and `routingEpoch` (if applicable).
- `aggregateVersion`, `lastAppliedVersion`, receive timestamp, processing start timestamp, and commit timestamp.
- Queue, exchange, routing key, consumer instance, ACK/NACK outcome, `redelivered`, and error code.
- Counts of gaps, duplicates, stale events, blocked aggregates, parked events, and DLQ depth.
- RabbitMQ `messages_ready`, `messages_unacknowledged`, consumer count, active shard count, publish/deliver/ACK rates, and per-shard backlog.
- **Per-shard load distribution**, such as p95 latency, events/s, and queue wait time.

Never use `deliveryTag` as an event ID: it is meaningful only within a channel. Never log payloads containing tokens, payment details, or sensitive customer data.

### 14.2. Mandatory Test Scenarios

| Scenario | Setup | Expected Correct Result |
|---|---|---|
| Two different aggregates | Interleave `O-1` v1/v2 and `O-2` v1/v2 | Each aggregate applies incrementing versions; both run concurrently |
| Same aggregate, multiple producers | Intentionally publish `O-1:v2` before `v1` | Consumer detects gap and refuses to apply v2 early |
| Duplicate delivery | Send same `eventId/version` twice | Only one side effect commits |
| Crash after DB commit before ACK | Kill consumer between the two | Event may redeliver, state is not applied twice |
| Replica failover | Stop one shard's active consumer | Standby takes over; version/idempotency holds |
| Poison message | `O-1:v2` malformed, `v3` valid | v2 goes to monitored error path; v3 does not bypass v2 |
| Hot key | One customer drives most traffic | Hot shard identified without sacrificing ordering for speed |
| Changing shard count | Test 4 → 8 transition with in-flight work | Detects split-route risk; drains/uses epoch before switching |

### 14.3. Suggested Hands-On Exercises

**Exercise 1 — Stable routing.** Create the four queues and exchange from Section 5. Send 100 events across 10 distinct `aggregateId` values. Print `partitionKey` and `shardIndex`; verify all events for the same `aggregateId` share the same shard.

**Exercise 2 — Aggregate vs. customer.** Send two orders `O-1001` and `O-1002` belonging to `C-77`. When routed by `orderId`, they can run concurrently on different shards. When routed by `customerId`, they land on the same shard. State which concrete invariant demands the second approach.

**Exercise 3 — One active consumer.** Run two replicas with the same four listeners and queue argument `x-single-active-consumer`. Observe only one active consumer per queue, then stop the active replica to observe failover.

**Exercise 4 — Out-of-order send.** Send `O-1001:v2` before `v1` and observe `VersionGapException`. Design a durable parking store and replay v2 only once the checkpoint reaches v1; avoid infinite hot requeues.

**Exercise 5 — Idempotency.** Send `O-1001:v1` twice with the same `eventId`. Verify `order_projection.last_version=1` and a single row in `applied_order_events`.

**Exercise 6 — Crash window.** Stop the consumer after DB commit but before the broker receives the ACK. Restart and verify the event redelivers without the DB applying it again.

**Exercise 7 — Rebalance.** Build a test table of partition keys and compute `shardFor` for `N=4` and `N=8` (in simulation, without touching production queues). List keys that moved routes and outline an in-flight drain procedure before changing topology.

**Exercise 8 — Measuring a hot shard.** Generate skewed traffic: one customer emits 80% of events. Measure per-shard backlog, apply latency, and pending count. Propose separating non-ordered work into another stream while keeping business invariants intact.

## 15. Self-Check Questions

1. In an Order management system, when should you pick `orderId` vs. `customerId` as the partition key?
2. With four shards, why don't one million orders require one million queues?
3. Does a key always landing in the same queue guarantee the producer published `v1` before `v2`?
4. Why can a queue with eight consumers finish processing in an order different from broker dispatch order?
5. Can `x-single-active-consumer` replace `aggregateVersion` checks and idempotency?
6. If a consumer receives `v4` while the checkpoint is `v2`, how do you handle it without losing `v4` or applying out of order?
7. What risk arises if you change shard count from 4 to 8 while old queues still hold messages?
8. Does a publisher confirm ACK prove the consumer applied the event successfully?
9. If an external HTTP API also mutates customer state, does routing by `customerId` protect the entire invariant?
10. After `v2` enters the DLQ, why can automatically applying `v3` be wrong even when `v3` passes schema validation?

## Key Takeaways

- **Partition keys must reflect the exact serialization boundary**: prefer aggregate ID for aggregate invariants; use customer ID only when a business invariant genuinely spans multiple aggregates of a customer.
- **Same key → same shard** is a routing contract requiring unified hash function, shard count, and configuration. A queue with **one active consumer**, synchronous handling, and post-commit ACKs reduces out-of-order completion.
- **Versions, idempotency, and transactions** remain essential because producers can publish out of order, messages can redeliver, or connections can drop between commit and ACK.
- **Gaps must be handled intentionally**: bounded retries, durable parking, or reconciliation; never apply later versions past a failed predecessor.
- **Topology changes require migration**: consistent hashing lowers key movement yet does not protect ordering of in-flight messages on its own.
- In Spring AMQP, combine `RabbitTemplate`, `@RabbitListener`, exchanges/queues/bindings, publisher confirms, consumer ACKs, retries, dead-lettering, and observability to scale concurrency while preserving business consistency boundaries.

## References

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Consumers and Single Active Consumer](https://www.rabbitmq.com/docs/consumers#single-active-consumer)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consistent Hash Exchange Plugin](https://github.com/rabbitmq/rabbitmq-consistent-hash-exchange)
- [Spring AMQP — RabbitMQ Support Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring AMQP — @RabbitListener and Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
