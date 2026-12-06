# Retry Topics and Their Impact on Key-Based Ordering

Retries allow consumers to reprocess records that failed due to transient errors such as database timeouts, disconnected dependencies, or resource limits. When failures persist, an application can route records to a retry topic for reprocessing after a delay rather than keeping the consumer waiting in place.

This approach improves resilience and lets the main topic continue being consumed. However, a retry topic introduces a separate processing stream. While an older event waits to retry, newer events for the same key can still be processed from the main topic. Therefore, **non-blocking retries can break ordering by key**, even if the producer originally sent every event for that key to the same partition.

Kafka only guarantees ordering within each individual partition log. Once a record is moved to a retry topic, it belongs to a different log with its own offsets and consumer progress. To preserve business ordering, the system must explicitly choose between blocking the partition for in-place retries, tolerating late arrivals with version checks, or building a per-entity holdback mechanism.

## 1. What Problem Does Retry Solve?

Consumers can encounter errors while processing records:

- Database temporarily unreachable.
- HTTP service returning 503 or timing out.
- Connection pool briefly exhausted.
- Downstream service rate limit exceeded.
- A dependency restarting or failing over.
- Transient resource errors preventing operation completion.

If an application drops the record immediately after an error, it can lose the event's business effect. If it retries endlessly directly on the poll thread, the consumer can stall, exceed the poll interval, and trigger a group rebalance.

Retries provide an opportunity to reprocess a record once the transient cause clears. A sound retry strategy must answer:

1. Which errors are retryable?
2. How many times should it retry?
3. How long should the wait between retries be?
4. While waiting, can other records still be processed?
5. When retries are exhausted, where does the record go?
6. Do retries alter ordering by key or partition?
7. How do we prevent duplicate side effects when a record is redelivered?

## 2. Distinguishing Blocking Retry, Retry Topics, and DLTs

These three concepts are often used together, yet serve distinct roles.

| Mechanism | How It Works | Primary Impact |
|---|---|---|
| Blocking retry | Consumer retries the record in the current processing flow before advancing | Better preserves partition ordering, but can stall subsequent records |
| Retry topic | Failing record is published to another topic for later retry | Main topic advances; later records may overtake the retrying record |
| Dead Letter Topic (DLT) | Records exhausting retries or hitting unprocessable errors move to an isolated topic | Isolates failures from the main flow for investigation and controlled replay |

A retry topic is not a DLT. A retry topic holds records awaiting another attempt. A DLT typically receives records that have exhausted the retry policy or are classified as unable to be processed automatically.

A record may pass through multiple retry topics with increasing delays before ultimately moving to a DLT.

~~~text
Main topic
    |
    v
Consumer processing
    |
    +---- Success -------------------------> Complete
    |
    +---- Transient error
    |        |
    |        v
    |    Retry topic (short delay)
    |        |
    |        v
    |    Retry consumer
    |        |
    |        +---- Success ----------------> Complete
    |        |
    |        +---- Still failing
    |                 |
    |                 v
    |             Next retry topic
    |                 |
    |                 v
    |                DLT
    |
    +---- Non-retryable error -------------> DLT or quarantine
~~~

Blocking retries keep the record within the partition's processing stream. Retry topics offload the record to another log. DLTs store records requiring investigation or manual handling.

## 3. Where Does Kafka Guarantee Ordering?

Kafka maintains record order within a single partition. Within a consumer group at any point in time, each partition is assigned to at most one member. When a consumer reads a partition sequentially, it receives records in offset order.

For example, topic `orders` has partition 2:

~~~text
partition 2
offset 100: OrderCreated(order-42)
offset 101: PaymentAuthorized(order-42)
offset 102: InventoryReserved(order-42)
offset 103: ShipmentCreated(order-42)
~~~

If all records use key `order-42` and the same partitioning rule, they can be stored in the same partition in the order the producer appended them.

However, when offset 100 fails and moves to a retry topic:

~~~text
orders partition 2:
offset 100: OrderCreated(order-42)       -> moved to retry
offset 101: PaymentAuthorized(order-42)  -> continues processing
offset 102: InventoryReserved(order-42)  -> continues processing

orders-retry partition 2:
retry record: OrderCreated(order-42)    -> waiting for delay
~~~

The main topic and retry topic are two independent logs. The main topic consumer can process `PaymentAuthorized` and `InventoryReserved` before `OrderCreated` succeeds on retry.

**The same key does not imply a single order across multiple topics.** The key can route events for the same entity to the same partition index if partitioners and partition counts match, yet both topics still have independent offsets, consumer progress, and processing schedules.

## 4. Why Can Retry Topics Break Key-Based Ordering?

Suppose an order has three consecutive events:

| Offset in Main Topic | Key | Event | Version |
|---:|---|---|---:|
| 100 | order-42 | OrderCreated | 1 |
| 101 | order-42 | PaymentAuthorized | 2 |
| 102 | order-42 | InventoryReserved | 3 |

The consumer receives version 1 while the database is failing. The framework publishes this record to a retry topic to retry after 30 seconds. The main consumer continues receiving version 2 and version 3.

The resulting timeline can look like this:

~~~text
10:00:00  version 1 hits database error
10:00:01  version 1 is moved to retry topic
10:00:02  version 2 is processed successfully
10:00:03  version 3 is processed successfully
10:00:30  version 1 is retried and processed successfully
~~~

Final state can regress from version 3 back to version 1 if the consumer overwrites without checking versions.

The issue is not Kafka misordering a partition. Kafka preserved exact order in the main topic. The application moved version 1 onto a stream with a different processing schedule, changing business completion order.

### 4.1. Keeping the Same Key on the Retry Topic Is Not Enough

When forwarding a record to a retry topic, producers normally preserve the original record's key. If the retry topic has a compatible partition count and partitioner, the record can land in the matching partition index for that key.

This groups retries of the same key together, but does not establish global ordering between the main topic and the retry topic:

- The main consumer keeps reading the main partition.
- The retry consumer reads the retry partition at its own pace.
- Both consumers can execute concurrently.
- Newer records on the main topic can finish before older records in the retry topic.
- Different delays can cause retry attempts to arrive in different orders.

To protect order, there must be coordination between the main flow and the retry flow.

### 4.2. Multiple Retry Tiers Make Ordering Even Less Predictable

Suppose an event moves through delay topics of 1 second, 10 seconds, and 1 minute. A version 2 event may fail fewer times and process right away, while version 1 sits in the longest delay tier.

Without entity version or state checks, events can complete in this order:

~~~text
version 2 -> completed
version 3 -> completed
version 1 -> retry succeeded
~~~

Never assume a retry topic automatically re-sorts events back into their original offset order. A delay queue coordinates retry timing, not business order restoration.

## 5. Choosing a Strategy by Ordering Requirement

Before selecting a retry strategy, define the ordering scope required by the business:

- **Partition-wide order:** every record in the partition must complete sequentially.
- **Per-key/entity order:** events for the same `orderId` must follow order, while other entities may still progress.
- **No strict ordering needed:** late-arriving events can be handled if the consumer checks versions and state.
- **Cross-topic order:** requires a workflow coordinator or version logic; Kafka does not provide total order across topics.

Decision table:

| Requirement | Usually Suitable Strategy | Trade-off |
|---|---|---|
| Strict ordering within a partition | Blocking in-place retry | One record can stall subsequent records |
| Per-entity ordering while other entities progress | Per-key holdback or durable state machine | Higher complexity; requires storing pending state |
| Late arrivals acceptable | Retry topic + aggregate version | Consumer must detect gaps and stale events |
| Unrecoverable failing events | DLT + controlled replay procedure | Requires DLT operations and monitoring |
| Multi-topic workflows | Correlation ID, sequence/version, and coordinator | Requires application-level orchestration |

No single strategy is optimal for every topic. Choose based on the consequence of a later step processing before an earlier step.

## 6. Blocking Retry: Preserving Order by Waiting in Place

Blocking retry retries a failing record before the consumer advances to subsequent records in the same flow. Within a partition, later records do not overtake the retrying record under sequential processing.

Example:

~~~text
partition 2:
offset 100: OrderCreated       -> failed, retrying
offset 101: PaymentAuthorized  -> waiting
offset 102: InventoryReserved  -> waiting

After offset 100 succeeds:
offset 101 is processed
offset 102 is processed
~~~

Advantages:

- Preserves partition processing order.
- No order coordination needed between main and retry topics.
- Easy to reason about when events for the same entity share one partition.
- Suitable for workflows where later steps must not overtake earlier ones.

Drawbacks:

- One failing record can stall every other entity in the same partition.
- Prolonged downstream errors raise consumer lag.
- Long retry delays can stall the poll loop.
- Consumers risk exceeding `max.poll.interval.ms` if blocking retries are not managed carefully.
- A hot partition or poison message can impact many other keys.

### 6.1. Spring Kafka Example with `DefaultErrorHandler`

You can configure bounded retries using `DefaultErrorHandler` and `FixedBackOff`:

~~~java
@Bean
public DefaultErrorHandler kafkaErrorHandler(
        KafkaTemplate<Object, Object> template) {

    DeadLetterPublishingRecoverer recoverer =
        new DeadLetterPublishingRecoverer(
            template,
            (record, exception) ->
                new TopicPartition(
                    record.topic() + ".DLT",
                    record.partition()
                )
        );

    FixedBackOff backOff = new FixedBackOff(
        1_000L, // delay between retries
        2L      // number of retries after initial delivery
    );

    DefaultErrorHandler handler =
        new DefaultErrorHandler(recoverer, backOff);

    handler.addNotRetryableExceptions(
        IllegalArgumentException.class,
        InvalidOrderEventException.class
    );

    return handler;
}
~~~

This example illustrates Spring Kafka configuration; register the bean on the listener container factory according to your version and ensure the DLT has enough partitions to accept records from source partitions. If not using a DLT, configure another recoverer per application policy.

With `FixedBackOff` in this example, the consumer performs finite retries. Once exhausted, the recoverer publishes the record to the DLT. Never configure infinite retries when a record can fail permanently.

Note: once a record is successfully recovered by publishing to the DLT, the main stream can continue to subsequent offsets. Thus, blocking retry preserves order only while the record is actively retrying; moving a record to a DLT does not guarantee that event will be processed before later events. If per-entity ordering remains mandatory after DLT routing, keep the entity in a blocked state or use a version gate until the record is recovered.

### 6.2. Bounded Backoff

Backoff reduces pressure on a failing service. Exponential backoff can be used:

~~~text
Attempt 1: wait 1 second
Attempt 2: wait 2 seconds
Attempt 3: wait 4 seconds
Attempt 4: wait 8 seconds
~~~

Include a maximum cap and consider jitter so multiple consumers do not retry simultaneously. Overly aggressive retries can trigger a retry storm, keeping a recovering dependency overloaded.

### 6.3. When Is Blocking Retry Unsuitable?

Avoid long blocking retries for every failure when:

- A partition holds many unrelated entities.
- A downstream outage lasts several minutes.
- The consumer must keep progressing on other entities.
- Retry duration exceeds poll limits or SLAs.
- Poison messages could block a partition indefinitely.

Route records to a DLT after bounded retries, or design per-key holdback to block only the failing entity.

## 7. Non-Blocking Retry: Routing Records to a Retry Topic

Non-blocking retry routes failing records to another topic for later reprocessing. The main consumer continues with subsequent records.

Spring Kafka supports retry topics via `@RetryableTopic`. The framework can create retry topics based on configured delays and advance records across retry tiers before sending them to a DLT.

Example:

~~~java
@RetryableTopic(
    attempts = "4",
    backoff = @Backoff(
        delay = 1_000,
        multiplier = 2.0,
        maxDelay = 30_000
    ),
    dltTopicSuffix = ".DLT"
)
@KafkaListener(
    topics = "orders",
    groupId = "order-projection"
)
public void listen(
        ConsumerRecord<String, OrderEvent> record) {

    orderProjection.apply(record.key(), record.value());
}
~~~

This example uses Spring Kafka annotations. Verify imports, framework version, topic auto-creation settings, serializers, and the application's DLT handler. The `attempts` attribute denotes total delivery attempts under your Spring Kafka version's semantics; confirm the documentation for your version before setting production retry counts.

### 7.1. DLT Handler

You can declare a handler for records that have exhausted retries:

~~~java
@DltHandler
public void handleDlt(
        ConsumerRecord<String, OrderEvent> record) {

    // Log eventId, key, original topic, and error.
    // Route into investigation or controlled replay workflow.
}
~~~

A DLT handler should record at minimum:

- Original topic, partition, and offset if available in metadata.
- Entity key and event ID.
- Aggregate version.
- Exception class and error message.
- Retry count and failure timestamp.
- Correlation ID or trace ID.

Do not log full payloads if they contain sensitive data or are large.

### 7.2. Advantages and Limitations

Advantages:

- A failing record does not stall the main topic for long.
- Long delays can be configured without blocking listener threads.
- Retries run on a separate stream, making them easy to monitor.
- Useful when downstream fails temporarily while other entities must keep progressing.

Limitations:

- Newer events for the same key may be processed before the retrying event.
- Retry consumers may run at different speeds and concurrency than the main consumer.
- Delays and multiple retry tiers add operational complexity.
- Records can be delivered multiple times, so consumers must be idempotent.
- Replaying from a DLT can change event order relative to original history.

### 7.3. A Retry Topic Is Not a Global Delay Queue

Each retry topic is a Kafka topic with its own partition logs and per-consumer-group read progress. Group IDs and how listener containers join groups are managed by the framework per configuration; do not assume a retry topic uses an independent group ID without checking actual settings. Delays are implemented per framework mechanisms, such as separate delay-tiered topics or version-specific schedulers.

Do not assume every record replays at an exact wall-clock timestamp. Consumer lag, broker load, scheduling, and queued record counts can push actual retry execution later than configured.

## 8. Enforcing Order with Aggregate Versions

A practical way to allow non-blocking retries while protecting state is attaching a monotonically increasing version per aggregate.

Example:

~~~text
orderId=order-42
version=1  OrderCreated
version=2  PaymentAuthorized
version=3  InventoryReserved
version=4  ShipmentCreated
~~~

The consumer stores the applied version. Upon receiving an event:

- Version equals `currentVersion + 1`: eligible to apply.
- Version less than or equal to `currentVersion`: likely a duplicate or stale event.
- Version greater than `currentVersion + 1`: gap detected; must wait or recover missing events.

For example, `currentVersion` is 0 yet the consumer receives version 2:

~~~text
Current version: 0
Received version: 2

Expected version: 1
Result: GAP
Action: Hold, retry, replay, or investigate
~~~

Do not apply version 2 merely because deserialization succeeded. If version 1 is still sitting in a retry topic, applying version 2 skips a step in entity state.

### 8.1. Conditional Update in the Database

Version checks must be protected by a transaction or optimistic locking. Avoid reading the version and writing state as two separate operations.

SQL example:

~~~sql
UPDATE orders
SET status = :new_status,
    version = :next_version
WHERE order_id = :order_id
  AND version = :expected_version;
~~~

If zero rows are updated, the current version did not match. The application must determine whether it is a duplicate, stale event, or gap.

This prevents old events from overwriting newer state if multiple consumers or retry workers touch the same entity.

### 8.2. Distinguishing Duplicates from Stale Events

Suppose `currentVersion = 4`:

| Received Version | Possible Interpretation | Handling Approach |
|---:|---|---|
| 5 | Next step | Apply if state transition is valid |
| 4 | Possible duplicate of same version | Check event ID or processed-events table |
| 3 | Old/stale event | Do not overwrite newer state |
| 7 | Gap for versions 5 and 6 | Hold or recover missing events |

Version does not replace event ID. Two distinct events might share a version if the domain model allows multiple events within a single transaction; in that case, use finer sequence numbers or an explicit versioning convention.

## 9. Per-Key Holdback: Block the Failing Entity, Let Others Continue

If business logic requires per-entity ordering without stalling the entire partition, build a holdback mechanism.

When version 1 of `order-42` fails:

1. Mark `order-42` as blocked at version 1.
2. When version 2 of `order-42` arrives, do not apply it immediately.
3. Persist version 2 into a durable waiting store.
4. Events for `order-57` can continue processing.
5. Once version 1 succeeds on retry, process version 2 next.
6. Clear the blocked state once the entity catches up.

~~~text
order-42:
  version 1 -> retry, blocked
  version 2 -> hold
  version 3 -> hold

order-57:
  version 1 -> process
  version 2 -> process

After order-42 version 1 succeeds:
  order-42 version 2 -> process
  order-42 version 3 -> process
~~~

This isolates failures per entity rather than per partition. However, holdback state must be persisted durably so consumer restarts do not lose waiting events.

### 9.1. What Components Does Holdback Require?

A typical design needs:

- Entity ID and pending version.
- Event ID and payload or payload reference.
- Retry status and attempt count.
- Next eligible retry timestamp.
- Blocked/unblocked state.
- Lock or lease mechanism so only one worker processes an entity at a time.
- Cleanup/completion logic after side effects commit.

Never keep waiting events solely in memory. If the process crashes, in-memory events are lost even if Kafka offsets have been committed.

### 9.2. Avoiding Logical Deadlocks

If an entity is blocked on version 1, never require version 2 to complete before version 1 can retry. Holdback state must allow missing versions to be processed independently.

Set limits on waiting event counts and wait duration. If an entity stays blocked too long, alert and escalate to operations rather than accumulating indefinitely.

## 10. Partition-Level vs. Key-Level Retry

These two scopes involve different trade-offs.

| Criterion | Partition-Level Blocking Retry | Per-Key Holdback |
|---|---|---|
| Blocked scope | Every key in the partition | Only the failing entity |
| Complexity | Lower | Higher |
| Partition ordering | Easy to maintain | Requires version and completion tracking |
| Throughput under poison events | Can drop sharply | Other entities keep progressing |
| Waiting state storage | No separate holdback store needed | Requires durable storage |
| Operations | Easier to reason about | Must monitor blocked entities and backlogs |
| Best fit | Low-error workflows with strict partition-wide order | Many independent entities requiring fault isolation |

If a partition carries many independent entities, blocking retry can let one failing order stall thousands of others. Holdback narrows blast radius, but requires careful data and concurrency design.

There is no absolute right answer. Measure error rates, recovery times, and business impact before deciding.

## 11. Classify Errors Before Retrying

Not every exception should be retried.

| Error Category | Examples | Handling Approach |
|---|---|---|
| Transient errors | Timeout, connection reset, HTTP 503 | Finite retry with backoff |
| Rate limit | HTTP 429 | Retry per `Retry-After` or backoff with jitter |
| Data errors | Malformed JSON, missing required field | Do not retry endlessly; route to DLT |
| Permanent business errors | Cancelled order, invalid state | Quarantine or handle per business rules |
| Config errors | Bad credentials, missing ACLs | Fix config; retries will not self-heal |
| Schema errors | Incompatible schema | Check versions; DLT or await rollout |
| Prolonged dependency outage | Database outage | Bounded retry, circuit breaker, and backpressure |

Whether an error is retryable should depend on root cause, not merely the exception superclass.

### 11.1. Exponential Backoff and Jitter

If many consumers retry after the exact same fixed interval, they can create a traffic spike when downstream recovers.

Exponential backoff progressively increases wait times:

\[
delay_n = \min(delay_{max}, delay_{base} \times multiplier^{n-1})
\]

Jitter can be added to spread retry timing:

\[
actualDelay = random(0, delay_n)
\]

These formulas are illustrative. Select jitter strategies and bounds matching SLAs. Never let retries extend past data retention or allowed business windows.

## 12. Idempotency: Records May Be Processed Multiple Times

Retry topics, DLT replays, and consumer restarts can all cause the same event to be processed repeatedly. Therefore, side effects must be designed to be idempotent.

One approach stores event IDs in an inbox table with a unique constraint:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Within one database transaction:

1. Insert the event ID into the inbox.
2. If the event ID already exists, skip re-applying the side effect.
3. Check the aggregate version.
4. Update state.
5. Commit the transaction.

If the consumer crashes after database commit but before Kafka offset commit, the record may be redelivered. The inbox prevents redelivery from duplicating side effects.

Idempotency alone does not enforce ordering. An older-version event carrying a new event ID still needs to be rejected via version/state transition checks.

## 13. DLT and Controlled Replay

A DLT holds records that remain unprocessable after the retry policy. DLTs require clear operational procedures:

- Alert when DLT counts climb.
- Store exceptions and original metadata.
- Classify data, business, and infrastructure failures.
- Identify root cause before replaying.
- Replay into the source topic or a controlled recovery stream.
- Verify key, partition, event ID, and aggregate version.
- Audit who executed the replay, when, and why.

### 13.1. DLT Replay Can Invert Ordering

Suppose version 1 and version 2 both enter the DLT, and an operator replays version 2 first. If the consumer does not validate versions, state can transition incorrectly.

During replay:

1. Group records by entity key.
2. Sort by aggregate version or business sequence.
3. Verify whether earlier events were already applied.
4. Replay missing versions first.
5. Verify state after each batch.
6. Monitor duplicates and side effects.

Never blindly replay an entire DLT into production. Run dry-runs, rate limits, and prepare rollback or business compensation plans.

### 13.2. Preserve Original Metadata

When routing records to retry topics or DLTs, preserve:

- Original topic, partition, and offset.
- Entity key.
- Event ID and aggregate version.
- Original timestamp.
- Retry attempt and exception.
- Trace/correlation ID.

Frameworks may store some original metadata in headers. Exact header names depend on Spring Kafka version and settings; applications should use framework APIs rather than hardcoding internal header names.

## 14. Spring Kafka: Choosing Blocking vs. Retry Topics

Spring Kafka supports both blocking retries via error handlers and non-blocking retries via retry topics.

### 14.1. Blocking Retry with `DefaultErrorHandler`

Configuration pattern:

~~~java
@Bean
public DefaultErrorHandler errorHandler(
        KafkaTemplate<Object, Object> template) {

    DeadLetterPublishingRecoverer recoverer =
        new DeadLetterPublishingRecoverer(
            template,
            (record, exception) ->
                new TopicPartition(
                    record.topic() + ".DLT",
                    record.partition()
                )
        );

    DefaultErrorHandler handler =
        new DefaultErrorHandler(
            recoverer,
            new FixedBackOff(1_000L, 3L)
        );

    handler.addNotRetryableExceptions(
        InvalidOrderEventException.class
    );

    return handler;
}
~~~

This configures in-place retry with finite backoff and routes recovered records to a DLT. Attach the handler to the listener container factory and configure the DLT appropriately.

### 14.2. Non-Blocking Retry with `@RetryableTopic`

~~~java
@RetryableTopic(
    attempts = "5",
    backoff = @Backoff(
        delay = 2_000,
        multiplier = 2.0,
        maxDelay = 60_000
    )
)
@KafkaListener(
    topics = "order-events",
    groupId = "order-projection"
)
public void consume(
        ConsumerRecord<String, OrderEvent> record) {

    projection.apply(record.key(), record.value());
}
~~~

Spring Kafka manages retry topics and forwards records per the backoff policy. Review version-specific considerations:

- Retry topic naming and topic creation.
- Partition counts and replication factors for retry/DLT topics.
- Included or excluded retry exceptions.
- DLT handlers and failing-record publishing behavior.
- Serializers/deserializers for both valid records and raw failing payloads.
- Concurrency and consumer groups for retry listeners.
- Impact on key-based ordering.
- Potential retry topic lag when downstream stays down.

Non-blocking retry is unsuitable if you strictly require that later events on the same partition/entity never process ahead of a failing event, unless protected by version gates or holdback.

### 14.3. Do Not Mix Both Strategies Without Clear Boundaries

An application may retry certain exceptions blocking and route others to retry topics, provided exception classification is explicit. If the same exception is sometimes blocking and sometimes non-blocking, ordering behavior becomes unpredictable and hard to operate.

Create an error classification table and standardize policies:

| Exception | Retry Policy | Allow Later Events to Continue? |
|---|---|---|
| DatabaseTimeoutException | Retry topic or blocking per ordering needs | Per entity requirement |
| InvalidPayloadException | Immediate DLT | Usually yes, once isolated |
| RateLimitException | Retry topic with delay | Yes, if protected by version gate |
| OutOfOrderEventException | Holdback or conditional retry | Do not apply out-of-version events |
| AuthenticationException | Stop/alert and fix configuration | Do not retry aggressively |

## 15. Retry Topics and Multiple Topics: No Total Order

If a workflow emits events across multiple topics, ordering must be managed even more explicitly at the application layer.

~~~text
orders:
  OrderCreated(order-42)

payments:
  PaymentAuthorized(order-42)

inventory:
  InventoryReserved(order-42)
~~~

Each topic has separate partition logs. Even with the same key `order-42`, Kafka provides no shared offset or total order across `orders`, `payments`, and `inventory`.

If an event in `orders` retries, an event in `payments` can still be processed. To protect workflows, you can:

- Use a single `aggregate-events` topic carrying multiple event types.
- Attach `aggregateVersion` across all steps.
- Use a saga/state machine to coordinate state transitions.
- Verify prerequisites before applying side effects.
- Hold events if preceding steps have not completed.

Kafka transactions can write multiple records atomically within Kafka, but do not establish business ordering across topics and do not cover external databases or APIs.

## 16. Observing Retries and Ordering Impact

Do not track only total retry counts. Observe by topic, key, and version to spot out-of-order entities.

| Metric or Signal | Meaning |
|---|---|
| Retry topic lag | Records piling up waiting to retry |
| DLT record count | Failures not automatically recovered |
| Retry attempts per event | Attempt counts and common failure categories |
| Retry age | Age of a record since its first failure |
| Main topic consumer lag | Whether the main consumer is making progress |
| Version gap count | Later steps arriving before earlier versions completed |
| Stale event count | Older events arriving after newer state |
| Duplicate event ID | Records redelivered or republished redundantly |
| Per-key blocked duration | Entities held back for too long |
| Retry publish failure | Framework unable to forward records to a retry topic |

Logs should include:

~~~text
entityKey=order-42
eventId=evt-1001
aggregateVersion=1
originalTopic=order-events
originalPartition=2
originalOffset=100
retryAttempt=2
exception=DatabaseTimeoutException
nextRetryAt=2026-11-20T10:30:00Z
~~~

Avoid logging full payloads if they contain sensitive data. Event ID, sanitized keys, and original coordinates are typically sufficient for investigation.

## 17. Runbook When Retries Cause Out-of-Order State

When detecting that version 2 was applied while version 1 sits in a retry topic:

1. Identify the entity key and current aggregate version.
2. Temporarily halt new events for that entity from creating further side effects if needed.
3. Inspect retry topics and DLT to locate missing versions.
4. Check event IDs to separate duplicates from unprocessed events.
5. Recover missing versions in order.
6. Use conditional updates or a state machine so newer state is not overwritten.
7. If irreversible side effects already occurred, issue business compensation.
8. Verify final state and release the entity from holdback.
9. Adjust the retry policy if similar failures can recur.

Never arbitrarily reset offsets on the main topic to restore order. Resetting offsets can replay many records and trigger duplicate side effects.

## 18. Choosing a Retry Strategy by Workload

| Workload | Characteristics | Typically Suitable Strategy |
|---|---|---|
| Ledger or financial transactions | Very strict ordering and correctness | Bounded blocking retry, version gate, inbox/outbox |
| Order workflow | Steps of the same order must run sequentially | Key=`orderId`, version, blocking or per-key holdback |
| Notifications | Can tolerate delays or bounded reordering | Retry topics, idempotent delivery |
| Telemetry | High volume; some data errors acceptable | Finite retries, DLT, and batch handling |
| Projections/read models | Rebuildable or replayable | Retry topics + version check + rebuild strategy |
| Inventory reservation | Must not deduct/reserve stock twice | Idempotency, conditional updates, and version gates |

These are initial design guidelines. Confirm RPO, RTO, business ordering, and duplicate consequences before deploying.

## 19. Common Mistakes

- **Assuming the same key guarantees order across retry topics:** each topic is a separate log.
- **Using non-blocking retry for strict workflows without version gates:** later steps can overtake failing events.
- **Retrying infinitely:** poison messages can cause retry storms and backlog buildup.
- **Skipping exception classification:** permanent data errors get retried like transient network glitches.
- **Having a DLT with no replay runbook:** records sit isolated with no recovery path.
- **Replaying DLTs without sorting by entity version:** state can break again.
- **Committing offsets right after enqueueing to workers:** crashes can lose incomplete tasks.
- **Non-idempotent consumers:** retries or replays duplicate side effects.
- **Increasing retry delays without tracking record age:** events exceed business SLAs.
- **Dropping original metadata:** hard to trace records from retry/DLT back to source partitions.
- **Treating retry topics as exact delay timers:** actual retry timing also depends on lag and scheduling.
- **Assuming Kafka transactions protect databases:** Kafka transactions do not cover side effects outside Kafka.

## 20. Retry Topic Design Checklist

| Item | Question to Confirm |
|---|---|
| Error classification | Which errors retry and which go straight to DLT? |
| Retry count | Is the number of attempts bounded? |
| Backoff | Are exponential backoff, max delay, and jitter appropriate? |
| Ordering scope | Is strict ordering needed partition-wide or per entity key? |
| Key preservation | Is the original key preserved when publishing retries? |
| Partitioning | Does the retry topic use an appropriate partition strategy? |
| Version gate | Do consumers detect duplicates, stale events, and gaps? |
| Holdback | Do later events for a failing entity need durable storage? |
| Idempotency | Are side effects protected against duplicates? |
| DLT | Are alerting, investigation, and controlled replay in place? |
| Observability | Are retry age, lag, DLT, and version gaps monitored? |
| Retention | Do retry/DLT topics retain data long enough for operations? |
| Capacity | Do retry consumers and downstreams have capacity when backlogs clear? |
| Spring Kafka | Are annotations/error handlers compatible with version and listener type? |

## 21. Conclusion

Retry topics decouple failing records from the main flow and reprocess them after a delay so the main consumer can keep advancing. In exchange, newer events with the same key can overtake a retrying event. Sharing a key only routes records to partitions within each topic; it does not enforce total order across the main topic, retry topics, and DLT.

When strict ordering matters, in-place blocking retries preserve partition order better, though they can block other entities in the same partition. When non-blocking retries are required, use aggregate versions, idempotent consumers, and conditional state transitions; when per-entity fault isolation is needed, build durable per-key holdback. DLTs and replays must have runbooks, retain original metadata, and restore state in version order.

A reliable retry strategy always combines error classification, finite retries, backoff, idempotency, backlog visibility, and recovery procedures. Choose your strategy based on the business impact of late or out-of-order events, not merely to keep the consumer moving.
