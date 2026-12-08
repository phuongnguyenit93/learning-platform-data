# Poison Messages, Retry Storms, and Dead-Letter Queues

In the **Async and Message APIs** chapter of the `SECURITY_API_SECURITY` module, message brokers enable APIs to process work asynchronously and decouple producers from consumers. However, a failing message can be redelivered repeatedly, a slow dependency can trigger simultaneous retries across many consumers, and a malicious or malformed message can tie up resources or stall an entire processing pipeline. Without retry limits and isolation mechanisms, a single bad message or transient fault can escalate into a system-wide outage.

Three concepts must be designed together:

- A **poison message** is a message that fails repeatedly due to its content, schema, state, or processing logic; normal retries will not fix it.
- A **retry storm** occurs when many requests or messages are retried too quickly or simultaneously, amplifying load on the broker, consumers, and already struggling dependencies.
- A **dead-letter queue (DLQ)** is an isolation destination for messages that cannot be processed after the retry policy is exhausted or are determined to be invalid, allowing controlled investigation and handling.

A DLQ does not fix messages automatically, and retries do not guarantee eventual success. A secure design must classify errors, cap retry counts and total duration, apply backoff with jitter, ensure idempotency, acknowledge only after durable persistence, protect data inside the DLQ, and strictly control redrives.

## 1. Why Can Message Errors Become Security Incidents?

A consumer typically processes a message by parsing the payload, verifying the source, checking permissions, querying data, and calling downstream services. If a step fails, the broker may redeliver the message. This is normal in at-least-once systems, but becomes a risk when the application fails to bound delivery attempts, processing cost, or side effects.

Consider an example message requesting an SMS:

```json
{
  "messageId": "msg-8f2a",
  "tenantId": "tenant-a",
  "type": "SendOtp",
  "phoneNumber": "+84901234567",
  "challengeId": "challenge-91"
}
```

If the SMS provider times out after accepting the request, the consumer may not know whether the SMS was sent. Retrying without idempotency can send duplicate SMS messages and incur duplicate charges. If the provider is experiencing a widespread outage, thousands of messages retrying immediately can worsen the outage.

Another message might contain schema-invalid JSON or reference a deleted resource. If the consumer continuously requeues it immediately, it can occupy processing slots and delay legitimate messages.

### 1.1. Impacts to Consider

| Risk | Example | Impact |
|---|---|---|
| Poison message | Schema-invalid payload, unsupported enum, undeserializable data | Error loops, stalled partitions/queues, wasted CPU |
| Retry storm | Provider returns `503`, consumers retry simultaneously | Load amplification, cascading timeouts, connection/thread exhaustion |
| Duplicate delivery | Consumer finishes processing but ack fails | Sends email/SMS or debits funds twice |
| Message tampering | Unauthorized producer sends administrative command | Triggers unauthorized actions |
| Tenant confusion | Trusting `tenantId` inside payload | Reads/writes another tenant's data |
| DLQ data exposure | DLQ stores payloads containing PII or tokens | Data leakage through operations tools |
| Unsafe redrive | Replaying old messages after permissions or state changed | Out-of-date or duplicated side effects |
| Queue exhaustion | Oversized or extremely slow-to-process messages | Exhausts storage, workers, and budgets |

### 1.2. The DLQ Is Sensitive Data Storage

DLQs often contain messages that entered business workflows and failed. Payloads may include emails, phone numbers, addresses, payment details, document contents, tenant IDs, or debug information. Therefore, a DLQ requires authentication, authorization, encryption, retention limits, and auditing just like a production data store.

Do not grant all developers or operators blanket read access to every DLQ just for debugging convenience. Scope permissions by queue, tenant, data type, and operation; prefer displaying masked metadata before revealing full payloads.

## 2. Distinguishing Poison Messages, Transient Failures, and Ambiguous Outcomes

Not every exception should be retried. Error classification is the decision step that prevents infinite retries as well as dropping recoverable errors.

### 2.1. Permanent Failures

Permanent failures cannot be resolved by resending the same message under the same conditions. Examples:

- Payload is not valid JSON or violates the schema.
- Message type is unsupported and has no compatible handler.
- Required fields are missing, mistyped, or exceed security limits.
- Invalid message signature, unauthorized producer, or invalid tenant mapping.
- Command requests an impossible business state transition.
- Message references a nonexistent resource and the contract defines that as a terminal failure.

These messages should be rejected or moved to quarantine/DLQ per policy rather than retried continuously. For signature or producer identity failures, raise a security event and investigate the source; never automatically redrive merely because an operator sees a message in the DLQ.

### 2.2. Transient Failures

Transient failures may resolve once a dependency or infrastructure component recovers:

- Database connection temporarily unavailable.
- Provider returns `429` or `503` with retry guidance.
- Brief network timeout or connection reset.
- Recoverable infrastructure error in the broker or consumer.
- Shared lock or resource briefly contended.

These failures can be retried, but require backoff, jitter, attempt caps, and total duration limits. On `429`, honor `Retry-After` if present while staying within the system's retry budget.

### 2.3. Ambiguous Outcomes

A timeout does not always mean an operation failed. For example, a provider may have sent an SMS before the response was lost; the database may have committed before the consumer could ack; or a payment request may have been accepted while the client timed out.

Never treat ambiguous outcomes as "definitely not executed" and issue a fresh side effect. Instead:

- Use a stable idempotency key for the business operation.
- Query status using the provider request ID or business reference if available.
- Record an intermediate state such as `UNKNOWN` or `PENDING_RECONCILIATION`.
- Retry the side effect only after confirming the prior attempt did not succeed or verifying the provider guarantees idempotency.

### 2.4. Failure Classification Matrix

| Failure Category | Example | Action |
|---|---|---|
| Permanent | Invalid schema, bad signature, invalid command | Quarantine/DLQ, no automatic retry |
| Transient | `429`, `503`, connection reset | Bounded retry with backoff |
| Ambiguous | Timeout after sending payment/SMS | Check idempotency/status, reconcile |
| Unknown | Unclassified exception | Very strict retry limit, alert, quarantine past threshold |

Do not classify errors solely by broad exception names like `RuntimeException`. Define clear exception groups in database, broker, and provider adapters, and review mappings whenever dependencies change.

## 3. Identifying Poison Messages

A poison message may stem from bad data, schema mismatches, business rules, or an interaction with a specific consumer version. Store sufficient metadata to pinpoint the cause without logging sensitive payloads.

### 3.1. Detection Signals

- The same `messageId` fails repeatedly with the same error code.
- A partition/queue has a head-of-line message making no progress for a long period.
- Deserialization or validation failure rates spike after a deployment.
- A specific message repeatedly causes consumer crashes or restarts.
- The same payload deterministically throws an exception at the exact same step.
- A message exceeds size, depth, element count, or processing time limits.

Not every message with multiple deliveries is a poison message. A consumer may have restarted, a lease may have expired, or an ack may have been lost after successful processing. Cross-check delivery count, processing state, and idempotency records before concluding a message is poison.

### 3.2. Distinguishing Poison Data from Code Bugs

A valid payload can act like a "poison" message when a buggy consumer is deployed or schema compatibility is broken. If all messages of a particular event type start failing after a release, the cause is likely a code regression rather than malicious producer data.

Analyze by grouping:

- **A single failing message:** likely bad data or an anomalous state.
- **An entire schema version failing:** likely consumer schema incompatibility.
- **One consumer group failing while another succeeds:** likely consumer-specific code or configuration.
- **Multiple dependencies timing out together:** likely infrastructure outage or retry storm.

Never bulk-redrive before identifying the root cause. If the bug is in the consumer, fix the code and test schema compatibility first; if the message itself is genuinely invalid, keep it isolated and follow data remediation procedures.

### 3.3. Limit Payloads Before Deep Parsing

Consumers must enforce limits on message size, JSON depth, field count, array element count, and string length before building large object graphs. Do not allow malicious messages to cause unbounded parser memory or CPU consumption. Broker maximum message size is only the first layer; consumers still need independent validation because messages can originate from internal producers or other ingestion paths.

## 4. Designing Bounded Retries

A retry policy must define maximum attempts, wait intervals, total deadline, and stop conditions. Never write code that simply catches exceptions and calls `nack(requeue=true)` without bounds.

### 4.1. Exponential Backoff and Jitter

A common backoff formula:

\[
delay_n = random(0, \min(maxDelay, initialDelay \times 2^{n-1}))
\]

This is full jitter: each retry chooses a random delay between 0 and an exponentially growing ceiling. Jitter prevents consumers from all retrying at the exact same instant.

Illustrative policy example:

| Retry Attempt | Maximum Wait Interval |
|---:|---:|
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 | 16 seconds |
| After attempt 5 | Route to DLQ or quarantine per classification |

Actual values must be tuned to latency, provider retry-after hints, recovery time, and SLAs. Do not copy a single fixed schedule across all dependencies. A minimum delay can also be added to avoid immediate tight retries.

### 4.2. Capping Attempts and Total Duration

Set all of the following:

- Maximum delivery attempts or retry attempts.
- Maximum elapsed time since first receipt.
- Maximum retry delay.
- Maximum processing time per attempt.
- Business message TTL/expiry.
- Retry budget per queue, tenant, or dependency.

Clearly define whether "max attempts" includes the initial delivery or counts only retries. For example, `maxAttempts = 5` may mean five total processing attempts (one initial plus four retries); document the exact semantics in configuration and metrics.

Do not rely solely on the broker's delivery count if moving across queues or republishing resets it. If retries span multiple queues, maintain managed and verified attempt metadata; never trust an arbitrary `attempt` field set by the producer in the payload.

### 4.3. Retry Budgets

A retry budget caps the total amount of retry work within a time window or as a ratio relative to new messages. When a dependency is failing, the system should throttle retries down rather than multiplying request volume.

Budgets can be scoped by:

- Dependency/provider, such as total retries to a payment gateway.
- Queue or consumer group.
- Tenant, so one failing tenant does not exhaust the entire retry capacity.
- Operation family/cost unit for email, SMS, export, or AI APIs.
- System-wide limits to protect databases and brokers.

When the budget is exhausted, move messages to a delayed queue or pause consumers per policy; do not immediately dump all legitimate messages into the DLQ if the cause is a widespread dependency outage. Use a dedicated recovery-wait state or bounded retry schedule.

### 4.4. Do Not Retry Permanent Failures

Do not retry errors such as invalid schema, permission denied, unsupported event type, or validation failure unless conditions change. For `401/403` errors from downstream services, check credentials and configuration; continuous retries only add load and mask misconfigurations.

If a currently permanent error can be fixed by deploying a newer consumer, route the message to the DLQ or quarantine to retain it and redrive once compatibility is verified. Do not hot-requeue while waiting for a release.

### 4.5. Do Not Retry Inline Inside a Consumer Loop

Avoid this pattern:

```java
while (true) {
    try {
        process(message);
        break;
    } catch (Exception ex) {
        // Immediate, unbounded retry
    }
}
```

This loop ties up workers, threads, and connections while a dependency is down. Use a broker or delayed retry scheduler to schedule the next attempt, free the current worker, and enforce concurrency limits.

## 5. Preventing Retry Storms and Failure Cascades

A retry storm happens when many components try to recover simultaneously by sending even more traffic to an already degraded dependency. Retries should improve success after recovery, never amplify an incident.

### 5.1. Backoff Must Be Paired with Concurrency Limits

Backoff slows individual message retries, but does not by itself bound total concurrent work. Use bulkheads or concurrency limits per dependency/queue, cap connection pools, and limit concurrent requests per tenant.

When a provider slows down, consumers must not open unbounded new requests. Reduce consumer concurrency, pause intake, or enforce bounded queueing. Monitor queue age and backlog to prevent uncontrolled queue growth.

### 5.2. Circuit Breakers

A circuit breaker opens when a dependency's error rate or latency crosses a threshold, stopping consumers from hammering an unhealthy service. When open:

- Do not call the dependency normally for every message.
- Route messages to bounded delayed retries or hold them in the queue per policy.
- Do not ack messages without a durable processing outcome.
- Allow a small number of half-open probes to verify recovery.
- Avoid having every consumer instance probe aggressively at once.

Circuit breakers do not replace retry limits or DLQs. They throttle dependency calls; messages still must be stored, delayed, or isolated according to delivery semantics.

### 5.3. Respect `Retry-After` and Provider Quotas

When a provider returns `429` or `503` with a `Retry-After` header, use it as the baseline delay while still enforcing maximum delay and retry budget caps. Never allow an anomalous header value to create an infinite wait or exceed business expiry.

If provider quotas are scoped per tenant or API key, isolate budgets and concurrency per credential/tenant so one customer cannot exhaust quotas for others.

### 5.4. Backpressure and Queue Limits

Queues are not infinite storage. Enforce:

- Maximum queue depth or storage quota.
- Message size limits.
- Message TTL/retention.
- Consumer concurrency and prefetch/batch size.
- Caps on pending retry volume.
- Policies for when the broker approaches capacity.

When a queue hits its threshold, reject new enqueues, apply backpressure to producers, or throttle intake. Never arbitrarily drop old messages if they represent business transactions; use dead-letter/quarantine or an approved backlog handling process.

### 5.5. Avoiding Synchronized Retries After Recovery

After an outage, thousands of messages may become due for retry at once. Jitter, tiered retry queues, rate limits, and gradual ramp-up smooth the load. Multi-tier delayed queues (e.g., 1s, 5s, 30s, 2m) or time-distributed schedulers can help, while still enforcing max attempts and expiry.

## 6. Dead-Letter Queues: Isolation, Not a Dumping Ground

A DLQ stores messages that cannot be processed under policy. A DLQ design must specify: which messages enter it, what metadata is preserved, who may read it, when records expire, who may redrive, and how duplicate side effects are prevented.

### 6.1. When Should a Message Go to the DLQ?

Typical cases:

- Permanent validation, schema, or authorization failures requiring investigation.
- Messages exceeding maximum attempts.
- Messages expiring before processing.
- Consumer schema incompatibility awaiting a fix.
- Unclassified errors after safe retry limits.
- Suspected forged messages or security policy violations requiring dedicated quarantine.

Do not necessarily use a single DLQ for all data types. Separate DLQs by domain, sensitivity, or risk level so access control and retention match the data. A security quarantine for bad signatures or unauthorized producers should follow a dedicated incident investigation workflow rather than being mixed with ordinary business errors.

### 6.2. Minimum Metadata in Dead Letters

Retain enough metadata to investigate:

| Metadata | Purpose |
|---|---|
| Original message ID | Deduplication and tracing |
| Original topic/queue and partition/key | Origin and ordering context |
| Message type/schema version | Selecting compatible consumers/schemas |
| Producer identity | Verifying message origin |
| Tenant/context reference | Partitioning and authorization checks |
| First/last received time | Calculating message age |
| Delivery/retry count | Tracking number of attempts |
| Error category/code | Classifying root cause |
| Consumer version | Identifying the processing build |
| Correlation/trace ID | Linking logs across services |
| Redrive history | Knowing who replayed it and when |

Never store access tokens, passwords, private keys, or provider secrets in DLQ headers. Do not dump full exception stack traces into message metadata if they may contain queries, credentials, or personal data.

### 6.3. Securing Stored Payloads

DLQ payloads may be needed for reprocessing, but must be protected:

- Encrypt in transit and at rest using system-managed keys.
- Broker ACLs grant only necessary producer/consumer access.
- Permission to read full payloads is narrower than permission to view metadata.
- Mask or tokenize sensitive fields if they can be reconstructed from secure sources.
- Enforce retention and deletion based on data type, contracts, and legal obligations.
- Audit all read, export, delete, and redrive actions.
- Enforce DLQ message size and storage quotas.

If immutable original payloads must be kept for investigation, enforce separate access controls and clear retention limits. Never copy DLQ contents into shared buckets or general logs with broader access than the broker.

### 6.4. Prevent the DLQ from Becoming an Unbounded Queue

Monitor message count, storage size, oldest message age, and ingress rate. Set retention, quotas, and alerts. When a DLQ fills up, define explicit behavior: block producers, pause source consumers, spill to secure quarantine storage, or trigger urgent alerts. Never silently drop critical messages.

## 7. Controlled DLQ Redrive

Redriving moves dead-lettered messages back into the processing pipeline. Because redrives can trigger real side effects, they require authorization, auditing, validation, and rate limiting.

### 7.1. Redrive Workflow

An appropriate workflow:

1. Operator inspects masked metadata and error category.
2. Confirm root cause is resolved (consumer bug fixed, provider recovered, or data corrected).
3. Check schema version, tenant, message expiry, and current policy.
4. Decide whether to redrive a single message, a filtered subset, or the entire DLQ.
5. Require dedicated permissions; bulk or sensitive operations may require two-person approval.
6. Run a redrive job with bounded rate, concurrency, and retry budget.
7. Preserve the original message ID for idempotency; attach redrive ID and actor to audit metadata.
8. Monitor outcomes and automatically halt if error rates climb again.

Never edit payloads directly inside the DLQ without preserving the original and recording an audit trail. If data correction is required, create a corrected message linked to the original message, reason, actor, and verified source of correction.

### 7.2. Checking Message Expiry and Business State

A command may no longer be valid when redriven hours or days later—for example, OTP confirmations, immediate notifications, or order state transitions. Validate `expiresAt`, business state, and authorization according to the operation's semantics.

For events recording a past fact, consumers may need to process according to event time and version. For commands requesting a current action, verify permissions and business conditions at execution time. Never assume all old messages remain valid.

### 7.3. Preserving Idempotency During Redrive

If a redrive generates a new message ID without preserving the original ID, consumers may treat it as a new operation and repeat side effects. Preserve the original business message ID or idempotency key and record the redrive attempt separately.

A message that succeeded but was dead-lettered due to a failed ack or commit can appear in the DLQ or be redelivered. Inbox/deduplication records must prevent executing the business action a second time. However, avoid unbounded deduplication retention if IDs can be reused; use appropriate scoping and retention.

### 7.4. Redrive Must Not Bypass Authorization

An operator authorized to manage queues is not automatically authorized to execute the business actions represented by messages. Consumers must still verify producer identity, tenant, and command authorization under policy. Redrive tooling must never turn payload edits into a way to mint new permissions.

When replaying events issued by a trusted producer, preserve proof of origin and verify signatures/integrity as designed. Never allow operators to modify `tenantId`, actor, or permissions inside a message just to "make it go through."

## 8. Delivery Semantics, Acknowledgements, and Idempotency

Brokers typically offer at-most-once, at-least-once, or scoped exactly-once semantics. Never interpret broker-level exactly-once to mean external side effects occur only once.

### 8.1. At-Least-Once and Duplicate Delivery

At-least-once prioritizes not losing messages, at the cost of possible duplicate delivery. Consumers must be idempotent: processing the same message multiple times must not produce additional business side effects.

A simple inbox pattern:

```sql
CREATE TABLE processed_messages (
    consumer_name   VARCHAR(100) NOT NULL,
    message_id      VARCHAR(200) NOT NULL,
    processed_at    TIMESTAMP NOT NULL,
    result_ref      VARCHAR(200),
    PRIMARY KEY (consumer_name, message_id)
);
```

In the same transaction as the business data update, the consumer inserts `(consumer_name, message_id)`. If a unique constraint violation indicates it already exists, the message was already processed and can be acknowledged per policy. Writing the inbox row and the business update must occur within the same database transaction to avoid marking a message processed without committing the business change or vice versa.

### 8.2. Acknowledge Only After Durable Outcomes

Never ack before critical side effects are durably stored. Acking first and then failing causes message loss. Completing processing and then failing to ack causes redelivery, which idempotency handles.

When calling providers outside the database, a local transaction cannot span both the broker and the external provider. Use outbox/inbox tables, provider idempotency keys, workflow state machines, and reconciliation. Never assume a database transaction can roll back an email or payment already executed by a provider.

### 8.3. Moving to DLQ Without Losing Messages

When moving a message to the DLQ, ack or commit the source offset only after the DLQ publish has been durably confirmed by the broker. When supported, use transactions or the broker's atomic dead-lettering mechanism. If the DLQ publish succeeds but the source ack fails, a duplicate DLQ entry may result; DLQ consumers/tools should deduplicate by original message ID.

Acking the source first and then failing to publish to the DLQ can lose the message completely. Never use that order unless the broker guarantees an atomic move operation.

### 8.4. Retry Topics and Message Ordering

Some brokers do not conveniently support per-message delays. Tiered retry queues/topics can be used instead. Consider ordering: moving a message to a retry topic allows subsequent messages to overtake it. If business logic requires strict ordering, use partition/key strategies, sequence numbers, or pause partitions according to policy.

Do not let one poison message block an entire partition indefinitely if it can be safely isolated. Conversely, do not skip a failing head message if ordering is a strict business invariant. This is a domain decision, not purely a broker setting.

## 9. Message Authentication and Authorization at the Consumer

The message broker is a transport channel, not proof that a payload is trustworthy. Consumers must verify message origin and permissions just like an API boundary.

### 9.1. Verifying Producer Identity

- Enable authentication for both producers and consumers connecting to the broker.
- Enforce ACLs per topic/queue/exchange so only authorized producers can publish each message type.
- Use workload identity or mTLS where supported by infrastructure.
- Across sensitive trust boundaries, consider message signatures and timestamps/nonces to detect tampering and replay.
- Do not trust `producerName` or `serviceName` simply because they appear in the JSON payload.

Broker ACLs prove which workload was allowed to publish to a destination; they do not guarantee every field inside the payload is valid. Consumers still need schema and business validation.

### 9.2. Do Not Trust Payload Tenant IDs or Actors

Payloads may include `tenantId`, `userId`, `requestedBy`, or `role`. These fields are untrusted input. Consumers must verify the producer is allowed to emit messages for that tenant and that the referenced resource belongs to that tenant. For commands representing user actions, store verified actor/delegation context and enforce policy permissions.

Never use `tenantId` from the payload to widen query scope. The tenant context must be verified via producer grants, message signatures, or server-side mappings, and repositories must still apply tenant predicates.

### 9.3. When Is Authorization Decided?

For events, a producer may emit a fact that already happened after authorization was verified when recording it. Consumers verify the producer and event integrity, then process according to the event contract. For delayed commands or sensitive side effects, consumers typically must re-verify permissions and resource state at execution time.

The design must state clearly whether permissions are locked at enqueue time or checked at execution time. If membership is revoked while a message sits in a queue, the expected behavior must be defined and tested. Never let a worker execute an old privileged command simply because the user was an admin at enqueue time.

### 9.4. Preventing Replay and Spoofed Messages

Use unique message IDs, timestamps/expiries, idempotency stores, and appropriate signatures or transport identities. For sensitive commands, bind signatures to message type, tenant, audience, payload hash, and issued-at timestamp. Consumers reject expired or already-processed messages per policy.

Do not rely on timestamps alone to stop replay; an attacker can replay a message within the validity window. Deduplication or a nonce store is required.

## 10. Java Example: Consumer Error Classification and DLQ Routing

The following example illustrates a broker-agnostic flow. Interfaces such as `Delivery`, `RetryScheduler`, `DeadLetterPublisher`, and `Inbox` are application abstractions; actual ack/commit APIs differ across RabbitMQ, Kafka, SQS, and other brokers.

```java
public final class MessageConsumer {
    private final MessageValidator validator;
    private final MessageAuthorization authorization;
    private final BusinessHandler handler;
    private final FailureClassifier classifier;
    private final RetryPolicy retryPolicy;
    private final RetryScheduler retryScheduler;
    private final DeadLetterPublisher deadLetters;
    private final Inbox inbox;

    public void onDelivery(Delivery delivery) {
        MessageEnvelope message;
        try {
            message = validator.validateAndDecode(delivery.body());
            authorization.requireAllowedProducerAndTenant(
                    delivery.authenticatedProducer(), message);
        } catch (PermanentMessageException | SecurityMessageException ex) {
            deadLetterThenAcknowledge(delivery, null, ex);
            return;
        }

        try {
            inbox.executeOnce(message.messageId(), () ->
                    handler.process(message));
        } catch (Exception ex) {
            FailureKind kind = classifier.classify(ex);
            int attempt = delivery.trustedDeliveryCount();

            if (kind == FailureKind.PERMANENT
                    || kind == FailureKind.SECURITY
                    || retryPolicy.exhausted(attempt, message)) {
                deadLetterThenAcknowledge(delivery, message, ex);
                return;
            }

            if (kind == FailureKind.AMBIGUOUS) {
                inbox.markOutcomeUnknown(message.messageId(), ex);
                retryScheduler.scheduleReconciliation(message, ex);
                delivery.acknowledgeAfterDurableSchedule();
                return;
            }

            Duration delay = retryPolicy.nextDelay(attempt, ex);
            retryScheduler.scheduleDurably(message, attempt + 1, delay);
            delivery.acknowledgeAfterDurableSchedule();
            return;
        }

        // Ack sits outside the business catch: ack failures must not be
        // misclassified as processing errors and create extra retries/DLQ entries.
        // The broker may redeliver; Inbox prevents duplicate business side effects.
        delivery.acknowledge();
    }

    private void deadLetterThenAcknowledge(
            Delivery delivery, MessageEnvelope message, Exception error) {
        DeadLetterRecord record = DeadLetterRecord.from(
                delivery, message, SafeErrors.code(error));
        deadLetters.publishAndConfirm(record);
        delivery.acknowledge();
    }
}
```

This is pseudocode showing order and boundaries, not a copy-pasteable production implementation. Key invariants to preserve:

- `authenticatedProducer()` must come from the verified broker connection/session, never from the payload.
- Parser, schema, and authorization adapters must map invalid-data errors to `PermanentMessageException` and trust-boundary errors to `SecurityMessageException`.
- `trustedDeliveryCount()` is metadata managed by the broker or retry subsystem; never trust an arbitrary `attempt` field in JSON.
- `Inbox.executeOnce` must keep the inbox record and business update in an appropriate transaction.
- `publishAndConfirm` returns success only after the DLQ message is durably stored.
- `scheduleDurably` must confirm the retry is saved before acknowledging the source message.
- If acking fails after publishing/scheduling, duplicates may occur; original message IDs and deduplication must handle them.
- An ack failure after a business commit causes redelivery, not a reason to re-run the business handler; inbox deduplication handles the subsequent delivery.
- For ambiguous outcomes, do not immediately re-invoke the side effect; reconciliation must determine the state first.

In real implementations, avoid holding a database transaction open while calling external providers or waiting on the broker. Use short transactions, outbox/inbox tables, or workflow state machines to link steps.

## 11. Key Differences Across Brokers

While concepts are shared, retry, ack, and DLQ mechanisms differ by broker. Never port configurations between brokers without reviewing semantics.

| Broker | Common Mechanisms | Points to Verify |
|---|---|---|
| RabbitMQ | `ack`, `nack/reject`, requeue, dead-letter exchange/queue, TTL/delay patterns | `requeue=true` can cause hot loops; verify DLX routing and publisher confirms |
| Apache Kafka | Retry topics, dead-letter topics, offset commits, consumer groups | Commit offsets only after processing or durable DLT publish; consider partition ordering |
| Amazon SQS | Visibility timeout, receive count, redrive policy, DLQ | Visibility timeout must match processing time; configure `maxReceiveCount`, retention, and redrive allow policy |
| Azure Service Bus | Delivery count, abandon/defer/dead-letter, lock duration | Lock renewal, max delivery count, DLQ access, and scheduled delivery |

### 11.1. RabbitMQ

If a consumer calls `nack` with `requeue=true` immediately on failure, the message can return to the queue right away and be redelivered to the same consumer in a tight loop. Use retry queues/delay patterns or managed retry mechanisms; on permanent failures or exhausted attempts, dead-letter to a separate queue. Verify dead-letter exchange configuration, routing keys, publisher confirms, and DLQ read permissions.

### 11.2. Kafka

Kafka stores messages per partition and consumers manage offsets. A repeatedly failing message can prevent offset commits and stall a partition. Consumers can publish failing messages to a dead-letter topic and then commit the source offset, provided the DLT publish is durably confirmed; Kafka transactions can help combine producing and offset commits within broker scope. Never commit offsets before processing succeeds or DLT persistence is confirmed.

When using retry topics, message ordering can change because failed messages are processed after newer arrivals. If business logic requires strict ordering, partition/key design and retry flows must preserve that invariant.

### 11.3. Amazon SQS

SQS uses a visibility timeout to temporarily hide messages while a consumer processes them. If processing takes longer than the visibility timeout, the message can reappear and be processed concurrently. Set an appropriate timeout, extend visibility when needed, and enforce idempotency. A redrive policy with `maxReceiveCount` routes messages to a DLQ after the configured number of receives; verify source and DLQ retention, redrive permissions, and rate limits during redrive.

### 11.4. Azure Service Bus

Service Bus provides delivery counts, lock durations, and dead-letter reasons. Consumers must renew locks during long processing, but not indefinitely. Use stable dead-letter reason/error codes, limit sensitive payload details in descriptions, and control permissions for peek, receive, dead-letter, and redrive.

## 12. Testing Poison Messages and Retry Behavior

Tests must prove that errors are classified accurately, retries respect budgets, and DLQs neither lose messages nor trigger duplicate side effects.

### 12.1. Error-Type Test Matrix

| Case | Scenario | Expected Result |
|---|---|---|
| Invalid JSON | Unparseable body | No hot retry; quarantine/DLQ |
| Unsupported schema | Unknown event version | Rejected with error code, metadata preserved |
| Invalid signature | Producer/message cannot be verified | Security quarantine and alert |
| Tenant mismatch | Payload tenant disagrees with producer grant/resource | Rejected, no out-of-scope queries |
| Permanent business error | Invalid state transition | No pointless retries |
| Transient `503` | Dependency recovers after a few attempts | Retried with backoff and succeeds within budget |
| `429 Retry-After` | Provider requests wait | Delay honors header and policy maximum |
| Retry exhaustion | Transient errors persist past threshold | Routed to DLQ once preserving original message ID |
| Ambiguous timeout | Provider accepted request, response lost | Reconciliation/idempotency prevents duplicates |
| Duplicate delivery | Same message ID delivered twice | Business side effect occurs only once |
| DLQ publish failure | Broker fails to confirm DLQ publish | Source message is not acked |
| Ack failure after processing | Business transaction committed | Redelivery produces no new side effect |
| Redrive expired | Message past `expiresAt` | Old command is not executed |
| Unauthorized redrive | Operator lacks permission | Rejected and audited |

### 12.2. Retry Storm Testing

Simulate a dependency returning `503` for many concurrent messages. Verify:

- Downstream requests do not exceed concurrency limits.
- Backoff includes jitter and retries do not cluster at the exact same timestamp.
- Circuit breakers open when error thresholds are reached.
- Retry budgets are enforced per dependency/tenant.
- Queue depth, oldest message age, and retry backlog do not grow unbounded.
- When the dependency recovers, consumer throughput ramps up in a controlled manner.

### 12.3. DLQ and Redrive Testing

- DLQ records contain original message ID, source, error code, and timestamp.
- Payloads are encrypted and readable only by authorized principals.
- Operators cannot tamper with tenant/actor or replay messages out of scope.
- Redrive jobs enforce rate limits, approvals, and auditing.
- Duplicate messages do not repeat side effects.
- Expired or schema-incompatible messages cannot be blindly redriven.
- DLQ storage quotas/retention work correctly and alert before reaching capacity.

### 12.4. Boundary Crash Testing

Simulate consumer crashes:

1. Before starting processing.
2. After writing the inbox row but before the business commit.
3. After the business commit but before ack.
4. After calling an external provider but before recording the result.
5. After publishing to the DLQ/retry queue but before acking the source message.

After each scenario, verify that the message is properly redelivered, side effects are not duplicated, and no messages are lost. These tests matter far more than merely asserting that an exception was thrown.

## 13. Monitoring, Alerting, and Incident Response

Do not monitor only the raw message count in a queue. Observe message age, delivery counts, retry rates, and dependency health.

Useful metrics:

- `messages_received_total`, `messages_processed_total`, `messages_failed_total`.
- Retry counts and retry delays by queue, consumer, and error category.
- DLQ depth, DLQ ingress rate, oldest message age, and storage bytes.
- Delivery count / attempt distribution.
- Consumer processing latency, timeouts, crashes/restarts, and concurrency.
- Queue backlog, oldest unprocessed age, partition lag, or visibility timeout expirations.
- Dependency error rate, latency, `429/5xx` counts, and circuit breaker state.
- Idempotency duplicate counts and ambiguous outcome counts.
- Redrive counts, actor, success/failure, and rate.

Never use `messageId`, email, phone number, or tenant ID as unbounded-cardinality metric labels. Use controlled logs/traces for ID-level investigations. Metrics should aggregate by queue, message type, consumer version, and error category.

### 13.1. Trend-Based Alerting

Alert when:

- DLQ depth or oldest message age exceeds thresholds.
- Poison message rates spike after a deployment.
- Retry rates grow faster than message ingress.
- Circuit breakers remain open for extended periods.
- Consumer lag rises while throughput drops.
- A single tenant or producer emits an anomalous message volume.
- DLQ storage approaches quota or retention jobs fail.
- Redrive jobs exceed rate limits or exhibit repeated failures.

Thresholds should be grounded in baselines and SLAs. A DLQ rising from 0 to 20 messages may be critical for payment commands while normal for droppable telemetry; classify alerts by message type and impact.

### 13.2. Handling a Retry Storm Incident

1. Identify the affected dependency and queues/consumers.
2. Reduce consumer concurrency or pause retries to the failing dependency.
3. Open the circuit breaker and hold messages in delayed retries per policy.
4. Protect critical business flows using dedicated quotas/bulkheads.
5. Identify messages whose side effects may have occurred despite ambiguous responses.
6. Resume load gradually only once the dependency recovers.
7. Reconcile idempotency records, retries, and provider usage to detect duplicate operations.

### 13.3. Handling Mass Poison Messages

If many messages of the same schema/type fail after a deployment, consider rolling back or hotfixing the consumer. Keep messages in a bounded DLQ/retry buffer and preserve ordering where required. After fixing, test against masked copies of the data, verify schema compatibility, and redrive in small batches.

If spoofed messages or tenant mismatches are detected, do not redrive. Isolate the involved producer/credentials, inspect broker ACLs, audits, and consumers that received the messages. Security quarantine DLQs must be protected against uncontrolled payload edits.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Immediate `nack(requeue=true)` | Hot loop, consumer spins on the same message | Delayed retries, backoff, and max attempts |
| Retrying every exception | Retries permanent errors, amplifies load | Explicit failure classifier |
| No jitter | Multiple consumers retry simultaneously | Exponential backoff + jitter |
| No total duration limit | Stale messages execute after losing relevance | Deadlines, TTL, and expiry |
| Ack before business commit | Message lost on processing failure | Ack after durable outcome |
| No idempotency | Duplicate deliveries repeat side effects | Inbox, provider idempotency, and reconciliation |
| Publishing to DLQ without confirm | Source ack can drop the message | Confirm DLQ before ack or use atomic broker transaction |
| Committing Kafka offset before DLT publish | Failed messages are lost | Durable DLT publish before commit/transaction |
| Unprotected DLQ ACLs | Sensitive payloads widely readable | Least privilege, encryption, and auditing |
| Bulk redriving the entire DLQ at once | Triggers a new retry storm | Batching, rate limits, canaries, and stop conditions |
| Trusting payload tenant/actor | Cross-tenant actions | Producer identity, grant mapping, and consumer authorization |
| Skipping message expiry checks | Stale commands cause side effects | Validate expiry and business state at execution |
| Logging full payloads/exceptions | Leaks secrets and PII | Safe error codes, redaction, and payload access control |

## 15. Pre-Release Review Checklist

- [ ] Messages have unique IDs, types, schema versions, and required metadata.
- [ ] Producers and consumers authenticate to the broker; ACLs restrict publish/consume per queue/topic.
- [ ] Consumers verify producer identity, tenant mapping, and command authorization.
- [ ] Payloads enforce size, depth, field, array, and schema limits prior to deep processing.
- [ ] Errors are classified as permanent, transient, ambiguous, or unknown.
- [ ] Retries enforce max attempts, max elapsed time, TTL, and maximum delay.
- [ ] Backoff includes jitter; `Retry-After` is honored within policy limits.
- [ ] Retry budgets, concurrency limits, circuit breakers, and backpressure are in place.
- [ ] Poison messages are isolated; no infinite hot requeueing.
- [ ] DLQs have ACLs, encryption, retention, quotas, auditing, and safe metadata.
- [ ] DLQ payloads omit unnecessary secrets; content read permissions are restricted.
- [ ] DLQ publishes are durably confirmed before acking/committing source messages.
- [ ] Consumers are idempotent; inbox and business updates share appropriate transactions.
- [ ] External side effects use idempotency keys and reconciliation.
- [ ] Redrives enforce permissions, risk-based approvals, rate limits, expiry checks, and auditing.
- [ ] Redrives preserve the original message ID and record separate redrive history.
- [ ] Command messages re-check permissions and state at execution time per defined semantics.
- [ ] Tests cover duplicates, crash boundaries, DLQ publish failures, retry storms, and poison payloads.
- [ ] Dashboards and alerts track backlog, oldest age, retries, DLQ, and dependency health.
- [ ] Runbooks exist for retry storms, poison messages, and bulk redrives.

## Conclusion

Poison messages must be detected and isolated; retries require error classification, backoff, jitter, budgets, and duration caps; and DLQs must be secured like sensitive data stores. Consumers must be idempotent and acknowledge only after durable outcomes. Redrives must verify root cause, expiry, tenant, permissions, and rate limits so they do not recreate an outage. Combining these controls with realistic crash/retry testing and monitoring enables asynchronous systems to recover from failures without amplifying load or turning the message broker into a security bypass.
