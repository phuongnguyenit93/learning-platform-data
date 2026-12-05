# Partitioning by Business Key Across Multiple Queues

## 1. The Problem: Preserving Per-Entity Order While Processing in Parallel

In the **Ordering and Concurrency** chapter of **Spring AMQP**, a common scenario is a system with thousands of independent business entities where **events for the same entity must be processed in order**. For example:

- Account `A` generates `Credit(100) → Debit(30) → Debit(20)`; the outcome of these three mutations must match their origination order.
- Order `O-17` transitions through `CREATED → PAID → SHIPPED`; `SHIPPED` must not be processed before `PAID`.
- Device `D-8` emits `Connected → Disconnected → Connected`; status reporting breaks if updated in arbitrary order.

Routing every event into **one queue with one consumer** keeps sequential execution fairly simple, yet caps throughput. Conversely, scaling competing consumers on the same queue can cause messages for the same entity to run concurrently and **finish out of order**.

The standard solution is **key-based partitioning**: compute a shard from `accountId`, `orderId`, or `deviceId`, then route all messages sharing that key to **the same queue**. Different queues process in parallel; inside each queue, a single active consumer processes sequentially.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **order within one queue**, **order per business key**, and **system-wide total order**.
2. Use `RabbitTemplate`, a direct exchange, queues, and bindings to route a key to the right shard deterministically.
3. Configure `@RabbitListener` and listener containers so each queue has one active consumer at a time, even across multiple application replicas.
4. Identify ordering exceptions caused by multiple producers, prefetch, retries, requeues, DLQs, and resharding.
5. Design `sequence`, idempotency, observability, and a shard-resizing strategy without corrupting business state.

## 2. Core Idea: Many Keys Share a Fixed Set of Queues

Suppose there are **8 queues**, and each account maps to one shard:

```text
shard(accountId) = floorMod(stableHash(accountId), 8)

account-101 -> shard 3 -> account.events.3
account-205 -> shard 6 -> account.events.6
account-308 -> shard 3 -> account.events.3
```

These shard numbers are illustrative; actual placement depends on the hash algorithm. `account-101` and `account-308` may share a queue due to hash collision/modulo, yet both keep **separate event streams**. They do not need a dedicated queue per account.

```mermaid
flowchart LR
    P["Producer / RabbitTemplate"] --> H["Compute shard from accountId"]
    H --> E["Direct exchange"]
    E -->|"account.shard.0"| Q0["account.events.0"]
    E -->|"account.shard.1"| Q1["account.events.1"]
    E -->|"account.shard.2"| Q2["account.events.2"]
    E -->|"account.shard.3 ... 7"| QN["account.events.3 ... 7"]
    Q0 --> C0["One active consumer"]
    Q1 --> C1["One active consumer"]
    Q2 --> C2["One active consumer"]
    QN --> CN["One active consumer / queue"]
    C0 --> DB[("Database")]
    C1 --> DB
    C2 --> DB
    CN --> DB
```

### 2.1. Routing Rules

A simple mapping in Java:

```java
public final class AccountShardRouter {
    public static final int SHARD_COUNT = 8;

    private AccountShardRouter() {}

    public static int shardOf(String accountId) {
        if (accountId == null || accountId.isBlank()) {
            throw new IllegalArgumentException("accountId is required");
        }
        // Do not use Math.abs(hashCode): Integer.MIN_VALUE stays negative.
        return Math.floorMod(accountId.hashCode(), SHARD_COUNT);
    }

    public static String routingKey(String accountId) {
        return "account.shard." + shardOf(accountId);
    }

    public static String queueName(int shard) {
        if (shard < 0 || shard >= SHARD_COUNT) {
            throw new IllegalArgumentException("Invalid shard: " + shard);
        }
        return "account.events." + shard;
    }
}
```

`String.hashCode()` is deterministic for the same Java string and Unicode content, sufficient for a Java-only producer example. Across **multiple languages** or hash libraries, publish a standard hash algorithm (matching encoding, seed, integer width, modulo), validate against a shared test vector suite, and standardize key normalization. If one producer computes a different shard, the same `accountId` can land in two queues and lose sequential guarantees.

**Never derive queue count from per-instance defaults** and hope they match. Shard count and routing algorithm must be a system-wide versioned contract. Changing `SHARD_COUNT` from 8 to 12 moves many keys to different queues; that is a migration operation, not merely editing a constant.

### 2.2. How Far Is Order Protected?

| Level | Reasonable Expectation | Limitation |
|---|---|---|
| Within one queue | Broker orders enqueued messages using standard queue FIFO mechanics | Redelivery, requeue, priority, TTL, multiple consumers, and broker features can affect observed order |
| Within one shard | With one active synchronous consumer, deliveries can be processed sequentially | One failing message can block the whole shard or go to DLQ, creating a gap |
| Within one `accountId` | All messages for the same account route to the same shard | Holds only when **publishers emitted in business order** and routing did not change |
| Between two accounts on two shards | Processed independently in parallel | No global total order |
| Across multiple producers for the same account | Broker records **broker arrival** order | Cannot infer business origination order across competing producers |

For example, producer 1 creates `sequence=10` but hits network delay; producer 2 creates `sequence=11` and publishes first. Using the same routing key **does not reorder** 10 ahead of 11; RabbitMQ enqueues them in broker arrival order. Thus, partitioning must be paired with **ordered emission** and/or **database sequence checks**.

## 3. RabbitMQ Topology: Direct Exchange + One Queue per Shard

RabbitMQ has no built-in concept of `accountId`; we build a **direct exchange** and explicit **bindings**:

```text
exchange: account.events.direct

routing key          queue
----------------------------------------
account.shard.0  ->   account.events.0
account.shard.1  ->   account.events.1
...
account.shard.7  ->   account.events.7
```

The producer computes `routingKey(accountId)` and calls `RabbitTemplate.send(...)`. Do not create one exchange per account or millions of per-`accountId` queues, since each queue consumes broker metadata, memory, and operational overhead.

### 3.1. Declaring Exchange, Queues, Bindings, and Per-Shard DLQs

Spring Boot example with `spring-boot-starter-amqp`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
```

The sample topology below creates **8 work queues** and **8 DLQs**, each with its own dead-letter routing key so one shard's errors do not mix with another's.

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
public class AccountShardTopology {
    public static final String EXCHANGE = "account.events.direct";
    public static final String DLX = "account.events.dead";

    @Bean
    Declarables accountShardDeclarables() {
        DirectExchange normal = new DirectExchange(EXCHANGE, true, false);
        DirectExchange dead = new DirectExchange(DLX, true, false);

        List<Declarable> declarations = new ArrayList<>();
        declarations.add(normal);
        declarations.add(dead);

        for (int shard = 0;
                shard < AccountShardRouter.SHARD_COUNT; shard++) {

            String key = "account.shard." + shard;
            String queueName = AccountShardRouter.queueName(shard);
            String deadKey = "account.dead." + shard;

            Queue queue = QueueBuilder.durable(queueName)
                    .withArgument("x-single-active-consumer", true)
                    .deadLetterExchange(DLX)
                    .deadLetterRoutingKey(deadKey)
                    .build();

            Queue dlq = QueueBuilder.durable(queueName + ".dlq").build();

            declarations.add(queue);
            declarations.add(BindingBuilder.bind(queue)
                    .to(normal).with(key));
            declarations.add(dlq);
            declarations.add(BindingBuilder.bind(dlq)
                    .to(dead).with(deadKey));
        }
        return new Declarables(declarations);
    }

    @Bean("accountShardQueueNames")
    String[] accountShardQueueNames() {
        String[] result = new String[AccountShardRouter.SHARD_COUNT];
        for (int shard = 0; shard < result.length; shard++) {
            result[shard] = AccountShardRouter.queueName(shard);
        }
        return result;
    }
}
```

RabbitMQ's `x-single-active-consumer=true` (SAC) attribute tells the broker to elect only **one active consumer** per queue; other consumers remain on standby to take over if the active consumer disconnects. SAC fits deployments where multiple replicas subscribe to each shard. It does not restrict the entire system to one consumer: **each shard gets its own active consumer**.

SAC must be supported by the broker and queue type; check your RabbitMQ version and queue type (classic or appropriate quorum). This queue argument is a declaration attribute: if the queue already exists with different arguments, redeclaring it may be rejected by the broker. Introducing it to a live system requires a topology migration plan.

**The DLQ in this example does not enforce order on its own.** If message `sequence=10` fails and gets dead-lettered, the consumer can still receive `sequence=11` on the main queue. The business safeguard is refusing to commit 11 before 10, then recovering and replaying per policy. When *strict progression* is required, pause/halt the shard on gap detection instead of letting subsequent messages cascade-fail.

### 3.2. Durability Notes

`QueueBuilder.durable(...)` preserves queues across broker restarts; it does not by itself guarantee every message survives all failure modes. Producers should use persistent messages and publisher confirms; to detect wrong routing keys, enable `mandatory` and handle publisher returns. Without a matching binding, messages sent to a direct exchange may be dropped unrouted.

In production, configuring dead-lettering via a **RabbitMQ policy** is often more flexible than hardcoding queue arguments; this example uses arguments to show explicit routing paths. When using quorum queues, also evaluate quorum replication, dead-letter strategies, and resource costs against reliability targets.

## 4. Producer: Send Same Key to Same Queue, Preserve ID and Sequence

A business message should carry at least:

| Field | Purpose |
|---|---|
| `eventId` | Unique identifier for **one event**; used for idempotency across redeliveries and publish retries |
| `accountId` | Partitioning key; all events for the same account must reach the same shard |
| `sequence` | Monotonically increasing order within **each account**, typically issued by the authoritative data source |
| `delta` | Balance change amount in this example |
| `schemaVersion` (production) | Lets consumers parse multiple payload versions |

For readability, this example uses payload `eventId|accountId|sequence|delta`. Real applications should use JSON/Avro/Protobuf with schemas, validation, and a consistent `MessageConverter`. The delimiter in this example must not appear in `eventId` or `accountId`.

```java
public record AccountEvent(
        String eventId, String accountId, long sequence, long delta) {

    public AccountEvent {
        if (eventId == null || eventId.isBlank() ||
                accountId == null || accountId.isBlank() ||
                eventId.contains("|") || accountId.contains("|") ||
                sequence <= 0) {
            throw new IllegalArgumentException("Invalid account event");
        }
    }

    public String encode() {
        return eventId + "|" + accountId + "|" + sequence + "|" + delta;
    }

    public static AccountEvent decode(String input) {
        String[] fields = input.split("\\|", -1);
        if (fields.length != 4) {
            throw new IllegalArgumentException("Malformed account event");
        }
        return new AccountEvent(
                fields[0], fields[1],
                Long.parseLong(fields[2]), Long.parseLong(fields[3]));
    }
}
```

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class AccountEventPublisher {
    private final RabbitTemplate template;

    public AccountEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(AccountEvent event) {
        Message message = MessageBuilder
                .withBody(event.encode().getBytes(StandardCharsets.UTF_8))
                .setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN)
                .setMessageId(event.eventId())
                .setHeader("accountId", event.accountId())
                .setHeader("sequence", event.sequence())
                .build();

        template.send(
                AccountShardTopology.EXCHANGE,
                AccountShardRouter.routingKey(event.accountId()),
                message);
    }
}
```

For `new AccountEvent("evt-101", "acc-42", 7, 100)`: the message uses the routing key computed by `AccountShardRouter.routingKey("acc-42")`. The next event for the same account, say `("evt-102", "acc-42", 8, -30)`, must use **the same algorithm, same shard count, and same normalized `accountId`**.

**Never generate a new `eventId` when retrying a publish for the same event.** Keep `eventId`, `accountId`, and `sequence` identical across retries so downstream consumers recognize duplicates. `RabbitTemplate.send(...)` returning without exception does not prove the broker persisted the message: configure publisher confirms/correlated confirms and returns when queue delivery assurance is needed.

### 4.1. Where Should Sequences Originate?

Do not assign `sequence` using `System.currentTimeMillis()` or per-instance local counters, because two producers can collide or issue numbers out of order.

A common pattern with relational databases:

1. Source-of-truth transaction locks aggregate `accountId`.
2. Increments the account's version from `n` to `n+1` and writes the business mutation.
3. Inserts an **outbox** row with `eventId`, `accountId`, `sequence=n+1`, and payload inside **the same DB transaction**.
4. Outbox relay publishes events in strict `sequence` order per account using the same partitioning function.
5. Marks the outbox row published only after appropriate confirmation; if the relay crashes between publish and marking, the event may republish, so consumers must be idempotent.

An outbox with `ORDER BY sequence` alone is not enough if **multiple relays race for events of the same account**: they need per-key partitioning/leases/locks and per-key ordered publishing. The broker will not fix misordered emissions from competing relays.

## 5. Consumer: One Active Worker per Queue

If you use a single `SimpleRabbitListenerContainerFactory` with one listener subscribing to **all queues** and `concurrentConsumers=1`, one consumer may listen to multiple queues simultaneously and share a single execution thread across shards. To give **each queue its own consumer**, choose `DirectRabbitListenerContainerFactory` with `consumersPerQueue=1`.

```java
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AccountEventConsumerConfig {

    @Bean("orderedShardFactory")
    DirectRabbitListenerContainerFactory orderedShardFactory(
            ConnectionFactory connectionFactory) {

        DirectRabbitListenerContainerFactory factory =
                new DirectRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConsumersPerQueue(1);
        factory.setPrefetchCount(1);
        // Failing messages must not spin in an infinite hot requeue loop.
        // Rejected messages route to DLQ if topology defines a matching DLX.
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

`prefetchCount=1` caps the number of unacked physical messages delivered to a consumer. When the listener processes synchronously without offloading to a thread pool and returning early, this makes sequential progress per queue easier to reason about. The trade-off is lower per-shard throughput while the broker waits for ACKs before sending more messages.

With multiple replicas, every replica can register consumers on the queues, yet RabbitMQ **Single Active Consumer** ensures only one consumer actively receives from each queue at a time. When the active consumer disconnects, the broker promotes a standby consumer and **redelivers unacked messages**; therefore duplicates must be handled. SAC does not guarantee side effects committed exactly once.

### 5.1. Listener Executing Business Logic

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AccountEventListener {
    private final AccountLedgerService ledger;

    public AccountEventListener(AccountLedgerService ledger) {
        this.ledger = ledger;
    }

    @RabbitListener(
            queues = "#{@accountShardQueueNames}",
            containerFactory = "orderedShardFactory")
    public void handle(String raw) {
        AccountEvent event = AccountEvent.decode(raw);
        ledger.applyOnceInOrder(event);
        // Returns normally only after the DB transaction has committed.
        // Container then treats delivery as succeeded and ACKs.
    }
}
```

The `accountShardQueueNames` bean from Section 3 returns the array of queue names; the SpEL expression in `@RabbitListener` subscribes the same handler across all shards. `AccountLedgerService` is a separate Spring bean so `@Transactional` runs through the Spring proxy instead of self-invocation.

**Regarding ordering:** this container setup only enforces sequential execution **at handler invocation time on the happy path for one queue**. If the callback opens a `CompletableFuture` or hands `AccountEvent` to an executor and returns before completion, the broker may ACK the event early and a later message can execute before an earlier one. Complete processing and commit before returning from the listener, or build an internal ordered queue with accurate completion-based acknowledgement.

### 5.2. Database Sequence Validation and Idempotency

Relying solely on routing and SAC is insufficient. Model each account's state alongside `last_sequence` and an applied-events table:

```sql
-- Illustrative PostgreSQL: each account is pre-created before receiving events.
CREATE TABLE account_ledger (
    account_id      VARCHAR(100) PRIMARY KEY,
    balance         BIGINT NOT NULL DEFAULT 0,
    last_sequence   BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE applied_account_events (
    event_id    VARCHAR(100) PRIMARY KEY,
    account_id  VARCHAR(100) NOT NULL,
    sequence    BIGINT NOT NULL,
    delta       BIGINT NOT NULL,
    UNIQUE (account_id, sequence)
);
```

Within a single database transaction, the worker must:

1. Lock the `account_ledger` row for `accountId` (e.g., `SELECT ... FOR UPDATE`). Accounts must be initialized atomically or pre-exist before processing; avoid two consumers racing to create the same account.
2. Check `eventId` in `applied_account_events`. If already seen with **matching `accountId`, `sequence`, and payload**, succeed without **crediting/debiting again**. If `eventId` matches with a different payload, raise a conflict error.
3. If unseen, verify `event.sequence == last_sequence + 1`. If less than or equal to `last_sequence` without being recorded, never ignore silently; this signals corrupt data or missing history requiring investigation.
4. If greater than `last_sequence + 1`, a **sequence gap** is detected. Do not update the balance; pause/halt the shard or route to a reconciliation workflow to find the missing event.
5. If equal to the next expected sequence, update balance and `last_sequence`, insert `eventId` under the unique constraint, and **commit everything in one transaction**.
6. If commit fails, let the exception propagate so the message is handled per error policy; never ACK while data state is uncertain.

Example implementation using `JdbcTemplate`, assuming the account row is already provisioned:

```java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AccountLedgerService {
    private final JdbcTemplate jdbc;

    public AccountLedgerService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnceInOrder(AccountEvent event) {
        Long lastSequence = jdbc.queryForObject(
                "SELECT last_sequence FROM account_ledger " +
                "WHERE account_id = ? FOR UPDATE",
                Long.class, event.accountId());

        List<AccountEvent> applied = jdbc.query(
                "SELECT event_id, account_id, sequence, delta " +
                "FROM applied_account_events WHERE event_id = ?",
                (rs, row) -> new AccountEvent(
                        rs.getString("event_id"),
                        rs.getString("account_id"),
                        rs.getLong("sequence"),
                        rs.getLong("delta")),
                event.eventId());

        if (!applied.isEmpty()) {
            if (!applied.get(0).equals(event)) {
                throw new IllegalStateException("EVENT_ID_CONFLICT");
            }
            return; // Already committed previously; simply ACK the redelivery.
        }

        if (event.sequence() != lastSequence + 1) {
            throw new IllegalStateException(
                    "SEQUENCE_GAP_OR_REGRESSION: account="
                    + event.accountId() + ", expected="
                    + (lastSequence + 1) + ", received="
                    + event.sequence());
        }

        int updated = jdbc.update(
                "UPDATE account_ledger SET " +
                "balance = balance + ?, last_sequence = ? " +
                "WHERE account_id = ? AND last_sequence = ?",
                event.delta(), event.sequence(),
                event.accountId(), lastSequence);

        if (updated != 1) {
            throw new IllegalStateException("CONCURRENT_UPDATE");
        }

        jdbc.update(
                "INSERT INTO applied_account_events " +
                "(event_id, account_id, sequence, delta) VALUES (?,?,?,?)",
                event.eventId(), event.accountId(),
                event.sequence(), event.delta());
    }
}
```

Here `@Transactional` protects data only within **this database**. After the database commits yet before the broker receives the ACK, the connection can drop and the broker will redeliver: thanks to `applied_account_events`, the retry recognizes the event was already applied. Never assume Spring AMQP provides an atomic transaction spanning DB and RabbitMQ; enabling `channelTransacted` or transaction synchronization still does not turn two resources into XA.

This example uses money to illustrate ordering, whereas real payment systems also require balance rules, transaction IDs, fraud checks, currency precision, and reconciliation. Do not treat a sample balance-addition query as complete financial protection.

## 6. What Breaks Order Even With Proper Partitioning?

### 6.1. Multiple Active Consumers or Async Work Inside One Shard

If `account.events.3` has two active consumers, `seq=8` on the second consumer can finish faster than `seq=7` on the first consumer. Broker arrival order is then no longer **business commit order**.

Recommendations for strict ordering:

- Enable **Single Active Consumer** on every queue or guarantee exactly one consumer per queue via external coordination.
- With `DirectRabbitListenerContainerFactory`, set `consumersPerQueue=1`; across multiple replicas, you still need a broker-side mechanism electing one active consumer.
- Use synchronous listeners, control `prefetch`, and avoid fanning out fragments of one key across threads without a serialized executor.
- Use database `sequence`/version as the final guardrail.

`prefetch=1` cannot create business order if producers published out of order; SAC does not change that fact either.

### 6.2. Retries, Requeues, and Dead-Lettering

This is the easiest trap to overlook:

```text
account-42: seq=7 [succeeded]
account-42: seq=8 [transient error]
account-42: seq=9 [waiting]
```

If `seq=8` moves to the DLQ and processing continues with `seq=9`, the consumer would cross an ordering hole. With `AccountLedgerService` above, `seq=9` **will not commit** because `last_sequence` is still 7; that protects data integrity, yet leaves the shard/entity stuck.

| Policy When seq=8 Fails | Benefit | Risks and Limits |
|---|---|---|
| Immediate requeue | Can recover quickly for truly fleeting glitches | Hot loop, CPU burn, congestion, unpredictable delivery order |
| In-listener retry with short backoff and cap | Keeps seq=8 in place during retries | Ties up the **entire shard's** consumer while waiting |
| Route seq=8 to DLQ, keep reading main queue | Isolates poison message, avoids hot loop | Seq=9 can arrive early; needs sequence guards or shard pause to avoid bad updates |
| Pause/stop shard consumer on actionable error | Refuses to advance past seq=8 until fixed | One failing key blocks **other keys** sharing the shard |
| Per-account retry queues/buffers at application layer | Limits head-of-line blocking across independent accounts | Must manage state/ordering, buffering, deadlines, and acknowledgements manually; much higher complexity |

The sample topology sets up a DLQ and `defaultRequeueRejected=false` to avoid hot loops. **That is a simple way to demonstrate error isolation**, not a complete policy for strict ordering. For domains requiring an unbroken sequence, upon detecting a `sequence gap`, **pause the shard or trigger sequential resolution** instead of blindly rejecting all subsequent events. After fixing the root cause, replay `seq=8` before `seq=9` and verify database versions.

Never blindly replay a DLQ while ignoring `eventId`, `sequence`, or altering `accountId`. A replay can arrive after the broker already redelivered the original: consumers must remain idempotent.

### 6.3. Producer Crash and Republishing

When a producer does not receive a publisher confirm, it may not know whether the message reached the broker. Safe resending requires **keeping the same `eventId`** and using the same shard mapping. If a publish retry generates a new event or changes shard count between attempts, one operation can appear in multiple queues.

In transactional data sources, a **transactional outbox** reduces the chance of committing the DB without publishing the event. Even so, the relay can still send duplicates; preventing duplicate side effects remains the consumer's responsibility.

### 6.4. TTL, Priority, and Other Routing Mechanisms

Message priority can let a later event overtake an earlier queued event. TTL, queue overflow, dead-lettering/requeue, and retry queues can also drop or delay mid-stream events. For streams requiring strict ordering, avoid arbitrary priorities within the same stream, and define explicitly how expired or dead-lettered events are handled.

If you need "latest-state-wins" rather than "apply every event in order," you can use optimistic versioning or projections accepting only newer `version` values. However, that **is not equivalent** to sequentially processing balance-mutating transactions; choose based on domain invariants.

## 7. Scale: Increasing Shard Count, Load Balancing, and Avoiding Hotspots

Suppose a service receives **12,000 events/second**, with **12 shards**, each handling up to 1,200 events/second under ideal conditions. With uniform distribution, average load is 1,000 events/second/shard, leaving little burst headroom. If one "hot" account generates 2,000 events/second, that single shard saturates even while other shards sit idle.

These numbers are purely back-of-the-envelope math; benchmark against actual SQL statement counts, payload sizes, broker specs, ack latency, prefetch, and hardware.

### 7.1. Choosing the Partition Key

A good key reflects **the boundary requiring order**:

| Case | Good Key | Bad Key |
|---|---|---|
| Order lifecycle state | `orderId` | `eventId`: every event differs and scatters across shards |
| Account balance movements | `accountId` | `transactionId` if multiple transactions on the same account must be sequential |
| Device timeline | `deviceId` | `eventType`: Connected and Disconnected may route to two queues |
| Product price updates | `productId` | `timestamp`: does not keep the same product on the same shard |

Size shard count by throughput and operational budget, not by number of business keys. Too few shards cause bottlenecks; too many queues multiply connections/consumers/metadata and monitoring overhead. Hashing distributes load only when keys have sufficient cardinality; it does not solve a single **hot key**.

### 7.2. One Hot Key Cannot Be Accelerated Indefinitely by Adding Consumers

If a single `accountId` must process sequentially, two events for that account cannot run in parallel while preserving the same invariants. Alternatives include optimizing transactions, batching compatible operations per business rules, or refactoring the data model to allow independent update branches. Simply raising `consumersPerQueue` to 5 destroys the required sequential execution.

### 7.3. When Shard Count Changes

`hash(key) % N` moves most keys to different queues whenever `N` changes. The biggest risk is **old messages for an account sitting in the old shard while new messages route to the new shard**.

A simple migration workflow using a maintenance window:

1. Lock in the new routing version, pre-create new exchanges/bindings/queues, and prepare a rollback plan.
2. Stop or pause publishing during the transition window; critical producers buffer events in their outbox so no data is lost.
3. Wait for consumers to process and ack all messages in the old topology, checking retries/DLQs and unresolved sequence gaps. Do not check only `ready=0`; inspect `unacked` and business state as well.
4. Upgrade **all producers and consumers** to the new mapping version and shard count; never let two versions route the same account to two queues.
5. Resume publishing from the outbox after cutover; verify database `sequence` integrity before deleting the old topology.

Zero-downtime systems can use **per-key barriers**, stamp routing versions onto events, synchronize offsets and progress by `sequence`, and migrate a key only after its old-version backlog drains. That design is significantly more complex and requires stateful migration—it cannot be replaced by swapping a modulo divisor in live config.

**Consistent hashing** and virtual shards reduce how many keys move when scaling, yet **do not automatically solve** draining and ordering between old and new queues. RabbitMQ offers a consistent-hash exchange plugin in some deployments, though you must verify plugin availability and routing determinism before adopting it; a direct exchange with explicit bindings is transparent for learning and practice.

## 8. Observability and Correctness Testing

### 8.1. Key Metrics

| Source | Metric or Log | Signal |
|---|---|---|
| Publisher | Events sent per shard, publisher confirms/returns, routing version | Producer partitioning drift or unroutable messages |
| RabbitMQ per queue | `messages_ready`, `messages_unacknowledged`, deliver/ack rate, consumer count, redeliveries | Overloaded shard, consumer disconnects, or heavy retries |
| DLQ per shard | Depth, oldest message age, rejection reason | An error stalling a shard |
| Consumer | Latency p50/p95/p99, DB execution time, errors by type, retry attempts | Bottlenecks inside sequential processing |
| Business | `last_sequence`/account, duplicate `eventId`, `SEQUENCE_GAP`, lag from creation to commit | Broken business order even while queues look healthy |
| Key distribution | Top accounts by event rate, message share per shard | Hot keys or skewed hashing |

Logs and traces should carry `accountId` (handled per privacy rules), `eventId`, `sequence`, `shard`, and `routingVersion`, without logging full sensitive payloads. If dashboards only aggregate across all queues, one severely backed-up shard can be masked by healthy throughput on other shards.

### 8.2. Test Scenarios

1. **Single account:** emit `seq=1,2,3`, verify all events share the same routing key and DB reaches `last_sequence=3`.
2. **Two accounts:** interleave events for accounts A and B across two shards. Verify parallel execution while **each account's** order remains intact.
3. **Duplicate message:** resend `eventId` for `seq=2` after DB commit. Verify delta is not applied twice and the listener ACKs cleanly.
4. **Sequence gap:** send `seq=5` when `last_sequence=3`. System must report a gap, **refuse to commit**, and trigger recovery.
5. **Out-of-order producer:** intentionally publish `seq=8` before `seq=7` for the same account. Verify the sequence guard rejects 8 until 7 is applied.
6. **Active consumer failover:** run two replicas subscribing to SAC shards, stop the active replica mid-processing. Verify broker redelivery and that idempotency prevents duplicate side effects.
7. **Poison message:** route a permanently failing event to the DLQ, verify `last_sequence` does not advance erroneously, and verify replay preserves `eventId`/`sequence`.
8. **Mismatched mapping config:** run one producer with `SHARD_COUNT=8` and another with 12. Observe the same account landing in different queues, then recover after aligning routing.
9. **Hot key:** burst events to one account and measure queue lag; explain why adding consumers fails when the key requires sequential handling.

## 9. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Hashing by `eventId` instead of aggregate ID | Events for the same entity scatter across queues | Pick the key matching the domain invariant |
| Raising concurrency when ordering is required | Multiple messages for the same entity run concurrently | One active consumer/queue plus sequence checks |
| Assuming a direct exchange understands `accountId` | Misrouting when routing keys are wrong | Hash at producer, bind explicitly per shard |
| Two producers using different shard counts/hashes | Same key splits across multiple queues | Unified, versioned mapping contract |
| Relying on FIFO to infer origination timestamps | Concurrent producers can publish inverted | Assign sequences at source and emit in order |
| Unbounded retry/requeue | Hot loops, backlog, duplicates | Bounded retries, idempotency, pause/recovery |
| Sending failed message to DLQ and committing later ones | Broken business order | Sequence guards and gap resolution |
| Changing `N` before old queues drain | Same key active across two shards simultaneously | Migration barriers, draining, `unacked` checks |
| Monitoring only aggregate traffic | Hides a hot or stalled shard | Per-shard and per-key metrics |

## 10. Review Questions

1. Why does hashing by `accountId` preserve shard affinity, whereas hashing by `eventId` fails per-account sequentiality?
2. With 8 queues and one active consumer per queue, how many accounts can share one queue? What happens if one account stays hot continuously?
3. If `seq=12` is published before `seq=11`, will RabbitMQ automatically reorder them into business order? Explain how a sequence guard resolves this.
4. What is the difference between `prefetch=1` and Single Active Consumer? Why might both be needed?
5. If `seq=5` is dead-lettered while `seq=6` reaches the main queue, what must be done to avoid corrupt state?
6. Why can a DB commit succeeding before broker ACK still cause duplicates, and how does `applied_account_events` help?
7. How can changing shard count from 8 to 16 while old messages are pending break ordering? Outline a safe migration plan.
8. When one key generates 70% of traffic, will increasing shard count reduce load on the shard holding that key? Propose two domain-level solutions.

## 11. References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/confirm boundaries and redelivery risks.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): unacked delivery limits and consumer impact.
- [RabbitMQ — Single Active Consumer](https://www.rabbitmq.com/docs/consumers#single-active-consumer): electing one active consumer per queue.
- [RabbitMQ — Message Ordering](https://www.rabbitmq.com/docs/queues#message-ordering): ordering guarantees and requeue cases.
- [Spring AMQP Reference — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): controlling concurrency for listener containers.
- [Spring AMQP Reference — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages.html): `@RabbitListener` and listener containers.
- [Spring AMQP Reference — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `RabbitTemplate`, publishing, and message properties.

**Key takeaway:** Partitioning by **business key** routes the same account/order/device consistently to **the same shard**, while allowing multiple shards to run in parallel. To turn that routing into **business correctness**, you also need sequence-ordered emission, one active consumer per queue, synchronous handling, idempotency, and explicit gap/retry/DLQ handling. Adding queues or changing hash algorithms is safe only when routing contracts and migrations are strictly managed.
