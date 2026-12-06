# Super Streams, Partitions, and Key-Based Routing

In asynchronous messaging systems with RabbitMQ, a single stream can handle high volumes, yet it remains bounded by the write, read, and storage capacity of the nodes hosting that stream. A **super stream** distributes load by grouping multiple physical streams into a single logical entity, where each physical stream is a **partition**. Producers select a partition based on a message's **routing key**; consumers can read multiple partitions in parallel.

This lesson belongs to the **Streams** chapter of the RabbitMQ module. The exchange, queue, and binding concepts familiar from AMQP 0-9-1 continue to appear in a super stream's *topology*; however, transferring data over the **RabbitMQ Stream protocol** uses the stream client's own mechanisms. The core theme of this lesson is designing partition keys to scale throughput while preserving processing order per business entity.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish a regular stream, super stream, partition, routing key, and binding key.
2. Create a multi-partition super stream using the CLI and the RabbitMQ Stream Java Client.
3. Write a producer that routes by key via hashing or via explicit bindings.
4. Explain the ordering boundary: **within one partition**, with no global order across partitions.
5. Organize consumers and single active consumer to share processing load while tracking offsets independently per partition.
6. Evaluate skew, hot keys, retention, partition scaling, and common routing failures.

## 1. How Do a Regular Stream and a Super Stream Differ?

A RabbitMQ stream is a durable, append-only log that allows reading back by offset. A **super stream** is a collection of multiple such streams presented as a single logical stream by the stream client.

Suppose a system needs to ingest order events from hundreds of customers:

```mermaid
flowchart TB
  P["Producer: order events"] -->|"key = customerId"| S["Super stream: orders.events"]
  S --> R{"Select partition"}
  R --> A["orders.events-0\nPhysical stream"]
  R --> B["orders.events-1\nPhysical stream"]
  R --> C["orders.events-2\nPhysical stream"]
  A --> CA["Consumer processing partition 0"]
  B --> CB["Consumer processing partition 1"]
  C --> CC["Consumer processing partition 2"]
```

In this example:

- `orders.events` is the **super stream name**, used in the producer and consumer APIs.
- `orders.events-0`, `orders.events-1`, `orders.events-2` are **three actual streams storing messages**, each with its own offsets, retention, resources, and replicas.
- A message is routed to a partition using the default hash strategy. Two messages with the same `customerId` land in the same partition as long as the topology and hash function remain unchanged.
- Partitions can be spread across multiple nodes to increase write, read, and storage capacity. Partition count is **not equal to** node count or replica count.

| Criterion | Single Stream | Super Stream |
|---|---|---|
| Structure | One physical stream | Multiple physical streams combined under one logical name |
| Load distribution | Bounded by resources for a single stream | Distributes traffic across partitions |
| Read position | One offset sequence | **Independent offsets per partition** |
| Ordering | Ordered within the stream | Ordered within each partition; no global order |
| Routing | Writes directly to stream name | Client determines partition by key/strategy |
| Replay capability | Within retained data | Replay per partition within its retention |
| Complexity | Lower | Requires key design, load-distribution monitoring, and consumer coordination |

Super streams were introduced in **RabbitMQ 3.11**. They provide a partitioning solution for streams; they do not completely replace single streams.

## 2. Topology: Exchange, Stream Queues, and Bindings

RabbitMQ uses AMQP 0-9-1 resource primitives to represent super stream topology:

1. An **exchange** represents the logical super stream.
2. Each partition is a **stream-type queue**.
3. **Bindings** connect the exchange to the stream partitions and define how routing keys map.

For example, creating a super stream `orders.events` with three partitions creates an exchange `orders.events` and streams `orders.events-0`, `orders.events-1`, `orders.events-2`. The bindings allow clients to discover the structure and routing rules.

> **Common confusion:** When using the RabbitMQ Stream Java Client over port `5552`, the client fetches topology metadata and then sends messages directly to the appropriate stream partition. The exchange and bindings represent the routing structure; they are not necessarily the AMQP 0-9-1 transport path for every message.

To inspect this directly, open RabbitMQ Management: check the exchange corresponding to the super stream, the `stream`-type queues, and the associated bindings in the same vhost. While you can declare this topology manually via AMQP, prefer the Java Stream Client or dedicated CLI commands to avoid missing bindings or misconfiguration.

## 3. Choose the Partition Key Before Writing the Producer

A **partition key** is the business attribute used to decide which partition a message belongs to. Choosing the right key is the most important part of super stream design.

| Partition Key | Result | Assessment |
|---|---|---|
| `customerId` | All events for a customer generally go to the same partition | Suitable when sequential processing per customer is needed |
| `orderId` | Updates for the same order generally go to the same partition | Suitable when the ordering invariant is per order |
| `region` | Events for a region share a partition | Reasonable for geographic partitioning, though few values can cause skew |
| Unique `eventId` | Nearly every event has its own key | Even distribution, but loses ordering per customer/order |
| A constant like `"default"` | Nearly all traffic lands in a single partition | Becomes a bottleneck, defeating load distribution |

Choose the key based on the **entity that needs serialization**, then verify real-world key distribution. With `customerId`, events `Customer-17: Created → Paid → Shipped` can reside in the same partition, while `Customer-25` events are processed independently in another partition.

**Distinguish two types of keys:**

- **Routing key**: the string returned by the producer to the stream client for *each message*, e.g., `"customer-17"`.
- **Binding key**: the key declared on the binding between the exchange and a partition, e.g., `"apac"`. Binding-based routing looks up this key instead of computing the default hash.

Simply having `customerId` inside the JSON payload **is not enough**. The producer must explicitly extract it inside the `routing(...)` function.

## 4. Setting Up the Practice Environment

You need RabbitMQ 3.11 or later, with the `rabbitmq_stream` plugin enabled and Stream protocol port `5552` exposed. Example running RabbitMQ in Docker locally:

```bash
docker run -d --name rabbitmq-superstream-lab \
  -p 5672:5672 -p 5552:5552 -p 15672:15672 \
  -e RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS='-rabbitmq_stream advertised_host localhost' \
  rabbitmq:4-management

docker exec rabbitmq-superstream-lab \
  rabbitmq-plugins enable rabbitmq_stream rabbitmq_stream_management
```

- `5672`: AMQP 0-9-1.
- `5552`: Stream protocol; the **Java Stream Client** connects here.
- `15672`: RabbitMQ Management (local default is typically `guest/guest`).

In Docker or Kubernetes, configure **advertised host/address** properly so the stream client can reach the node actually holding the leader/replica. Depending on deployment, port mapping alone may not be sufficient.

### Option A — Creating a Super Stream via CLI

The official `rabbitmq-streams` command creates the stream partitions and required topology automatically:

```bash
docker exec rabbitmq-superstream-lab \
  rabbitmq-streams add_super_stream orders.events --partitions 3
```

Result: creates super stream `orders.events` with three partitions suffixed `-0`, `-1`, `-2`. Run `rabbitmq-streams add_super_stream --help` to see flags supported by your broker version. If you create it via Java in the next section, use a different name or run **only one of the two options**.

### Option B — Creating via the RabbitMQ Stream Java Client

Add the Maven dependency:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>stream-client</artifactId>
    <version>1.13.1</version>
</dependency>
```

Java 11 or later is supported by this client version. The snippet below creates a three-partition super stream (if you did not already run Option A):

```java
import com.rabbitmq.stream.Environment;

public class CreateSuperStream {
    public static void main(String[] args) {
        try (Environment environment = Environment.builder()
                .host("localhost")
                .port(5552)
                .build()) {

            environment.streamCreator()
                    .name("orders.events")
                    .superStream()
                    .partitions(3)
                    .creator()
                    .create();

            System.out.println("Created orders.events (3 partitions)");
        }
    }
}
```

Note the method chain `.name(...).superStream().partitions(...).creator().create()`. Calling `.stream(name).create()` creates a single stream and **does not** create a super stream.

## 5. Hash Routing: Same Key, Same Partition

When created with `partitions(3)`, the Java Stream Client uses a default **hash** strategy. The producer extracts a routing key from the message and hashes it to select one of the three partitions. By default, the client uses **32-bit MurmurHash3** modulo the partition list.

```text
routingKey = "customer-17"
         |
         v
   MurmurHash3 + modulo 3
         |
         v
   orders.events-{0,1,2}

Repeated sends with same key => same partition
(while partition count/order and algorithm are unchanged)
```

In the Stream Java Client, provide the key-extraction logic via `routing(message -> ...)`. The code below sends four events, three of which belong to the same customer.

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.Producer;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class PublishCustomerEvents {
    private static void send(
            Producer producer,
            String customerId,
            String event,
            CountDownLatch confirms,
            AtomicInteger failures) {

        Message message = producer.messageBuilder()
                .applicationProperties()
                    .entry("customerId", customerId)
                .messageBuilder()
                .addData(event.getBytes(StandardCharsets.UTF_8))
                .build();

        producer.send(message, confirmation -> {
            if (!confirmation.isConfirmed()) {
                failures.incrementAndGet();
                System.err.println("Publish not confirmed: " + event);
            }
            confirms.countDown();
        });
    }

    public static void main(String[] args) throws Exception {
        try (Environment environment = Environment.builder()
                .host("localhost").port(5552).build()) {

            Producer producer = environment.producerBuilder()
                    .superStream("orders.events")
                    .routing(message -> {
                        Object key = message.getApplicationProperties()
                                .get("customerId");
                        if (key == null) {
                            throw new IllegalArgumentException(
                                    "Missing customerId routing key");
                        }
                        return key.toString();
                    })
                    .producerBuilder()
                    .build();

            try {
                CountDownLatch confirms = new CountDownLatch(4);
                AtomicInteger failures = new AtomicInteger();

                send(producer, "customer-17", "order-created", confirms, failures);
                send(producer, "customer-17", "payment-confirmed", confirms, failures);
                send(producer, "customer-25", "order-created", confirms, failures);
                send(producer, "customer-17", "order-shipped", confirms, failures);

                if (!confirms.await(15, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Timed out waiting for confirms");
                }
                if (failures.get() > 0) {
                    throw new IllegalStateException("Some publishes were not confirmed");
                }
            } finally {
                producer.close();
            }
        }
    }
}
```

**Result analysis:** `customer-17`'s events are sent to **the same stream partition**. That establishes the basis for per-customer ordering when the producer sends in order and the consumer processes sequentially. `customer-25`'s event may land on a different partition or happen to share the same one; hashing does not guarantee that *distinct* keys always land in distinct partitions.

Do not use a unique per-event `messageId` as the routing key if you want per-customer ordering. If multiple applications publish to the same super stream, they must also agree on key normalization (casing, data type, encoding) and the partition-selection algorithm.

## 6. Binding-Key Routing: Partitioning by Business Values

Hashing suits large key spaces such as `customerId`. For finite, meaningful values—such as regions `apac`, `emea`, `amer`—you can declare **binding keys** to explicitly control target partitions.

Create another super stream named `orders.by-region`:

```java
environment.streamCreator()
        .name("orders.by-region")
        .superStream()
        .bindingKeys("apac", "emea", "amer")
        .creator()
        .create();
```

This topology creates three partitions: `orders.by-region-apac`, `orders.by-region-emea`, and `orders.by-region-amer`. To make the producer use bindings, call `.key()` on the routing configuration:

```java
Producer producer = environment.producerBuilder()
        .superStream("orders.by-region")
        .routing(message -> {
            Object region = message.getApplicationProperties().get("region");
            if (region == null) {
                throw new IllegalArgumentException("Missing region");
            }
            return region.toString();
        })
        .key() // resolve by binding instead of default hash
        .producerBuilder()
        .build();

// Example message sent to the APAC region
Message message = producer.messageBuilder()
        .applicationProperties().entry("region", "apac")
        .messageBuilder()
        .addData("order-created".getBytes(StandardCharsets.UTF_8))
        .build();
producer.send(message, confirmation -> {
    if (!confirmation.isConfirmed()) {
        System.err.println("Publish APAC failed");
    }
});
```

With `key()`, the client queries the broker to resolve the list of partitions matching the binding key (caching the result). Depending on topology, it may resolve **multiple partitions or zero partitions**. By contrast, the standard hash strategy always selects **one partition**. If a producer sends `"asia"` when you only declared `"apac"`, do not assume the message automatically falls back to APAC: validate key values and handle empty routes.

| Scenario | Strategy |
|---|---|
| Many customers/orders, needing roughly even distribution | Hash on `customerId` or `orderId` |
| Fixed key domain such as `apac`, `emea`, `amer` | Binding keys and `.key()` |
| One message needs to go to multiple partitions or none | Custom `RoutingStrategy`, only after fully understanding the semantics |

**Do not confuse the two calls:** `.routing(...)` only extracts the key; `.key()` switches to binding lookup. Without `.key()`, the producer uses the default hash on the routing key.

## 7. Order Preservation: Per Partition, Not Across the Whole Super Stream

A super stream does not have a single shared offset sequence ordering every message across all partitions. For example:

| Send Time | Routing Key | Example Partition | Meaning |
|---|---|---|---|
| T1 | `customer-17` | `orders.events-1` | `order-created` |
| T2 | `customer-25` | `orders.events-2` | `order-created` |
| T3 | `customer-17` | `orders.events-1` | `payment-confirmed` |
| T4 | `customer-25` | `orders.events-2` | `order-cancelled` |
| T5 | `customer-17` | `orders.events-1` | `order-shipped` |

*This is an illustrative partitioning example; the specific partition numbers shown are not computed hashes of those strings.*

Within partition `orders.events-1`, the consumer observes `customer-17` events in broker-recorded order. There is **no guarantee** that a consumer processes T2 before T3 simply because T2 was published earlier on a wall clock: the two partitions are read in parallel.

Preserving business order requires all of the following simultaneously:

1. Messages for the same entity are consistently routed to **one partition**.
2. Producers emit events for that entity in the right sequence; multiple concurrent writers need coordination, versions, or sequences in the payload.
3. Consumers process related messages sequentially within a partition; avoid dispatching individual messages to worker threads that update the same entity out of order.
4. Design consumers to be **idempotent**, because events can be reprocessed after reconnects, retries, or consumer handoffs.

If the business strictly requires a **global total order** across all events system-wide, multi-partition splitting is usually unsuitable; you may need a single serialized stream or an external global sequence mechanism.

## 8. Super Stream Consumers and Single Active Consumer

A super stream consumer is a **composite consumer**: it discovers the partitions and creates child consumers to read each partition. If two instances subscribe without coordination, both can read **the entire dataset redundantly** from those partitions.

The example below uses **single active consumer** with the same group name `order-projection-v1` so at most one consumer is active per partition, allowing instances to share load:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import java.nio.charset.StandardCharsets;

public class ConsumeOrderSuperStream {
    public static void main(String[] args) throws Exception {
        try (Environment environment = Environment.builder()
                .host("localhost").port(5552).build()) {

            Consumer consumer = environment.consumerBuilder()
                    .superStream("orders.events")
                    .name("order-projection-v1")
                    .singleActiveConsumer()
                    .offset(OffsetSpecification.first())
                    .messageHandler((context, message) -> {
                        String payload = new String(
                                message.getBodyAsBinary(),
                                StandardCharsets.UTF_8);
                        System.out.printf("partition=%s offset=%d payload=%s%n",
                                context.stream(), context.offset(), payload);

                        // In a real app: process idempotently,
                        // ensure results are persisted before confirming progress.
                    })
                    .build();

            try {
                Thread.sleep(30_000); // Demo only: allow time to receive messages
            } finally {
                consumer.close();
            }
        }
    }
}
```

Run **two or three instances** of the program above with the same name `order-projection-v1`. While all are running, each partition has one active consumer in the group, and the remaining instances act as standbys for that partition. When an instance stops, another consumer can take over; a single instance can hold multiple partitions.

With **three partitions**, the maximum number of active processing lanes under single active consumer for one group is **three**. Adding more instances than partitions does not create additional processing partitions.

**Per-partition offsets:** each stream stores its own read position. `context.stream()` and `context.offset()` apply only to the partition currently delivering the message. You cannot apply a single global offset like `offset = 100` to every partition and assume identical progress. With super streams, when storing offsets manually, use `context.storeOffset()`; `Consumer#store(long)` cannot specify a target partition and is unsuitable for a super stream consumer.

**Note on replay:** `OffsetSpecification.first()` applies when no stored offset exists; a named consumer using server-side tracking may resume from its stored position instead of reading from the beginning. To replay independently for testing, use a separate consumer name or separate offset tracking.

## 9. Partition Design to Avoid Skew and Hot Keys

More partitions do not automatically mean linear throughput scaling. Common issues include:

- **Hot key:** one customer or tenant generates most events; all of them funnel into a single partition while other partitions sit idle.
- **Low cardinality:** using a `status` key with only three values `NEW/PAID/DONE` across 16 partitions; many partitions receive little or no data.
- **Skew from real-world traffic distribution:** the hash spreads keys evenly across the key space, yet traffic per key is uneven; partitions still become imbalanced.
- **Slow consumer:** one partition stalls or hits backpressure; adding consumers on other partitions does not clear the backlog on that partition.

For example, suppose there are 1,000 customers, yet 1 customer accounts for 60% of events. Hashing `customerId` still sends all 60% into a single partition. If business rules allow parallelizing some operations within a customer, consider a finer key such as `orderId`. However, changing keys can relax per-customer ordering; decide based on business invariants.

Initial sizing steps:

1. Identify the aggregate that requires ordering (customer, order, cart, etc.).
2. Gather statistics on key count, event rate per key, and message size.
3. Choose partition count based on projected throughput, CPU, I/O, desired active consumer count, and cluster capacity.
4. Measure publish/consume rates, lag, and disk usage **per partition**, not only super stream totals.
5. When a key is too hot, consider adjusting business boundaries or special-case routing rather than merely adding partitions.

## 10. Adding Partitions, Changing Keys, and Preserving Compatibility

Hash routing depends on **partition count and order**. If mapping relies on `hash(key) mod N`, changing `N` can shift an existing key to a different partition. As a result, a customer's older history may sit in an old partition while new messages land in another; replay logic and cross-partition ordering can break.

Therefore:

- Do not assume increasing partition count automatically preserves existing key-to-partition mappings.
- Treat partition count and the hash algorithm as part of the **data contract** across producers.
- If you must significantly increase partitions or change keys, plan a cutover: create a new versioned topology, switch producers at a business boundary, let consumers drain the old backlog, and monitor both versions during transition.
- Do not alter key formatting (e.g., from `customerId=17` to `customerId=00017`) without evaluating the partitioning impact.
- With binding-key routing, manage mappings carefully when adding/removing bindings; one key resolving to multiple partitions duplicates records unless intentional.

**Retention also runs independently per partition.** Old data in one partition may expire by age or size while another partition still retains its data. To replay a super stream's history, check remaining data boundaries across every relevant partition.

## 11. Hands-On Lab: Verifying Routing and Ordering

Follow these steps:

1. Create super stream `orders.events` with three partitions (Section 4).
2. Run the producer from Section 5. It sends 3 events with `customer-17` and 1 event with `customer-25`.
3. Run the consumer from Section 8. Observe the printed `partition` and `offset` for each message.
4. Verify that all three `customer-17` events appear on the **same partition**; two different keys do not necessarily land on different partitions.
5. Run two consumer instances with the same `name("order-projection-v1")` to observe single active consumer behavior per partition; stop one instance and watch the remaining instance take over partitions on failover.
6. Create `orders.by-region` with three binding keys, switch the producer to `.key()`, and send two events with `region="apac"`. Verify they land in `orders.by-region-apac`.

**Extension exercise:** Propose two partitioning designs for a delivery system with 50,000 drivers, each sending GPS updates every second. One option prioritizes per-driver coordinate ordering; the other prioritizes querying data by geographic region. Explain the trade-offs and skew risks of each option.

## 12. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `Connection refused` on `5552` | Stream plugin not enabled or listener not open | Enable `rabbitmq_stream`, check port and Docker/network settings |
| Client connects to seed yet fails to publish to partition | Broker advertised hostname not reachable from client | Configure advertised host/port reachable from the app's network |
| Events for the same customer land in multiple partitions | Inconsistent key extraction, changed algorithm or topology, or using `eventId` | Normalize keys; keep strategy fixed and plan cutovers |
| Declaration creates a single stream instead of a super stream | Called `streamCreator().stream(...)` | Use `name(...).superStream()...creator().create()` |
| Region events missing from expected partition | Forgot `.key()` or binding does not match exactly | Check `routing(...)`, binding keys, and effective topology |
| One partition overloaded while others sit idle | Hot key, low-cardinality key, or skewed distribution | Measure per-key traffic, reconsider key or aggregate choice |
| Multiple instances process duplicate data | Single active consumer not enabled; every consumer reads all partitions | Use the same `name` + `singleActiveConsumer()` for the group |
| Older messages reprocessed after restart | Offset tracking stores periodically; retry/failover occurred | Implement idempotency, configure offsets and replay appropriately |
| Consumer reports no data | Default offset is `next`; no new messages or partition expired by retention | Specify `OffsetSpecification.first()` when replaying; inspect retained data |

## 13. Self-Check Questions

1. Why does a super stream need an exchange, stream partitions, and bindings in its topology?
2. Why does hashing by `eventId` fail to preserve processing order per `orderId`?
3. How do hash routing and binding-key routing differ in how they select partitions?
4. With three partitions and six consumer instances in the **same group** using single active consumer, how many active child consumers can run?
5. One customer accounts for 70% of all events: why might scaling from 3 to 12 partitions fail to solve the bottleneck?
6. Why can't you use `offset=250` from partition 0 to infer processing progress on partition 2?

**Suggested answers:** (1) to represent the logical entity and map it to physical streams; (2) updates for the same order can scatter across partitions; (3) hash computes a single partition, whereas binding resolves declared keys and can match multiple or zero partitions; (4) at most three active partition consumers; (5) the same hot key still routes to a single partition; (6) offsets are meaningful only within their own stream partition.

## Summary

- A **super stream** is a set of stream partitions, scaling capacity when a single stream becomes a bottleneck.
- The **partition key** determines where messages go; choose it based on the entity that requires ordered processing.
- The **default hash** strategy in the Java Stream Client uses MurmurHash3 to pick one partition; the **binding key** strategy uses `.key()` and broker-resolved topology.
- Ordering is preserved **within a partition**, with no global order across partitions.
- **Single active consumer** lets multiple instances in the same group split partition processing; offsets remain per partition.
- Monitor skew, hot keys, replay, and retention, and plan migrations carefully whenever changing partition counts or routing keys.

## References

- [RabbitMQ — Streams and Superstreams (Partitioned Streams)](https://www.rabbitmq.com/docs/streams): architecture, topology, and applicability.
- [RabbitMQ Stream Java Client — Reference Guide, Super Streams](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/#super-streams): creating super streams, hash routing, binding-key routing, consumers, and single active consumer.
- [RabbitMQ Stream Java Client — ProducerBuilder API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/com/rabbitmq/stream/ProducerBuilder.html): configuring `routing(...)`, `key()`, and hashing.
- [RabbitMQ Stream Java Client — RoutingStrategy API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/com/rabbitmq/stream/RoutingStrategy.html): custom routing strategies.
