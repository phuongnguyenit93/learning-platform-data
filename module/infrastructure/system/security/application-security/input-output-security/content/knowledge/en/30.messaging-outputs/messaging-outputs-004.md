# Limiting Size, Depth, and Poison Message Retries

Message queues and event streams decouple producers from consumers, absorb traffic spikes, and handle work asynchronously. However, untrusted messages can still exhaust parser memory, create excessively deep nesting, trigger overly expensive processing, or cause consumers to fail repeatedly. A malformed message redelivered indefinitely can tie up workers, stall an entire partition, and create an endless retry loop.

Within the scope of `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, this lesson belongs to the **Messaging Outputs** chapter and focuses on three related control layers: limiting message size, limiting structural depth/complexity, and bounding retries for poison messages. Producers must emit messages under a contract with explicit budgets; consumers must validate before executing side effects; retries must distinguish transient errors from permanent errors; and unprocessable messages must be quarantined and investigated in a controlled manner.

## 1. Syntactically Valid Messages Can Still Exhaust Resources

Messages may use JSON, Avro, Protobuf, XML, CloudEvents, or a custom envelope. A format-valid message passing a parser does not mean the payload is safe. Common risks include:

- Large messages increase network I/O, memory allocation, serialization/deserialization time, and storage cost.
- Deeply nested objects can overflow recursive parser stacks or make validation CPU-intensive.
- Arrays with too many items can trigger thousands of downstream queries or tasks.
- Very long string fields increase decoding, copying, logging, indexing, and business processing costs.
- Small compressed payloads that expand into massive data can cause memory/disk exhaustion.
- Batches of many small records can exceed the aggregate budget even if each individual record is valid.
- Schema-invalid messages or messages missing required data can fail repeatedly on every delivery.
- Messages triggering deterministic consumer bugs can continuously crash workers or stall partitions.

Message brokers usually enforce their own limits on message size, batch size, header/property size, retention, and processing time. Broker limits are an important defense layer, but they do not replace producer and consumer validation. A message under the broker limit can still exceed business budgets or exhaust downstream resources.

## 2. Budgeting the Entire Message Envelope

Do not count only the payload body. A message may include headers, attributes, keys, metadata, schema identifiers, trace context, and broker framing. Define explicit budgets:

| Limit | Measurement | Purpose |
|---|---|---|
| Wire/message bytes | Total message bytes as calculated by the broker | Limit data transfer and storage. |
| Payload bytes | Payload bytes before or after serialization per contract | Limit application content. |
| Decoded bytes | Size after decompression/decoding | Prevent small compressed payloads from expanding enormously. |
| Header/property count | Number of metadata fields | Prevent excessive numbers of small attributes. |
| Header/property bytes | Total metadata key/value bytes and per-value limits | Prevent oversized metadata or log amplification. |
| Nesting depth | Number of object/array levels or nested structures | Prevent parsers and validators from processing overly deep trees. |
| Token/node count | Total tokens or nodes after parsing | Limit syntactic complexity. |
| Array/collection count | Items per collection and total items | Limit fan-out and downstream processing. |
| String length | Length of each key/value string | Prevent a single oversized field. |
| Total string bytes | Total bytes across all key/value strings | Limit text memory and processing cost. |
| Processing time | Time spent parsing and processing one message | Prevent one message from monopolizing a worker. |
| Fan-out budget | Number of child jobs, queries, or messages emitted | Limit cascading impact. |

Specify counting units and measurement points: bytes on the wire, bytes after decompression, UTF-8 bytes versus code points, whether root depth counts as 0 or 1, and whether token counts include keys and delimiters. Producer, broker adapter, parser, and consumer must share the same contract so no layer checks a different representation than the layer using it.

### 2.1. Sizing Limits by Use Case

No single threshold fits every message. A status-update event may need only a few kilobytes; a batch-import message may be larger but require streaming, quotas, and chunked processing. Determine budgets based on:

- Required schema and fields.
- Maximum records or items per message.
- Downstream processing and fan-out costs.
- Limits of the broker, client libraries, and receiving services.
- p95/p99 sizes of legitimate traffic.
- Memory/CPU allocation per consumer concurrency slot.

Choose the lowest threshold that meets the use case with justified headroom. Do not raise the broker maximum message size just so one producer can send an anomalously large payload; consider pagination, chunking, object storage, or events referencing large data instead.

## 3. Enforcing Size Limits Across Producer, Broker, and Consumer

### 3.1. Producer

Producers should validate schema and budgets before publishing:

1. Build payloads from a DTO or event model with allowlisted fields.
2. Validate types, ranges, string lengths, collection counts, and cross-field relationships.
3. Serialize according to the published schema version.
4. Measure the byte size of the serialized payload and metadata.
5. If compression is used, verify both uncompressed and compressed sizes per contract.
6. Reject or split payloads exceeding budgets; never silently truncate data.
7. Emit metrics for payload sizes and publish outcomes without logging full payloads.

Do not check only character count prior to serialization. UTF-8 byte counts differ from code point counts; JSON escaping can expand payloads; envelopes and metadata also consume space. Measure bytes on the exact representation the producer actually transmits.

### 3.2. Broker and Transport

Configure broker limits to block oversized messages before they consume deeper resources. Review:

- Maximum message size or record batch size.
- Producer maximum request size and consumer fetch size.
- Maximum header/property size if supported by the broker.
- Quotas per producer, tenant, topic, or account.
- Queue/topic retention and storage capacity.
- Batch limits so a single fetch does not pull excessive data into memory.

Configuration names and semantics vary across brokers. A limit might apply per message, per batch, or per multi-message request. Read the documentation for the exact broker/client version in use and test boundary cases near the threshold. Never assume a setting named max message size measures the same unit across platforms.

### 3.3. Consumer

Consumers must re-verify received messages because:

- Messages may arrive from older producers, other producers, or external integrations outside your control.
- Broker limits may exceed a specific consumer's budget.
- Messages may be replayed from older topics or a DLQ.
- Schemas and policies may have evolved since the message was created.
- Compressed messages can expand after decompression.

Enforce limits before materializing the full payload if the parser supports streaming. If the client library buffers messages, configure fetch/batch limits and concurrency appropriately so aggregate memory remains within budget. Never rely on producer validation as the sole defense.

## 4. Limiting Depth, Tokens, and Element Counts

### 4.1. Nesting Depth

JSON, XML, or nested schemas can contain many layers of objects, arrays, or elements. Set a max depth in the contract. Reject messages exceeding the limit before calling recursive functions or passing data into business logic.

Depth must be defined consistently: whether the root object/array is level 1 or 0, whether XML elements and object members increment depth, and how nested maps/lists are counted. If the parser and validator use different conventions, a payload might exceed a downstream limit despite passing an upstream check.

### 4.2. Token and Node Counts

A shallow message can still hold huge numbers of tokens. For instance, an array of thousands of small objects creates massive key/value and node counts. Bound token counts, total nodes, and total properties to control overall complexity.

With streaming parsers, increment counters while reading tokens and abort immediately once the threshold is crossed. With DOM/tree parsers, post-parse checks only protect the business layer; the parser may have already exhausted memory. Combine byte limits with parsers that support max depth/token limits to protect the parsing phase itself.

### 4.3. Arrays, Maps, and Collections

Bound the element count within each array/map as well as the total element count across the entire message. Global limits stop payloads from splitting data across many small collections to evade local limits. Check key counts in objects, record counts in batches, and nested element counts.

Do not rely on item count alone: a 100-item array where each item has thousands of fields can still be excessive. Combine item counts with node counts, property counts, string bytes, and payload bytes.

### 4.4. Strings and Numbers

Bound the length of every key/value string and total string bytes. Define lengths in UTF-8 bytes or code points per contract; still enforce byte limits to control memory. For numbers, bound range, digit count, and precision. Never parse large IDs or monetary values into floating-point types that lose precision; use representations aligned with the contract.

## 5. Compression and Payload Expansion

Compression shrinks wire bytes but does not necessarily shrink decompression cost. A small compressed message can expand into an enormous payload, many records, or deep structures. If the broker/client supports compression:

- Enforce limits on both compressed bytes and decoded bytes.
- Abort decompression as soon as decoded size exceeds budget.
- Limit compression ratios or output bytes as supported by the library.
- Set timeouts and concurrency limits for decompression.
- Avoid decompressing everything into memory if streaming processing is possible.
- Validate schema and structure after decompression before executing side effects.

If payloads contain Base64 or embedded archives, limit both encoded and decoded sizes. Never assume a message below the broker limit contains safe embedded files/archives. For large data, consider storing objects in object storage and sending messages containing an object ID, checksum, verified content type, and minimal metadata.

## 6. Batching and Chunking Must Respect Aggregate Budgets

Splitting a large payload into multiple messages helps streaming and partial retries, but introduces ordering, completeness, and aggregate resource challenges:

- Limit chunks per job and total bytes across the entire job.
- Include validated chunk IDs, sequence numbers, and total counts or manifests.
- Bound wait times for complete chunks; clean up expired temporary data.
- Check for duplicates, missing chunks, and out-of-order chunks per contract.
- Do not commit final results before verifying completeness if the use case requires all-or-nothing semantics.
- Apply per-tenant quotas so one job cannot monopolize storage or workers.

Do not emit thousands of child messages for a single request without fan-out limits. Chunking spreads cost over messages; it does not eliminate the aggregate processing budget.

## 7. What Is a Poison Message?

A poison message is a message that causes a consumer to fail repeatedly. It may trigger deterministic errors or induce dependency failures. Common causes include:

- Malformed schema, missing required fields, or invalid types.
- Payloads exceeding size/depth/item limits.
- Unacceptable business values or references to nonexistent resources.
- Content causing parsers or file-processing libraries to throw exceptions.
- Deterministic consumer bugs that always fail on a specific input.
- Messages incompatible with the running consumer version.
- Messages containing identifiers or states that cause downstream services to return permanent errors.

Not every processing failure is a poison message. Database timeouts, broker outages, or temporary external service unavailability are typically transient errors and can be retried. Classify the root cause before deciding to retry or quarantine.

## 8. Classifying Errors: Retry or Do Not Retry?

Retries only help when the next attempt has a chance to succeed. Retrying a deterministic failure without changing the input or code simply repeats the failure.

| Error category | Examples | Typically appropriate action |
|---|---|---|
| Transient infrastructure | Network timeout, connection reset, temporarily unavailable broker/database | Retry with backoff and jitter within a time budget. |
| Throttling | HTTP 429 or broker/service overload signals | Respect `Retry-After` if present; apply backoff and reduce concurrency. |
| Temporary conflict | Optimistic concurrency conflict resolvable on a fresh read | Bounded retries if the operation is designed to be idempotent. |
| Invalid schema/data | Malformed JSON, missing required field, wrong type | Do not retry the same message; quarantine/DLQ or reject per policy. |
| Resource limit | Oversized message, depth/item count exceeding thresholds | Do not retry the same payload; DLQ or quarantine for investigation/producer fix. |
| Authorization/policy | Unauthorized actor/tenant or policy-violating event | Do not retry hoping permissions change; reject or quarantine per audit requirements. |
| Deterministic application bug | An input consistently crashes the parser or business handler | Very limited retry if confirmation is needed; then quarantine and alert. |
| Unknown error | Unclassified exception | Use a conservative retry budget, emit telemetry, and move to DLQ once exhausted. |

Do not classify solely by generic HTTP status codes or exception class names. Map errors specifically per client library, database driver, and downstream contract. When unsure whether an error is transient or permanent, use a small retry budget and monitor; never let unknown errors spin forever.

## 9. Bounded Retries with Exponential Backoff and Jitter

A retry policy should specify:

- Maximum attempts or maximum delivery count.
- Maximum elapsed retry time.
- Initial delay and maximum delay.
- Exponential backoff or delay schedule suited to the broker.
- Jitter so multiple consumers do not retry simultaneously.
- Retryable vs. permanent error classification.
- Stop mechanisms when a dependency is down or a circuit breaker opens.
- Metrics and logs for each retry attempt without recording sensitive payloads.

A usable backoff formula is:

\[
d_n = \min(d_{\max}, d_0 \times 2^{n-1})
\]

Where `d0` is the initial delay, `n` is the upcoming retry attempt number, and `dmax` is the delay cap. Full jitter can be added by picking an actual random delay between `0` and `d_n`. Jitter prevents many messages from retrying at the exact same instant after an outage.

Illustrative example: up to 5 retries, delay growing from a few seconds to a few minutes, total retry duration not exceeding a defined operational window. These are not universal defaults; choose values based on latency SLOs, retention, business deadlines, and dependency characteristics.

Do not retry immediately in a tight loop. Fast retries worsen outages, occupy workers, and trigger retry storms. For brokers supporting delayed delivery or retry topics, use native mechanisms instead of blocking workers in long sleeps.

## 10. Dead-Letter Queues and Quarantine

Once a message exhausts its retry budget or is classified as a permanent failure, move it to a dead-letter queue (DLQ) or quarantine stream per policy. The DLQ preserves evidence and enables investigation without blocking the main message flow.

A DLQ entry should capture:

- Reference to the original message or securely stored payload.
- Original topic/queue, partition, offset, or broker-provided message ID.
- Schema/event version and authenticated producer identity.
- Failure category, stable error code, attempt count, and timestamp.
- Consumer/service version that processed it.
- Correlation/trace ID and processing stage.
- Retention, access control, encryption, and audit trails for read/replay actions.

Do not dump full payloads into standard logs. Payloads in the DLQ remain untrusted data and may contain tokens, personal data, or malicious content. Enforce size limits, encryption at rest, least-privilege access, and retention policies. If a payload is too large, store it in quarantine object storage under a random key and keep only the reference in the DLQ.

A DLQ is not an indefinite dumping ground. Assign an owner, investigation SLAs, retention limits, data deletion procedures, and incident closure criteria. Monitor the age of the oldest message and anomalous volume spikes.

## 11. Poison Message Handling Workflow

A practical workflow:

1. Consumer receives the message and checks envelope, size, and schema version.
2. Parse/validate structure enforcing depth, token, collection, and string limits.
3. Classify errors before executing side effects.
4. For transient errors, retry within policy and budget.
5. For permanent errors or exhausted budgets, route to DLQ/quarantine.
6. Ack/commit the original message only after processing or DLQ handoff is durably confirmed per broker semantics.
7. Emit metrics, alerts, and redacted diagnostic metadata.
8. Operators identify root cause: producer bug, schema drift, consumer bug, dependency outage, or malicious data.
9. Fix producer/consumer/schema or data via a reviewed process.
10. Selectively replay after verification; preserve idempotency and rate limits.

Never acknowledge the original message before the DLQ record or quarantine state is durably persisted. Without atomic transactions spanning broker and DLQ, design the forwarding step to be retry- and duplicate-safe; crashing between DLQ publish and source ack may leave duplicate entries in the DLQ. This is acceptable if the DLQ supports deduplication or investigation handles duplicates.

## 12. Ack, Visibility Timeout, and Redelivery

Brokers use different delivery models:

- In queues with visibility timeouts/leases, unacknowledged messages are redelivered once the lease expires.
- In partitioned streams, offset commits mark processing progress.
- In subscriptions with ack deadlines, consumers must ack or extend the lease before expiration.

If processing takes longer than the visibility timeout, a message can be delivered to another consumer while the first attempt is still running, producing duplicate side effects. Base timeouts/leases on p99 processing times and extend them in a controlled manner; still design for idempotency since redelivery can occur due to crashes or network ambiguity.

Ack only after required side effects are committed or written to a transactional outbox/inbox. Never ack immediately upon receiving a message. For batches, explicitly define per-message ack vs. batch offset commit; one failing message must not cause unprocessed messages to be lost.

## 13. Idempotency and Preventing Duplicate Processing

Most messaging systems provide at-least-once delivery or redeliver when consumers fail to confirm. Therefore, consumers should assume any message can be processed multiple times.

Countermeasures:

- Use a stable message ID or idempotency key generated by the producer per contract.
- Store processed markers within the same database transaction as business side effects whenever possible.
- Enforce unique constraints to prevent applying the same event twice.
- Maintain an inbox table or deduplication store with an appropriate TTL/retention.
- For external APIs, pass idempotency keys if supported by the provider.
- Never use the current timestamp or a fresh random ID on each retry as the deduplication key.
- Define semantics when the same ID arrives with a different payload; typically treat this as a conflict and alert.

Database flow example:

~~~text
BEGIN
  INSERT message_id into inbox with unique constraint
  if already exists:
      skip duplicate side effect
  if not exists:
      update business data
      write outbox event if downstream emission is needed
COMMIT
ACK message
~~~

This pseudocode must be implemented within a transaction tailored to your database and broker. If side effects happen outside the database, use a dedicated idempotency mechanism or a durable stateful workflow/saga. Never claim end-to-end exactly-once semantics solely because a broker offers a special delivery feature; end-to-end semantics depend on transactions and downstream systems as well.

## 14. Retry Topics, Ordering, and Partitions

Retries can alter processing order. If event B depends on event A, and A is sent to a retry queue, B may be processed first. On partitioned streams, one failing message can stall a partition if the consumer cannot advance the offset; moving the message to a retry topic unblocks the partition, but ordering semantics must be accounted for.

Before adopting retry topics:

- Determine whether ordering matters per key, aggregate, or partition.
- Define explicit retry delay tiers and maximum attempt limits.
- Preserve the original message key and correlation metadata where needed.
- Prevent retry topics from forming routing loops across topics.
- Enforce a maximum age/deadline; expired messages must not be replayed as fresh.
- Define how subsequent events are handled once an earlier event lands in the DLQ.

If ordering is a business invariant, you may need to pause the partition, hold subsequent events in a bounded buffer, or move the related group into a recovery flow. Never sacrifice data correctness just to keep the consumer moving.

## 15. Safe DLQ Replay

Replaying is an operational action that can trigger side effects again. Only replay after:

1. Identifying the root cause and verifying the producer, consumer, or data has been fixed.
2. Confirming the message still passes current schema validation and security policies.
3. Verifying the requester's authorization and topic/tenant scope.
4. Selecting a targeted set of messages rather than blindly replaying the entire DLQ.
5. Preserving original message IDs/idempotency keys or maintaining explicit mappings to prevent duplicate side effects.
6. Running dry-run/validation checks if supported.
7. Throttling replay rate, batch size, and concurrency.
8. Monitoring outcomes and retaining the ability to halt replay if errors spike.
9. Recording an audit log of who replayed, when, how many messages, and under which ticket/incident.

Do not replay unfixed poison messages. If older schemas are no longer supported, run a controlled migration to the current schema; never edit payloads directly in the DLQ without retaining audit trails and originals per retention policy.

## 16. Backpressure, Circuit Breakers, and Retry Storms

During downstream outages, synchronized retries can create massive load spikes the moment a dependency recovers. Combine retries with:

- Backpressure to throttle message ingestion when workers or downstream services are overloaded.
- Concurrency and connection pool limits.
- Circuit breakers to temporarily halt calls to continuously failing dependencies.
- Queue capacities and quotas to prevent unbounded accumulation.
- Jitter and delay tiers to spread retries over time.
- Rate limits per tenant or event type.
- Bounded autoscaling to prevent workers from scaling indefinitely against backlogs.

A large backlog does not mean concurrency should immediately be increased. If a downstream system is already overloaded, adding workers can make matters worse. Monitor consumer lag, processing latency, retry rates, and downstream saturation together.

## 17. Observability and Alerting

Useful metrics include:

| Metric | Meaning |
|---|---|
| Message size histogram | Distribution of payload/envelope sizes. |
| Decoded size and compression ratio | Detect anomalous payload expansion. |
| Parse depth/token/node count | Track structural complexity. |
| Validation failure count | Separate schema errors from resource limit breaches. |
| Retry attempts and retry delay | Identify transient errors and retry storms. |
| DLQ ingress rate | Rate of quarantined messages over time. |
| Oldest DLQ age | How long messages have waited without investigation. |
| Consumer lag/backlog | Processing capacity and queue pressure. |
| Processing duration | Detect slow messages or anomalous parsing. |
| Redelivery/duplicate count | Measure redelivery frequency and idempotency effectiveness. |
| Replay success/failure | Track recovery outcomes. |

Logs should capture message ID, topic, schema version, verified producer/consumer identity, failure category, attempt count, size, and correlation ID. Never log raw payloads or secrets. For parse errors, logging byte offsets and bounded field paths helps investigation without exposing content.

Set alerts for DLQ spikes, oldest DLQ age breaching SLAs, rising retry rates, sustained consumer lag growth, message sizes approaching thresholds, and frequent parser/resource limit rejections. Every alert should have an owner and a runbook.

## 18. Example: Consumer Pseudocode with Retry Budgets

The conceptual example below illustrates error classification, bounded retries, and message quarantine:

~~~python
def handle_delivery(delivery):
    message = delivery.message

    try:
        enforce_wire_and_payload_limits(message)
        event = parse_with_depth_and_token_limits(message)
        validate_schema_and_business_contract(event)
        process_idempotently(event, message.id)
        delivery.ack()

    except PermanentMessageError as error:
        persist_to_quarantine(
            message=message,
            category="permanent",
            error_code=stable_error_code(error),
        )
        delivery.ack_after_quarantine_commit()

    except TransientDependencyError as error:
        if delivery.attempt >= MAX_ATTEMPTS:
            persist_to_quarantine(
                message=message,
                category="retry_exhausted",
                error_code=stable_error_code(error),
            )
            delivery.ack_after_quarantine_commit()
        else:
            delivery.retry_after(backoff_with_jitter(delivery.attempt))

    except Exception as error:
        record_redacted_failure(message.id, error)
        if delivery.attempt >= UNKNOWN_ERROR_BUDGET:
            persist_to_quarantine(
                message=message,
                category="unknown_retry_exhausted",
                error_code="UNCLASSIFIED_FAILURE",
            )
            delivery.ack_after_quarantine_commit()
        else:
            delivery.retry_after(backoff_with_jitter(delivery.attempt))
~~~

This is pseudocode, not a specific broker API. In production implementations, `ack_after_quarantine_commit` must guarantee durable persistence; `retry_after` should leverage delayed delivery, retry topics, or native broker mechanisms. The final catch-all exception handler must not mask severe programming bugs or process-level failures; unknown error handling needs a tight budget, telemetry, and fail-fast capability per operational policy.

## 19. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Relying only on broker max message size | Payloads below the broker limit can still overwhelm the consumer. | Enforce budgets at producer, broker, and consumer. |
| Limiting only compressed bytes | Payloads expand enormously during decompression. | Bound decoded bytes and decompression resources. |
| Parsing fully before checking depth/counts | Parsers may already exhaust memory or stack. | Use streaming/parser limits and early byte budgets. |
| Limiting only individual arrays | Many small collections combine to breach total budget. | Add aggregate node/property/item/string budgets. |
| Retrying every exception indefinitely | Poison messages monopolize workers and cause retry storms. | Classify errors, enforce retry budgets, and route to DLQ. |
| Retrying immediately | Increases load during dependency outages. | Use exponential backoff, jitter, and circuit breakers. |
| Acking before side effects are durable | Messages can be lost on process crash. | Ack after commit or durable handoff. |
| Non-idempotent processing | Redeliveries create duplicate side effects. | Use inbox/deduplication keys and proper transactions. |
| Non-atomic DLQ handoff and ack | Crashes can duplicate or drop messages if ordered poorly. | Use durable handoffs, dedup, and failure-window testing. |
| Uncontrolled full-DLQ replays | Creates duplicate side effects or overloads the system. | Use selective replay, authorization, rate limits, and audit logs. |
| Logging entire poison payloads | Data leakage and log amplification. | Log redacted metadata; store payloads in controlled quarantine. |

## 20. Design and Review Checklist

1. Does the producer validate schema and serialized byte size before publishing?
2. Does the broker enforce appropriate message/batch/header limits verified under its exact semantics?
3. Does the consumer enforce limits on decoded bytes, depth, tokens, nodes, arrays, properties, and strings?
4. Are compressed and uncompressed sizes bounded to prevent payload expansion?
5. Do batches/chunks enforce aggregate quotas, sequencing, timeouts, and cleanup?
6. Are errors explicitly classified as transient, permanent, or unknown?
7. Do retries enforce maximum attempts, maximum elapsed time, backoff, jitter, and concurrency budgets?
8. Are poison messages quarantined in a DLQ with proper metadata and retention?
9. Is the original message acked only after side effects or DLQ handoff are durably persisted?
10. Is the consumer idempotent/deduplicated to tolerate redelivery?
11. Are ordering and partition semantics preserved when using retry topics?
12. Do replays enforce authorization, dry-run, rate limits, audit logs, and re-validation?
13. Do metrics/alerts track message size, retry rates, DLQ age, consumer lag, and parser failures?
14. Do logs avoid raw payloads, secrets, and personal data?
15. Do failure-injection tests cover crashes before/after commit, duplicate deliveries, and broker outages?

Size and depth limits prevent a single message from consuming resources beyond budget; retry budgets and DLQs prevent a failing message from occupying consumers forever. Validate messages at producer, broker, and consumer; distinguish transient from permanent errors; retry with backoff and jitter; and ack only after processing or quarantine is durably recorded. Combining idempotency, controlled replay, and observability allows systems to recover while preserving data correctness.
