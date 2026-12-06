# Declaring Streams, Time-Based and Size-Based Retention

In RabbitMQ, a **stream** is a message log (append-only log) stored durably on disk. Producers append data to the end of the stream; consumers read by position (**offset**) and can re-read messages that are still retained. Because reading does not delete messages, a stream needs **retention** to remove old data before disk space runs out.

This lesson belongs to the **Streams** chapter of the RabbitMQ module, focusing on how to create streams and control retention duration and size. This knowledge forms the foundation for building asynchronous messaging systems, storing events, serving multiple consumer groups, and replaying data when needed.

## Learning Objectives

After this lesson, you can:

1. Declare a RabbitMQ stream using the AMQP 0-9-1 Java client or the RabbitMQ Stream Java Client.
2. Accurately explain the parameters `x-queue-type`, `x-max-age`, `x-max-length-bytes`, and `x-stream-max-segment-size-bytes`.
3. Combine time-based and size-based retention; understand why data is deleted by **segment**, not per individual message.
4. Use policies to update retention on an existing stream and verify the result in RabbitMQ Management.
5. Estimate disk capacity, identify declaration errors, and avoid losing replay capability due to overly short retention.

## 1. Why Do Streams Need Retention?

A classic queue typically deletes a message once a consumer processes and ACKs it successfully. A stream, by contrast, keeps messages after consumers read them; multiple consumers can start at different offsets. On disk, a stream consists of sequentially appended **segment files**; each segment contains multiple messages.

```mermaid
flowchart LR
    P["Producer"] -->|Appends| S1["Old segment"]
    S1 --> S2["Next segment"]
    S2 --> S3["Active segment"]
    S1 -.->|May be deleted by retention| R["Free disk space"]
    C1["Consumer A: replay"] -->|Reads from existing offset| S1
    C2["Consumer B: tail read"] -->|Reads near end of log| S3
```

Retention determines **which oldest data is still kept**, based on one or both conditions:

- **Time-based:** keeps data up to the configured age, for example `7D` (7 days).
- **Size-based:** sets a target size limit for the log, for example `10_000_000_000` bytes (10 GB in decimal).

When both conditions are set, **whichever condition makes an old segment eligible for deletion first can cause data to be removed earlier**. Therefore, `7D` does not guarantee every message is kept for a full 7 days if the stream hits the size limit first.

> **Important distinction:** Stream retention is not classic/quorum queue message TTL; nor is it a message count limit (`x-max-length`). A stream does not delete an individual message the moment it expires.

## 2. Preparing the Practice Environment

The examples use a local RabbitMQ instance and Java. If you already have a broker, you can skip the Docker step.

```bash
docker run -d --rm --name rabbitmq-streams-lab \
  -p 5672:5672 -p 5552:5552 -p 15672:15672 \
  -e RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS='-rabbitmq_stream advertised_host localhost' \
  rabbitmq:4-management

docker exec rabbitmq-streams-lab \
  rabbitmq-plugins enable rabbitmq_stream rabbitmq_stream_management
```

Ports used:

| Port | Purpose |
|---|---|
| `5672` | AMQP 0-9-1: declare stream-type queues, bindings, publish/consume via the Java AMQP client |
| `5552` | RabbitMQ Stream protocol: used with the `com.rabbitmq:stream-client` library |
| `15672` | RabbitMQ Management UI; local environments typically use `guest/guest` |

A stream is a **queue type** in RabbitMQ. To declare one via AMQP 0-9-1, you must pass `x-queue-type = stream` at creation time. To use the Stream protocol, you must enable the `rabbitmq_stream` plugin. In the Management UI, go to **Queues and Streams → Add a new queue** and select type **Stream** before creating.

Streams are always durable; AMQP examples must use `durable=true`, `exclusive=false`, and `autoDelete=false`. In a multi-node cluster, streams use a leader/replica mechanism and require quorum; retention is configured **per stream** and does not replace capacity planning for replicas.

## 3. Declaration Parameters to Remember

| Queue argument at declaration | Policy key | Meaning | Example |
|---|---|---|---|
| `x-queue-type` | Not applicable via policy | Selects the queue type, fixed at creation time | `stream` |
| `x-max-age` | `max-age` | Desired maximum age of data | `7D` |
| `x-max-length-bytes` | `max-length-bytes` | Desired maximum size of the log, in bytes | `10000000000` |
| `x-stream-max-segment-size-bytes` | `stream-max-segment-size-bytes` | Target size of a single segment file | `100000000` |

**Default values:** `x-max-age` and `x-max-length-bytes` are not set by default; if you omit both, the log can grow until the disk fills up. According to RabbitMQ documentation, the default segment size is `500000000` bytes.

The duration format for `x-max-age` is case-sensitive: `Y` (years), `M` (months), `D` (days), `h` (hours), `m` (minutes), `s` (seconds). For example `7D`, `12h`, `30m`. Do not use `7d` instead of `7D`.

> **Configuration note:** `x-stream-max-segment-size-bytes` directly affects the granularity of data deletion. It should be chosen at stream creation time; changing it via a policy on an existing stream does not change the actual segment size. The retention keys `max-age` and `max-length-bytes`, however, can be updated dynamically via policies.

## 4. Declaring a Stream with the AMQP 0-9-1 Java Client

This is convenient if your system already uses `com.rabbitmq:amqp-client` or Spring AMQP with AMQP 0-9-1. The example declares the stream `orders.events.stream`, retaining at most 7 days or about 10 GB, with a segment size of about 100 MB.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.HashMap;
import java.util.Map;

public class DeclareOrderStream {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            Map<String, Object> arguments = new HashMap<>();
            arguments.put("x-queue-type", "stream");
            arguments.put("x-max-age", "7D");
            arguments.put("x-max-length-bytes", 10_000_000_000L);
            arguments.put("x-stream-max-segment-size-bytes", 100_000_000);

            channel.queueDeclare(
                "orders.events.stream",
                true,   // durable
                false,  // exclusive
                false,  // autoDelete
                arguments
            );

            System.out.println("Stream declared: orders.events.stream");
        }
    }
}
```

Explanation:

1. `x-queue-type` must have the value `stream` on initial declaration; you cannot convert an existing classic/quorum queue into a stream via a policy.
2. `10_000_000_000L` is a `long`; the `L` suffix is required to avoid Java `int` overflow.
3. A stream can be bound to an exchange and receive messages via routing just like other queues when using AMQP 0-9-1.
4. Redeclaring with **incompatible arguments** can cause `PRECONDITION_FAILED` and close the channel. To adjust retention on a running stream, use a policy instead of repeatedly redeclaring with different `x-arguments`.

## 5. Declaring with the RabbitMQ Stream Java Client

RabbitMQ provides a dedicated client using the **Stream protocol** on port `5552`. This API is suitable when an application needs offset-based reads, replay, high-throughput stream producers/consumers, or stream-specific capabilities.

Add the `com.rabbitmq:stream-client` dependency to Maven (for example version `1.11.0`):

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>stream-client</artifactId>
    <version>1.11.0</version>
</dependency>
```

```java
import com.rabbitmq.stream.ByteCapacity;
import com.rabbitmq.stream.Environment;
import java.time.Duration;

public class DeclareNativeStream {
    public static void main(String[] args) {
        try (Environment environment = Environment.builder()
                .host("localhost")
                .port(5552)
                .build()) {

            environment.streamCreator()
                    .stream("orders.events.native")
                    .maxAge(Duration.ofDays(7))
                    .maxLengthBytes(ByteCapacity.GB(10))
                    .maxSegmentSizeBytes(ByteCapacity.MB(100))
                    .create();

            System.out.println("Native stream created");
        }
    }
}
```

`StreamCreator.create()` is idempotent when the stream already exists. Each example creates a **different stream name** so you can practice independently. Note that `ByteCapacity.GB(10)` follows the library's capacity conventions; if you need to control the limit down to an exact byte count, verify the units against your configuration and observed metrics.

## 6. Retention Operates per Segment, Not per Message

Suppose you create a stream with:

```text
max-age                  = 7D
max-length-bytes         = 10,000,000,000 bytes
max-segment-size-bytes   = 100,000,000 bytes
```

RabbitMQ writes data to the current segment. When the segment reaches its target size, it is closed and a new segment is created. When retention needs to compact the log, RabbitMQ **deletes entire old segments**, rather than trimming part of a segment to match an exact byte count or timestamp.

Practical consequences:

- **The size limit is a retention limit, not a strict per-byte hard cap.** Total disk usage can exceed the configured threshold for a while due to the active segment and cleanup lag.
- **The age limit does not guarantee deletion accurate to the second.** Segment rotation and segment cleanup affect when deletion happens; a low-traffic stream may keep data longer than desired.
- **At least one segment containing messages is retained.** Even if it exceeds the age or size threshold, RabbitMQ will not wipe out the last remaining segment solely to satisfy a retention condition.
- When multiple consumers have different offsets, once an old segment is deleted by retention, data in that segment **can no longer be replayed**. Neither consumer ACKs nor read positions lock old segments to prevent deletion.

For example, if the log has segments A, B, C, D, when the total size exceeds the limit and segment A is deleted, the earliest readable offset moves to segment B. A consumer wanting to replay from A must restore the data from an external storage system if available; retention cannot be undone.

### When Both Limits Are Set Together

| Scenario | Expected Outcome |
|---|---|
| Data is under 7 days old, but total log exceeds 10 GB | Old segments may be deleted due to the size limit |
| Log is only 3 GB, but some segments are over 7 days old | Old segments may be deleted due to the age limit |
| Neither limit has been reached | Data continues to be retained |
| Only the active segment containing messages remains | That segment may still be kept, even if a limit is exceeded |

**Do not use retention as a guarantee of a minimum storage duration.** If the business requires keeping at least 7 full days of history, you must allocate enough capacity so the byte limit does not delete data early, and consider long-term storage outside RabbitMQ.

## 7. Updating Retention via RabbitMQ Policies

Setting `x-arguments` at declaration time works well for initial configuration. When you need to adjust retention for active streams, **policies** are more flexible. Policies use key names **without the `x-` prefix** and can apply via regex on stream names within a vhost.

The following example runs inside the **Linux shell of the RabbitMQ container** (avoiding JSON escaping issues in PowerShell):

```bash
docker exec -it rabbitmq-streams-lab sh

# Run the following lines inside the container:
rabbitmqctl set_policy order-stream-retention \
  '^orders[.]events[.]' \
  '{"max-age":"7D","max-length-bytes":10000000000}' \
  --apply-to streams \
  --priority 5

rabbitmqctl list_policies
```

Command explanation:

- `order-stream-retention`: policy name in the default vhost `/`.
- `^orders[.]events[.]`: regex matching only streams starting with `orders.events.`.
- `--apply-to streams`: does not affect classic or quorum queues in the same vhost.
- `--priority 5`: priority when multiple policies match the same pattern; the highest-priority policy takes effect.

RabbitMQ allows **updating** a stream's `max-age` and `max-length-bytes` via policies, and for stream configuration, a policy can override the corresponding queue arguments. Because only **one effective policy** applies per stream, if you want to keep both limits, include both keys in the same policy definition.

In RabbitMQ Management, you can use **Admin → Policies** to create a policy with `Apply to = Streams`, entering `max-age = 7D` and `max-length-bytes = 10000000000`. Check the vhost, regex, and policy priority before concluding the configuration has taken effect.

**Do not use a policy to change `x-queue-type`.** The queue type is decided at creation time. Adding `stream-max-segment-size-bytes` to a policy after a stream has already been created also does not change the segment size of the existing stream.

## 8. Choosing Limits Appropriate for Traffic

Suppose you have 100 events/second, an average payload size of 1 KiB, and need to retain up to 7 days:

```text
Raw data/day
  = 100 events/s × 1,024 bytes × 86,400 s
  = 8,847,360,000 bytes ≈ 8.85 GB/day

Raw data/7 days
  ≈ 61.93 GB for one stream copy

With 3 replicas
  ≈ 185.8 GB of raw data cluster-wide
```

These numbers **do not yet include** metadata, segment/index files, offset tracking, message size variance, spare headroom, and filesystem overhead. You also need to factor in the actual replica count and storage distribution across nodes.

At this traffic rate, configuring `max-length-bytes = 10 GB` risks deleting old data after just over a day, even with `max-age = 7D`. You would need to increase the size limit, shorten the retention duration, or archive old events to another data store.

When choosing your configuration:

1. Determine the **maximum replay horizon** the application truly needs: 30 minutes, 24 hours, 7 days, or longer.
2. Measure **peak traffic** and actual message sizes, not just averages.
3. Estimate storage across all replicas, adding headroom for the active segment and load spikes.
4. Pick a reasonable segment size: larger segments generally reduce file management overhead but make data cleanup coarser; overly small segments can increase overhead.
5. Monitor disk usage, stream size, write rate, oldest data age, and consumer lag to adjust before replayable data is deleted.

## 9. Hands-On Verification and Troubleshooting

**Practice exercise:** Create `orders.events.stream` as in Section 4; open `http://localhost:15672`, locate the stream under **Queues and Streams**, and verify the `stream` type and declared arguments. Next, apply the policy from Section 7 and inspect which policy is effective. Use a publisher to write multiple events and a consumer to read from the earliest existing offset; verify that reading does not shrink the log like a classic queue.

To observe retention more clearly in an isolated test environment, you can create another stream with `x-max-age = "1m"`, a low `x-max-length-bytes`, and a small segment size, then write enough data to create **multiple** segments. Do not expect messages to vanish the instant the clock crosses into the next minute: deletion depends on segments. Do not run this test on a stream holding real data.

| Symptom | Common Cause | What to Check |
|---|---|---|
| Redeclaration returns `PRECONDITION_FAILED` | Same queue name with incompatible queue type or arguments | Check the existing declaration; use a policy to change retention instead of redeclaring |
| Cannot connect to port `5552` | `rabbitmq_stream` not enabled, port not open, or wrong advertised host | Inspect enabled plugins, listener config, and stream protocol advertised host |
| Retention does not delete at the exact time or exact 10 GB | Deletion is segment-based; low-traffic stream has not rotated segments | Check segment size, write rate, and observation window |
| Policy created but has no effect | Wrong vhost, regex, `apply-to`, or overridden by another higher-priority policy | Run `list_policies` and check effective policy in Management |
| Consumer cannot replay a very old offset | The segment containing that offset was deleted by retention | Read from the earliest existing offset or restore from external storage |
| Disk grows rapidly despite retention | Limits set too high, replicas multiply disk usage, large backlog, or cleanup not triggered yet | Measure disk usage per node/replica; check limits and write rate |

## 10. Key Takeaways

- Create a stream using `x-queue-type = stream` at declaration time, or use `Environment.streamCreator()` in the Java Stream Client.
- `x-max-age` and `x-max-length-bytes` can be combined; they correspond to `max-age` and `max-length-bytes` in policies, respectively.
- RabbitMQ cleans up **old segments**, so retention is neither a per-second expiration guarantee nor a per-byte exact cap.
- Consumers can replay retained messages, but cannot re-read segments already deleted by retention.
- Choose retention based on replay requirements, traffic, replica count, and disk capacity; monitor it as part of RabbitMQ operations.

## References

- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): AMQP declaration, queue arguments, retention, and segment-based semantics.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): how to create policies, `apply-to streams`, priorities, and vhost scope.
- [RabbitMQ Stream Java Client — Reference Guide](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): `StreamCreator`, `maxAge`, `maxLengthBytes`, and retention behavior.
- [RabbitMQ Stream Java Client — StreamCreator API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/com/rabbitmq/stream/StreamCreator.html): method signatures used in the Java examples.
