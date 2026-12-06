# Avoiding Misuse of Kafka as a Query Database or Scheduler

Apache Kafka is an event-streaming platform built around a distributed log capable of durable storage and distributing records to many consumers. Kafka excels at moving events between services, retaining record history for a window of time, replaying streams, and processing data in partition order. However, Kafka does not provide the full capabilities of an operational query database or a task scheduler.

Good architecture keeps Kafka in its proper role. Producers publish events or commands under contracts; consumers process streams and can build read models; specialized storage serves queries; and a scheduler or workflow engine manages execution timing and long-running job state. These components collaborate through Kafka without forcing Kafka to own every responsibility.

This lesson addresses two common misuses: reading Kafka as if it were an arbitrarily searchable database, and using record retention or consumers to simulate scheduling. After this lesson, learners can:

- Explain why Kafka is ill-suited for arbitrary multi-field queries.
- Distinguish logs, offsets, retention, log compaction, and read models.
- Design query-ready projections using Kafka Streams or consumers paired with databases.
- Choose where authoritative data lives and where queries are served based on responsibility.
- Separate when a record is published from when a task is permitted to execute.
- Choose a scheduler, retry topic, or workflow engine for each workload.
- Handle duplicates, crashes, ordering, and recovery when coordinating tasks via Kafka.

## 1. Kafka Provides a Log, Not a General-Purpose Query Database

A Kafka topic is a log split into partitions. Records append sequentially to partitions and receive an offset marking their position within that partition. Consumers read sequentially by offset, track progress via consumer offsets, and can replay records while they remain in the log.

This organization differs fundamentally from relational or document databases:

| Need | Kafka | Query Database |
|---|---|---|
| Writing data | Appends records sequentially to partitions | Writes rows, documents, or indexed structures |
| Sequential reads | Highly efficient via offsets | Possible, though not always optimal |
| Multi-condition search | No arbitrary SQL querying over topics | Indexes, query planners, and query languages |
| Updating a record | Normally appends a new record; append-oriented log | Updates or deletes in place by key or predicate |
| Relationships and joins | Requires stream/table processing or custom app logic | Native joins and integrity constraints |
| Serving lookup APIs | Usually requires projections or external storage | Primary standard role |
| Replaying history | Core strength while records remain retained | Depends on storage model and audit tables |

Kafka retains large volumes and sustains high sequential throughput. That does not make brokers appropriate for answering queries like:

- Find all orders for a customer in the past month.
- Filter transactions by status, amount range, and region.
- Search records matching a specific nested JSON attribute.
- Sort results by multiple columns and fetch page 20.
- Conditionally update an order's status.

To answer such queries directly from Kafka, an application must scan many records, filter in memory, and maintain its own state. That wastes I/O, produces unpredictable latency, and couples consumers to topic partitioning and retention settings.

Treat Kafka as a log-based event source consumed as a stream. Whenever users need fast search or current-state lookups, project data into a read model suited to those queries.

## 2. Understanding Offsets, Retention, and Log Compaction

These three concepts are frequently mistaken for database storage and querying features.

### 2.1. Offsets Are Positions Within a Partition

An offset marks a record's position inside one partition. It is not a business ID, not a topic-wide global order, and not contiguous across partitions.

For example, in a three-partition topic:

~~~text
orders partition 0: offset 0, 1, 2, 3, ...
orders partition 1: offset 0, 1, 2, 3, ...
orders partition 2: offset 0, 1, 2, 3, ...
~~~

Consumers save processed offsets to resume safely after restarts. Offsets control sequential reading and replay; they do not provide queries like "find all records with `customerId = C102`."

Never substitute offsets for `orderId`, `paymentId`, or `eventId`. Offsets only carry meaning within a specific topic-partition; copying records to another topic or recreating a topic alters offsets.

### 2.2. Retention Controls How Long or How Much Is Kept

Retention policies govern how long or up to what byte limit Kafka preserves records. Once expired, Kafka deletes old log segments. Retention does not imply Kafka stores all business history forever.

If a topic retains seven days of data and a consumer stays offline for ten days, the consumer may lose access to missed records. Systems needing longer recovery windows must size retention to outage duration, reprocessing time, and audit rules—or archive historical data in dedicated storage.

Nor is retention a delivery delay mechanism. A record retained for seven days is immediately visible to consumers as soon as it is written. Retention duration does not postpone delivery.

### 2.3. Log Compaction Keeps the Latest State per Key

Topics with log compaction enabled discard older versions of the same key to retain the latest value, along with tombstones per compaction rules. This works well for changelogs or current-state topics keyed by entity.

Example:

~~~text
key=order-42, value={status: "CREATED"}
key=order-42, value={status: "PAID"}
key=order-42, value={status: "SHIPPED"}
~~~

After compaction runs, Kafka may retain only the latest record for `order-42`. A compacted topic therefore ceases to hold the full history of every transition. New consumers can reconstruct current state for active keys, but cannot count on replaying every intermediate transition once compacted.

Log compaction also does not index fields inside record values. If you need every order with `status = SHIPPED`, compaction keyed by `orderId` does not make status queries fast. It optimizes retaining latest values per key, not arbitrary attribute lookups.

## 3. Building Read Models for Query Needs

A read model is a data structure shaped around how an application reads data. In event-driven systems, consumers read events from Kafka and populate dedicated read models—a standard application of CQRS, recognizing that write models and read models serve different purposes.

Suppose Orders owns order state, and an admin API needs to search orders by customer, status, and creation date. Instead of querying Kafka directly, structure the architecture like this:

~~~mermaid
flowchart LR
    A["Orders Service"] --> B[("Orders Database")]
    A --> C[("Outbox")]
    C --> D[("Kafka: order-events")]
    D --> E["Projection Consumer"]
    E --> F[("Read Database")]
    F --> G["Order Query API"]
    G --> H["Admin UI"]
~~~

Orders remains the owner of authoritative data and business rules. The outbox captures outbound events atomically with source updates. Consumers update projections in the read database, and the API queries indexed tables cleanly.

Read models can be tailored to each access pattern:

| Query Pattern | Suggested Read Model |
|---|---|
| Look up a single order by `orderId` | Table or document keyed by `orderId` |
| List a customer's orders over time | Composite index on `customerId` and `createdAt` |
| Filter orders by status and region | Indexes covering frequent filter fields |
| Aggregate daily revenue | Daily summary table or analytical store |
| Full-text search on descriptions | Search engine designed for full-text queries |
| Multi-dimensional analytics at scale | Data warehouse or OLAP store |

You do not need a single read database for every query. Maintain multiple independent projections, each with its own schema and indexes. One consumer can maintain compact order summaries for customer support while another aggregates daily regional totals.

### 3.1. Read Models Are Derived Data

Because projections update asynchronously from events, they lag slightly behind the source database—known as eventual consistency. After Orders emits `OrderPlaced`, a brief window elapses before the projection commits. APIs must surface this behavior clearly, particularly for immediate read-after-write flows.

Ways to avoid surprises:

- Write APIs return the committed write state directly instead of promising instant projection updates.
- Read APIs accept a version or correlation token to wait briefly until the projection catches up.
- UIs display a syncing indicator during the expected lag window.
- Business invariants requiring strong consistency are checked against the owning domain, never against a lagging read model.

Never let consumers edit read models ad hoc without a rebuild strategy. If a projection corrupts, you must be able to drop and rebuild it from retained events, snapshots, or the authoritative source—requiring managed schemas, versions, and replay procedures.

### 3.2. Kafka Streams and State Stores

Kafka Streams offers stream and table APIs for filtering, mapping, joining, aggregating, and managing local state stores. A `KTable` models latest state per key, making it effective for building projections or joining evolving streams.

However, Kafka Streams state stores do not turn an application into an enterprise-wide query database. Interactive queries route to the instance holding the key's partition, meaning the app must track host ownership and route requests across instances, while also accounting for changelog restoration.

When diverse applications, users, or BI tools need flexible queries, sink projections into a database or search engine built for those queries. Kafka Streams can compute the projection, while query storage should still match the query workload.

## 4. Choosing Authoritative Sources vs. Query Stores

A key architectural question is: which store is the source of truth, and which stores are read projections?

The source of truth belongs to the data-owning domain. Orders Database is where Orders enforces rules and confirms order state. A projection table in Search Service is purely a derived copy. If two stores disagree, governance rules must designate which store is authoritative and how projections rebuild.

| Data Store | Role | Accountable Owner |
|---|---|---|
| Orders Database | Authoritative order state | Orders |
| Order Events Topic | Event distribution and retained log | Event-emitting domain and Kafka platform per operational split |
| Search Projection | Optimized search and filtering | Search/Query service |
| Analytics Warehouse | Analytics and reporting | Data/Analytics platform |
| Cache | Accelerates access to authoritative data | Service owning the cache |

Never let multiple services write to the same read model without strict ownership rules. Multiple consumers updating one shared table muddies ordering and merge logic. Each projection should have a single owner managing updates, schemas, and replays.

Also separate business events from technical change streams. Kafka can carry domain events, CDC records, or telemetry, yet external apps should not query internal table structures directly. When stable business contracts are required, publish explicit integration events with clear domain semantics.

## 5. Kafka Is Not a Task Scheduler

Kafka has no native feature saying "deliver this record to consumers at 9:00 AM tomorrow." Once a producer appends a record to a partition, active consumers read it as soon as they reach that offset.

A record's timestamp reflects creation time or broker append time depending on topic configuration. It is not a delivery schedule and does not hide records from consumers until a future timestamp.

For example, this call does not schedule anything for tomorrow:

~~~java
kafkaTemplate.send("orders.events", orderId, event);
~~~

Even if the payload carries `dueAt` or `scheduledAt`, consumers receive the record immediately. The application itself must inspect the timestamp and manage execution timing.

### 5.1. Distinguishing Events, Commands, and Scheduled Tasks

| Concept | Meaning | Example |
|---|---|---|
| Event | A fact that already happened | `OrderPlaced`, `PaymentAuthorized` |
| Command | Requests a service to perform an action | `CapturePayment`, `ReleaseReservation` |
| Scheduled task | Work to run at or after a specified future time | Send payment reminder after 30 minutes |
| Workflow | Stateful multi-step process with timeouts and branching outcomes | Complete an order across payment, inventory, and shipping |

Events are emitted when facts happen. Scheduled tasks describe future actions. When a service must act at a future deadline, model it as a command or a persistent job record with explicit state, ownership, and retry policy.

Never fabricate a past-tense event to schedule future work. Do not emit `OrderExpired` at order creation time just because the order expires in 30 minutes; emit `OrderExpired` only after expiration is verified.

## 6. Choosing the Right Scheduling Mechanism

Different timing requirements call for different tools. No single mechanism fits all workloads.

| Requirement | Suitable Mechanism | Notes |
|---|---|---|
| Simple recurring job | CronJob, platform scheduler, or Spring scheduling | Prevent duplicate runs across multiple replicas |
| One-time future task | Persistent schedule store publishing a command when due | Needs durable state, retries, and idempotency |
| Delayed message retry | Retry topic or delayed-retry service | Must address ordering and max retry limits |
| Long-running multi-step workflow with timeouts | Workflow engine or Saga/process manager | Needs persisted workflow state and compensation |
| Stream time processing | Kafka Streams windows or punctuators | Built for stream processing, not general business scheduling |

### 6.1. Recurring Jobs

For nightly report generation or hourly audits, use your deployment platform's scheduler. Kubernetes CronJobs or orchestration schedulers launch jobs on schedule.

Spring offers `@Scheduled` for Java applications. When multiple replicas run, however, every replica fires the same schedule. Ensure only one instance executes—or design idempotent jobs backed by distributed locking/claiming. Adding `@Scheduled` alone does not create a distributed scheduler.

Once a scheduled job identifies due items, it can publish events or commands to Kafka for parallel consumer processing. The scheduler triggers when work starts; Kafka distributes the due workload.

### 6.2. One-Time Future Tasks

Suppose an order placed without payment after 30 minutes should be checked and potentially cancelled by Orders. A durable design persists schedules in a database:

| scheduleId | orderId | dueAt | status |
|---|---|---|---|
| sch-901 | order-42 | 2026-11-20T10:00:00Z | PENDING |

A scheduler periodically polls for due tasks, claims them safely, and publishes commands to Kafka. When processing completes, status updates or a consumer records the outcome via an event.

Illustrative flow:

~~~mermaid
sequenceDiagram
    participant O as Orders
    participant DB as Orders DB / Schedule
    participant S as Scheduler
    participant K as Kafka
    participant C as Consumer

    O->>DB: Save order and check schedule
    S->>DB: Claim due tasks
    S->>K: Publish CheckUnpaidOrder
    K->>C: Deliver command
    C->>O: Verify order status
    O->>DB: Update outcome
    O->>K: Publish OrderExpired if eligible
~~~

Crucially, the scheduler only triggers a check. The consumer or owning Orders domain must verify the order is still unpaid and eligible to expire. Payment might arrive seconds before `dueAt`; blindly emitting `OrderExpired` without checking latest state risks cancelling paid orders.

Schedule records need stable identifiers, `dueAt`, status, attempt counts, error info, and aggregate links. When users cancel or update an order, the owning domain must update or invalidate matching schedules.

### 6.3. Delayed Retry Topics

Retry topics help when transient failures require waiting before retrying. For example, an external call times out and the consumer routes the record to a retry topic carrying attempt metadata and next retry time.

Kafka does not hold back records inside retry topics automatically; a retry consumer reads records immediately upon write. To enforce delay, applications implement patterns such as:

- Checking `dueAt` and deferring processing until due.
- Having a scheduler or delay service move due records back to a processing topic.
- Tiering retry topics by fixed delay intervals with controlled polling/pausing.
- Offloading complex delays and states to a dedicated task orchestrator.

Never let a consumer read a record and sleep for long intervals waiting on `dueAt`. Long sleeps block partitions, slash throughput, and stall subsequent records. For substantial delays, manage due times externally and re-emit when ready.

Retry topics can also disrupt order. If `OrderPlaced` enters retry while `OrderCancelled` continues on the main topic, a consumer may process `OrderCancelled` first. When per-`orderId` order is mandatory, prevent newer aggregate events from overtaking retrying events or enforce versioned, idempotent state checks in handlers.

### 6.4. Kafka Streams Punctuators and Time Processing

Kafka Streams provides windowing and Processor API punctuators for periodic actions driven by stream time or wall-clock time. These fit stream-oriented tasks like emitting windowed aggregations or sweeping state stores.

Punctuators are tied to running topologies and tasks. Stream-time punctuation advances only when stream time advances—if no new records arrive, callbacks stall. Wall-clock punctuation follows instance local clocks while still subject to task migration, state restoration, and distributed timing.

Thus, punctuators suit time-driven stream logic, not general business scheduling features like cancelling jobs, rescheduling, assigning owners, multi-step timeouts, or admin schedule UIs.

## 7. Designing Resilient Schedulers and Consumers

When a scheduler publishes commands over Kafka, edge cases happen:

- The scheduler claims a task and crashes before publishing.
- Kafka writes the record, but the scheduler misses the ack and republishes.
- The consumer finishes processing and crashes before committing its offset.
- A task is modified or cancelled after the command was emitted.
- Another event invalidates the expiration before the command runs.

Assume duplicate emissions and redeliveries will happen. Kafka producer idempotence handles producer protocol retries, not business-level deduplication.

A schedule record typically includes:

| Field | Purpose |
|---|---|
| `taskId` | Unique identifier of the schedule or job |
| `aggregateId` | Related business entity |
| `taskType` | Kind of task to perform |
| `dueAt` | Time when the task becomes due |
| `status` | `PENDING`, `CLAIMED`, `PUBLISHED`, `COMPLETED`, `CANCELLED`, or `FAILED` |
| `attempt` | Number of attempts tried |
| `version` | Schedule revision to detect stale commands |
| `idempotencyKey` | Key preventing repeated side effects |

### 7.1. Claiming Tasks Safely

When multiple scheduler instances read one schedule table, they must claim tasks atomically so two instances do not emit the same work simultaneously. Use database transactions with row locks, optimistic locking, or atomic claim updates transitioning `PENDING` to `CLAIMED` with a lease and owner.

Expiring leases enable recovery if an instance dies mid-claim: once the lease expires, another instance can reclaim the task. Still, if a stalled instance wakes up after its lease expired, both may publish—making consumer idempotency essential.

Never hold database transactions open while calling Kafka or waiting for tasks to finish. Separate claiming, publishing, and status updates, ensuring each step is safely repeatable.

### 7.2. Pairing with Outbox to Prevent Lost Commands

If a scheduler updates schedule status in the database and then publishes to Kafka, crashes between operations lose commands. Transactional outbox closes that gap: within one transaction, the scheduler marks the task ready and writes the command to an outbox table, which a relay publishes to Kafka.

Because relays may re-emit on restart, commands need stable `taskId` or `idempotencyKey` values so consumers record completion atomically with business updates.

### 7.3. Cancelling or Rescheduling

Schedules often change after a command was sent to Kafka. Kafka cannot retract an already appended record from its log like a database scheduler deletes a row.

Use schedule versions or generations:

1. Increment `version` whenever creating or modifying a schedule.
2. Include `taskId` and emission `version` inside the command.
3. Consumers verify that version against current authoritative state in the owning domain.
4. If the command is stale or the schedule was cancelled, safely ignore it.
5. If the version is still current, execute idempotently.

For example, a cancel-order command at version 3 was published; the customer extends payment, bumping the schedule to version 4. When version 3 reaches the consumer, it sees current version 4 and skips cancelling the order.

You never need to delete old records from Kafka to cancel schedules. Contracts and authoritative state checks let consumers reject stale commands cleanly.

## 8. Spring Example: Scheduler Publishing Due Commands

The snippet below illustrates organizing a simple scheduler. Database queries and atomic claims live inside the repository; production implementations need transactions, leases, or locks suited to your database.

~~~java
import java.time.Instant;
import java.util.List;

import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class DueTaskPublisher {
    private final ScheduledTaskRepository repository;
    private final KafkaTemplate<String, CheckUnpaidOrder> kafkaTemplate;

    public DueTaskPublisher(
            ScheduledTaskRepository repository,
            KafkaTemplate<String, CheckUnpaidOrder> kafkaTemplate) {
        this.repository = repository;
        this.kafkaTemplate = kafkaTemplate;
    }

    @Scheduled(fixedDelayString = "PT5S")
    public void publishDueTasks() {
        List<ScheduledTask> tasks =
                repository.claimDueTasks(Instant.now(), 100);

        for (ScheduledTask task : tasks) {
            CheckUnpaidOrder command = new CheckUnpaidOrder(
                    task.taskId(),
                    task.orderId(),
                    task.version()
            );

            kafkaTemplate.send(
                    "orders.commands",
                    task.orderId(),
                    command
            );
        }
    }
}
~~~

This is a structural example, not complete production code. The repository must claim tasks atomically with leases so crashed publishers recover. Marking tasks published should reflect send outcomes or go through an outbox. When multiple replicas share the schedule, enforce distributed coordination or distributed claiming.

Commands carry `taskId` and `version` for consumer validation. Consumers confirm the order remains unpaid, the schedule is active, and the version matches before cancelling.

Example command DTO:

~~~java
public record CheckUnpaidOrder(
    String taskId,
    String orderId,
    long scheduleVersion
) {}
~~~

When emitting commands belongs inside the schedule update transaction, write the command to an outbox in that transaction and let a separate relay publish to Kafka. That prevents marking a task published when the command never reached Kafka.

## 9. When to Use a Workflow Engine?

A simple scheduler works well for independent one-off tasks with clear due times. Long business processes often span multiple states, services, timeouts, retries, decision branches, and compensations.

For example, order fulfillment might involve:

1. Awaiting payment.
2. On expiration, verifying status and initiating cancellation.
3. On payment success, reserving warehouse stock.
4. On insufficient stock, issuing refunds or alternatives.
5. Closing the workflow upon shipment delivery.

Hand-rolling a full state machine across dozens of topics and tables forces the team to implement versioning, timers, retries, history, replays, correlation, and operator tooling manually. Once complexity passes that threshold, a dedicated workflow engine or process manager often pays off.

Kafka still plays a clean role alongside it: the workflow engine sends commands to services over Kafka and consumes outcome events. The engine owns process state and timing; Kafka transports messages.

| Characteristic | Simple Scheduler | Workflow Engine |
|---|---|---|
| Periodic or one-off tasks | Well suited | Supported |
| Multi-step stateful flows | Must build manually | Core capability |
| Per-step timeouts | Must manage manually | Usually built in |
| Retries and compensation | Must coordinate manually | Native orchestration model |
| Progress visibility | Custom tables/logs | Built-in workflow state and history |
| Operational complexity | Lower for simple jobs | Higher; justified for complex processes |

Do not adopt a workflow engine for trivial tasks. Choose based on step count, process lifetime, visibility requirements, schedule mutability, and operational cost.

## 10. Common Anti-Patterns When Misusing Kafka

| Anti-Pattern | Problem | Better Approach |
|---|---|---|
| Scanning an entire topic to find one order | High I/O and latency scaling with log size | Build a read model keyed by `orderId` or indexed queries |
| Using a compacted topic as a search DB | Compaction keys by ID, not arbitrary value fields | Project into a query database or search engine |
| Treating retention as permanent history | Records expire per policy | Align retention with replay needs; archive history elsewhere |
| Using offsets as business IDs | Offsets only mean something inside one partition | Use `eventId`, `taskId`, and `aggregateId` |
| Sending a record with `dueAt` expecting Kafka to wait | Consumers read records right away | Use a scheduler or delay service to emit when due |
| Sleeping inside consumers to wait out delays | Blocks partitions and kills throughput | Move timing management out to a scheduler |
| Using retry topics for long business schedules | Retries are not durable business state/schedules | Persist schedules or use a workflow engine |
| Assuming producer idempotence stops all duplicates | Does not cover external side effects or consumer redelivery | Enforce idempotency in consumers and target services |
| Cancelling schedules by expecting Kafka record deletion | Appended records are still read by consumers | Track cancellation state and versions to ignore stale commands |
| Running `@Scheduled` across replicas uncoordinated | Every replica runs the same job | Use distributed locks/claims or coordinated schedulers |

## 11. Pre-Implementation Design Checklist

Before using Kafka for a query-heavy stream or time-triggered workload, verify:

- [ ] Kafka is transporting events/commands rather than acting as an ad-hoc query store.
- [ ] The source of truth and data-owning domain are identified.
- [ ] Query patterns have matching read models, databases, or search engines.
- [ ] Offsets are understood as partition-scoped coordinates, not business IDs.
- [ ] Retention covers required outage recovery and replay windows.
- [ ] Compacted topics are understood as latest-state-per-key, not full histories.
- [ ] Projections have owners, schemas, indexes, and rebuild workflows.
- [ ] APIs handle eventual consistency lag gracefully.
- [ ] Future tasks use durable schedulers and persisted state.
- [ ] Retry topics handle retries, not arbitrary business scheduling.
- [ ] Schedulers implement atomic claims/leases, crash recovery, and duplicate protection.
- [ ] Commands include `taskId`, idempotency keys, and versions to reject stale schedules.
- [ ] Consumers verify current authoritative business state before critical mutations.
- [ ] Multi-step flows with timeouts or compensation have an appropriate process manager/workflow.
- [ ] Metrics, logs, alerts, and runbooks cover overdue or failed tasks.

## 12. Self-Check Exercises

**Exercise 1:** An admin UI needs to filter orders by `customerId`, status, and creation date, sorted by total amount. The team proposes scanning the entire `orders` topic and filtering inside the API. Analyze the risks and propose an architecture.

**Hint:** Kafka excels at distributing `OrderPlaced` and lifecycle events. A projection consumer should populate a read database indexed on `customerId`, `status`, `createdAt`, and `totalAmount`, which the Query API reads directly instead of scanning topics.

**Exercise 2:** A producer writes a record with `scheduledAt` set to tomorrow. Will a running consumer receive it today? Why?

**Hint:** Yes. Kafka appends the record to a partition and consumers read sequentially up to the latest offset immediately. `scheduledAt` is merely payload data; the application needs a scheduler or delay mechanism to defer command emission.

**Exercise 3:** An auto-cancel schedule command has already been published to Kafka, and the customer pays moments later. How do you prevent the stale command from cancelling the order?

**Hint:** The consumer checks current order status and schedule version inside the Orders domain before cancelling. The command carries `taskId` and `scheduleVersion`. Seeing the order is paid or the version advanced, the consumer idempotently ignores the stale command.

**Exercise 4:** A Spring application runs four replicas with a `@Scheduled` job set for midnight. What can go wrong and how do you fix it?

**Hint:** All four replicas can fire simultaneously, running the job four times. Use a coordinated scheduler, distributed lock/claim, or an idempotent job backed by unique constraints so only one business outcome is applied.

Kafka works best when used to store and distribute partitioned event streams. Databases and read models serve structured queries; schedulers and workflow engines govern execution timing and process state. Keeping each component focused on its strength makes systems easier to scale, recover, and reason about.
