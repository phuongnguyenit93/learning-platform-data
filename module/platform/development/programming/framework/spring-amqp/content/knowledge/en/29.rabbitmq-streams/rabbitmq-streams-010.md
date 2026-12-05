# SuperStreams, Partitioning, and Choosing Routing Keys in RabbitMQ Streams

**RabbitMQ Streams** store messages as an ordered log and allow consumers to read from arbitrary positions (*offsets*) while data remains within its retention period. This makes them well suited for high-throughput event streams, historical replay, building read models, and analytics. However, a single stream has throughput and parallelism limits. A **SuperStream** extends this model by splitting one logical stream into multiple physical streams called **partitions**.

The single most important design decision when using a SuperStream is **choosing the routing/partition key**. The key determines which events land in the same partition, directly affecting ordering guarantees, load distribution, and consumer scalability.

This lesson belongs to the **RabbitMQ Streams** chapter of **SPRING_AMQP**: it connects SuperStream concepts with Spring AMQP components such as `RabbitTemplate`, exchange/queue/binding configuration, consumers, publisher confirms, retries, and observability. It also draws a clear line between the **stream protocol** and standard queues where `@RabbitListener` processes deliveries using ACK/NACK.

## 1. What Are Streams, Partitions, and SuperStreams?

A **stream** is an append-only message log. Producers append messages to the tail; consumers read by offset and can replay messages while retention keeps them. A consumer reading a message **does not immediately delete it** as in a standard work queue.

A **SuperStream** is a logical name representing multiple physical streams together with a routing mechanism:

```mermaid
flowchart TB
    P["Producer: OrderCreated"]
    R{"SuperStream orders: route by orderId"}
    S0["orders-0 (partition 0)"]
    S1["orders-1 (partition 1)"]
    S2["orders-2 (partition 2)"]
    C0["Consumer reading partition 0 offsets"]
    C1["Consumer reading partition 1 offsets"]
    C2["Consumer reading partition 2 offsets"]
    P --> R
    R --> S0
    R --> S1
    R --> S2
    S0 --> C0
    S1 --> C1
    S2 --> C2
```

For example, a SuperStream named `orders` has three partitions: `orders-0`, `orders-1`, and `orders-2`. These names reflect a common convention, not a guarantee that every provisioning tool names them identically.

**Each partition is its own log with its own offsets.** Offset `42` on `orders-0` and offset `42` on `orders-1` do not represent the same position in a single global log. A SuperStream does not create a shared offset or global ordering across partitions.

### Comparison with Standard Queues

| Criterion | Classic/quorum work queue | Stream and SuperStream |
|---|---|---|
| Reading messages | Consumer receives delivery and ACKs/NACKs; message leaves queue per queue mechanics | Consumer reads log by offset; log stays until retention purges it |
| Re-reading history | Usually requires saving copies or republishing | Can seek to an older offset while data remains retained |
| Parallelism | Multiple competing consumers on one queue | SuperStream splits across partitions for parallel reads/processing |
| Ordering | Depends on queue, consumers, requeues, and handlers | Append order **within each partition**, not across the whole SuperStream |
| Storage limits | Based on queue type and broker policies | Time/size retention on streams |
| Error handling | Familiar ACK, NACK, requeue, DLX/DLQ | Requires managing offsets, error handling, and replay workflows per stream semantics |

Never call a regular exchange with multiple bound queues a “SuperStream” assuming it supports offsets and replay. A SuperStream requires stream topology and clients consuming with stream semantics.

## 2. Why Partition?

A single stream can become a bottleneck as volume grows. Partitioning splits write load, read load, and storage across multiple independent logs. Applications can assign partitions to different consumers and balance storage across nodes depending on the RabbitMQ deployment.

Suppose an order system emits 3 million events per hour. If each partition hits a practical throughput ceiling imposed by workload or broker hardware, adding partitions **can** increase aggregate capacity. Actual throughput still depends on message type, payload size, storage, node count, network, replication, producer tuning, and consumer speed.

Key benefits:

- Increases parallelism across independent business key groups.
- Keeps events for the same stable key in one partition to preserve ordering.
- Allows multiple independent consumer groups to replay the same data for different views.
- Distributes data and load better than a single log when keys are chosen well.

In exchange, partitioning adds complexity: **no global ordering**, per-partition lag monitoring, consumer balancing, and careful planning for topology changes.

## 3. Routing Keys Determine Which Partition Gets a Message

Typically, the producer extracts a **routing key** from the business message, and the SuperStream's routing mechanism selects the partition. With a **hash** strategy, identical keys under the same topology/mapping land in the same partition. Some setups/clients also support **explicit key/binding routing** to target specific partitions directly.

```text
OrderCreated(orderId=ORD-1001) --> key "ORD-1001" --> partition 1
OrderPaid   (orderId=ORD-1001) --> key "ORD-1001" --> partition 1
OrderShipped(orderId=ORD-1001) --> key "ORD-1001" --> partition 1

OrderCreated(orderId=ORD-2007) --> key "ORD-2007" --> partition 0
```

The partition numbers above are **purely illustrative**. Actual routing depends on exchange/producer configuration and topology; never assume RabbitMQ literally computes Java's `String.hashCode() % partitionCount`.

### Hash Routing vs. Key Routing

| Strategy | Idea | Best suited for |
|---|---|---|
| **Hash routing** | Hashes the routing key onto a partition per topology rules | High-cardinality business keys needing automatic load spread |
| **Key/binding routing** | Routes via explicit key/binding mappings to specific partitions | When specific partitions or custom routing rules must be pinned |
| Direct partition selection | Caller picks the target partition with topology awareness when supported | Special orchestration flows; requires strict mapping/migration control |

Not every client version or SuperStream declaration tool exposes the exact same API to pick a strategy. Align the routing strategy across all producers; if one producer hashes by key while another targets partitions directly, **the same `orderId` can end up split across two partitions**.

## 4. Choosing a Routing Key Based on What Needs Ordering

Start by asking: **Which events must land in the same partition to be processed in order?** Usually these belong to the same aggregate, entity, or business key.

### 4.1. Order System Examples

| Key | What happens? | Notes |
|---|---|---|
| `eventId` | Every event gets a distinct key, even three events for the same order | Distribution is usually even, but **per-order ordering is lost** |
| `orderId` | All events for one order route to the same partition | **Good fit** when business order per order must be preserved |
| `customerId` | All orders for one customer land in one partition | Preserves per-customer order, but risks creating a “hot key” |
| `tenantId` | All events for a tenant hit a single partition | Very prone to skew for large tenants |
| `tenantId + ":" + orderId` | Groups one order scoped within a tenant | Fits multi-tenant systems where order IDs are not globally unique |
| Timestamp or random UUID per send | Retries of the same event can switch keys | Avoid whenever ordering or stable routing matters |

If `ORD-1001` can exist in two different tenants, `tenantId + ":" + orderId` prevents two independent aggregates from colliding onto the same key.

### 4.2. Normalizing Keys Before Publishing

A good key must be **stable, deterministic, and built with the exact same rule across every producer**:

```java
public record OrderEvent(
        String eventId,
        String tenantId,
        String orderId,
        String type,
        long sequence) {}

public final class OrderPartitionKeys {
    private OrderPartitionKeys() {}

    public static String forOrder(OrderEvent event) {
        if (event == null
                || event.tenantId() == null || event.tenantId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()) {
            throw new IllegalArgumentException("Missing tenantId or orderId");
        }

        // This convention assumes normalized IDs that do not contain '|'.
        // If inputs might contain '|', use length-prefixed encoding
        // or an unambiguous escaping rule shared across all producers.
        return event.tenantId() + "|" + event.orderId();
    }
}
```

Note: `eventId` uniquely identifies an event for deduplication; `orderId` groups events belonging to one order. The two IDs serve distinct purposes. A retried publish must carry the **same partition key** as the original attempt.

### 4.3. Key Evaluation Criteria

1. **Ordering domain:** which entity needs sequential ordering, e.g., `orderId` or `accountId`?
2. **Cardinality:** are there enough distinct keys to spread load across partitions?
3. **Skew:** do a handful of keys account for most of the throughput?
4. **Stability:** do retries, replays, and multiple producers yield the exact same key?
5. **Security/tenancy:** could the key mix two tenants' scopes or expose sensitive data?
6. **Schema evolution:** after format changes, will old and new producers still route the same aggregate identically?

**A good hash cannot cure a hot key.** If one `customerId` generates 80% of traffic, every event for that customer still routes to one partition to preserve order. Adding partitions will not split a single key as long as all events with that key must stay together.

## 5. How Much Ordering Does a Stable Key Provide?

Inside each partition, the broker stores events in **log-append order**. If all messages for an `orderId` route to the same partition, a consumer reading sequentially sees that log order.

Still, distinguish three orders:

- **Event creation order:** app A creates `OrderPaid` at 10:00:01; app B creates `OrderCancelled` at 10:00:02.
- **Broker arrival order:** two asynchronous publishes can reach the broker in reversed order.
- **Processing order:** a consumer reading sequentially but dispatching into a thread pool can finish items out of order.

Thus, *same partition* gives a consistent append order, **not automatic business order across concurrent producers**. When strict business order is required, include a monotonically increasing per-aggregate `sequence` or serialize emissions at the source.

```text
orderId = ORD-1001, partition = 1

offset 120: OrderCreated, sequence=1
offset 121: OrderPaid,    sequence=2
offset 122: OrderShipped, sequence=3
```

In this ideal trace, the consumer verifies `sequence` advancing 1 → 3. If `sequence=3` arrives before `sequence=2`, the consumer needs buffering, waiting, or error handling—never assume an offset equals an aggregate version.

**There is no global ordering across partitions.** If `ORD-1001` sits on partition 1 and `ORD-2007` sits on partition 0, offsets cannot tell which event occurred first across the SuperStream.

## 6. Creating a SuperStream and Choosing the Partition Count

RabbitMQ Streams require the stream plugin and stream protocol listener when using native clients. Stream traffic typically uses **port 5552** by default, separate from AMQP 0-9-1's **5672**.

In a lab environment, you can provision a SuperStream with RabbitMQ Streams admin tooling. Conceptual layout:

```text
Logical SuperStream name: orders
Partition count         : 4
Child streams           : orders-0, orders-1, orders-2, orders-3
Routing strategy        : hash(order partition key) per configured topology
Retention               : sized to real capacity and time targets
```

On RabbitMQ versions with the SuperStream CLI, a typical command is:

```bash
rabbitmq-streams add_super_stream orders --partitions 4
```

**Verify the exact CLI syntax and RabbitMQ/Stream plugin version before running.** This provisions broker topology—Java code does not auto-create partitions merely by publishing a message. You can also declare SuperStream topology via the RabbitMQ Stream Java Client API if your SDK version supports it.

### Are More Partitions Always Better?

No. Every partition carries metadata, storage, replication, connection/handler, and monitoring overhead. A quick sizing breakdown:

| Input | Hypothetical example | Implication |
|---|---|---|
| Target parallelism | 8 consumer workers | Need enough partitions to distribute work in a coordinated consumer group |
| Peak per-key rate | 500 msg/s | This hot key cannot be split simply by adding partitions |
| Total throughput | 10,000 msg/s | Benchmark per-partition throughput on real hardware |
| Storage/retention | 7 days | Calculate total disk, replication, and headroom |
| Topology evolution | Might grow from 4 to 8 partitions | Needs a migration plan because key mappings can shift |

There is no fixed rule like “partitions = CPU count.” Choose partition counts from measured throughput, key distribution, consumer concurrency, retention, and future scaling plans.

## 7. Example: Publishing by Key from a Spring AMQP Application

Distinguish two integration paths:

1. **RabbitMQ Stream protocol:** uses the RabbitMQ Stream Java Client or Spring AMQP's stream support (`RabbitStreamTemplate`/`StreamListenerContainer` in supporting versions). This API natively targets stream producers/consumers, offsets, and SuperStreams.
2. **AMQP 0-9-1:** `RabbitTemplate` publishes to the exchange created by the SuperStream topology, **provided that exchange supports AMQP publishing and routing/permissions are properly configured**. `RabbitTemplate` remains an AMQP publish API; it does not turn into an offset-tracking stream consumer.

The example below shows **how to pass a stable routing key when publishing via an AMQP exchange**, not a full replacement for native SuperStream configuration:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderSuperStreamAmqpPublisher {
    private static final String SUPER_STREAM_EXCHANGE = "orders";

    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper objectMapper;

    public OrderSuperStreamAmqpPublisher(
            RabbitTemplate rabbitTemplate,
            ObjectMapper objectMapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.objectMapper = objectMapper;
    }

    public void publish(OrderEvent event) throws JsonProcessingException {
        String partitionKey = OrderPartitionKeys.forOrder(event);
        String json = objectMapper.writeValueAsString(event);

        rabbitTemplate.convertAndSend(
                SUPER_STREAM_EXCHANGE,
                partitionKey,
                json,
                message -> {
                    MessageProperties properties =
                            message.getMessageProperties();
                    properties.setContentType(
                            MessageProperties.CONTENT_TYPE_JSON);
                    properties.setMessageId(event.eventId());
                    properties.setHeader("eventType", event.type());
                    return message;
                });
    }
}
```

**Prerequisites for this example:** the `orders` exchange must exist in the right vhost with SuperStream routing topology, and `RabbitTemplate` must target that broker. If the SuperStream was never created or the exchange lacks the right routing strategy, this method will not automatically create partitions.

The routing key goes into `convertAndSend(...)`'s `routingKey` parameter. `messageId` aids event tracing, not automatic deduplication across every AMQP path.

### Publisher Confirms and Retries

If the producer needs broker acknowledgment, enable publisher confirms on the AMQP connection factory and handle `ack/nack`; combine `mandatory`/returns to catch unroutable publishes. These mechanisms differ from **stream protocol publisher confirmations**, though both aim to track send outcomes.

If a connection drops after the broker stores the publish but before the confirm reaches the client, the outcome is uncertain. Retries can introduce duplicate messages; consumers should deduplicate by `eventId`. Never generate a new random partition key on retry.

### Illustrative Native Stream Producer API (Directional)

With the RabbitMQ Stream Java Client, the typical pattern uses an `Environment`, builds a SuperStream producer, and supplies a routing function extracting the key from each message:

```java
// Directional code: adjust exact builders/APIs for the
// rabbitmq-stream-client version in use.
Environment environment = Environment.builder()
        .host("localhost")
        .port(5552)
        .build();

Producer producer = environment.producerBuilder()
        .superStream("orders")
        .routing(message -> {
            Object key = message.getApplicationProperties()
                    .get("partitionKey");
            return key.toString();
        })
        .build();

// Each message must carry application property "partitionKey"
// set via OrderPartitionKeys.forOrder(event). After sending, observe
// stream publish confirmations and close producer/environment on shutdown.
```

This snippet highlights the **routing contract** rather than being a standalone runnable example: you need the Stream Java Client dependency, messages populated with application properties, `producer.send(...)`, and connection/confirmation management. Exact API names vary across versions; never mix builders from different SDKs. Similarly, when using `RabbitStreamTemplate` in Spring AMQP, configure the stream environment, SuperStream, and routing function according to the API in your actual dependency version.

## 8. Consuming Partitions and Managing Offsets

Stream consumers must specify **which offset to read from**. Common choices:

| Starting position | Meaning | When to use |
|---|---|---|
| First/earliest retained | Re-read from earliest data still within retention | Backfills, building read models |
| Last/latest per client semantics | Starts at or near the tail per client option | Only interested in recent/new events |
| Explicit offset | Resume from a known position | Controlled recovery or replay |
| Stored per consumer/group | Resume from previous processed position | Continuous consumers surviving restarts |

**Offsets belong to individual partitions.** When storing state externally, key by at least `(consumerGroup, partition, offset)`, or use the client's equivalent offset-tracking support. Storing one single number for the whole SuperStream is insufficient.

Example state:

```text
consumer = order-projection
orders-0 -> next offset to process: 2150
orders-1 -> next offset to process: 1988
orders-2 -> next offset to process: 2421
orders-3 -> next offset to process: 2054
```

In a stream, saving a checkpoint/offset too early risks **skipping unfinished business work** after a crash. Saving the offset after processing risks **reprocessing** if the effect committed before the checkpoint saved. Thus you need idempotency and commit/checkpoint ordering aligned with your database or downstream systems.

### Distributing Partitions Across Consumers

A consumer group configured with Stream Client coordination (such as single-active-consumer / group assignment where supported) can split partitions across instances to avoid competing processing of the same partition within a group.

```mermaid
flowchart LR
    subgraph Super["SuperStream 4 partitions"]
        P0["orders-0"]
        P1["orders-1"]
        P2["orders-2"]
        P3["orders-3"]
    end
    C1["Worker A"]
    C2["Worker B"]
    P0 --> C1
    P1 --> C1
    P2 --> C2
    P3 --> C2
```

With two workers and four partitions, each worker can be assigned two partitions at a time. With eight workers and only four partitions, **you cannot expect all eight workers to each process a separate partition inside one coordinated group**. Adding consumers only helps up to the parallelism allowed by partition count and consumer assignment rules.

Do not assume giving consumers the same name automatically enables partition splitting as intended: configure group/SAC/offset tracking using your client's API and test worker joins, leaves, and disconnects.

### Difference from Standard `@RabbitListener` ACK/NACK

A `@RabbitListener` on a classic/quorum queue works with deliveries and acknowledgments. RabbitMQ Streams retain logs by policy and read by offset; error handling does not behave like `basicNack(requeue=true)` on a work queue.

Spring AMQP's stream integration uses `StreamListenerContainer`; to use `@RabbitListener` with a stream container factory on supporting versions, wire the stream-specific factory explicitly. **Never configure a classic queue listener assuming it automatically understands SuperStreams, partition assignment, and offset tracking.**

## 9. Choosing Partition Keys in Multi-Tenant Systems

Suppose a platform serves 100 tenants, each with many orders:

```text
Tenant A: 10,000 orders/hour
Tenant B:    100 orders/hour
Tenant C:     10 orders/hour
...
```

If the key is `tenantId`, all of Tenant A's orders funnel into **one** partition. If Tenant A drives most of the load, that partition becomes a bottleneck while other partitions sit nearly idle.

If ordering is only required **within a single order**, `tenantId|orderId` produces far more distinct keys and distributes load much more evenly. Still, if one extreme order emits hundreds of thousands of events, that single order remains a hot key.

| Business requirement | Key to consider | Risk |
|---|---|---|
| Process events for one order in append order | `tenantId|orderId` | A hot order still concentrates on one partition |
| Keep all changes for one account ordered | `tenantId|accountId` | Large accounts create skew |
| Serialize every event of a tenant through one processor | `tenantId` | Caps per-tenant parallelism |
| No per-entity ordering needed; prioritize even load | Hash on a high-cardinality ID | No ordering guarantee per aggregate |

Never “fix” skew by appending a random suffix to the key when business logic still needs order; that breaks the “same aggregate, same partition” invariant. If ordering requirements can be narrowed, adjust the **ordering scope** before changing keys.

## 10. Changing Partition Counts: Why You Need a Plan

Suppose `tenant-A|ORD-1001` currently hashes to `orders-1` in a 4-partition SuperStream. Switching topology to 8 partitions can alter the hash mapping so new events for the same key route to a different partition.

When that happens:

- Past history for an aggregate stays in the old partition while new events land in the new partition.
- Two consumers may simultaneously process slices of the same aggregate.
- Old partition offsets cannot be used on new partitions.
- There is no automatic broker guarantee migrating old events into the new partitions in business order.

Whether partitions can be added or altered depends on your RabbitMQ version and SuperStream management setup; never assume “increasing partition count” is completely transparent.

### Practical Migration Strategy

1. **Assess beforehand:** skew, per-partition throughput, retention, and ordering requirements.
2. **Provision a versioned destination:** e.g., SuperStream `orders-v2` with the target partition count.
3. **Define a clean cutover point** and producer switchover rules; avoid old and new producers scattering events for the same aggregate unknowingly.
4. **Use event IDs and sequences** to reconcile, detect duplicates/gaps, and guard business order during transition.
5. **Migrate consumers and checkpoints** cleanly, draining backlog on the old topology before retiring it.
6. **Verify rollback** and retire the old topology only after retention windows and audit obligations pass.

No single partition-migration recipe fits every case; the goal is preserving the event's business contract, especially ordering and replay.

## 11. Retries, Retention, and Replay in SuperStreams

### 11.1. Never Equate Replay with Requeue

With classic queues, apps use ACK/NACK, requeue, or DLX/DLQ on errors. With streams, logs stay within retention and consumers can rewind to earlier offsets to re-read. **This does not automatically create classic-queue dead-lettering.**

When processing a stream event fails, the system can:

- Retry in-application with bounded attempts and backoff.
- Write failed events to a **dedicated error stream/queue** for later remediation.
- Record processed status/results in a database and proceed per business rules.
- Halt partition processing to avoid skipping past an event that must finish in order.
- After fixing the bug, restart the consumer from a controlled offset.

**Design against poison events:** if every restart trips on the exact same malformed event, a partition stalls. Define explicit error classification, quarantine steps, and recovery workflows that still protect ordering rules.

### 11.2. Retention Limits the Replay Window

Streams are not infinite archives when bounded by size/time retention. Once older log segments are trimmed, those offsets are gone. A consumer disconnected longer than retention can miss data unrecoverable from that stream.

If business requires multi-month replay, use longer retention, archive events to durable long-term storage, or build controlled data-reconstruction paths. Track **per-partition lag** against the age of the oldest retained data.

### 11.3. Replay Can Trigger Duplicate External Effects

Re-reading `OrderPaid` can cause a consumer to call a payment API a second time without idempotency. To mitigate this risk:

1. Keep `eventId` immutable across replays.
2. Enforce unique constraints or an inbox keyed by `eventId` (or `tenantId, eventId`) where needed.
3. Pass stable idempotency keys to external APIs and reconcile uncertain results.
4. Never save a checkpoint claiming completion before business side effects succeed.
5. For reporting-only backfills, separate projection consumers from side-effecting consumers.

Publisher confirmations, offset tracking, and idempotency protect **different stages** of end-to-end reliability.

## 12. Observing a SuperStream Per Partition

A SuperStream can appear healthy in aggregate while one partition is hot or its consumer lags far behind.

| Metric | How to interpret | Signals to investigate |
|---|---|---|
| Per-partition publish throughput | Messages/s, bytes/s | One partition far exceeds others due to hot key or skew |
| Per-partition consumer throughput | Successful processing rate | One worker is slow, failing, or downstream is throttled |
| Offset lag | Distance between tail write position and processed checkpoint | Lag growing long-term; risk of crossing retention |
| Retention / oldest available offset | Data still available for replay | Consumer falling behind the retained window |
| Partition/consumer assignment | Which worker owns which partition | Frequent rebalances or unassigned workers |
| Publish confirmation failures | NACKed, timed-out, or unknown publishes | Need controlled retries and deduplication |
| Error/retry counts | Failure and quarantine rates | Poison events, bad schemas, or downstream outages |
| Key distribution | Message/byte share by key group | Hot tenants, hot orders, overly coarse keys |

Never attach raw `orderId`/`eventId` values directly as metric labels because of high cardinality. Use sampled logs, histograms, top-N hot-key summaries, and bounded partition/consumer labels.

### Diagnosing a Hot Partition

Suppose `orders-2` carries 70% of traffic even though the SuperStream has 8 partitions:

1. Inspect both **message counts and bytes**, as a few huge payloads can cause congestion.
2. Identify which keys dominate traffic, e.g., `tenant-A` or one `accountId`.
3. Verify all producers use the same routing function and topology.
4. Inspect consumer assignments, handler latency, and downstream bottlenecks.
5. If the key is too coarse, consider a finer-grained aggregate key **when business rules permit**.
6. Re-measure performance; never change keys directly in production without a migration plan.

## 13. Integration Testing Matrix Against Real RabbitMQ

Unit testing `OrderPartitionKeys.forOrder()` verifies key stability, but cannot prove broker partition assignment, stream offsets, or consumer assignment. Run integration tests against a RabbitMQ version supporting Streams and compatible clients.

| Scenario | What to verify |
|---|---|
| Send multiple events with the same `tenantId|orderId` | All events with the same key land in the same partition under stable topology |
| Send many independent keys | Events spread across multiple partitions; measure load skew |
| Two producers in different languages emit for one order | Identical key/routing rules; no split across partitions |
| Send same key with increasing `sequence` | Log order verified; consumers do not reorder via thread pools |
| More workers than partitions | Not all workers process separate partitions inside one coordinated group |
| Consumer restart | Resumes from expected checkpoint/offset and safely handles redeliveries |
| Consumer lag exceeds retention | Detects lost range and triggers documented recovery procedure |
| One event permanently fails | Quarantined/retried without blinding partition observability |
| Producer disconnects after publish | Unknown confirm handled; retry causes no duplicate side effect |
| Testing partition count or routing changes | Mapping shifts identified and business order protected |
| Replaying history to rebuild read model | Never triggers unintended external side-effect APIs |
| Replayed identical event | Inbox/idempotency suppresses duplicate effects |

Tests should inspect real partitions and offsets via the Stream Client or compatible monitoring tools rather than guessing from exchange names, routing keys, or listener callback counts.

## 14. Choosing an Architecture by Requirement

| Requirement | Recommendation | Trade-off |
|---|---|---|
| High-volume independent events needing throughput & replay | Multi-partition SuperStream hashed by high-cardinality key | Must manage offsets, retention, and consumer assignment |
| Preserve order within one order | `tenantId|orderId` key | One order is bounded to a single partition |
| Strict global order across all events | Single sequential stream or business sequencing | Limits horizontal scaling |
| Worker queue with traditional NACK/requeue/DLQ | Classic/quorum queue and standard `@RabbitListener` | No stream-style log replay |
| Historical analytics over shared data | Stream/SuperStream with independent consumer offsets per use case | Retention and operational costs |
| Keep DB state and events consistent on producer crash | Transactional outbox + publish confirmations | Possible duplicate sends; consumers still need idempotency |

### Self-Check Questions

1. Why does a SuperStream increase parallelism without creating global ordering?
2. How do `eventId` and `orderId` differ when `OrderCreated`, `OrderPaid`, and `OrderShipped` must be processed in order for one order?
3. Why can using `tenantId` as a partition key cause a hot partition?
4. Can offset `100` from two different partitions be compared directly?
5. Why can increasing partition counts move an aggregate to a different partition on topology change?
6. In Spring AMQP, why does publishing via `RabbitTemplate` to a SuperStream exchange not mean a standard queue `@RabbitListener` automatically reads offsets?
7. When replaying an `OrderPaid` event, what prevents charging or notifying a payment system twice?

**Key Takeaway:** A SuperStream is **one logical stream backed by multiple stream partitions**. The routing key chooses which partition receives a message, shaping ordering domains, load balance, and parallelism limits. Pick keys matching the aggregate needing order, keep keys stable across retries and replays, monitor offsets/lag per partition, and plan ahead for topology changes. For end-to-end reliability in Spring AMQP, you still need publisher confirmations, well-timed checkpoints, bounded error handling, and business-layer idempotency.
