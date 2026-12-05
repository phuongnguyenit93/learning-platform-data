# Time-Based or Size-Based Retention

## 1. Why Does a RabbitMQ Stream Need Retention?

In an application built with **Spring AMQP** and **RabbitMQ**, producers can emit events via `RabbitTemplate` or `RabbitStreamTemplate`. With traditional queues, processed and ACKed messages normally leave the queue. A **RabbitMQ Stream** works differently: it is a durable **append-only log** designed so multiple consumers can re-read data from different positions. Reading a message **does not delete that message** from the stream.

For example, an order service continuously emits events:

```text
offset 1001 | 2026-11-20 08:00 | OrderCreated:ORD-42
offset 1002 | 2026-11-20 08:01 | OrderPaid:ORD-42
offset 1003 | 2026-11-20 08:02 | OrderCreated:ORD-43
...
```

An `analytics` consumer reads them to build reports; an `audit` consumer can re-read older data for reconciliation. Keeping every event forever would cause the stream to grow disk usage indefinitely. **Retention** is the policy letting the broker **purge old segments** once data exceeds a configured age or storage size.

In the **RabbitMQ Streams** chapter of the `SPRING_AMQP` module, this lesson focuses on:

1. Distinguishing **time-based retention** (`max-age`) from **size-based retention** (`max-length-bytes`).
2. Understanding that RabbitMQ deletes by **segment**, not message-by-message at an exact instant.
3. Declaring retention when creating a stream with Spring AMQP or the RabbitMQ Stream Java Client.
4. Adjusting retention with **RabbitMQ policies** and evaluating impacts on consumer replay, offsets, disk usage, and operations.

> **Key outcome:** Retention bounds **how far back history remains replayable**. It does not determine whether a consumer succeeded, does not replace ACKs/offset tracking, and does not guarantee required replay data is still present.

## 2. How Does a Stream Differ from Standard Queues?

```mermaid
flowchart LR
    P["Publisher"] --> X["Exchange / stream producer"]
    X --> S["Stream: append-only log"]
    S --> A["Analytics consumer<br/>reads from offset 1050"]
    S --> B["Audit consumer<br/>reads from offset 900"]
    S --> C["Replay consumer<br/>re-reads from first"]
    R["Retention policy"] -.->|"Purges old segments"| S
```

| Aspect | Classic/quorum queue (queueing model) | RabbitMQ Stream |
| --- | --- | --- |
| After consume and ACK | Message is normally deleted from the queue | Message **remains** in the log |
| Multiple consumers | Consumers compete for work unless separate queues exist | Multiple consumers independently read the same stream's history |
| Re-reading the past | Must store/copy messages elsewhere | Re-read from any offset or timestamp **still within retention** |
| Data limits | TTL, queue length, DLX, and queue-specific policies | Log retention by **age** and **bytes** |
| ACK/offset | ACK triggers removal once processed | Offset/credit/tracking tracks read position; **does not shield data from retention** |
| Disk usage | Depends on backlog, ACKs, and queue type | Grows with written events until retention purges old segments |

A stream is not a queue designed to wait for ACKs and delete messages one by one. Thus work-queue concepts such as `x-message-ttl` or dead-lettering should not be treated as substitutes for stream `x-max-age`.

## 3. Two Primary Retention Limits

RabbitMQ supports **two independent limits that can be combined**. When data qualifies for removal under **either** limit, the broker can delete the corresponding old segments even if the other limit has not been reached.

| Goal | Queue argument at stream declaration | Key in RabbitMQ policy | Illustrative value |
| --- | --- | --- | --- |
| Retain data by age | `x-max-age` | `max-age` | `"7D"`: 7 days |
| Cap stream storage size | `x-max-length-bytes` | `max-length-bytes` | `10_737_418_240`: 10 GiB |
| Segment size controlling retention granularity | `x-stream-max-segment-size-bytes` | `stream-max-segment-size-bytes` | `100_000_000`: ~100 MB |

**Note:** `x-stream-max-segment-size-bytes` is not a third retention condition. It sets the target size of **one segment file**, influencing when a segment closes and becomes eligible for deletion. RabbitMQ documents the default value as **500,000,000 bytes** (500 decimal MB).

### 3.1. Time-Based Retention: `x-max-age`

```text
x-max-age = "7D"
```

This configures the stream to keep a **rolling window of roughly seven days**. Qualifying older segments are removed even if no consumer has ever read those messages.

Duration units accepted by RabbitMQ:

| Symbol | Meaning | Example |
| --- | --- | --- |
| `s` | Seconds | `"30s"` |
| `m` | Minutes | `"15m"` |
| `h` | Hours | `"6h"` |
| `D` | Days | `"7D"` |
| `M` | Months | `"1M"` |
| `Y` | Years | `"1Y"` |

Symbols are **case-sensitive**: `m` is minutes, `M` is months. In hands-on labs, prefer `6h` or `7D` for clarity. Do not interpret `"7D"` as an exact promise that every message vanishes at the precise seven-day second.

### 3.2. Size-Based Retention: `x-max-length-bytes`

```text
x-max-length-bytes = 10737418240
```

Byte caps are useful when event rates fluctuate or operators need a disk budget per stream. Once accumulated data crosses the threshold, RabbitMQ deletes the **oldest eligible segments** to reclaim space.

Do not treat `x-max-length-bytes` as an absolute **hard cap** on actual disk usage:

- The active segment currently being written is generally not trimmed message-by-message.
- The broker always retains at least one segment while that segment holds messages.
- Retention enforcement depends on segment rollover/closure timing.
- Indexes, metadata, offset tracking, and stream replicas across nodes also consume disk space.

Consequently, if a disk has only 10 GiB of free space remaining, it is **unsafe** to set a 10 GiB stream limit expecting the broker never to exceed it.

### 3.3. Combining Time and Size

A frequent requirement is: “Keep up to 7 days of history, yet if traffic spikes, do not let the stream exceed a ~10 GiB budget.”

```text
x-max-age          = "7D"
x-max-length-bytes = 10_737_418_240
```

| Condition | Which limit triggers first | Effect on replay |
| --- | --- | --- |
| Low write rate; data reaches 7 days while stream stays small | Age | Old data is purged as segments age out |
| High write rate; stream hits 10 GiB within hours | Size | History is **shorter than 7 days** despite age being 7D |
| Stream is within both age and byte limits | No retention purge yet | Data remains in the log |
| Stream has only one segment holding messages | Cannot delete the final active segment | Actual size/age may temporarily exceed configured thresholds |

**Interpret requirements carefully:** `max-age = 7D` does not mean “guaranteed 7 full days of replay” when a byte cap is also active. It is only a **target maximum age**, and the size limit can shrink the available history window.

## 4. Segments: Why Retention Is Not Exact Per Message

A RabbitMQ Stream stores data across sequential **segment files**. The broker appends to the active segment; once it reaches its size limit, the broker closes it and opens a new one. Retention works by **deleting whole old segments**, rather than slicing out individual records mid-file.

```mermaid
flowchart LR
    A["Segment S1<br/>offsets 0–999<br/>oldest"] --> B["Segment S2<br/>offsets 1000–1999"]
    B --> C["Segment S3<br/>offsets 2000–2999"]
    C --> D["Segment S4<br/>offsets 3000–...<br/>active write"]
    R["Retention threshold reached"] -.->|"Deletes whole segment"| A
```

Suppose a stream has four segments (illustrative numbers):

| Segment | Hypothetical size | Time span | Eligible for deletion? |
| --- | ---: | --- | --- |
| `S1` | 100 MB | Day 1 | Yes, if retention conditions match |
| `S2` | 100 MB | Day 2 | Yes, if conditions match |
| `S3` | 100 MB | Day 3 | Yes, if conditions match |
| `S4` | 35 MB | Day 4, active | Not trimmed per-message to force the cap |

If the size cap requires freeing 60 MB, the broker can delete **all 100 MB of `S1`**. There is no “delete the first 60% of S1.” Likewise, if one segment holds messages straddling the seven-day mark, the **entire segment** is governed by broker segment rules, so individual message age is not the exact deletion moment.

RabbitMQ Stream Java Client documentation emphasizes that retention runs on **segment rollover**, making segment size an important tuning parameter in testing and production. Low-traffic streams with infrequent rollovers may retain data longer than the target age.

### Why Not Simply Make Segments Tiny?

- Smaller segments let data expire in finer-grained chunks and can reduce reclaim lag.
- However, file counts and metadata grow; rollover, indexing, and file management add overhead.
- Larger segments cut file-management overhead but make purging coarser, potentially overshooting target age/size longer.

No single segment size fits every workload. Measure write rates, message sizes, stream counts, replicas, traffic bursts, and required history precision.

## 5. Declaring Streams and Retention with Spring AMQP

Spring AMQP supports RabbitMQ Streams via two paths that must be kept distinct:

1. **AMQP 0-9-1 protocol**: declare a `stream`-type queue with `QueueBuilder.stream()`, manage exchanges/queues/bindings via `RabbitAdmin`, and publish with `RabbitTemplate`.
2. **Dedicated RabbitMQ Stream protocol**: use `spring-rabbit-stream`, `RabbitStreamTemplate`, `StreamListenerContainer`, and `StreamAdmin` over `com.rabbitmq.stream.Environment` to leverage stream-specific features and performance.

Both paths can interact with the same stream, yet **never treat `SimpleRabbitListenerContainerFactory` as having all the semantics of a native `StreamListenerContainer`**.

### 5.1. `QueueBuilder.stream()` with `RabbitAdmin`

Suppose a service wants to retain audit events for up to seven days or ~10 GiB with ~100 MB segments. Define infrastructure beans:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AuditStreamTopology {

    @Bean
    public Declarables auditStreamDeclarables() {
        DirectExchange eventsExchange =
                new DirectExchange("audit.events.x", true, false);

        Queue auditStream = QueueBuilder
                .durable("audit.events.stream")
                .stream()
                .withArgument("x-max-age", "7D")
                .withArgument("x-max-length-bytes", 10_737_418_240L)
                .withArgument("x-stream-max-segment-size-bytes", 100_000_000)
                .build();

        return new Declarables(
                eventsExchange,
                auditStream,
                BindingBuilder.bind(auditStream)
                        .to(eventsExchange).with("audit.event")
        );
    }
}
```

Here:

- `.stream()` sets `x-queue-type = stream`, a **queue type fixed at creation time**.
- `x-max-age` and `x-max-length-bytes` set retention right in the declaration.
- `x-stream-max-segment-size-bytes` sets segment size. Choose this at creation time; **changing a policy later does not guarantee altering segment sizes of an existing stream**.
- Exchange and binding allow producers to send via `RabbitTemplate.convertAndSend("audit.events.x", "audit.event", ...)`, since a `stream` queue type can still bind to exchanges.

In a Spring Boot app with `CachingConnectionFactory` in channel-cache mode and `RabbitAdmin` enabled, the `Declarables` bean runs when an AMQP connection opens. If the app uses **only** the native stream protocol without opening an AMQP connection, this queue bean **may not be auto-declared by `RabbitAdmin`**; in that case `StreamAdmin` is clearer.

**Do not rename or switch a classic queue in place to “fix” a mismatch:** RabbitMQ forbids changing the queue type of an existing resource by re-declaring the same name. Plan a migration to a new stream when changing types or immutable arguments.

### 5.2. Declaring with Native `StreamAdmin`

Applications using the dedicated stream protocol should add `org.springframework.amqp:spring-rabbit-stream` matching their Spring AMQP/Spring Boot version and configure a `com.rabbitmq.stream.Environment` connecting to the stream port (typically 5552 by default when the plugin is enabled).

Spring AMQP provides `StreamAdmin` to configure a stream creator. Example:

```java
import java.time.Duration;
import com.rabbitmq.stream.Environment;
import org.springframework.amqp.rabbit.stream.StreamAdmin;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class NativeAuditStreamConfig {

    // Environment bean configured separately with host, TLS, credentials,
    // stream port, and virtual host for your target infrastructure.
    @Bean
    public StreamAdmin auditStreamAdmin(Environment environment) {
        return new StreamAdmin(environment, creator -> {
            creator.stream("audit.events.stream")
                    .maxAge(Duration.ofDays(7))
                    .maxLengthBytes(
                            com.rabbitmq.stream.ByteCapacity.GB(10))
                    .maxSegmentSizeBytes(
                            com.rabbitmq.stream.ByteCapacity.MB(100))
                    .create();
        });
    }
}
```

This declares **one native stream** through the application's configured `Environment`. `.maxAge(Duration)` and `.maxLengthBytes(ByteCapacity)` come from the RabbitMQ Stream Java Client via `StreamAdmin`.

**Important:** Sections 5.1 and 5.2 are **alternatives** for declaring the same stream. In real apps, make topology ownership explicit. Never have two admins declare the **same name with different arguments**. If you want AMQP exchange routing from 5.1 in an app using `StreamAdmin`, exchanges and bindings must still be provisioned separately by an AMQP admin or external infrastructure.

### 5.3. Publishing Messages: `RabbitTemplate` vs. `RabbitStreamTemplate`

With the exchange/binding in 5.1, an AMQP publisher can send:

```java
// RabbitTemplate: goes through exchange + routing key (AMQP 0-9-1).
rabbitTemplate.convertAndSend(
        "audit.events.x", "audit.event", "OrderCreated:ORD-42");
```

With the native stream client:

```java
import org.springframework.amqp.rabbit.stream.RabbitStreamTemplate;

// Given a valid Environment and stream name for RabbitStreamTemplate.
RabbitStreamTemplate streamTemplate =
        new RabbitStreamTemplate(environment, "audit.events.stream");

streamTemplate.convertAndSend("OrderCreated:ORD-42")
        .thenAccept(confirmed -> {
            if (!confirmed) {
                // Record publish failure and perform controlled retry.
            }
        });
```

`RabbitStreamTemplate` targets a **stream name** and returns an asynchronous result (such as `CompletableFuture<Boolean>`). When managing it as an application bean, govern the template and `Environment` lifecycles, handle publisher confirms, retries/idempotency, and connection errors. Never assume a message is replayable merely because `convertAndSend` was invoked; it also depends on publish success and subsequent retention.

## 6. Setting Retention with RabbitMQ Policies

For live systems, **RabbitMQ policies** are often more flexible than hardcoding retention in Java:

- Retention limits can be updated across groups of streams by pattern without redeploying code.
- Retention age or size can be lowered urgently when disks fill up.
- Limits can be raised to extend the replay window **for data still present**.
- Segments already deleted by retention cannot be resurrected.

RabbitMQ lets policies configure both `max-age` and `max-length-bytes`. **Policy retention takes precedence over matching queue-argument retention** when both are set; always inspect effective policies on the broker before assuming Java configuration is what applies.

### 6.1. Bash Shell Example

Run these commands only in a lab environment or after agreeing on retention changes for a real stream:

```bash
# Vhost /, matching only the exact stream audit.events.stream.
rabbitmqctl set_policy -p / --apply-to streams \
  audit-retention '^audit[.]events[.]stream$' \
  '{"max-age":"7D","max-length-bytes":10737418240}'

# Inspect policies in the virtual host.
rabbitmqctl list_policies -p /

# To remove the lab policy when done:
rabbitmqctl clear_policy -p / audit-retention
```

`--apply-to streams` scopes the policy to streams instead of accidentally matching classic/quorum queues. Anchoring the regex `^...$` avoids unintentionally altering other streams. In the RabbitMQ Management UI, verify the matched policy and effective arguments in the **target vhost**.

**Shell note:** The snippet uses Bash syntax. PowerShell and `cmd.exe` quote-escape JSON differently; on Windows, follow RabbitMQ CLI quoting docs or use the Management UI/HTTP API rather than copying Bash quotes verbatim.

### 6.2. What Can Be Changed on a Running Stream?

| Property | Changeable at runtime via policy? | Caveats |
| --- | --- | --- |
| `max-age` | Yes | May trigger deletion of qualifying older segments; cannot restore purged data |
| `max-length-bytes` | Yes | Lowering the limit shrinks history; not an instant per-byte disk cap |
| `x-stream-max-segment-size-bytes` | Can be set at creation | On an existing stream, changing policy **does not guarantee** changing segment size |
| `x-queue-type=stream` | No | Queue type is fixed at creation; migrating requires a new stream |
| Stream exchanges/bindings | Managed via AMQP administration | Retention policies do not create exchanges or bindings |

**Never edit `x-max-age` in Java code and treat declaration-mismatch errors as a runtime update mechanism.** For operational retention adjustments, manage broker policies and monitor which effective config is active.

## 7. How Retention Affects Offsets and Replayability

RabbitMQ Streams use **offsets** to denote positions in the log. Consumers can start from the earliest retained data, the tail, a specific offset, or a timestamp (depending on client/protocol).

```mermaid
flowchart LR
    A["Purged by retention<br/>offsets 0–999"] -.-> B["Earliest remaining<br/>offset 1000"]
    B --> C["offsets 1001…4999"]
    C --> D["Current last<br/>offset 5000"]
    L["Slow consumer<br/>saved offset 450"] -.->|"451–999 no longer exist"| B
    R["Replay consumer"] -->|"Reads from first available"| B
```

Once the broker purges old segments:

- Log offsets **do not renumber back to 0**; “first” now points to the earliest remaining offset.
- A consumer requesting an offset already purged by retention may be **clamped** to available data (per protocol/offset rules); this **never restores deleted messages**.
- Data lost to retention can leave a slow consumer **unable to catch up** even if its offset was durably stored.
- Reading from a timestamp older than retained history cannot recover purged events either.

### 7.1. Native Consumer Reading from Earliest Retained Data

RabbitMQ Stream Java Client example (requires `Environment`):

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;

Consumer replayConsumer = environment.consumerBuilder()
        .stream("audit.events.stream")
        .offset(OffsetSpecification.first())
        .messageHandler((context, message) -> {
            long offset = context.offset();
            // Process message and record checkpoint per app policy.
            System.out.println("Read stream offset " + offset);
        })
        .build();

// Close when consumption is no longer needed:
// replayConsumer.close();
```

`OffsetSpecification.first()` means the **earliest message still accessible at read time**, not the first message ever published since the stream was created. If your system needs audit history **beyond retention**, copy data to long-term storage or an archival store outside RabbitMQ.

### 7.2. A Stored Offset Is Not a Data-Retention Guarantee

The RabbitMQ Stream Java Client supports server-side offset tracking for named consumers. Offset tracking lets consumers resume where they left off, yet **the broker will not hold expired segments just because a consumer has not read them yet**.

Suppose a consumer must process every event to keep reports up to date:

```text
T0: Consumer processed up to offset 500.
T1: Consumer stops for 2 days.
T2: Traffic spikes; size retention deletes segments through offset 799.
T3: Consumer restarts, requesting offset 501.
T4: Can only read history starting at the earliest remaining offset.
```

That creates a **data gap**. The application must detect gaps between its expected checkpoint and the earliest retained offset, and **rebuild from snapshots or primary sources**, flag reconciliation, or raise alerts rather than silently pretending the consumer caught up.

### 7.3. Retention and ACKs Differ Fundamentally

With standard queues, ACKs tell the broker to delete processed deliveries. With streams, messages persist until retention drops segments, even after consumers have read them. Over AMQP 0-9-1, ACKs while consuming a stream relate to **credit/flow control**; in the native Stream Java Client, offset tracking and consumer credits have their own APIs.

Never use `basicAck` on a stream expecting to “clear space in the log,” and never assume `storeOffset()` blocks the broker from applying retention.

## 8. Sizing Retention from Product Needs and Real Capacity

Suppose a system emits audit events at an average rate of `r` bytes/sec and wants to retain `T` seconds of history. A rough single-replica raw size estimate is:

\[
S_{\mathrm{estimated}} \approx r \times T
\]

For example, an app writing an average of **20 MiB/minute**:

```text
20 MiB/min × 60 min × 24 hr = 28,800 MiB/day
                            ≈ 28.125 GiB/day

Retaining ~7 days:
28.125 GiB/day × 7 = 196.875 GiB raw data
```

This is only a **raw payload/log estimate**—it excludes segment overhead, indexes, metadata, payload growth, and cluster replicas. Setting `max-length-bytes = 10 GiB` on that workload would shrink the history window to far less than seven days.

### 8.1. A Formula for Choosing Limits

For realistic capacity planning:

1. Measure write rate in bytes/sec at **average and P95/P99** over time, not just message counts.
2. Decide how many hours/days are truly required for replay and reconciliation.
3. Estimate `r × T`, adding headroom for bursts, segment overhead, and recovery time.
4. Set `max-length-bytes` generously enough for the target window; if disk budgets are tight, **document** that history may shrink.
5. Account for **replica count** and total streams per node; cluster disk budget does not equal one stream's limit.
6. Plan external snapshots/archives if compliance or business rules demand retention beyond stream limits.

### 8.2. Design Scenarios

| Scenario | Starting configuration to evaluate | Risk to manage |
| --- | --- | --- |
| Internal debug stream, short replay | `max-age=6h`, relatively small size limit | Data purged before engineers inspect it |
| Events serving weekly analytics | `max-age=7D` plus byte cap sized for peak traffic | During bursts, size cap triggers first and shortens retained days |
| Audit requiring multi-year retention | Short stream retention + long-term archive/snapshot | Streams should not be the sole store for multi-year compliance |
| Multiple consumers, one occasionally down for days | Retention strictly longer than max planned downtime plus buffer | Backlog exceeds retention; checkpoints do not preserve data |
| Heavy load on multi-partition super stream | Policies and budgets per partition stream | Total disk multiplies by partition count and replica factor |

A super stream consists of multiple partition streams; size retention **per underlying partition stream** and sum the total budget. Never mistake a 10 GiB per-partition limit for a 10 GiB cap across the **entire** super stream.

## 9. Operations: Monitoring Segments, Offsets, and Disk Usage

In production, monitor both **configured retention** and **retention outcomes**:

| Metric group | Question to answer |
| --- | --- |
| Effective policies/arguments | What `max-age` and `max-length-bytes` are active, and is a policy overriding arguments? |
| Actual disk usage | How much disk are the stream, replicas, and indexes/metadata consuming per node? |
| Segments | Are segment size and rollover rate allowing retention cleanup as expected? |
| First/last available offset | What is the actual remaining replay window? |
| Consumer offset/lag | How far is the slowest consumer from the head/tail, and is it nearing retention loss? |
| Publish/consume rates | Forecasting when size-based retention will shorten the replay window |
| Disk alarms / node health | Is retention aggressive enough to prevent disk pressure? |

Inspect stream stats and policies in the RabbitMQ Management UI under the target virtual host, or via the HTTP API, metrics, and CLI for your broker version. `rabbitmqctl list_queues` and `rabbitmqctl list_policies` help check metadata, while **earliest/latest offsets and history depth** should come from stream monitoring tools rather than reading `messages_ready` as for normal queues.

### Recommended Alerts

- **Free disk dropping fast** despite retention: check segment rollover, replication, and other streams sharing the node.
- **Consumer lag approaching retained history length**: consumer risks losing unread data as retention purges old segments.
- **Effective age/size differs from expectations**: verify applied policies, vhost, and queue argument equivalence.
- **Unbounded stream/partition creation**: per-stream retention does not cap the number of streams created.
- **Publisher timeouts/NACKs**: retention only cleans stored data; it does not replace publish confirmation guarantees.

## 10. Hands-On Lab: Time-Based and Size-Based Retention

### Setup

Prepare a RabbitMQ broker supporting stream queues. If using native `RabbitStreamTemplate` or native consumers, enable the RabbitMQ Stream plugin and configure connectivity to the stream protocol. If testing declaration/publishing purely over AMQP 0-9-1, use `RabbitAdmin`, `RabbitTemplate`, and a stream queue as in section 5.1.

To observe retention quickly, **use a dedicated lab stream** such as `lab.retention.stream`—never alter policies on production streams holding valuable data.

Example declaring a lab stream:

```java
@Bean
Queue retentionLabStream() {
    return QueueBuilder.durable("lab.retention.stream")
            .stream()
            .withArgument("x-max-age", "6h")
            .withArgument("x-max-length-bytes", 100_000_000L)
            .withArgument("x-stream-max-segment-size-bytes", 20_000_000)
            .build();
}
```

**Note:** If `Queue` and `QueueBuilder` are not imported in the snippet, add the imports from section 5.1. With a 100 MB lab stream and 20 MB segments, testing size retention requires publishing enough data to produce **multiple segments**; a handful of tiny messages will not trigger segment rollover. Do not send a single oversized message violating broker message-size limits as a shortcut.

### Experiment A — Without Consumers, the Stream Still Retains Data

1. Publish multiple messages with incrementing IDs into the lab stream.
2. With no consumer running, verify the broker keeps the log.
3. Start a native consumer from `OffsetSpecification.first()`; confirm it reads all older messages within retention.
4. Let it finish, then start another consumer from `first`; verify it re-reads the history. Processing by the first consumer did not delete the log.

### Experiment B — Triggering Size Retention

1. Publish batches large enough in payload and total bytes to exceed 100 MB **and roll over multiple segments**.
2. Watch segments close, byte counts climb, and qualifying oldest segments get removed.
3. Check the earliest available offset after retention; do not expect it to start at offset 0 of full history.
4. Compare actual broker disk usage against the 100 MB cap; explain the difference via active segments, metadata, and replication.

### Experiment C — Triggering Age Retention

1. Update the **lab stream's** policy to `"max-age":"30s"`; confirm the policy matches only the lab stream.
2. Publish batches spaced across intervals so **multiple closed segments** exist.
3. Observe old segments aging out as retention runs.
4. If deletion does not occur right at 30 seconds, inspect **rollover** and retention sweep timing; never assume retention is broken based on one message sitting inside the active segment.

### Experiment D — Both Limits Active Together

1. Set a policy with both `max-age=6h` and `max-length-bytes=100000000`.
2. Publish well over 100 MB within a few minutes.
3. Observe early stream data purged by size **before** six hours pass.
4. Start a consumer at an offset saved before retention ran; observe the gap and plan how the app must reconcile missing data.

### Experiment E — Removing Policy and Verifying Irreversibility

1. Remove the retention policy on the lab stream with `rabbitmqctl clear_policy` or the Management UI.
2. Confirm the policy is gone and declared/default queue arguments remain in effect.
3. Attempt to replay from a purged offset; deleted messages **never come back** after raising the limit.
4. Delete the lab stream **only once you are sure no needed data remains**, avoiding accidental removal of shared resources.

## 11. Common Misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| “Consumer ACK deletes the message on a stream.” | Streams are non-destructive logs | Data is removed only by retention/operational policy or deleting the stream |
| “`max-age=7D` guarantees always replaying 7 full days.” | Size caps can trigger earlier; retention works per segment | Actual retained duration is the window surviving **both** conditions |
| “Messages vanish at the exact 7-day mark.” | Segments must qualify and rollover/cleanup runs periodically | Treat age as an approximate upper target and monitor segments |
| “`max-length-bytes=10GiB` strictly caps disk at 10 GiB.” | Cleanup is not byte-exact; replicas and metadata also consume disk | Budget disk headroom per node and replica |
| “Making segments tiny is always better.” | Increases file count and metadata/I/O overhead | Tune from measurements balancing granularity and cost |
| “Offset tracking makes RabbitMQ hold unread messages.” | Retention does not wait for slow consumers | Monitor lag; design snapshots, rebuilds, or archives |
| “A new policy recovers already-deleted segments.” | Retention permanently deletes older data | Raising limits only affects data **not yet deleted** |
| “Convert a queue type to stream via policy.” | Queue type is fixed at declaration time | Create a new stream and migrate when changing types |
| “Stream retention is just classic queue `x-message-ttl`.” | Different mechanism and semantics | Use `x-max-age`/`x-max-length-bytes` for streams |
| “`RabbitAdmin` creates streams even without an AMQP connection.” | Auto-declaration depends on AMQP connection lifecycle | Use `StreamAdmin` when apps use only the native stream protocol |

## 12. Self-Check Questions

1. Why does a RabbitMQ Stream need retention even when consumers have read and ACKed messages?
2. How do `x-max-age` and `x-max-length-bytes` differ in what triggers data removal? When both are enabled, why can history be shorter than the configured age?
3. Why does the broker delete whole **segments** instead of individual messages past the age limit? Which setting adjusts segment size?
4. Does `max-length-bytes=10GiB` guarantee disk usage never exceeds 10 GiB? Analyze the case of an active segment and multi-replica streams.
5. Contrast `x-max-age="7D"` with a standard queue's `x-message-ttl`.
6. When should you use `QueueBuilder.stream()` + `RabbitAdmin` vs. `StreamAdmin` + native `Environment`?
7. If Java declares `x-max-age=7D` while a RabbitMQ policy sets `max-age=6h`, which value governs stream retention?
8. Why does changing `x-stream-max-segment-size-bytes` via policy after a stream exists not necessarily change actual segment size?
9. A consumer saved offset 500, but on restart the earliest available offset is 800. How should the application react instead of pretending 501–799 were processed?
10. Estimate disk space needed to retain 7 days given average and peak traffic, then explain how to choose age limit, size limit, and disk headroom.
11. For a super stream with six partitions and three replicas per partition, why can't a **single partition's** byte limit represent the whole system's disk budget?
12. Propose metrics and alerts that confirm retention behaves properly and consumers are not falling behind the remaining window.

**Key Takeaway:** RabbitMQ Streams keep messages in an append-only log for replay; **reading/ACKing does not delete messages**. `x-max-age` bounds age, `x-max-length-bytes` bounds size, and both can work together. Because the broker **deletes old segments**, cleanup is never exact to the single message or byte. When operating with Spring AMQP, configure retention via `QueueBuilder.stream()` or `StreamAdmin`, use policies for flexible runtime tuning, and continuously monitor **earliest available offset, consumer lag, segment rollover, and disk headroom** to prevent unexpected history loss.

### Official References

- [RabbitMQ — Streams and Super Streams: Data Retention](https://www.rabbitmq.com/docs/streams#retention): `x-max-age`, `x-max-length-bytes`, segments, and retention behavior.
- [RabbitMQ — Configurable Limits](https://www.rabbitmq.com/docs/limits): stream limits vs. queue limits.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): applying and updating policies for streams.
- [RabbitMQ Stream Java Client](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): `Environment`, `StreamCreator`, `ByteCapacity`, offsets, and segment-size effects.
- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): `QueueBuilder.stream`, `RabbitAdmin`, `StreamAdmin`, `RabbitStreamTemplate`, and `StreamListenerContainer`.
