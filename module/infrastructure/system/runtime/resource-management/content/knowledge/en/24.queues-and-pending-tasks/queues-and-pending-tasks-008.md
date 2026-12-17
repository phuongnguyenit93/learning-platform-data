# Retry Queues, Dead-Letter Queues, and Faulty Data Limits

## 1. Why are retry queues and dead-letter queues needed?

In asynchronous processing systems, a message may fail because a dependency is temporarily unavailable, a request times out, a database deadlocks, a quota is throttled, or input data is invalid. If a consumer retries immediately, a brief error can amplify into a heavier load loop: the message redelivers nonstop, workers stay busy on the same failing work, queues back up, and the struggling dependency has an even harder time recovering.

Retry queues and dead-letter queues (DLQs) separate two distinct scenarios:

- **Retry queue:** holds messages likely to succeed after a wait period or once dependency health recovers.
- **Dead-letter queue:** holds messages that have exhausted retry policies or hit unrecoverable failures, preserving them for investigation, data repair, or controlled redrive.

Both queues still consume resources. Messages can hold payloads, headers, metadata, stack traces, buffers, and object references. Without limits on message count, total bytes, message age, and redrive rate, retry queues and DLQs merely shift overload from the main queue elsewhere.

Designs must coordinate retry policies, queue capacities, payload sizes, waiter/in-flight work, retention, and DLQ operations. The goal is preserving message reliability, bounding resources, and giving dependencies room to recover.

## 2. Classify errors before deciding to retry

Not every exception should be retried. Classify failures based on operation semantics and dependency state:

| Error class | Examples | Typical appropriate action |
|---|---|---|
| Transient | Connection reset, brief timeout, HTTP 503, rolled-back DB deadlock | Retry with backoff and limits |
| Throttling/quota | HTTP 429, broker quota, DB connection limit | Retry after waiting; honor `Retry-After` if present |
| Permanent input | Invalid schema, missing required fields, domain rule violation | DLQ or quarantine immediately; do not repeat same payload |
| Configuration/authorization | Bad credentials, wrong endpoint, missing permissions | Pause/throttle consumer, alert operators; blind retries cannot fix config |
| Unknown | Unclassified failure | Limited retries with conservative budget, then DLQ |
| Expired/obsolete | Message past deadline or business validity | Expire/drop per defined policy and audit if needed |

HTTP 5xx is not always safe to retry; 4xx also has retryable exceptions like 429. Likewise, a SQL exception can be transient or permanent depending on `SQLState`, database engine, and operation. Failure classifiers should inspect specific error codes/contracts rather than relying only on broad exception classes.

For permanent errors like malformed schemas, retrying the same payload will never make it valid. Routing messages to a DLQ with a clear reason addresses root causes instead of wasting worker cycles.

## 3. Retry queues vs. sleeping inside the consumer

An anti-pattern is holding a worker thread and calling `Thread.sleep()` between attempts. When many messages fail together, worker threads sit blocked during the wait and cannot handle other messages. Threads, request contexts, and associated resources remain pinned.

A retry queue or delayed delivery lets the consumer:

1. Classify the failure and compute the next retry timestamp.
2. Persist the retry message and metadata durably.
3. Acknowledge the original message only after the retry transfer is safely persisted.
4. Free the worker and current resources for other work.
5. Let the scheduler or broker redeliver the message when due.

If the broker supports delayed delivery or scheduled messages, use that mechanism. Otherwise, use delay-tiered retry topics/queues or a durable scheduler. Never rely on an in-memory `ScheduledExecutorService` as the sole store for critical retries, because process restarts wipe pending schedules.

## 4. What should a retry envelope retain?

Do not push raw payloads alone into a retry queue. An envelope typically includes:

| Field | Purpose |
|---|---|
| `messageId` | Original message identifier, stable across retries |
| `idempotencyKey` | Key preventing duplicate side effects |
| `payload` or `payloadRef` | Original content or reference to object storage |
| `schemaVersion` | Schema version for selecting a compatible decoder |
| `attempt` | Delivery/processing attempt count under a consistent definition |
| `firstEnqueuedAt` | Timestamp when the message first entered the system |
| `nextAttemptAt` | Earliest timestamp eligible for the next retry |
| `expiresAt` / `deadline` | Timestamp after which processing has no business value |
| `lastFailureCode` | Classified error code |
| `lastFailureAt` | Timestamp of the most recent failure |
| `correlationId` / `traceId` | Links logs and traces across deliveries |
| `sourceQueue` | Original queue/topic |
| `redriveGeneration` | Number of times operators redrove the message from the DLQ |

Keep `messageId` and idempotency keys stable; increment attempt/generation counts by clear rules. Never mint a fresh message ID on every retry if that breaks tracking of the same business operation.

Metadata must have bounded size. Stack traces, response bodies, or full exception messages must not be appended endlessly across retries. Keep only an error code, truncated message, relevant stack snippet, and references to detailed logs/traces.

## 5. Exponential backoff and jitter

Retrying after a fixed interval causes many failing messages to wake up simultaneously and hit dependencies in bursts. Exponential backoff lengthens waits as failures accumulate:

\[
cap_n = \min(maxDelay, baseDelay \times 2^{n-1})
\]

Where `n` is the retry index starting at 1. Jitter picks a randomized delay within the allowed window to spread retry attempts:

\[
delay_n \sim Uniform(0, cap_n)
\]

For example, with `baseDelay=1s` and `maxDelay=1m`: the cap grows roughly 1s, 2s, 4s, 8s, capping at 60s. Full jitter picks a random value between 0 and the cap. Some policies use equal jitter or decorrelated jitter; what matters is avoiding synchronized worker retries.

During calculation, guard against multiplication/exponentiation overflow and clamp `maxDelay` against business deadlines. If upstream returns `Retry-After`, you can use it as a floor per API contract, still clamping so it does not exceed message retention/deadlines.

## 6. Safe retry delay calculation example

The following Java snippet illustrates full jitter with finite configuration bounds:

```java
static Duration retryDelay(
        int retryNumber,
        Duration baseDelay,
        Duration maxDelay,
        RandomGenerator random) {
    if (retryNumber < 1 || baseDelay.isNegative()
            || baseDelay.isZero() || maxDelay.compareTo(baseDelay) < 0) {
        throw new IllegalArgumentException("Invalid retry policy");
    }

    long baseMillis = baseDelay.toMillis();
    long maxMillis = maxDelay.toMillis();
    if (baseMillis <= 0 || maxMillis <= 0 || maxMillis == Long.MAX_VALUE) {
        throw new IllegalArgumentException("Delays must fit positive millisecond bounds");
    }
    int shift = Math.min(retryNumber - 1, 62);

    long cap;
    if (baseMillis > (maxMillis >> shift)) {
        cap = maxMillis;
    } else {
        cap = Math.min(maxMillis, baseMillis << shift);
    }

    // Configuration must keep maxMillis less than Long.MAX_VALUE.
    long delayMillis = random.nextLong(cap + 1);
    return Duration.ofMillis(delayMillis);
}
```

This example assumes `maxDelay` fits below `Long.MAX_VALUE` milliseconds and `baseDelay` has millisecond granularity. Production code should validate durations after unit conversion because `Duration.toMillis()` can overflow on extreme durations. For finer precision, compute with `Duration` or nanoseconds with overflow checks.

Do not use `Math.pow(2, attempt)` with naive casting; large attempt counts can overflow or lose precision. Always clamp to `maxDelay` and validate bounds.

## 7. Limiting attempt counts and total message age

Backoff paces retries, but does not cap total work. Set:

- `maxAttempts`: maximum processing attempts, clearly defining whether the initial try is included.
- `maxElapsedTime`: total elapsed time from first enqueue until completion or DLQ.
- `messageDeadline`: business cutoff after which the message is no longer useful.
- `maxRedrives`: maximum times an operator may redrive a message from the DLQ.

Example policy: at most 6 total deliveries, 20-minute maximum age, and 2-minute max retry backoff. If only 10 seconds remain before the business deadline, do not schedule a retry 30 seconds out just because attempts remain.

Standardize counting conventions. Either `attempt=1` means the first try (`retryCount=0`) or `attempt=0` is the first try. Both work as long as producers, consumers, dashboards, and DLQs agree.

Once a message expires, move it to an expired/dead-letter state or drop per business policy. Never resurrect expired messages to apply stale business changes.

## 8. Retry budgets to prevent retry storms

Per-message retry limits alone are not enough. During a full dependency outage, millions of distinct messages can each retry within their individual limits, generating massive aggregate retry traffic.

Retry budgets cap retries system-wide or per dependency:

- Maximum ratio of retries to original requests over a time window.
- Token buckets permitting a finite retry burst and refilling steadily.
- Global, per-tenant, or per-downstream concurrency limits on loaders/consumers.
- Circuit breakers pausing dependency calls once error thresholds trip.
- Separate retry budgets for critical operations vs. deferrable work.

When the budget exhausts, keep messages in retry queues with longer delays, pause consumers, or route to DLQs/quarantine per policy. Never keep firing fast retries merely because messages still have attempts left.

Retry budgets must coordinate with circuit breakers: circuit breakers block calls to broken dependencies, while retry queues hold work for later. While a circuit is open, consumers should not pull huge batches of messages only to spawn waiters unable to reach the dependency.

## 9. Retries are safe only when side effects are idempotent

Queues typically deliver at-least-once: a message can redeliver if a consumer finishes side effects yet its ack is lost or the process crashes before acking. Thus, one message can execute multiple times.

Consumers need idempotency:

- Use a stable `messageId` or `idempotencyKey`.
- Record processed keys in an inbox/deduplication table with a unique constraint.
- Persist deduplication records and business updates in the same DB transaction where possible.
- Pass idempotency keys to external APIs when providers support them.
- If a side effect cannot be made idempotent, track operation state or use reconciliation.

Never claim retry queues deliver exactly-once processing. Broker transactions can make consume/publish atomic within the broker's scope, yet side effects on databases, emails, or payment services still need dedicated consistency mechanisms.

## 10. Acknowledge the original message only after persisting the retry

A critical rule: acknowledge the original message only after the retry message has been persisted durably.

Simple flow:

```text
Receive original
      |
      v
Classify failure and calculate nextAttemptAt
      |
      v
Persist retry envelope durably
      |
      +---- persist failed ----> Do not ack original; retry/alert by broker policy
      |
      v
Ack original
```

If publishing the retry succeeds yet acking the original fails, the original may redeliver and emit a duplicate retry envelope. Therefore, the transfer must be idempotent by `messageId + retryNumber` or a stable transfer ID.

When the retry queue and original queue share a broker supporting consume-publish transactions, you can transfer and ack atomically within the broker. If writing retries to a database or a separate broker, consider transactional outbox/inbox or reconciliation; no simple JDBC transaction spans two independent systems atomically.

Never ack the original message first and then try to publish the retry. Crashing between those two steps loses the message.

## 11. The dead-letter queue is quarantine, not an infinite retry loop

DLQs receive messages when:

- `maxAttempts` or `maxElapsedTime` is exceeded.
- Payloads/schemas are invalid and need data fixes.
- Errors are permanent or unrecoverable.
- Messages hit business expiration.
- Operators manually divert messages for investigation.

Treat the DLQ as a queue with its own lifecycle:

1. Preserve the original payload or reference to an immutable payload.
2. Record failure codes, attempt history, and timestamps.
3. Attach source queue, schema version, correlation ID, and redrive generation.
4. Cap record size and total DLQ capacity.
5. Enforce retention and deletion/archival workflows.
6. Alert when DLQ count, bytes, or oldest age rise.
7. Let authorized operators inspect, repair, replay, or close messages.

DLQs do not fix messages by themselves. Automatically pulling from a DLQ back into the main queue turns permanent errors into an infinite loop across main queue, retry queue, and DLQ.

## 12. Poison messages and limits on faulty data

Poison messages consistently fail consumers or trigger severe errors. Examples:

- Malformed JSON/XML or unsupported schema versions.
- Payloads exceeding element counts, nesting depth, or size limits.
- Field values triggering parser or business exceptions.
- Data referencing deleted resources or invalid state transitions.
- Messages causing abnormal CPU/memory spikes or consumer crashes.
- Syntactically valid payloads violating business invariants.

Faulty-data bounds should apply from ingress through the DLQ:

- Maximum message bytes before and after decompression.
- Maximum header/attribute count and total header bytes.
- Maximum nesting depth, collection length, string length, and blob size.
- Maximum error detail / stack trace bytes.
- Maximum attempts, message age, and redrive generation.
- Maximum DLQ bytes, record count, and retention.

Do not validate only `Content-Length` or encoded payload size. For compressed messages, also bound decoded bytes to prevent decompression bombs. Count actual bytes during reads and halt parsers once quotas are exceeded.

## 13. Cap message size before enqueue

Reject oversized payloads or offload them to reference storage right at ingress before they occupy queue capacity.

Options:

- Reject with an explicit error if the payload violates contract.
- Store large payloads in object storage; keep only URI/object key, checksum, size, and metadata in the queue.
- Split payloads into bounded chunks managed via a manifest for order/lifecycle.
- Transfer large files via file/object storage and emit small readiness events.

Object-storage references need clear lifecycles, access controls, checksums, retention, and cleanup. Never put public URLs with long-lived tokens into messages or logs. Consumers must verify object size/checksum before processing.

Avoid copying full payloads into every retry envelope when immutable payloads can be referenced safely. Ensure the referenced object survives at least as long as retries, DLQ retention, and permitted redrives.

## 14. Retry queues must also be bounded by count and bytes

Limiting message count is insufficient when payload sizes vary. For example, 10,000 × 4 KiB messages equal ~40 MiB raw payload; 10,000 × 2 MiB messages equal ~20 GiB before indexes, replication, broker metadata, and disk overhead.

A retry queue should enforce:

- Maximum message count.
- Maximum total payload bytes or storage quota.
- Maximum single-message bytes.
- Maximum delayed-message age.
- Maximum in-flight deliveries.
- Maximum consumer concurrency.
- Maximum waiters/pending tasks in the application.
- Retention and overflow policies.

When full, never silently drop reliable messages. Apply producer backpressure, pause/throttle consumers, reject new enqueues, or write to quota-bounded durable overflow storage per contract. For loss-tolerant data, drop policies apply only where business rules allow and must emit metrics/audits.

## 15. DLQ limits and handling a full DLQ

A DLQ can also fill up if a bad schema rollout sends waves of messages into it. Cap:

- Record count and total bytes.
- Maximum payload/error detail per record.
- Retention aligned with data classification and compliance rules.
- Intake rate and operator redrive rate.
- Maximum redrive count and generation.
- Archive/object storage capacity.

If the DLQ is full, never silently ack and discard original messages that require preservation. Pause consumers or leave messages unacked for backpressure while avoiding hot redelivery loops. Another option is quota-allocated durable quarantine storage with confirmed writes.

A full DLQ is a high-severity operational alert. Maintain runbooks to expand quotas safely, archive, fix root causes, or triage stale records. Increasing capacity only buys time if poison messages keep arriving.

## 16. Delay-tiered retry queues

One implementation pattern uses multiple queues/topics for distinct wait tiers:

| Queue | Target delay | When used |
|---|---:|---|
| `retry-short` | 1–5 seconds | Brief network blips, light throttling |
| `retry-medium` | 30–60 seconds | Recovering dependency or quota reset |
| `retry-long` | 5–15 minutes | Extended outage where message still holds value |
| `dead-letter` | No automatic redelivery | Needs investigation or controlled redrive |

Values are illustrative, not defaults. Each queue needs its own capacity, retention, consumer rate, and monitoring. With delay tiers, brokers may deliver slightly earlier or later than exact target times; consumers must still verify `nextAttemptAt` or timing contracts.

Avoid having consumers pull messages from long-delay queues and hold/sleep on them in RAM until due. That turns delayed queues into unbounded in-process waiters.

## 17. Retries and message ordering

Retries can alter processing order. Suppose account X has event A then event B. A fails and routes to the retry queue; B in the main queue processes before A. When A returns, business order has inverted.

When ordering matters:

- Partition by aggregate/key and permit only one active operation per key.
- Use sequence numbers/versions to reject stale events or detect gaps.
- Block the partition/key until the earlier event finishes if strict ordering is required.
- Design handlers to tolerate out-of-order events when business rules permit.
- DLQ events can create gaps; define policies for pausing partitions, skipping with audit, or compensation.

Never assume a retry queue preserves main-queue ordering. For FIFO/partitioned brokers, verify exact product/version semantics for delayed retries, visibility timeouts, and dead-letter transfers.

## 18. Visibility timeouts, leases, and long-running work

Some brokers use visibility timeouts/leases: after delivery, the broker hides the message from other consumers for a set period. Consumers must ack before the lease expires or renew it when processing takes longer.

If processing outlasts the lease without renewal, the message can redeliver while the first consumer is still active. Two consumers may then execute duplicate side effects.

Policies should ensure:

- Visibility timeout exceeds normal processing time without being excessively long.
- Heartbeat lease renewals while the operation makes progress.
- A hard overall deadline so hung workers do not hold messages forever.
- Idempotency, since duplicate deliveries can still happen.
- Acking the current delivery cleanly once a retry is durably scheduled.
- Reclaiming expired leases when a worker crashes.

Never use heartbeats to extend a stalled operation endlessly. Track progress and enforce total execution bounds.

## 19. Safe DLQ redrives

Redriving moves messages from the DLQ back into processing. It is an operational change capable of generating traffic spikes and repeating side effects if done recklessly.

A redrive procedure should:

1. Confirm root cause is fixed: code, schema, credentials, dependency, or data.
2. Select messages by time range, failure code, source, tenant, or schema version.
3. Validate payload size, checksum, schema compatibility, and idempotency key.
4. Run a dry run to count messages, total bytes, and projected rate.
5. Redrive in small batches with rate limits and concurrency caps.
6. Record `redriveGeneration`, operator/action ID, and timestamp.
7. Monitor success, retry, duplicate, DLQ return, and downstream latency rates.
8. Halt redrive automatically if failure rates or queue depths cross thresholds.

Never delete the original DLQ record before the message is durably republished and redrive state is recorded. If republishing succeeds yet source marking fails, duplicate redrives can occur; use transfer IDs/idempotency to reconcile.

Preserve original history for auditing. If payloads need repair, store the repaired version alongside provenance and checksums rather than overwriting original content.

## 20. Security and sensitive data in DLQs

DLQs often capture malformed payloads that normal pipelines failed to handle; they can retain sensitive data longer than intended.

Enforce:

- Encryption at rest and in transit.
- Role-based access control; separate payload read rights from metrics visibility.
- Auditing for every inspect, export, edit, and redrive action.
- Masking/redacting secrets, tokens, credentials, and personal data in error details.
- Retention/TTL aligned with data classification and compliance rules.
- Never log full payloads or tokens or put them in metric labels.
- With object storage, tighten bucket policies, object retention, and URL access.

Never treat a DLQ as an unrestricted debug scratchpad. Operators should access only necessary data, backed by clear deletion/archival rules.

## 21. Example retry/DLQ handling flow

The following pseudocode illustrates decision order; exact publish/ack APIs depend on the broker:

```java
void handle(Delivery delivery) throws Exception {
    Message message = delivery.message();
    try {
        validateEnvelopeAndPayload(message);
        processIdempotently(message);
    } catch (Exception failure) {
        FailureClass kind = classifier.classify(failure);

        if (kind.isRetryable()
                && retryPolicy.withinAttemptBudget(message)
                && retryPolicy.withinDeadline(message)) {
            RetryEnvelope retry = retryPolicy.nextEnvelope(message, failure);
            retryPublisher.publishDurably(retry);
        } else {
            DeadLetterRecord dead = deadLetterFactory.create(message, failure);
            deadLetterPublisher.publishDurably(dead);
        }
    }
    delivery.ack();
}
```

This is pseudocode, not a complete implementation. Never catch `Throwable` and blindly retry; fatal JVM errors like `OutOfMemoryError` generally cannot be safely recovered by application logic. Production code must distinguish business exceptions, infrastructure errors, and fatal errors, and ack only after outcomes or queue transfers are durably confirmed.

Ack runs after either successful processing or durable retry/DLQ transfer. If acking fails after side effects completed, the broker may redeliver; consumer idempotency must prevent repeated side effects. If acking fails after transfer publishing, a transfer ID must prevent duplicate envelopes. Never classify an ack failure as a business processing error and spawn a new retry.

If `publishDurably()` fails, do not ack the original delivery. The broker can redeliver; transfer IDs/idempotency must prevent creating duplicate retry/DLQ copies.

## 22. Batch processing and partial failures

A batch may hold multiple messages where only a subset fails. If the broker/API supports partial acknowledgement, ack successful items individually and retry/DLQ failed items separately.

When only batch-level ack exists:

- Process each message idempotently so duplicates do not repeat side effects.
- Ack the batch only once all messages are processed or durably transferred per policy.
- Never let one poison message force an entire batch to retry endlessly without isolating the bad item.
- Bound batch count and total payload bytes; small batch counts can still contain huge payloads.

On batch retry, previously successful messages may redeliver. Inbox/dedupe keys let consumers identify them.

## 23. Retention, TTL, and queue cleanup

Retry queues and DLQs require distinct retention rules:

- Retry messages live only until their deadline or max elapsed time.
- DLQs retain records long enough for investigation and redrive, optionally archiving before deletion.
- Large payloads can live in object storage with matching TTLs.
- Metadata/audits may require longer retention than sensitive payloads.
- Expired messages need a distinct cause separating them from permanent failures.

Never retain retry messages indefinitely. Expired business messages still consume disk, indexes, replication bandwidth, and operational overhead.

Do not set DLQ TTLs so short that operators miss investigating incidents. Nor retain sensitive payloads indefinitely just for lack of triage workflows. Define retention by data category and archival capability.

## 24. Metrics and alerting

Monitor main queues, retry queues, and DLQs together:

| Metric | Meaning |
|---|---|
| `queue_ready_messages` | Messages ready for processing |
| `queue_in_flight_messages` | Deliveries currently held by consumers |
| `queue_payload_bytes` | Total payload bytes in queue if provided by broker |
| `queue_oldest_message_age` | Age of the oldest message |
| `retry_scheduled_total` | Messages scheduled for retry |
| `retry_attempt_total` | Actual retry executions |
| `retry_delay` | Distribution of retry wait times |
| `retry_budget_remaining` | Remaining retry budget |
| `retry_queue_waiters` | Tasks waiting on retry capacity if app-managed |
| `retry_publish_failure_total` | Failures persisting retry envelopes |
| `dead_letter_total` | Messages routed to DLQ |
| `dead_letter_bytes` | Total DLQ bytes |
| `dead_letter_oldest_age` | Age of oldest DLQ record |
| `dead_letter_by_failure_code` | Error distribution by normalized code |
| `redrive_total` | Messages redriven |
| `redrive_failure_total` | Redrives failing or returning to DLQ |
| `consumer_processing_duration` | Message processing duration |
| `consumer_ack_failure_total` | Failed acknowledgements |
| `duplicate_delivery_total` | Duplicate deliveries detected |

Alert on retry rate spikes, oldest age breaching SLA, DLQ bytes nearing quota, rising DLQ oldest age, any retry publish failures, or redrives elevating downstream latency.

Never use message IDs, user IDs, or full payloads as metric labels due to cardinality and sensitive data risks. Use bounded-cardinality queue names, failure classes, and schema versions/tiers.

## 25. Testing retry queues and DLQs

A test suite should verify:

1. Transient errors schedule with backoff/jitter and increment attempts properly.
2. Permanent errors route directly to the DLQ without pointless retries.
3. Max attempts and max elapsed time are strictly enforced.
4. Expired messages do not re-enter processing.
5. Full retry queue: original message is not acked before durable transfer.
6. Retry publish succeeds yet original ack fails: duplicate transfers are deduplicated.
7. Full DLQ: messages are not silently lost; consumers pause/backpressure per policy.
8. Payloads exceeding byte limits are rejected/quarantined before large allocations.
9. Compressed payloads exceeding decoded limits are halted.
10. Mass concurrent failures stay within retry budgets and source concurrency caps.
11. Batched/rate-limited redrives do not trigger retry storms.
12. Redrive generation and idempotency keys are preserved accurately.
13. Ordered-key messages obey sequence policies after retries.
14. Visibility timeout expirations do not cause duplicate side effects thanks to idempotency.
15. Consumer crashes before/after publish, ack, and commit recover cleanly.
16. Retention/archival deletes payloads on schedule while keeping audit records per policy.

Use fake clocks for backoff/deadlines, broker test containers or test brokers matching production semantics, and fault injection to crash across transfer steps. Tests should not merely mock `publish()` success; verify durability, redelivery, and duplicate behavior.

## 26. Common mistakes

- **Retrying every exception:** permanent failures loop forever. Classify errors first.
- **Immediate retries:** trigger retry storms. Use exponential backoff, jitter, and retry budgets.
- **Sleeping inside consumers:** pins threads and resources during waits. Use durable delayed queues/schedulers.
- **Capping only max attempts:** messages can linger too long. Add max elapsed time/deadlines.
- **Acking before publishing retry/DLQ:** crashing in between loses the message. Persist transfer first, then ack.
- **Assuming exactly-once delivery:** acks can be lost and messages redelivered. Consumers must be idempotent.
- **Limiting only queue count:** large payloads blow byte quotas. Bound both count and bytes.
- **DLQs without retention:** disk/indexes grow endlessly. Enforce clear archival and TTLs.
- **Blindly redriving the whole DLQ:** repeats failures and causes bursts. Dry-run, filter, rate-limit, and monitor.
- **Dropping original schema/version:** prevents decoding or investigating older records. Preserve schema metadata.
- **Appending full stack traces on every retry:** bloats metadata and risks leaking secrets. Bound error details.
- **Ignoring ordering:** later messages overtake failed earlier ones. Use sequences/versions or partition policies.
- **Using retry queues to mask broken sources:** queues grow unboundedly. Apply circuit breakers, backpressure, and alerts.
- **Treating DLQs as permanent unguarded sensitive storage:** enforce access control, encryption, and retention.

## 27. Design and operational checklist

- Are errors classified into transient, throttling, permanent, and configuration?
- Does the retry policy use exponential backoff, jitter, max delay, and max attempts?
- Are max elapsed time/deadlines and global retry budgets enforced?
- Do workers avoid sleeping/blocking during retry waits?
- Do retry envelopes carry message ID, idempotency key, attempt, timestamps, and schema version?
- Is the original message acked only after retry/DLQ writes are durable?
- Are retry/DLQ transfers idempotent if an ack is lost?
- Do consumers enforce idempotency/deduplication for duplicate deliveries?
- Are main queues, retry queues, and DLQs bounded by count, bytes, and single-message size?
- Are payloads bounded both before and after decompression?
- Does the DLQ enforce retention, archival, access control, and encryption?
- Does a full DLQ apply backpressure/pausing instead of silent message loss?
- Do redrives include dry-runs, filters, rate limits, generations, and auditing?
- Are ordering/partition semantics defined across retries?
- Do visibility timeouts/leases align with processing times and heartbeats?
- Do metrics cover oldest age, retry rate, DLQ bytes, failure codes, and redrive rates?
- Are crash windows between publish/ack/commit, duplicate deliveries, and slow sources tested?

## 28. Conclusion

Retry queues handle recoverable failures; DLQs isolate messages that exhausted retry policies or require investigation. Retries need error classification, exponential backoff, jitter, max attempts, deadlines, and retry budgets so incidents are not amplified. Original messages must be acknowledged only after retries/DLQs are durably persisted, and consumers must stay idempotent because duplicate deliveries remain possible.

Limits must govern message count, total bytes, per-payload size, message age, redrive counts, and processing rates. Poison messages should be quarantined with bounded metadata rather than looping endlessly. DLQs require retention, security, quotas, and controlled redrive workflows. Monitoring queue depth, oldest age, retry rates, DLQ bytes, loader/consumer concurrency, and publish/ack failures lets operators detect growing backlogs or degrading dependencies before queues, disks, and runtime resources run out.
