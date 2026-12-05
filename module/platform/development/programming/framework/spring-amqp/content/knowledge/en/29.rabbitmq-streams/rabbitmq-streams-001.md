# When to Use a Stream Instead of a Standard Consuming Queue

In systems built with **RabbitMQ and Spring AMQP**, standard queues work very well for asynchronous work distribution: a producer sends a message through an exchange, the broker routes it to a queue, and a `@RabbitListener` receives, processes, and ACKs it. However, some workloads require keeping **event history** after processing finishes, allowing multiple applications to re-read data, or rebuilding an aggregation table after an incident. In those cases, **RabbitMQ Streams** are worth considering.

The deciding point is not simply that “a stream is faster than a queue.” **Standard queues serve the delivery of work that needs to be completed; streams serve storing and re-reading an event sequence by offset.** The two models differ in data lifecycle, ACK/checkpointing, consumer scaling, and error handling.

This lesson belongs to the **RabbitMQ Streams** chapter of the **SPRING_AMQP** module. We will distinguish classic/quorum queues from streams, identify when replay, retention, multiple consumer groups, and event ordering are needed, and then connect those concepts to `RabbitTemplate`, `@RabbitListener`, exchanges, bindings, and Spring AMQP's stream-native integration.

## 1. Work Queues vs. Event Logs

Suppose an e-commerce system produces `OrderCreated`, `OrderPaid`, and `OrderShipped` events.

**With a standard consuming queue**, consumer instances registered on the same queue act as **competing consumers**: each message is delivered to one consumer at a time. When the consumer finishes processing and the broker records the ACK, the message leaves the queue. If the consumer loses its connection before ACKing, the broker can redeliver the message. To give another business group a copy of the same event, you typically create a separate queue and bind it to the exchange.

**With a stream**, the broker stores messages as records in an **append-only log**. Each record has a position called an **offset**. Consumers read by offset, track their own progress, and can re-read from an earlier position as long as the data remains within the retention window (*retention*). Reading a record **does not remove it** from the stream.

~~~mermaid
flowchart TB
    subgraph Q["Standard Queue"]
        P1["Producer"] --> EX1["Exchange"]
        EX1 --> W["orders.work.q"]
        W --> WA["Worker A"]
        W --> WB["Worker B"]
        WA --> ACK["ACK: work completed"]
        WB --> ACK
    end
    subgraph S["RabbitMQ Stream"]
        P2["Event producer"] --> ST["Stream: offsets 0, 1, 2, 3..."]
        ST --> CA["Projection: offset 100"]
        ST --> CB["Analytics: offset 80"]
        ST --> CC["Audit: history replay"]
    end
~~~

In the queue model, Worker A and B **split** the work between them. In the stream model, Projection, Analytics, and Audit have **independent read progress** over the same data source, so all of them can read the exact same event.

### Core Comparison

| Question | Classic/quorum queue | RabbitMQ stream |
|---|---|---|
| Does the message remain after a successful ACK? | Typically **no** | **Yes**, until retention cleans up the data |
| Read position | Broker tracks unACKed deliveries | Consumer tracks **offset/checkpoint** |
| Re-reading processed messages? | Cannot replay from the queue itself after deletion | Yes, if the offset is still within retention |
| Multiple instances on one queue | Split deliveries across competing consumers | Independent consumers can all read the same record |
| Multiple applications receiving the event | One queue/binding per application | Multiple readers on one stream, each with its own progress |
| Capacity management | ACK, TTL, queue length, and appropriate policies | Retention by **time and/or size** |
| Retry on failure | ACK/NACK, requeue, DLX, and retry queues | Reader-side retry, checkpointing, quarantining failed records |
| Primary goal | Distributing tasks, commands, and jobs | Event log, replay, multiple readers, continuous data |
| Common Spring AMQP API | `RabbitTemplate`, `@RabbitListener` | `spring-rabbit-stream` integration for the Stream Protocol |

**A quorum queue is not a stream.** A quorum queue is a queue type with consensus-based replication that still uses standard queue delivery and ACK semantics. A stream uses a log that retains records so consumers can go back and read them.

## 2. When Should You Keep Standard Queues?

Queues remain a strong choice in the following scenarios:

- **One job needs one worker to execute it:** generating a PDF, sending an email, processing an image, or calling a partner API.
- **Competing consumers:** multiple `@RabbitListener` instances share load, and after successful processing there is no need to re-read old jobs.
- **Per-delivery retry and dead-lettering:** NACK, requeue, DLX, TTL-based retry queues, and parking-lot queues are well-established patterns.
- **Request/reply:** one request expects one result, using correlation IDs and reply queues.
- **Short-term backlog:** you need prefetch, concurrency, ACKs, and redelivery when a worker dies, without keeping ACKed history.

Example:

~~~text
POST /orders
    |
RabbitTemplate -> billing.requests.x -> billing.jobs.q
                                           |
                                 @RabbitListener workers
                                           |
                              Invoice created successfully -> ACK
~~~

Once the invoice has been created, keeping every invoice-creation request message for days usually adds no value. A stream would introduce unnecessary offset and retention management overhead that does not serve this goal.

If **multiple applications** want to receive the same event but **do not need replay**, an exchange with multiple queues still works well:

~~~text
orders.events.x
    |-- billing.events.q
    |-- inventory.events.q
    +-- notification.events.q
~~~

Each queue has its own ACK and retry handling. Having three types of consumers **does not automatically require a stream**; the real question is whether old data needs to be re-read after it has already been processed.

## 3. Signs You Should Choose RabbitMQ Streams

### 3.1. Needing Replay to Rebuild State

Suppose `sales_summary` is updated from order events. When a calculation bug is discovered, you want to fix the code and **replay 30 days of events** to build a new table.

With a queue where messages are already ACKed, the old data is no longer in the queue to replay. With a stream that has adequate retention, a new consumer can start from an earlier offset and rebuild the projection without requiring producers to re-emit the entire history.

~~~mermaid
flowchart LR
    P["Orders service"] --> ST["orders.events.stream"]
    ST --> LIVE["Projection v1: continue reading"]
    ST --> NEW["Projection v2: replay from old offset"]
    ST --> AUD["Audit: query history"]
~~~

**Limitation:** replay only covers data **still present in the stream**. If retention is 7 days, you cannot rebuild 1 year of history that has already been purged. For long-term audit needs, a separate archive store is usually required.

### 3.2. Multiple Independent Consumers with Different Progress

For example: a search service updates its index quickly; an analytics service runs slowly; a fraud detection service needs to re-scan data from the day a new model was deployed. These groups do not want fast consumers to delete data before slow consumers have a chance to read it. A stream fits well when each group manages its own offset and accepts a shared retention policy.

### 3.3. Events Valuable Beyond a Single Processing Pass

`OrderPaid`, `InventoryAdjusted`, or `AccountBalanceChanged` describe **facts that occurred**. They can serve multiple existing applications or new ones deployed later. In contrast, `SendEmailNow` or `GenerateReportJob` are **work commands**, which are usually better suited to queues.

### 3.4. Continuous, High-Throughput Data

Streams are designed for sequential append/read operations and can fit telemetry, clickstreams, and event pipelines well. However, “high throughput” alone **is not enough to prove a stream is better**: you must benchmark with realistic message sizes, durability, replication, producer/consumer counts, network bandwidth, disk I/O, batching, and latency requirements.

## 4. Offset, Checkpoint, and Retention: The Deciding Trio

### 4.1. An Offset Is a Position Within One Stream

An offset represents the position the broker assigns to a record. A consumer can start from the beginning of retained data, a specific position, or the tail of the log according to the capabilities of the stream client.

~~~text
Stream:
    offset:     100   101   102   103   104   105
    event:       A     B     C     D     E     F

Projection: processed up to offset 103
Analytics:  processed up to offset 101

After restart:
    Projection resumes from 104
    Analytics resumes from 102
~~~

An offset **is not a business event ID** and **is not a global sequence across multiple streams**. When data is split across multiple partitions, each partition has its own offsets. Business ordering by `orderId` still requires an event version assigned at the source.

### 4.2. Checkpointing Must Follow the Business Side Effect

Suppose a consumer needs to process the record at offset 104 and update a database. If it **saves checkpoint 104 before the database commits** and crashes partway through, the next startup could skip 104 even though the business write never succeeded.

~~~mermaid
sequenceDiagram
    participant S as Stream
    participant C as Consumer
    participant DB as Database
    participant O as Offset store
    S->>C: Record offset 104
    C->>DB: Write business state and dedup marker
    DB-->>C: COMMIT
    C->>O: Save checkpoint 104
    Note over C,O: Crash before checkpoint can re-read 104
~~~

Common execution order:

1. Read the record containing `eventId` and its offset.
2. Within a database transaction, write the business effect and a completion marker keyed by `eventId`.
3. Commit the database transaction first.
4. After the commit, save the offset/checkpoint so the next run can resume.

Crashing after the DB commit but before the checkpoint still causes **re-reading**. Therefore, controlling offsets alone does not guarantee an *exactly-once business effect*. You need an **idempotent** consumer backed by a unique constraint, such as `(consumer_name, event_id)`.

### 4.3. Retention Does Not Wait for Slow Consumers

Streams retain data according to policies such as **time**, **size**, or a combination of both. The broker cleans up data by **segment**, so actual deletion timing or byte boundaries may not be exact to the second or individual message.

**A slow consumer can lose its read position** if the segment containing the required offset has already been deleted, even if the consumer has not finished processing it. Unlike a standard queue, stream retention is **independent** of read progress.

~~~text
Stream retention: 3 days
Analytics offline: 5 days

On restart, the checkpointed offset may no longer exist in the stream.
=> Must recover via snapshot, another storage system,
   or a clearly defined reset/restart policy.
~~~

Measure **consumer lag**, the age of the oldest retained record, and the data ingestion rate. If you need 30 days of replay, do not just configure 30-day retention and assume it is enough: size limits, concurrent policies, segments, and actual data volume all affect how long data stays available.

## 5. Ordering and Consumer Scaling

### 5.1. Log Order Is Not Automatically Business Order

The broker writes records into a stream in a log order that consumers can read via offsets. However, **multiple producers using different connections/channels** can emit events out of order: `OrderPaid(v2)` may arrive before `OrderCreated(v1)` even though v1 was created first in business logic. An offset reflects **actual write order in the stream**, not a guarantee of correct business version order.

Even when records are read strictly by offset, an application using an asynchronous executor might finish offset 102 before 101. If strict ordering by `orderId` is truly required, you must use a consistent partition key, version checks, sequential processing within the appropriate partition, and a recovery strategy for missing versions.

### 5.2. Independent Consumers Are Not Competing Consumers

With a queue, adding workers to one queue splits deliveries and increases parallelism. With a stream, starting additional **independent** consumers can cause each consumer to read every record. If you want multiple workers to **partition** data by key, you need an appropriate partitioning and assignment model.

**Super streams** are RabbitMQ's mechanism for organizing a data flow into multiple streams/partitions to scale. Producers route by key; consumers can be assigned partitions through client/application-side coordination. This preserves ordering *within a partition* while processing across multiple partitions in parallel.

~~~mermaid
flowchart TB
    P["Multiple producers"] --> HASH["partition by orderId"]
    HASH --> S0["events.partition.0"]
    HASH --> S1["events.partition.1"]
    HASH --> S2["events.partition.2"]
    S0 --> C0["Worker owning P0"]
    S1 --> C1["Worker owning P1"]
    S2 --> C2["Worker owning P2"]
    C0 --> DB["Projection database"]
    C1 --> DB
    C2 --> DB
~~~

Do not assume `concurrency=8` on a standard AMQP listener is equivalent to “8 workers sharding a stream.” When scaling, verify the partition count, routing key, consumer assignment mechanism, checkpointing, and whether a failing record blocks a partition. Changing the partition count can also alter key routing and affect ordering.

## 6. Spring AMQP: Choosing the Right Protocol and API

RabbitMQ can expose a stream over **AMQP 0-9-1** as a stream queue, and also provides the dedicated **RabbitMQ Stream Protocol** to unlock stream-native capabilities. Although it is the same stream resource on the broker, the APIs and offset-tracking behavior differ.

| Approach | API in Java/Spring | Best for | Notes |
|---|---|---|---|
| Classic/quorum queue | `RabbitTemplate`, `@RabbitListener`, SMLC/DMLC | Jobs/commands, retries, DLQ | ACK/NACK, prefetch, concurrency |
| Stream queue via AMQP 0-9-1 | `RabbitTemplate` publish, AMQP consumer with appropriate arguments | Existing AMQP integration using partial stream features | Choose read offset and prefetch as required by stream queues |
| Stream Protocol | RabbitMQ Java Stream client, `spring-rabbit-stream` module | Replay, stream producer/consumer, offsets | Environment, `RabbitStreamTemplate`, `StreamListenerContainer`, checkpoints |

**`RabbitTemplate` does not automatically switch to the Stream Protocol** just because a routing key leads to a stream queue. It continues publishing over AMQP 0-9-1. Likewise, a standard `@RabbitListener` does not automatically provide the offset/checkpoint model of the stream-native client. When using the Stream Protocol, you need the corresponding Spring AMQP library and listener container.

### 6.1. Declaring a Stream Queue with Spring AMQP

Example declaring a stream queue, exchange, and binding:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AuditStreamTopology {
    @Bean
    DirectExchange auditEventsExchange() {
        return new DirectExchange("audit.events.x", true, false);
    }

    @Bean
    Queue auditEventsStream() {
        return QueueBuilder.durable("audit.events.stream")
                .withArgument("x-queue-type", "stream")
                .withArgument("x-max-age", "7D")
                .build();
    }

    @Bean
    Binding auditEventsBinding(
            @Qualifier("auditEventsStream") Queue stream,
            @Qualifier("auditEventsExchange") DirectExchange exchange) {
        return BindingBuilder.bind(stream)
                .to(exchange)
                .with("audit.created");
    }
}
~~~

An AMQP publisher can continue sending through the exchange:

~~~java
// RabbitTemplate uses AMQP 0-9-1 and can route to a stream queue.
rabbitTemplate.convertAndSend(
        "audit.events.x",
        "audit.created",
        new AuditCreated(eventId, aggregateId, payload));
~~~

This example assumes the application has configured a `MessageConverter` for `AuditCreated`. The broker must have stream support, permissions, and matching topology enabled. For the Stream Protocol, the typical listener port is **5552**, depending on deployment configuration.

**Do not convert a classic queue into a stream in place by changing `x-queue-type` and redeclaring with the same name.** Queue type is immutable; plan to create a new resource, migrate producers/consumers, and drain remaining messages from the old queue. Retention arguments must also be managed consistently to avoid conflicting queue declarations.

### 6.2. Stream-Native Integration via Spring

For the Stream Protocol, Spring AMQP's `spring-rabbit-stream` module provides integration components built on top of the RabbitMQ Java Stream client:

- `com.rabbitmq.stream.Environment`: connects to the broker and configures the stream client.
- `RabbitStreamTemplate`: sends records to a stream.
- `StreamListenerContainer` and the corresponding listener adapter/factory: consume stream records.
- Stream client offset mechanisms: choose starting read positions, track checkpoints, and recover consumers.

Example declaring an environment and producer template:

~~~java
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;

@Configuration
public class NativeStreamConfiguration {
    @Bean(destroyMethod = "close")
    Environment streamEnvironment() {
        return Environment.builder()
                .host("localhost")
                .port(5552)
                .build();
    }

    @Bean
    RabbitStreamTemplate auditStreamTemplate(Environment environment) {
        return new RabbitStreamTemplate(environment, "audit.events.stream");
    }
}
~~~

This illustrates producer configuration and does not include stream deployment workflows or consumers. `spring-rabbit-stream`, the RabbitMQ Stream Java client, and Spring AMQP must be compatible versions; in production, externalize endpoints, TLS, and credentials outside source code. Exact publish and offset-tracking APIs must match the library version your application uses.

For consumers, the safe pattern can be expressed in **pseudocode**:

~~~text
consumer = openStreamConsumer(
    stream = "audit.events.stream",
    consumerName = "audit-projection-v2",
    startOffset = checkpointOrFirstAvailable()
)

onRecord(record, offset):
    beginDbTransaction()
    if not inbox.exists(record.eventId):
        applyBusinessEffect(record)
        inbox.insert(record.eventId)
    commitDbTransaction()

    storeCheckpoint(offset)  // Only after DB commit.
~~~

In real implementations, you must also handle checkpoint write failures, duplicate events, offsets removed by retention, and multiple workers sharing a partition. A new consumer can start from the first available offset; a regularly running consumer should resume from its saved progress.

## 7. Publisher Confirms and At-Least-Once Are Still Required

For standard queues, Spring AMQP supports publisher confirms and returns to track whether a publish was processed by the broker and routed to a queue. Stream-native producers also have their own **publish confirmation** mechanism. Both must handle connection drops before a result arrives.

~~~text
T1  Producer sends eventId=e102
T2  Broker writes record e102 to stream at offset 500
T3  Broker sends publish confirmation
T4  Connection drops before producer receives confirmation
T5  Producer retries e102
T6  Stream may now contain a second e102 record
~~~

**Not receiving a confirm does not prove the broker failed to write the record.** RabbitMQ Streams can support publisher-side deduplication using a producer name and publishing ID when the Stream Protocol's deduplication capability/configuration is used properly, but that does not guarantee every downstream business effect happens only once. Keeping `eventId` stable across retries and deduplicating on the consumer remain essential.

In particular, if an application **writes to a database and then emits an event**, use a **transactional outbox** to persist the intent to publish reliably:

~~~mermaid
flowchart LR
    API["Order service"] --> TX["DB transaction"]
    TX --> ORD["orders"]
    TX --> OB["outbox_events"]
    OB --> REL["Publisher relay"]
    REL --> ST["RabbitMQ Stream"]
    ST --> P["Projection consumer"]
    ST --> A["Analytics consumer"]
    REL -->|"Publish confirmed"| SENT["Mark outbox SENT"]
    REL -->|"Unknown outcome"| RETRY["Keep event, retry"]
~~~

The outbox guarantees that business data and the **intent to emit an event** commit in the same SQL transaction. The relay publishes to the stream and marks the row as sent after confirmation. If the relay crashes after publishing but before updating the outbox, the record may be published again. Consumers must enforce idempotency by `eventId`.

Spring `RabbitTemplate` over AMQP 0-9-1 and `RabbitStreamTemplate` over the Stream Protocol have different send and confirmation APIs. When migrating, rewrite how publisher results are tracked based on the actual protocol; do not assume the two APIs share identical callbacks.

## 8. Retries, Poison Events, and Checkpoints Differ from Queue NACKs

With standard queues, the familiar failure flow is:

~~~text
@RabbitListener fails
  -> NACK/reject
  -> DLX + retry queue with TTL
  -> back to work queue
  -> max attempts exceeded: parking-lot queue
~~~

With a stream, the record remains in the log even after a consumer reads it. Instead of “NACKing to push the message back onto a queue,” the reader must decide whether to **reprocess the record, halt progress, or quarantine it and advance the checkpoint**.

| Policy | How it works | Pros | Risks |
|---|---|---|---|
| Stop on failing record | Do not advance checkpoint; retry with backoff | Preserves strict partition ordering | One poison event blocks subsequent records |
| Bounded in-reader retries | Retry transient errors a fixed number of times | Simple for errors that recover quickly | Increases lag; does not solve permanent errors |
| Quarantine then checkpoint | Persist failure durably, wait for confirmation, then advance progress | Does not block the entire stream | May break business ordering; requires replay plan |
| Persist failed record to DB with separate worker | Store payload/metadata and status for remediation | Clear auditing and traceability | Adds infrastructure, code, and operational tooling |

**Do not advance a checkpoint past an unprocessed or unquarantined record**, unless it is an explicitly documented business decision. If offset 100 fails and you checkpoint 120, a restart can skip offsets 100–119 with no automatic recovery.

Example quarantine flow:

~~~mermaid
flowchart TB
    R["Read offset 200"] --> OK{"Processed successfully?"}
    OK -->|Yes| TX["Commit DB"]
    TX --> CP["Checkpoint offset 200"]
    OK -->|No| RET{"Retries remaining?"}
    RET -->|Yes| DELAY["Backoff and retry offset 200"]
    DELAY --> OK
    RET -->|Exhausted| PARK["Publish/store in durable quarantine"]
    PARK --> CONF{"Storage confirmed?"}
    CONF -->|Yes and policy allows skip| CP
    CONF -->|No| HOLD["Hold progress, alert"]
~~~

For systems that must process **every version of an aggregate** in exact order, quarantining offset 200 and continuing with 201 can violate business ordering. You need version guards or per-key pause/buffering mechanisms. If progress halts for too long, retention may purge the record before it is resolved; configure alerts well before expiration thresholds.

**A standard queue's dead-letter exchange does not automatically replace error handling for a stream-native consumer.** To send a record to a parking queue, the application must explicitly publish it via `RabbitTemplate` or an appropriate API, wait for confirmation, and only then advance the checkpoint.

## 9. Operational Costs and Limits of RabbitMQ Streams

Streams provide replay and multiple readers, at the cost of additional operational overhead:

1. **Storage capacity:** records stay on disk until retention purges them, even after all consumers have processed them. Estimate storage using events/sec × bytes/event × retention duration × replication factor, plus overhead and headroom.
2. **Consumer lag:** a slow reader can lose the ability to replay due to retention. Monitor the gap between the latest offset and each checkpoint, as well as the age of the oldest retained record.
3. **Checkpointing:** requires stable consumer names, clear restart policies, controlled offset resets, and recovery procedures when an offset has been purged.
4. **Replication and recovery:** consider node fault tolerance, disk I/O, cluster topology, and disaster recovery. A stream does not replace backups.
5. **Scaling and ordering:** super streams/partitioning increase parallelism but require stable key routing, assignment management, ordering guarantees, and retry handling.
6. **Poison events:** one bad record can stall an entire partition. You need backoff, quarantine, and intervention runbooks.
7. **Schema evolution:** replay can surface records emitted by much older application versions. Consumers must maintain appropriate versioning and backward compatibility.
8. **Security and retention:** longer history means sensitive data persists longer; enforce read permissions, data masking, and policy-compliant retention.

A stream is not an infinite archive. If you need multi-year history or ad-hoc attribute queries, consider adding a data lake, object storage, or dedicated query database rather than placing the entire burden on the stream broker.

## 10. Decision Matrix: Queue or Stream?

| Scenario | Starting choice | Reason |
|---|---|---|
| Dispatching a PDF generation job to one worker | **Classic/quorum queue** | Competing consumers, ACKs, and DLQs fit naturally |
| Email sending command with delayed retries | **Standard queue** | Retry/backoff and parking-lot queues are straightforward |
| `OrderPaid` needing replay to build a new projection | **Stream** | Can re-read while still within retention |
| Multiple services receiving events without needing replay | **Exchange + multiple queues** remains reasonable | Independent fan-out and ACKs without a shared log |
| Multiple analytics groups with independent progress | **Stream** | Each group reads at its own offset |
| Continuous high-throughput telemetry | **Consider stream, benchmark** | Suits continuous append/read; verify with real measurements |
| Ensuring a DB side effect happens only once | **Both require idempotency** | Replay, redelivery, and duplicates can still occur |
| Ordering by `accountId` alongside horizontal scaling | **Partitioned stream or sharded queues** | Both require key-based routing and version checks |
| Immutable history legally required for years | **Dedicated long-term storage** | Stream retention is not an infinite compliance archive |
| Both event history and tasks needing ACK/retry | **Combine queues + streams** | Each workload gets appropriate semantics |

### Combining Queues and Streams

~~~mermaid
flowchart LR
    API["Order API"] --> DB["Orders DB + outbox"]
    DB --> REL["Outbox relay"]
    REL --> ST["orders.events.stream"]
    ST --> ANA["Analytics / replay"]
    ST --> PROJ["Projection / replay"]
    ST --> ADAPT["Event-to-job adapter"]
    ADAPT --> EX["jobs.exchange"]
    EX --> Q["emails.jobs.q"]
    Q --> WORK["Email workers + ACK / DLQ"]
~~~

Event history lives in the stream, while email-sending commands flow through a queue. The component translating events into jobs must preserve a consistent `eventId`/idempotency key; if it replays an old record and unconditionally creates a new job, users could receive duplicate emails.

## 11. Hands-On Verification of Differences

Use a real RabbitMQ instance in an integration environment with one standard queue and one stream queue. Log `eventId`, offset, receive timestamp, and processing outcome.

### Experiment A: ACK and Replay

1. Publish `e1`, `e2`, and `e3` to both the standard queue and the stream.
2. Have the queue consumer receive, process, and ACK all three messages. Verify that completed messages leave the queue.
3. Have the stream consumer read all three records and save its checkpoint.
4. Start a **new** stream consumer from the earliest available offset. Verify it can still read all three records as long as retention has not purged them.

### Experiment B: Two Independent Readers

1. Create two stream consumers with distinct identities/progress.
2. Let A read fast; keep B slow or paused.
3. Observe A advancing far ahead of B while B can still read older records within retention.
4. In a test environment, lower retention and observe what happens when B's offset is no longer available.

### Experiment C: Crash Before Checkpoint

1. Have the reader pull record `e101` and commit the business write to the DB.
2. Stop the reader **before writing the checkpoint**.
3. Restart it; the record may be delivered again.
4. Verify that a unique key `(consumer_name, event_id)` prevents applying the business effect a second time.

### Experiment D: Poison Event and Ordering

1. Publish versions 1, 2, and 3 for the same `orderId`.
2. Make version 2 fail continuously and observe the reader halting, retrying, or quarantining per policy.
3. Verify version 3 is not applied in violation of ordering rules.
4. Recover version 2 and check the checkpoint and subsequent read progress.

| What to measure | Standard queue | Stream |
|---|---|---|
| Backlog | `ready`, `unacked`, and DLQ | Offset lag, checkpoint, and retained segments |
| Progress | ACK/redelivery | Per-consumer offset/checkpoint |
| Latency | Publish to consumer ACK | Append to processing and checkpoint |
| Errors | NACK/requeue, DLX/parking | Reader retries, blocked checkpoint, quarantine |
| Duplicates | Redelivery when unACKed | Replay or duplicate publishes |
| Capacity | Queue depth and queued messages | Retention, disk usage, replication |

## 12. Common Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| “A stream is just a faster queue” | Streams have a different retention, log, and offset model than queues |
| “Reading from a stream deletes the record” | Records remain until retention cleans them up |
| “Streams guarantee exactly-once” | Publishes/consumes can duplicate; idempotency is still required |
| “Streams don't need quarantine” | Poison events still require controlled handling |
| “Adding more readers automatically splits work” | Independent readers can each read every record; partitioning/assignment is needed |
| “Retention waits for every slow consumer” | Retention can purge records not yet read by a consumer |
| “An offset is a global business sequence” | Offsets are per stream/partition and do not replace aggregate versions |
| “`RabbitTemplate` automatically uses the Stream Protocol” | `RabbitTemplate` still uses AMQP 0-9-1; stream-native has its own API |
| “Standard queues don't support fan-out” | An exchange can route to multiple queues |
| “A stream fully replaces an event store/database” | Streams lack general-purpose querying, indefinite retention, and business transactions |

## 13. Checklist Before Moving from Queues to Streams

1. **Do you truly need replay?** How far back must you re-read, and who will read it?
2. **Is the message a command or a past event?** One-off jobs usually fit queues better.
3. **How many independent reader groups exist?** Does each group need its own checkpoint and recovery policy?
4. **How strict is ordering?** Global across the log, per `orderId`, or unimportant?
5. **How are errors and checkpoints handled?** Bounded retries, partition pause, or quarantine?
6. **Can you tolerate duplicates?** Design event IDs, publisher confirms, and inbox idempotency.
7. **Have you sized retention and storage?** Measure record volume, lag, and retained data age.
8. **Which API fits?** Limited AMQP 0-9-1 usage or `spring-rabbit-stream` with the Stream Protocol?
9. **Do you need storage beyond retention?** Add archives, snapshots, or a data warehouse if needed.
10. **Have you benchmarked the actual workload?** Compare throughput, latency, replication, disk usage, and operational complexity.

**Conclusion:** Choose **standard queues** when the goal is dispatching a task to a worker, ACKing upon completion, and removing the message from the queue. Choose **RabbitMQ Streams** when event records have value beyond a single processing pass and require **retention, replay, offsets, and multiple independent readers**. Whichever model you choose, you still must design routing, publish confirmations, error handling, and idempotency. With Spring AMQP, pick the right AMQP or stream-native API and treat **checkpoint + retention** as part of your data contract, not merely configuration parameters.
