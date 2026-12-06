# Process for Repairing Data and Redriving Failed Records into the Stream

In event streaming systems, not every failed record should be discarded or immediately re-sent. Some errors last only seconds, such as timeouts or brief downstream outages; some stem from invalid data; others arise from incompatible code or schemas. Each group demands a distinct recovery path.

A sound workflow preserves traceability to the original record, bounds retries, avoids infinite loops, fixes the root cause, and controls how records re-enter the stream. Merely moving records to a Dead Letter Topic (DLT) and auto-replaying them risks repeating identical errors, duplicating side effects, or scrambling event order.

This lesson constructs an end-to-end production workflow from failure detection through data repair, redriving records, and verifying outcomes.

## 1. Distinguishing Retry, Repair, and Redrive

Three operations often go together, each serving a distinct purpose:

- **Retry:** re-attempting processing of the same record after a transient failure may have cleared.
- **Repair:** fixing the root cause preventing processing—whether code, configuration, reference data, or event content.
- **Redrive:** returning an isolated or repaired record into a processing stream for re-execution.

For example, a consumer receives `OrderCreated` while the database is briefly unreachable:

1. Consumer retries a few times with backoff.
2. If the database recovers, the record processes and the offset is acknowledged.
3. If retries exhaust, the record moves to the DLT.
4. Operations confirms the database is healthy.
5. The record is redriven for consumer reprocessing.

Another case: a record carries `currency=VNDX`, while the system supports only `VND`, `USD`, and `EUR`. Retrying will never fix bad data. Verify the upstream source, repair the payload or emit an adjustment event, and only then redrive.

| Action | Question to Answer | Goal |
|---|---|---|
| Retry | Can the error clear on its own after waiting? | Reprocess the same record |
| Repair | What is the root cause and where must it be fixed? | Eliminate the failing condition |
| Redrive | Which stream will the record re-enter and how is it identified? | Controlled recovery |

## 2. Classify Errors Before Retrying

Never apply the same retry policy to every exception. Start by classifying errors by recoverability.

| Error Category | Examples | Handling Approach |
|---|---|---|
| Transient errors | Network timeout, connection reset, HTTP 503 | Bounded retry with backoff |
| Overload or throttling | HTTP 429, exhausted database connection pool | Backoff, cap concurrency, honor `Retry-After` if present |
| Data errors | Missing required field, invalid enum, bad format | Never retry blindly; quarantine and repair data |
| Compatibility errors | Consumer does not yet support new schema version | Upgrade code/schema then replay |
| Configuration errors | Wrong endpoint, expired credentials, missing ACLs | Fix config/permissions; retry only after confirming cause resolved |
| Business errors | Order already closed, invalid state transition | Verify rules; may need compensating event or manual handling |
| Repeatedly failing records | Poison pill, payload always crashes consumer | Isolate in DLT and investigate separately |

### 2.1. Distinguishing Transient vs. Permanent Errors

Transient errors are likely to resolve after waiting—for example, a brief database failover or downstream HTTP 503 during deployment.

Permanent errors do not disappear by trying again—such as malformed JSON, missing `orderId`, unsupported currency codes, or domain invariant violations.

Some errors straddle both groups. HTTP 401 may indicate bad credentials or an expired refreshable token; Schema Registry errors may stem from network glitches or a missing schema. Inspect specific error details and system state rather than judging solely by coarse exception superclasses.

### 2.2. Poison Pills

A poison pill is a record that consistently fails reading or processing. Examples:

- Oversized or un-deserializable payload.
- Field with an incompatible data type.
- A value causing code to throw on every execution.
- Event violating invariants so database constraints repeatedly reject it.

If the consumer retries infinitely on the same record, the partition stalls and blocks subsequent records. Bound retries, route failing records to a DLT, or pause the partition while fixing the root cause.

## 3. Designing Bounded Retries

Retries provide resilience against temporary faults, yet each attempt consumes resources. Infinite retries can amplify incidents: while a database struggles, consumers fire extra requests, slowing the database further and triggering even more retries.

A retry policy should define:

- Maximum attempt count.
- Wait interval between attempts.
- Exponential vs. fixed backoff.
- Jitter to disperse concurrent requests.
- Which exceptions are retryable.
- Maximum processing duration per record.
- Terminal action once retries exhaust.

### 3.1. Fixed Backoff

Fixed backoff waits the exact same duration between retries.

Example:

| Attempt | Relative Time |
|---:|---:|
| Initial attempt | 0 seconds |
| Retry 1 | After 1 second |
| Retry 2 | After 1 more second |
| Retry 3 | After 1 more second |
| Retries exhausted | Move to DLT or halt processing per policy |

Fixed backoff is straightforward and fits brief glitches with predictable recovery windows.

### 3.2. Exponential Backoff and Jitter

Exponential backoff increases wait intervals with each attempt:

\[
d_n = \min(d_{\max}, d_0 \times m^{n-1})
\]

Where:

- \(d_0\): initial wait duration.
- \(m\): multiplier, typically greater than 1.
- \(d_{\max}\): maximum wait duration.
- \(n\): retry sequence number.

Example with \(d_0=1s\), \(m=2\), \(d_{\max}=30s\):

| Retry Attempt | Wait Duration |
|---:|---:|
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 | 16 seconds |
| 6 | 30 seconds |

Jitter adds random variance to wait intervals. If thousands of consumers retry at exactly 30 seconds after an outage, they hammer the downstream together right as it recovers. Jitter spreads that load.

### 3.3. Retry Budgets

Do not cap attempt counts alone; cap total retry duration as well. For instance, allow up to 5 retries within at most 2 minutes. Once expired, move to DLT or operational intervention.

Retry budgets protect SLAs and keep records from lingering endlessly in the main stream.

## 4. Blocking Retry vs. Retry Topics

Kafka consumers have two common retry patterns.

### 4.1. Blocking Retry at the Consumer

The consumer holds the current record and retries inside the same processing flow. While retrying, the partition may not advance to later records.

~~~mermaid
flowchart TD
    A["Consumer receives record"] --> B["Business processing"]
    B --> C{"Succeeded?"}
    C -->|Yes| D["Commit next offset"]
    C -->|No| E{"Retry budget left?"}
    E -->|Yes| F["Backoff"]
    F --> B
    E -->|No| G["Publish to DLT or stop"]
    G --> H["Advance offset only on valid recovery"]
~~~

Advantages:

- Easier to preserve per-partition processing order.
- No extra retry topics required.
- Simpler logic and observability.
- Fits short glitches and strict ordering requirements.

Trade-offs:

- Failing records block subsequent records in the same partition.
- Consumer thread stays occupied during backoff.
- Long handling risks exceeding `max.poll.interval.ms` and triggering rebalances.
- Unsuited for multi-minute or multi-hour retry delays.

### 4.2. Retry Topics

With retry topics, failing records move to an intermediate delayed topic. The main consumer advances to later records while a retry consumer handles delayed attempts.

Example:

~~~text
orders
   |
   | processing failed
   v
orders-retry-1s
   |
   | still failing
   v
orders-retry-10s
   |
   | still failing
   v
orders-retry-1m
   |
   | retries exhausted
   v
orders.DLT
~~~

Advantages:

- Avoids stalling the main consumer for long periods.
- Supports long retry schedules.
- Easy to monitor backlog per retry tier.
- Lets teams dedicate isolated capacity to retry workloads.

Trade-offs:

- Increases topic, partition, consumer counts, and operational overhead.
- Order between original and retried records can shift.
- Requires retaining metadata to trace back to the original record.
- Must coordinate retry publishing with source offset commits.
- Records can bounce across retry topics if policies are misconfigured.

### 4.3. Retry Topics Can Alter Ordering

Suppose one partition contains these events:

| Source Offset | Event | Outcome |
|---:|---|---|
| 10 | OrderCreated | Failed, moved to retry topic |
| 11 | OrderPaid | Succeeded on main topic |

The consumer processes offset 11 before offset 10 returns from the retry topic. If business rules require `OrderCreated` to finish before `OrderPaid`, state can invert.

Therefore:

- Use blocking retry when strict per-partition ordering is required.
- Use retry topics when later records may advance and logic handles out-of-order arrivals.
- For per-entity ordering, attach entity sequence/versions and validate before applying events.
- Alternatively, hold back events for that entity until earlier events recover.

Retry topics do not guarantee ordering merely because records retain the same Kafka key.

## 5. What Is a Dead Letter Topic For?

A Dead Letter Topic (DLT) holds records that exhausted retries or cannot be processed automatically. It acts as a quarantine zone for investigation and recovery.

Example naming:

- Source topic: `orders`
- DLT: `orders.DLT`
- Retry topic: `orders-retry-1m`

A DLT record should preserve:

- Original payload or readable failing payload.
- Key and required business headers.
- Original topic, partition, and offset.
- Original timestamp if available.
- Exception class, message, and appropriate stack trace.
- Attempt count and last retry timestamp.
- Consumer group and processing service.
- Correlation ID, event ID, and trace ID.

Never log only an exception message and discard the payload. Operations needs the exact failing record to repair it.

### 5.1. DLT Partitions

With `DeadLetterPublishingRecoverer`, the default resolver routes records to `<topic>.DLT` while preserving the source partition. Under this routing, the DLT needs partitions matching the source topic.

If the source topic has 12 partitions and the DLT has only 3, publishing to partition 8 fails when the resolver keeps the original partition index. Provision the DLT with matching partitions or configure a resolver selecting valid target partitions.

### 5.2. A DLT Is Not Infinite Storage

Set retention aligned with incident workflows and audit needs. Establish:

- DLT owners and triage responsibility.
- DLT handling SLAs.
- Alerts for rapid DLT growth or aging records.
- Retention and backup rules where required.
- ACLs restricting read/write access.
- Encryption and sensitive-data masking policies.

DLTs can contain broken payloads, personal data, or sensitive details. Apply data protection standards at least as strict as the source topic.

## 6. Spring Kafka: `DefaultErrorHandler` and DLT

Spring Kafka offers `DefaultErrorHandler` for retries and invokes a recoverer once retries exhaust. `DeadLetterPublishingRecoverer` is a standard recoverer publishing records to a DLT.

Configuration example:

~~~java
@Bean
DefaultErrorHandler kafkaErrorHandler(
        DeadLetterPublishingRecoverer recoverer) {

    DefaultErrorHandler handler = new DefaultErrorHandler(
            recoverer,
            new FixedBackOff(1_000L, 3L)
    );

    handler.addNotRetryableExceptions(
            IllegalArgumentException.class
    );

    return handler;
}
~~~

In this example, the handler waits 1 second between retries and allows 3 retries after the initial attempt. Once exhausted, the recoverer publishes the record to the DLT per the configured resolver.

Verification checklist:

- Which exceptions retry and which do not.
- Whether the DLT exists with adequate partitions.
- Whether the DLT producer's serializer handles both normal payloads and raw broken payloads.
- Whether DLT publish failures surface so source records are not falsely marked recovered.
- Whether offsets advance only after valid recovery per policy.
- Whether metrics and logs record retry attempts and DLT publish success/failure.

### 6.1. Deserialization Errors Before the Listener

If JSON or schemas fail deserialization, the listener is never invoked. Use `ErrorHandlingDeserializer` to bring deserialization failures into Spring Kafka's error-handling flow.

Consumer configuration example:

~~~java
props.put(
    ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    ErrorHandlingDeserializer.class
);

props.put(
    ErrorHandlingDeserializer.VALUE_DESERIALIZER_CLASS,
    JsonDeserializer.class.getName()
);
~~~

Configure trusted packages and type mappings on the delegate `JsonDeserializer` for your application. Never open trusted packages widely if payloads may come from untrusted sources.

When a DLT receives records whose values failed deserialization into objects, the DLT publisher needs a serializer supporting raw `byte[]` payloads. Test deserialization failure paths explicitly; never assume a single JSON serializer can publish every DLT record type.

## 7. Spring Kafka: `RetryableTopic` and `DltHandler`

For long retry delays or offloading retries from the main consumer, Spring Kafka provides non-blocking retry topics via `@RetryableTopic`.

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
    groupId = "orders-service"
)
public void consume(OrderEvent event) {
    orderService.process(event);
}

@DltHandler
public void handleDlt(
        OrderEvent event,
        @Header(KafkaHeaders.RECEIVED_TOPIC) String topic) {

    log.error("Order event moved to DLT topic={}", topic);
    dltAuditService.record(event);
}
~~~

Here, `attempts="4"` sets four total deliveries including the initial attempt; backoff scales exponentially up to 30 seconds. The DLT handler should persist audit state and raise alerts rather than auto-redriving endlessly.

Non-blocking retries excel for long waits without stalling main partitions, though they can reorder records. Verify compatibility with your Spring Kafka version, especially regarding batch listeners and transactions.

## 8. Data Repair Workflow Before Redrive

Once records land in a DLT, do not immediately re-send all of them. First understand the failure and pick the right repair strategy.

Operational workflow:

~~~mermaid
flowchart TD
    A["Detect DLT record"] --> B["Triage and classify error"]
    B --> C{"Root cause clear?"}
    C -->|No| D["Keep isolated, gather logs/traces"]
    D --> B
    C -->|Yes| E{"What needs fixing?"}
    E -->|Code or config| F["Fix and deploy tested release"]
    E -->|Payload or reference data| G["Produce audited repair"]
    E -->|Wrong side effect applied| H["Emit compensating event"]
    F --> I["Validate on copy / single record"]
    G --> I
    H --> I
    I --> J{"Result correct?"}
    J -->|No| D
    J -->|Yes| K["Canary redrive"]
    K --> L{"Metrics and business OK?"}
    L -->|No| M["Halt redrive and investigate"]
    L -->|Yes| N["Bounded redrive of remainder"]
    N --> O["Reconcile and close incident"]
~~~

### 8.1. Fixing Code or Configuration

When payloads are valid yet consumer code had a bug, fix the code and deploy a verified build. Once tested, redrive original records unmodified.

Example: old consumer code assumed `discount` was always non-null while the schema allowed null. After deploying proper null handling, original records process cleanly as-is.

### 8.2. Repairing Payloads

When payloads themselves are wrong, never mutate records already appended to Kafka logs. Kafka logs are append-only; produce a new record linked to the original.

A repaired event should include:

- `eventId` or `correctionId` per system convention.
- `originalEventId` linking back to the original event.
- `correlationId` and `causationId`.
- Schema version.
- Repair reason and referenced incident/ticket.
- Actor or service executing the correction.
- Correction creation timestamp.

Be explicit about event IDs:

- If retrying the exact same logical event whose side effects never completed, keep the original event ID so idempotency treats it as the same event.
- If issuing a brand-new correction event, assign a new event ID and link `originalEventId`.
- If the database already recorded the original event ID as processed yet an intentional re-execution is needed, never delete deduplication records arbitrarily. Use a correction ID or processing generation under approved business rules.

### 8.3. Correcting State with Compensating Events

If the original event already executed and produced wrong state, redriving the old event can worsen the error.

Example:

- Original event deducted 5 units of inventory.
- Later investigation reveals the order only held 3 units.
- Re-sending the old event could deduct 5 more units.
- The proper fix is emitting a compensating event adding back 2 units or an inventory adjustment per business rules.

Compensating events append new changes to bring state back into alignment rather than erasing event history.

## 9. Redriving Records from the DLT

Redriving republishes DLT records back into a processing stream. Before acting, choose the destination and metadata preservation rules.

Options:

| Redrive Approach | When Suitable | Notes |
|---|---|---|
| DLT → source topic | Root cause fixed, original payload valid | Record receives a new offset; requires idempotency |
| DLT → repair topic → main consumer | Validation/transformation needed before re-entering stream | Adds a processing step and intermediate topic |
| DLT → dedicated replay topic | Need to re-run via a separate consumer group | Does not disturb production group offsets |
| Repaired payload → source topic | Original data invalid and valid correction produced | Preserve `originalEventId` and correction audit |
| Emit compensating event | Original side effect applied with wrong outcome | Requires business logic for compensating events |

### 9.1. Preserving Original Traceability

When redriving, preserve:

- `originalTopic`
- `originalPartition`
- `originalOffset`
- `originalTimestamp`
- `originalEventId`
- `redriveId`
- `redriveAttempt`
- `incidentId`
- `repairReason`
- `redrivenAt`

Do not rely solely on new offsets, since redriven records are fresh appends with new offsets. Original coordinates link events during investigations.

With Spring Kafka, `DeadLetterPublishingRecoverer` adds DLT headers for original location and exception details. During redrive, decide which headers stay and which old error headers are removed or archived into audit metadata so stale exception headers do not cause the redriven record to look failed again.

### 9.2. Basic Java Redrive Example

Example service republishing a verified record from DLT back to the source topic:

~~~java
public void redrive(
        ConsumerRecord<String, OrderEvent> failed,
        OrderEvent repaired,
        String incidentId) throws Exception {

    Headers headers = new RecordHeaders();

    headers.add(
        "original-topic",
        failed.topic().getBytes(StandardCharsets.UTF_8)
    );
    headers.add(
        "original-partition",
        Integer.toString(failed.partition()).getBytes(StandardCharsets.UTF_8)
    );
    headers.add(
        "original-offset",
        Long.toString(failed.offset()).getBytes(StandardCharsets.UTF_8)
    );
    headers.add(
        "incident-id",
        incidentId.getBytes(StandardCharsets.UTF_8)
    );
    headers.add(
        "redrive-id",
        UUID.randomUUID().toString().getBytes(StandardCharsets.UTF_8)
    );

    ProducerRecord<String, OrderEvent> replay =
            new ProducerRecord<>(
                "orders",
                failed.partition(),
                null,
                failed.key(),
                repaired,
                headers
            );

    kafkaTemplate.send(replay).get(10, TimeUnit.SECONDS);
}
~~~

This is an illustrative example. In production:

- Match serializers to the target topic.
- Verify the target partition exists; if partition counts changed, never send to an out-of-range partition.
- Retain necessary business headers while stripping obsolete error headers.
- Do not default to null timestamps if business event-time preservation is required; preserve the original timestamp in headers and record the redrive timestamp.
- Record pre/post audit entries for reconciliation.
- Confirm the `Future` completes cleanly before marking the redrive as sent.

### 9.3. Do Not Delete DLT Records Right After Republishing

A successful redrive publish only proves the broker accepted the new record per producer ACK. It does not prove consumers processed it successfully.

Retain the DLT record until:

- The redriven record is consumed.
- Business processing completes.
- Offsets/checkpoints commit.
- Business outcomes reconcile.
- The incident closes per procedure.

Mark DLT records as redriven in an audit store or dedicated audit topic. Do not try to delete individual records from Kafka logs; let retention expire them per policy.

## 10. Preserving Idempotency During Redrives

Redrives create new producer publishes. An idempotent producer does not block business duplicates caused when an operator intentionally republishes a record.

Use stable event IDs and consumer-side inbox/deduplication. For example, a processed-events table keyed by logical event ID:

~~~sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL,
    result_code VARCHAR(50) NOT NULL
);
~~~

When receiving an event, the consumer writes the event ID and business update in one database transaction. If the event ID already exists, the consumer treats it as redelivery and avoids repeating side effects.

When a correction is a new business event, give it a distinct `correctionId` linked to the original event. Never reuse event IDs in a way that causes deduplication to drop valid corrections.

## 11. Controlling Ordering During Redrives

Redriving an old record into the source topic appends it to the end of the log, assigning a newer offset higher than existing records. Kafka cannot insert records back at historical offsets.

Example:

| Order | Event | Status |
|---:|---|---|
| Offset 100 | OrderCreated | Routed to DLT |
| Offset 101 | OrderPaid | Processed |
| Offset 102 | OrderShipped | Processed |
| Offset 150 | OrderCreated redrive | Republished after repair |

If business logic assumes events always apply in arrival order, offset 150 can arrive after the entity has already transitioned to `shipped`.

Controls:

- Attach monotonically increasing sequences/versions per entity.
- Reject or hold events when later versions lack earlier versions.
- Pause affected partitions during repair when strict ordering is mandatory.
- Redrive in original order and validate current state before applying.
- For events already superseded by later events, issue corrections/compensations instead of blind replays.

Historical ordering cannot be restored merely by sending old records back to the source topic.

## 12. Batched Redrives and Rate Throttling

Never redrive hundreds of thousands of records simultaneously against an unverified downstream. A massive replay spike can overwhelm databases or drive consumer lag up dramatically.

Safe rollout procedure:

1. Count records by exception type, source topic, partition, and timestamp.
2. Select a small sample covering each failure class.
3. Run a rate-limited canary redrive.
4. Monitor error rates, retry rates, DLT rates, and downstream latency.
5. Scale batch size gradually once metrics stay healthy.
6. Halt immediately on duplicates, ordering violations, or new errors.
7. Reconcile redriven record counts against business successes.

Controls to configure:

- Maximum records per batch.
- Maximum records per second.
- Maximum concurrent redrive workers.
- Maximum retry/redrive generations.
- Pause/resume kill switch.
- Time window and partition filters.
- Event type or incident ID allowlists.

## 13. Replaying via Consumer Offset Reset

Another way to re-read historical data is resetting a consumer group's offsets:

~~~bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group orders-service \
  --topic orders \
  --reset-offsets \
  --to-earliest \
  --dry-run
~~~

After reviewing output, apply with `--execute`. Other options include `--to-offset`, `--shift-by`, `--to-datetime`, and `--to-latest` depending on CLI version.

Exercise extreme caution:

- Offset resets alter progress for the specified consumer group.
- Per-partition resets re-deliver many already-processed records.
- It is not a selective tool for replaying a single record.
- Never reset an active production group without stopping consumers and following an explicit plan.
- Prefer a dedicated replay consumer group for testing or state rebuilds.
- Since resetting re-runs side effects, idempotency remains mandatory.

Use DLT redrives to selectively recover specific failing records. Use offset resets when replaying an entire partition/time/offset range and accepting reprocessing of every record in that span.

## 14. Publishing to Retry/DLT and Committing Source Offsets

An important failure window exists when a consumer publishes to a retry topic or DLT and commits the source offset.

Without transactions, these are two separate writes:

- Retry/DLT publish succeeds, source offset commit fails: the record may be sent to retry/DLT again after consumer restart.
- Source offset commits first, retry/DLT publish fails: the source record can be skipped with no retry copy saved.

Under at-least-once design, tolerate potential duplicates and deduplicate by event ID in retry/DLT consumers. When atomicity between retry/DLT outputs and input offsets is required, use Kafka transactions with a transactional producer sending source offsets into the transaction; Spring Kafka offers transaction-capable listener containers with matching rollback and recovery support.

Never assume calling `KafkaTemplate.send()` followed by a separate consumer offset commit is atomic.

## 15. DLT Incident Runbook

A minimal incident runbook can follow these stages:

### Step 1: Triage

- Identify the DLT topic, consumer group, and service.
- Count failing records, inspect ages, and check partition distribution.
- Classify exceptions and trace logs.
- Determine whether errors are ongoing or resolved.
- Check whether any partial side effects occurred prior to failure.

### Step 2: Containment

- Pause automatic redrives if the root cause is unclear.
- Preserve DLT records and audit metadata.
- Group records by event type, schema version, or source.
- Scope the set of impacted entities.

### Step 3: Fix Root Cause

- Fix code/config/reference data or construct corrected events.
- If incorrect side effects already executed, design compensating events.
- Validate in staging or on a safe copy.
- Verify idempotency and ordering guards.

### Step 4: Canary Redrive

- Select a few representative records.
- Attach `incidentId` and `redriveId`.
- Publish at a low rate.
- Confirm producer ACKs, consumer processing success, and offset commits.
- Verify database/business state.

### Step 5: Controlled Redrive

- Expand in measured batches.
- Cap throughput and concurrency.
- Watch for new retries or fresh DLT entries.
- Halt if error rates or downstream latencies breach thresholds.

### Step 6: Reconciliation and Incident Closure

- Compare initial DLT counts, redriven counts, and business successes.
- Confirm duplicates were properly deduplicated.
- Verify no entity ended up with broken ordering or state.
- Archive the repair report and root cause.
- Apply retention/cleanup per policy.

## 16. Metrics and Auditing for Retries, DLTs, and Redrives

Track these metrics:

| Metric | Meaning |
|---|---|
| `retry_attempt_total` | Total retry attempts |
| `retry_exhausted_total` | Records exhausting retry budgets |
| `dlt_publish_total` | Records sent to DLT |
| `dlt_publish_failure_total` | Failed DLT publishes |
| `dlt_records_current` | Records currently sitting in DLT per tool/exporter |
| `dlt_oldest_record_age` | Age of the oldest record in DLT |
| `redrive_attempt_total` | Total operator/service redrive attempts |
| `redrive_success_total` | Redrives published and acknowledged |
| `redrive_business_success_total` | Redriven records completing business processing |
| `duplicate_event_total` | Duplicate events caught by deduplication |
| `retry_topic_lag` | Backlog in retry consumers |

Audit logs should capture:

- Incident/ticket ID.
- Event ID and original topic-partition-offset.
- Initial exception and confirmed root cause.
- Repair version or correction ID.
- Operator/service initiating the redrive.
- Timestamp, attempt number, and target topic.
- Producer send outcome.
- Business processing outcome.
- Reconciliation status.

Do not rely on a single aggregate metric for DLTs. Break down by topic, exception class, event type, schema version, and source service to spot systemic issues.

## 17. Common Pitfalls

| Pitfall | Consequence | Prevention |
|---|---|---|
| Infinite retries | Partitions stall, downstream overloads | Retry budgets, backoff, and DLT |
| Retrying every exception | Wastes resources on permanent data faults | Classify exceptions |
| Committing despite failed DLT publish | Records vanish from processing | Verify DLT publish outcome before recovery/commit |
| Redriving entire DLT at once | Creates traffic bursts and repeat failures | Canaries, rate limits, and batches |
| Mutating historical records directly | Breaks immutability and audits | Append corrected/compensating events |
| Redriving same event ID without understanding dedupe | Consumer skips corrections or repeats side effects | Separate logical event IDs from correction IDs |
| Using retry topics when strict ordering is needed | Later events overtake earlier ones | Blocking retries or per-entity sequences/versions |
| Dropping source coordinates | Cannot trace back to original records | Retain topic, partition, offset, and event ID |
| Using offset reset to replay one record | Re-reads far more records than intended | Selective DLT redrive or dedicated replay group |
| Clearing DLT on redrive producer ACK | Loses evidence before business work finishes | Retain audit trail until business reconciliation finishes |

## 18. Lab: Returning Failed DLT Records to the Stream

Goal: produce a data-invalid record, route it to a DLT, repair the payload, redrive it, and verify clean consumer processing.

### Step 1: Create Topics

Create test topics:

~~~bash
bin/kafka-topics.sh --create \
  --bootstrap-server localhost:9092 \
  --topic orders \
  --partitions 3 \
  --replication-factor 1

bin/kafka-topics.sh --create \
  --bootstrap-server localhost:9092 \
  --topic orders.DLT \
  --partitions 3 \
  --replication-factor 1
~~~

### Step 2: Produce an Invalid Record

Send an event with `currency=VNDX` or missing `orderId`. The consumer validates and throws a non-retryable exception.

### Step 3: Route to the DLT

Configure `DefaultErrorHandler` with `DeadLetterPublishingRecoverer`. Confirm the DLT contains the payload and headers identifying original topic, partition, and offset.

### Step 4: Investigate Root Cause

Read the DLT record and inspect event ID, exception, schema version, and source coordinates. Determine whether the fault lies in payload or code.

### Step 5: Create a Corrected Event

Fix `currency` to a valid value or construct a correction event carrying `correctionId` and `originalEventId`. Log the incident ID and repair reason.

### Step 6: Canary Redrive

Send one record to `orders` or a repair topic. Wait for the consumer to read it, update the database, and commit offsets. Check event ID and business state.

### Step 7: Reconcile

Compare initial DLT counts, published redrives, and business successes. Verify no duplicates or ordering violations occurred.

### Step 8: Test Repeated Redrive

Re-send the exact same event once more to confirm inbox/deduplication prevents side effects from executing twice. Then test a valid correction event with a distinct ID to verify correction handling rules.

## 19. Pre-Production Checklist

- [ ] Classify transient errors, permanent errors, and poison pills.
- [ ] Cap retry attempts and total retry duration.
- [ ] Configure backoff; add jitter when multiple consumers retry concurrently.
- [ ] Isolate non-retryable exceptions early.
- [ ] Choose blocking retry vs. retry topics based on ordering requirements.
- [ ] Provision DLTs with matching partitions and serializers.
- [ ] Ensure DLT publish failures are never treated as successful recovery.
- [ ] Retain source topic, partition, offset, event ID, and exception metadata in DLTs.
- [ ] Enforce retention, ACLs, and sensitive payload protection.
- [ ] Define workflows for code fixes, payload repairs, and compensating events.
- [ ] Tag redrives with incident ID, redrive ID, and audit trails.
- [ ] Test idempotency/deduplication against repeated redrives.
- [ ] Protect ordering by partition or entity version.
- [ ] Equip redrives with canaries, rate limits, batch sizing, and pause switches.
- [ ] Never reset production offsets without evaluating replay scope.
- [ ] Reconcile business outcomes before closing incidents.
- [ ] Track metrics for retries, DLTs, redrives, duplicates, and failing record age.

## 20. References

- [Apache Kafka 4.4 – Consumer Configs](https://kafka.apache.org/44/configuration/consumer-configs/)
- [Apache Kafka 4.4 – KafkaConsumer Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)
- [Apache Kafka 4.4 – KafkaProducer Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/producer/KafkaProducer.html)
- [Spring Kafka – Handling Exceptions](https://docs.spring.io/spring-kafka/reference/kafka/annotation-error-handling.html)
- [Spring Kafka – Non-Blocking Retries](https://docs.spring.io/spring-kafka/reference/retrytopic.html)

Retry, repair, and redrive form one controlled workflow. Classify errors before retrying, preserve original records with traceability metadata, fix root causes prior to redriving, and verify business outcomes beyond producer ACKs. Combining retry budgets, DLTs, idempotency, ordering guards, and auditing lets systems recover failing data while keeping event streams accurate.
