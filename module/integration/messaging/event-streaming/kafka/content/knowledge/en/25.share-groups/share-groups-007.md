# Delivery Count, Unprocessable Records, and Error Handling Strategies

Share Groups change how Kafka distributes work to consumers. In a traditional consumer group, a partition is assigned to one consumer member at a time; the offset represents the partition's committed progress. With Share Groups, multiple consumers can concurrently receive records from a single partition and confirm outcomes per record. The broker tracks delivery state, which records are held by consumers for processing, and how many times a record has been delivered.

Consequently, error handling in Share Groups must be approached at the record level: how many times has the record been acquired, should the consumer confirm success, release the record for redelivery, or reject it permanently, and when does a record exceed the delivery limit. A poison record or malformed data must not cause consumers to loop forever; at the same time, a temporary database glitch must not cause a record to be permanently discarded.

## 1. Share Groups Handle Work Differently from Traditional Consumer Groups

Traditional consumer groups assign partitions to a member in the group. The consumer processes records in partition order and commits offsets representing the next position to read. If a record fails, the application typically retries at the consumer, pauses the partition, or routes to a retry/DLT topic before committing the offset.

Share Groups use record acquisition and acknowledgement mechanisms. Multiple consumers in the same share group can concurrently process records belonging to one partition; the broker tracks per-record state. The consumer confirms each specific record after processing, rather than merely committing a contiguous offset for the whole partition as in the traditional model.

| Characteristic | Traditional consumer group | Share Group |
|---|---|---|
| Primary distribution unit | Partition assigned to a member | Record acquired by a consumer |
| Multiple consumers on one partition | Not within the same group at the same time | Possible |
| Progress | Committed offset per partition | Per-record acknowledgement and delivery state |
| Error handling | Retry/seek/pause/DLT usually coordinated per partition by the app | `ACCEPT`, `RELEASE`, `REJECT`, and per-record delivery count |
| Ordering | Consumer reads in partition order; sequential processing is easier to control | Multiple consumers may process concurrently; global completion order is not guaranteed |
| Use case | Event processing needing per-partition ordering | Work sharing, independent per-record processing, and higher parallelism |

Share Groups do not automatically make every consumer group application faster. If business logic requires strict per-aggregate ordering or requires a failing record to block subsequent records, evaluate semantics carefully before switching.

## 2. Delivery Lifecycle of a Record

Conceptually, a record in a Share Group passes through these states:

~~~mermaid
stateDiagram-v2
    [*] --> Available
    Available --> Acquired: consumer receives record
    Acquired --> Acknowledged: ACCEPT
    Acquired --> Available: RELEASE or lock expired
    Acquired --> Archived: REJECT
    Available --> Archived: delivery count limit exceeded
    Acknowledged --> [*]
    Archived --> [*]
~~~

- **Available:** the record can be delivered to a consumer in the share group.
- **Acquired:** a consumer has received the record and holds processing rights for the lock/lease duration.
- **Acknowledged:** the consumer confirmed successful processing; the broker records the record as complete in the group.
- **Released:** the consumer returns the record to a state where it can be acquired again.
- **Archived:** the record is no longer normally redelivered to that share group, e.g., because the consumer rejected it or it exceeded the delivery limit.

Internal state names and broker representations may differ across Kafka versions. The key concept is that acquisition grants temporary processing rights, acknowledgement determines the outcome, and unacknowledged records can be redelivered when released or when locks expire.

~~~mermaid
sequenceDiagram
    participant B as Share Group broker
    participant C1 as Consumer A
    participant C2 as Consumer B
    B->>C1: Acquire record R
    C1->>C1: Process R
    C1-->>B: RELEASE (temporary error)
    B->>C2: Re-acquire record R
    C2->>C2: Process successfully
    C2-->>B: ACCEPT
    Note over B: R completed in share group
~~~

The example above shows a record can be delivered to a different consumer after being released. Applications should not rely on the same instance always receiving a failing record back.

## 3. What Is Delivery Count?

Delivery count is the number of times the broker has delivered/acquired a record for consumers in a share group. It helps applications and brokers recognize whether a record has already been attempted multiple times.

A simple reading:

| Delivery | Processing outcome | Consequence |
|---:|---|---|
| 1 | Consumer acquires record | Delivery count starts incrementing |
| 1 | Consumer calls `RELEASE` | Record can be redelivered |
| 2 | Another consumer acquires record | Delivery count increments further |
| 2 | Consumer calls `RELEASE` | Record can continue to be delivered |
| 3 | Consumer succeeds and calls `ACCEPT` | Record is confirmed complete |

Delivery count is tied to a record within a share group, not to consumer process restarts or consumer lag. A record with a high delivery count indicates it has been delivered repeatedly without being successfully confirmed.

### What Is Delivery Count Used For?

- Distinguishing transient glitches from repeatedly failing records.
- Enforcing per-record retry limits.
- Choosing when to route a record to a DLT/quarantine.
- Emitting metrics on poison records and data quality.
- Investigating which records consume excessive delivery attempts.

Do not rely solely on delivery count to conclude an error is permanent. A prolonged database outage can give many records high delivery counts even though their payloads are completely valid. Combine exception class, error duration, downstream health, and retry policies.

### Reading Delivery Count from the Client

Kafka's Share Consumer API may expose delivery count alongside record info depending on the client version. In versions offering the accessor on `ConsumerRecord`, delivery count can be read from record metadata. Check the Javadoc for your exact `kafka-clients` version; do not infer delivery attempts from local `poll` call counts.

Illustrative example:

~~~java
for (ConsumerRecord<String, String> record : records) {
    var deliveryCount = record.deliveryCount();
    log.info(
        "topic={}, partition={}, offset={}, deliveryCount={}",
        record.topic(),
        record.partition(),
        record.offset(),
        deliveryCount
    );
}
~~~

If the client version does not expose this accessor, do not manually track delivery count in a local variable because it is lost on consumer restarts and does not reflect broker-side deliveries. Use the version-supported API/metadata or appropriate broker metrics.

## 4. Delivery Attempt Limit

The broker has a configuration limiting how many times a record is delivered to a share group. In versions supporting Share Groups, the broker config is often called `share.group.max.delivery.count`. Default values and dynamic mutability depend on the Kafka version; check the actual cluster configuration.

Illustrative example:

~~~properties
share.group.max.delivery.count=5
~~~

This limit protects the share group from having a single record redelivered indefinitely. When a record hits/exceeds the threshold per broker version semantics, the broker may archive the record so it is no longer normally delivered to the group.

### Delivery Count Limit Is Not a Dead Letter Topic

This is a critical distinction:

| Delivery count limit | Dead Letter Topic |
|---|---|
| Broker tracks deliveries and prevents infinite retries | Application or recovery pipeline writes a copy of the record to a separate topic |
| Record may be archived out of normal delivery flow | DLT stores payload and metadata for investigation/replay |
| Does not automatically copy payloads into another topic | Can store raw payload, exception, and record provenance |
| A protection mechanism at the Share Group layer | An application-layer strategy for handling failed data |

Do not assume the broker automatically sends records exceeding the threshold to a DLT. If you need to retain failed payloads for investigation or data repair and replay, the application must implement quarantine/DLT routing before the record is archived.

### What Limit Should You Choose?

There is no single number suitable for all workloads. Consider:

- How many transient failures downstream usually needs to recover.
- How expensive each processing attempt is.
- Lock/acquisition duration and retry delay.
- Rate of new records entering the share group.
- DLT observability and operational capacity.
- Risk of a poison record consuming excessive resources.

A limit that is too low may archive records during a brief outage. A limit that is too high lets poison records burn excessive CPU, I/O, and logs. Set the limit alongside retry/backoff and DLT policies.

## 5. Three Key Acknowledgement Types

Share Consumer uses acknowledgements to report record processing outcomes. Three common types:

| Acknowledge type | Meaning | When to use |
|---|---|---|
| `ACCEPT` | Record was processed successfully | Required side effects are complete and the application is ready to confirm |
| `RELEASE` | Record not completed; return it for possible redelivery | Transient error or need to retry on another consumer |
| `REJECT` | Reject record; do not continue normal delivery | Poison payload or permanent error already handled/quarantined |

### ACCEPT

Only `ACCEPT` after business processing succeeds. If a listener updates a database, ensure the database transaction commits before sending the acknowledgement. If `ACCEPT` is sent before side effects complete, a crash can prevent redelivery even though business work was not saved.

### RELEASE

`RELEASE` returns the record to a state where another consumer can acquire it. This is the common choice for temporary errors such as database timeouts, HTTP 503, or overloaded dependencies.

`RELEASE` does not mean the broker will wait for an application-requested backoff delay in all versions. If the record becomes available immediately, it may be redelivered very quickly. Do not create a hot loop by releasing repeatedly without delay/backoff.

### REJECT

`REJECT` indicates the application does not want the record redelivered normally. Use it only after deciding the record cannot be processed in the current flow and storing the payload in a recovery location if needed.

Do not `REJECT` solely because a single database call timed out. Misusing `REJECT` can cause the record to be archived and never redelivered within the share group.

## 6. Classify Errors Before Choosing an Action

Handling policies should be driven by root cause:

| Error category | Example | Typically appropriate action |
|---|---|---|
| Transient error | DB timeout, HTTP 503, network reset | `RELEASE` with bounded backoff |
| Rate limit | HTTP 429, temporary quota | Backoff per `Retry-After` if present, then `RELEASE` |
| Malformed payload | Broken JSON, unparseable bytes | Write to DLT/quarantine, then `REJECT` |
| Incompatible schema | New enum, changed field type, missing schema ID | Quarantine or DLT; fix contract, then controlled replay |
| Permanent business violation | Negative amount, account nonexistent per rules | Reject/quarantine or business exception flow |
| Programming bug | Null pointer, bad mapping, code bug | Alert, optionally bounded `RELEASE` during rollout; never retry infinitely |
| Credential/permission error | SASL auth failure, topic authorization | Stop/throttle retries, fix configuration, and alert ops |

Transient errors generally have a chance of self-recovery. Permanent errors will not change if the same payload is reprocessed. However, some errors can shift from permanent to recoverable after consumer/schema updates; a DLT preserves data for replay after fixing.

## 7. Retry Strategy with Backoff

Immediate retries can worsen downstream degradation. If the database is overloaded, thousands of records continuously releasing and re-acquiring generate extra requests, logs, and lock churn.

A retry strategy should include:

- A cap on retry attempts.
- Exponential backoff to lengthen pauses between attempts.
- Jitter so multiple consumers do not retry in lockstep.
- An overall timeout for a record or batch of work.
- A circuit breaker/health signal on widespread downstream failures.
- Clear criteria for when to `RELEASE` vs. DLT/`REJECT`.

Illustrative backoff schedule:

| Attempt | Illustrative wait |
|---:|---:|
| 1 | 500 ms |
| 2 | 1 s |
| 3 | 2 s |
| 4 | 4 s |
| 5 | Route to retry topic/DLT per policy |

This schedule is managed by the application, not a guarantee that the broker delays individual records automatically. If the Share Consumer does not support delayed redelivery as needed, publish to a delayed retry topic or use an external scheduler. When using retry topics, preserve the event ID, key, and source metadata.

### Do Not Hold Records Acquired While Sleeping Too Long

If a consumer acquires a record and sleeps for several minutes before calling `RELEASE`, the record remains acquired and unavailable to other consumers. The lock/lease may expire while the consumer is still holding it, allowing redelivery and concurrent execution.

Instead of holding the acquisition during a long wait:

1. Record the error and decide on a retry delay.
2. If a long delayed retry is needed, move the record to a retry topic or persistent scheduler.
3. Confirm the retry handoff succeeded.
4. Only then acknowledge/reject the source record per design.

## 8. What Is a Poison Record?

A poison record is a record that consistently fails processing due to an unrecoverable payload or condition. Examples:

- Invalid JSON or missing required structure.
- Schema unsupported by the consumer.
- Unmapped enum value.
- Record exceeding business size limits.
- A field value that throws an exception on every attempt.
- Data violating an invariant that the consumer cannot repair.

In traditional consumer groups, a poison record can stall partition progress if the consumer keeps retrying at the same offset. Share Groups reduce the risk of blocking an entire partition because records are tracked individually and can be released, rejected, or archived by delivery policy. Still, poison records can cause redelivery loops, waste resources, and cause data loss if archived without saving to a DLT.

### Detection Signs

- Delivery count climbing steadily for the same record.
- Same topic/partition/offset appearing repeatedly in logs.
- Same exception class and stack trace repeating.
- Specific records showing abnormal processing times.
- Increasing DLT/quarantine rate.
- Increasing count of records archived due to delivery limit.

## 9. Dead Letter Topic for Share Groups

A DLT stores records that cannot be processed in the main flow. A useful DLT record should contain:

| Field | Purpose |
|---|---|
| Original topic | Source topic |
| Original partition/offset | Source record coordinates |
| Original key/value or raw bytes | Data for investigation and replay |
| Event ID/correlation ID | Business correlation |
| Delivery count | Number of times the record was delivered |
| Exception class/message | Failure cause |
| First/last failure time | Tracks failure age |
| Consumer group | Share group that processed the record |
| Consumer instance | Last instance to handle it |
| Schema/version | Aids contract fixes and replay |

Do not merely log an exception message and `REJECT`. If data recovery is required, store the payload and metadata in a durable location with appropriate ACLs and retention.

### Safe DLT Sequence

1. Confirm a permanent error or exhausted retry budget.
2. Serialize the original payload and metadata to a DLT/quarantine topic.
3. Wait for publish confirmation.
4. Only then `REJECT` the source record.
5. If publishing to the DLT fails, do not `REJECT`; `RELEASE` or retry per policy.

~~~mermaid
flowchart TD
    A[Acquire record] --> B[Process]
    B -->|Success| C[ACCEPT]
    B -->|Transient error| D[Backoff]
    D --> E[RELEASE]
    B -->|Permanent error / retry budget exhausted| F[Publish to DLT]
    F -->|Publish confirmed| G[REJECT source record]
    F -->|Publish failed| H[Do not reject]
    H --> I[RELEASE / retry DLT publish]
~~~

Publishing to the DLT and acknowledging the source record are typically two separate operations. If the DLT publish succeeds but the consumer crashes before `REJECT`, the source record may be redelivered and the DLT may receive a duplicate. Use the event ID/source coordinates as an idempotency key in the DLT consumer or storage to deduplicate.

Do not assume current Kafka transactions automatically create an atomic transaction between share acknowledgements and DLT production across all versions/APIs. Verify the exact transaction capabilities of `ShareConsumer` and the release in use; if no supported transaction boundary exists, design for duplicates.

## 10. Java ShareConsumer: Processing and Acknowledgement

The Share Consumer API is provided in Kafka versions supporting Share Groups. APIs and preview/maturity status vary by release; use `kafka-clients` matching the broker version and consult the corresponding Javadoc.

Basic configuration example:

~~~java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
          "kafka-1:9092,kafka-2:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG,
          "order-share-workers");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
          StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
          StringDeserializer.class.getName());

ShareConsumer<String, String> consumer =
    new ShareConsumer<>(props);
~~~

Consumer subscribes to topics and polls records:

~~~java
consumer.subscribe(List.of("orders.events"));

while (!Thread.currentThread().isInterrupted()) {
    ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(500));

    for (ConsumerRecord<String, String> record : records) {
        try {
            orderService.handle(record.value());
            consumer.acknowledge(record, AcknowledgeType.ACCEPT);
        }
        catch (TransientProcessingException ex) {
            consumer.acknowledge(record, AcknowledgeType.RELEASE);
        }
        catch (PermanentProcessingException ex) {
            deadLetterPublisher.publishAndConfirm(record, ex);
            consumer.acknowledge(record, AcknowledgeType.REJECT);
        }
    }
}
~~~

This skeleton illustrates the processing flow; constructor names, `acknowledge` overloads, exceptions, and publish confirmation methods must be verified against your specific Kafka client version. In production, do not catch every `RuntimeException` and `REJECT`. Classify errors, enforce timeouts and backoff, handle DLT failures, and close the consumer properly per lifecycle.

### Handling Delivery Count in Policy

Pseudocode example:

~~~java
int deliveryCount = readDeliveryCount(record);

if (deliveryCount <= 2 && isTransientFailure(error)) {
    backoffFor(deliveryCount);
    release(record);
}
else if (isPermanentFailure(error) || deliveryCount >= retryLimit) {
    publishDltAndConfirm(record, error);
    reject(record);
}
else {
    backoffFor(deliveryCount);
    release(record);
}
~~~

`readDeliveryCount()`, `release()`, `reject()`, and `publishDltAndConfirm()` are illustrative application-defined helpers; exact APIs for fetching delivery counts/acknowledging depend on the `kafka-clients` version. Never use a local variable as the authoritative source of delivery count.

## 11. Handling Consumer Crashes or Lock Expiration

Share Groups use a lock/lease mechanism to prevent multiple consumers from acquiring the same record simultaneously under broker semantics. If a consumer fails to acknowledge, crashes, or loses connection, the lock can expire and the record returns to an assignable state.

An important scenario:

1. Consumer A acquires record R.
2. A updates the database successfully.
3. A crashes before sending `ACCEPT`.
4. The lock expires.
5. Consumer B re-acquires R and processes it again.

This is a duplicate window. A already produced side effects, yet the broker never received the acknowledgement. Therefore, consumers must be idempotent:

- Use a unique event ID and an inbox table with a unique constraint.
- Use upserts by aggregate ID/version.
- Write ledger entries with a business transaction ID.
- Check state before applying side effects.
- Do not rely on delivery count to prevent duplicate business execution.

If consumer A continues processing after its lock expires, B may already have started processing the same record. Enforce business timeouts shorter than the lock budget and downstream idempotency to protect against concurrent execution.

### Inbox Pattern to Prevent Duplicate Side Effects

If the consumer updates a database, the event ID should have a unique constraint in the same database transaction as the business update. A common pattern is inserting the inbox marker first and executing side effects only if the insert succeeds.

~~~sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

PostgreSQL example:

~~~sql
INSERT INTO processed_events(event_id, processed_at)
VALUES (:event_id, CURRENT_TIMESTAMP)
ON CONFLICT (event_id) DO NOTHING;
~~~

The application checks the inserted row count. If no row was inserted, the event was already processed and can be acknowledged without repeating side effects. If the insert succeeded, apply the business update in the same transaction; if the transaction rolls back, both the inbox marker and the side effect roll back.

Do not split the inbox insert and business update into two separate transactions, because a crash between them leaves the marker recorded without the business work completed.

## 12. Ordering During Retries in a Share Group

Share Groups increase parallelism by letting multiple consumers receive records from the same partition. Consequently, completion order can differ from log order.

Example:

| Record | Consumer | Processing time | Outcome |
|---|---|---:|---|
| R1 | A | 8 seconds | `RELEASE` due to DB timeout |
| R2 | B | 1 second | `ACCEPT` |
| R3 | C | 2 seconds | `ACCEPT` |
| R1 | D | 1 second | `ACCEPT` after redelivery |

R2 and R3 can finish before R1. If R1 is `OrderCreated` and R2 is `OrderPaid` for the same order, applying R2 before R1 can corrupt business state.

Solutions when ordering matters:

- Route events for the same aggregate into a stream/partitioning strategy capable of serialized processing.
- Use an aggregate version or sequence number and reject/wait on out-of-order versions.
- Design idempotent state transitions that tolerate controlled out-of-order event arrival.
- Choose traditional consumer groups if strict partition order matters more than work sharing.
- Do not use Share Groups for flows needing total ordering without an application-layer ordering mechanism.

## 13. Retry Topics and Delayed Retries

`RELEASE` generally returns a record to an acquirable state; it is not a scheduler for retrying after 5 minutes. If long delays or exception-specific retry schedules are needed, retry topics can be used:

~~~mermaid
flowchart LR
    A[orders.events share group] --> B{Process}
    B -->|Success| C[ACCEPT]
    B -->|Retryable| D[orders.retry.1m]
    D --> E[Retry consumer / scheduler]
    E --> F[orders.retry.ready]
    F --> G[Share group or main processor]
    B -->|Permanent / exhausted| H[orders.DLT]
~~~

Retry topics should retain:

- Original event ID.
- Original topic/partition/offset.
- Attempt number.
- Next eligible time or retry tier.
- Most recent exception category.
- Aggregate key and sequence/version.

A retry topic produces a new record stream, so it does not preserve the source record's delivery state. The application must manage its own retry count in metadata if needed. Consumers must deduplicate because retry publishes and source acknowledgements can repeat.

Do not chain infinite retries across multiple topics. Set maximum attempts, maximum age, and a final DLT.

## 14. Choosing Strategies by Error Type

| Scenario | Recommended policy | Why |
|---|---|---|
| DB temporarily unreachable | Backoff, `RELEASE` | Likely to self-recover |
| Downstream returns 429 | Honor `Retry-After`, delay/retry topic | Avoid worsening rate limits |
| Malformed JSON payload | DLT then `REJECT` | Same payload will keep failing |
| Schema unsupported by consumer | Quarantine/DLT; fix schema, then replay | Immediate retry will not teach old consumer a new schema |
| Newly deployed bug | Alert, rollback/fix; bounded retry | Prevent retry loops across all records |
| Single record spikes CPU/memory | Size limits, timeouts, DLT/quarantine | Protect workers and other records |
| Expired credentials | Alert and stop hot retries; fix credentials | Systemic failure, not a per-record error |
| Record exhausted retry budget | DLT then `REJECT` | Stop poison record from consuming resources |

If an error affects the entire downstream system, pause pulling more work or throttle consumers. However, do not hold records acquired too long; release or route to a retry topic per policy.

## 15. Observing Delivery Count and Failed Records

Monitor metrics at the group, consumer, and record levels:

| Metric/log | Purpose |
|---|---|
| Records acquired | Delivery throughput |
| Delivery count distribution | Detect records delivered multiple times |
| `ACCEPT`/`RELEASE`/`REJECT` counts | Understand processing outcomes |
| Archived record count | Detect records hitting delivery limit or rejected |
| Acquisition/lock expiry | Whether consumers hold records too long |
| Processing latency | Whether records exceed business timeouts |
| DLT publish success/failure | Whether failed data is persisted durably |
| Retry topic depth/age | Whether retry backlog is growing |
| Duplicate event ID | Whether side effects or publishes are repeating |
| Consumer count and throughput | Parallelism and load distribution |
| Per-partition completion skew | Whether a partition/key is bottlenecked |

Logs should include group ID, consumer ID, topic, partition, offset, key/event ID, delivery count, acknowledgement type, and exception class. Avoid logging unbounded raw payloads since they may contain personal data or secrets.

### Recommended Alerts

- Delivery count exceeding warning threshold.
- Abnormal increase in archived records.
- Sustained high `RELEASE` rate.
- DLT publish failures.
- Increasing acquisition lock expirations.
- Same event ID processed repeatedly.
- Retry topic containing records older than SLO.
- `ACCEPT` rate dropping while input throughput remains steady.

## 16. Security and Operational Permissions

Share Groups have dedicated ACL resources and operations depending on Kafka version. Applications need consume/share permissions on topics and share groups per the cluster's authorizer; operational tools need permissions to inspect state and manage corresponding resources.

Principles:

- Use a dedicated principal per service/share group.
- Grant permissions only on required topics and share groups.
- Never use superusers for consumer runtime.
- DLT/retry topics require separate write/read ACLs.
- Protect event info and failed payloads under the same data classification as the source topic.
- Audit changes to delivery limit configurations and share group permissions.

ACL operation/resource names and Share Group support vary by Kafka version. Consult documentation for the deployed broker/client and inspect actual authorization errors before granting broad permissions.

## 17. Testing Error Strategies

Testing must cover success paths, retries, DLTs, and crash windows:

1. Send a valid record and verify the consumer sends `ACCEPT`.
2. Induce a transient database error, `RELEASE`, and verify the record can be re-acquired.
3. Send an invalid payload, publish to the DLT successfully, and then `REJECT`.
4. Make the DLT broker/topic unavailable and verify the consumer does not `REJECT` the source record.
5. Kill the consumer after side effects but before `ACCEPT`; verify redelivery and confirm inbox/idempotency prevents duplicate side effects.
6. Let an acquisition lock expire in the lab; verify another consumer can receive the record.
7. Produce a poison record and observe delivery count/maximum delivery count.
8. Verify records exceeding the limit follow the archive policy without being lost from investigation workflows.
9. Send records for the same aggregate with varying processing times; verify ordering and version guards.
10. Test retry topics, DLT replay, and deduplication.

Never intentionally exhaust disk space, purge logs, or alter delivery limits on a production cluster for testing.

## 18. Poison Record Runbook

When detecting a record with a steadily climbing delivery count:

1. Record the share group, topic, partition, offset, event ID, and delivery count.
2. Identify which consumer acquired it and the most recent exception.
3. Classify the error as transient, permanent, or systemic.
4. If transient, check downstream health and apply backoff before `RELEASE`.
5. If permanent or retry budget exhausted, publish the raw payload and metadata to the DLT.
6. Only `REJECT` after confirming the DLT publish succeeded.
7. If DLT publish fails, keep the record in the retry/release flow; do not drop it.
8. Monitor archived counts and verify records are not lost from recovery processes.
9. Fix the data, schema, code, or dependency.
10. Replay from the DLT/retry topic in a controlled manner, preserving event ID and checking aggregate versions.
11. Monitor duplicates, ordering, and DLT backlog after replay.

If a record was already archived by the broker due to the delivery limit before the application could write to the DLT, use the recovery mechanism supported in your Kafka version or reconstruct/replay from source storage/origin topic per runbook. Never assume archived records automatically appear in a DLT.

## 19. Practice Lab: Share Group Retries and DLT

Set up a lab environment with Kafka supporting Share Groups, topic `orders.events`, topic `orders.DLT`, and two `ShareConsumer` instances in the same share group.

1. Configure broker share group and maximum delivery count per lab version.
2. Send a valid record, observe the initial delivery count, and `ACCEPT`.
3. Have a consumer intentionally `RELEASE` a record; observe the next acquisition and delivery count.
4. Run two consumers concurrently and verify a record can be picked up by the other consumer after `RELEASE`.
5. Induce a transient error, apply backoff, and `RELEASE`.
6. Induce a permanent error, publish to DLT with source coordinates, event ID, delivery count, and exception.
7. Confirm DLT publish and then `REJECT` the source record.
8. Make DLT publish fail and verify the source record is not `REJECTED`.
9. Simulate a crash after side effects before `ACCEPT`; verify inbox/unique constraint behavior.
10. Hit the delivery limit and observe archive behavior.
11. Replay from the DLT after fixing the bug and verify no duplicates occur.
12. Send multiple events for the same aggregate to test out-of-order completion and sequence guards.

Run intentional failure scenarios only in a lab environment. Before production, verify exact broker/client versions, Share Groups support status, and delivery limit behavior for your release.

## 20. Production Checklist

- Confirm Kafka broker and `kafka-clients` support Share Groups at an appropriate maturity level.
- Clearly define group IDs, topic scopes, and ACL permissions.
- Define handling for success, transient failure, and permanent failure.
- Use `ACCEPT` only after side effects complete.
- Use `RELEASE` for bounded retries with backoff.
- Use `REJECT` after quarantining/DLT or confirming no retry is needed.
- Set maximum delivery count based on outage budgets and retry policies.
- Monitor delivery counts, archived records, lock expiry, and DLT.
- Preserve event ID/source coordinates for deduplication.
- Design idempotent consumers for crash windows.
- Do not assume Share Groups preserve ordering like traditional consumer groups.
- Use sequences/versions if business logic needs per-aggregate ordering.
- Do not hold records acquired while waiting on long backoff delays.
- Ensure DLT publish succeeds before calling `REJECT`.
- Maintain replay procedures for DLT and archived records.
- Protect raw payloads and secrets in logs/DLTs.
- Test DLT failures, crashes, lock expiry, delivery limits, and duplicates before production.

## 21. Common Misconceptions

- **Delivery count equals consumer restart count:** delivery count measures how many times a record was delivered/acquired, not process restarts.
- **RELEASE means retry after a delay:** `RELEASE` makes a record eligible for redelivery; delayed retries require appropriate backoff or retry topics.
- **REJECT is the same as RELEASE:** `REJECT` removes the record from normal delivery; `RELEASE` allows redelivery.
- **Maximum delivery count automatically creates a DLT:** the broker limit guards against infinite retries; a DLT must be built separately by the application/pipeline.
- **Broker archiving a record means the payload is saved for investigation:** the archive state does not replace a DLT copy.
- **ACCEPT first, then update the DB:** can lose processing if the DB fails after acknowledgement.
- **REJECT immediately on DB timeout:** timeouts may be transient; wrong rejection prevents redelivery.
- **RELEASE repeatedly without backoff:** can create a hot loop and increase load.
- **A record always returns to the same consumer:** after release or lock expiry, another consumer can acquire the record.
- **Share Groups preserve per-partition completion order:** multiple consumers can process in parallel and complete out of order.
- **Idempotency is unnecessary because the broker tracks acknowledgements:** crashes between side effects and `ACCEPT` can still create duplicates.
- **DLT publish and REJECT are always atomic:** check transaction support; if non-atomic, you must deduplicate.

Delivery count, acknowledgements, and maximum delivery count are the core mechanisms enabling Share Groups to handle failing records without halting an entire partition. Use `ACCEPT` after successful processing, `RELEASE` for recoverable errors, and `REJECT` for quarantined records or those needing no redelivery. Combining retries with backoff, durable DLTs, idempotency, per-aggregate ordering, and delivery/archival monitoring allows systems to leverage work sharing while keeping poison records and data-loss risks under control.
