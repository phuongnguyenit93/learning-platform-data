# Configuring Retries and Isolating Unprocessable Messages

In an asynchronous system, a message may not be processed successfully on the first attempt. A consumer may temporarily lose its database connection, a dependency may respond slowly, a broker may redeliver a message after a worker restarts, or a payload may no longer be compatible with the current schema. Retries help recover from transient failures; message isolation prevents an unprocessable message from blocking an entire queue or being retried endlessly.

Retries and isolation must be designed as an integral part of the processing flow, with clear rules for error types, attempt counts, wait intervals, idempotency, message states, replay permissions, and operational evidence. The objective is to recover automatically when errors can resolve, retain messages that require investigation, and protect remaining messages from a failing consumer or bad payload.

## 1. Distinguishing retry, redelivery, and replay

These terms are often used interchangeably, yet they describe distinct actions:

- **Retry:** the application or broker re-executes a processing operation after a prior attempt fails. Retries can happen inline within the consumer, via a retry topic, or by requesting the broker to redeliver.
- **Redelivery:** the broker delivers the same message again because it did not receive an acknowledgement, the visibility lease expired, the consumer disconnected, or the broker determined the prior delivery did not complete.
- **Replay:** an operator or controlled process proactively re-emits stored messages—typically from a DLQ, quarantine, or archive—for reprocessing after the root cause has been resolved.
- **Redrive:** moving messages from a DLQ/quarantine back into the main processing flow or a designated retry flow. Redrive is usually a form of controlled replay.

A message can be redelivered even when the consumer does not actively trigger a retry. A retry can create a new message on a retry topic. A replay can run days after the initial attempt. Therefore, record message identity, attempt counts, timestamps, and replay sources to distinguish each case.

## 2. Classifying errors before retrying

Not every error should be retried. Retrying is only useful when the failure is likely transient or a subsequent attempt can succeed with the same logical operation.

### Transient errors eligible for retry

Examples:

- Brief connection interruptions to a database or dependent service.
- HTTP 429 or rate-limit signals requesting a wait before trying again.
- HTTP 502/503/504 or transient gateway errors, if the dependency's contract allows retries.
- Timeouts with unknown outcomes, provided the operation is idempotent or state can be verified.
- Temporarily unavailable brokers, DNS, or networks.
- Deadlocks or serialization conflicts where the transaction can safely re-run.
- Temporarily unready resources, such as object storage or a service starting up.

Even for transient errors, retries must be bounded. If a dependency is overloaded, immediate retries can make conditions worse.

### Permanent errors or errors unsuitable for automatic retry

Examples:

- Malformed payloads, missing required fields, or deserialization failures.
- Schema versions unsupported by the consumer.
- Business values violating invariants or invalid rules.
- Messages referencing non-existent entities that will not appear under the contract.
- Unauthorized callers or messages failing authentication checks.
- Event types unsupported by the consumer.
- Data exceeding published limits or violating policies.

These errors typically require isolation, payload/contract fixes, or business intervention. Retrying the exact same unchanged payload usually repeats the identical error and wastes resources.

### Unknown-outcome errors

Certain failures, such as a timeout when calling a payment provider, leave it unclear whether the operation succeeded. Never assume every timeout is a definite failure. Before retrying, query status by transaction reference/idempotency key or use a reconciliation process. If the operation carries side effects, blind retries can produce duplicate transactions.

### Reference classification table

| Error category | Example | Common action |
|---|---|---|
| Transient dependency | Connection reset, service unavailable | Bounded retry with backoff |
| Rate limited | HTTP 429, broker throttling | Honor `Retry-After`, reduce pace |
| Timeout, unknown outcome | Payment request timeout | Query status or perform idempotent retry |
| Concurrency conflict | Deadlock, optimistic lock conflict | Bounded transaction retry |
| Invalid payload | Invalid JSON/schema | Isolate, do not retry repeatedly |
| Unsupported schema/version | Consumer does not yet support event version | Isolate or route to compatible consumer |
| Business rule violation | Invalid quantity or state transition | Isolate or route to business handling |
| Authorization/security failure | Invalid signature, disallowed source | Reject, quarantine per policy, and alert |
| Unknown exception | Unclassified error | Limit attempts, then isolate and investigate |

Classification must rely on exception types, response codes, broker statuses, and business context. Do not rely solely on error message strings, as wording can change across library versions.

## 3. Designing a bounded retry policy

A retry policy must define attempt limits, wait intervals, total duration, retry conditions, attempt tracking, and actions upon exhaustion.

A policy typically includes:

- List of retryable error categories.
- Maximum attempts or maximum delivery count.
- Initial delay and maximum delay.
- Backoff strategy.
- Jitter to spread out retry attempts.
- Total retry window or message expiry/deadline.
- Retry budget per dependency/consumer.
- Action once attempts are exhausted: DLQ, quarantine, or terminal failure.
- Idempotency and deduplication rules.
- Owner and runbook for isolated messages.

### Limiting attempts and duration

Attempts must not be infinite. Set maximum attempts appropriate to expected recovery time and operation impact. For messages with business deadlines, retrying after expiration may yield no value or trigger late side effects.

Distinguish delivery count from actual application processing attempts. A broker may increment delivery count when a consumer receives a message and crashes before processing code runs. Record both delivery attempts and application processing attempts if the platform supports it.

### Exponential backoff

Exponential backoff increases wait intervals after each failure. A basic form is:

\[
delay_n = \min(maxDelay,\ initialDelay \times multiplier^{n-1})
\]

For example, an initial delay of 1 second, multiplier of 2, and max delay of 30 seconds yields 1, 2, 4, 8, 16, 30, 30... seconds before applying jitter. This configuration is illustrative; tune values to match dependencies and SLAs.

### Jitter

If thousands of messages fail together, fixed backoff can cause them to retry simultaneously and trigger a secondary load spike. Jitter adds randomness to delays to spread out retries. Full jitter, equal jitter, or decorrelated jitter can be chosen based on libraries and policies.

When a dependency returns `Retry-After` or an equivalent signal, respect that delay within policy bounds. Never use a shorter delay simply because internal backoff wants to retry sooner.

### Retry budget

A retry budget limits the additional load generated by retries. It can be defined as a ratio of retries to original requests, maximum attempts within a time window, or a quota per consumer/dependency. When the budget is exhausted, the system reduces or halts retries and shifts to isolation or waiting for recovery.

Retry budgets prevent a degraded service from receiving even more requests generated by recovery mechanisms themselves. Track retry rate alongside success rate; surging retries with flat success signals the need to shed or reduce load.

## 4. Avoiding retry storms and multi-layer retries

A message may traverse multiple layers: client, API, service, SDK, service mesh, broker, and consumer. If every layer retries independently, actual attempts can multiply.

For instance, if a client retries 3 times, a service retries a dependency 3 times, and a consumer retries a message 5 times, downstream executions can far exceed 5 attempts. Total attempts must be evaluated end-to-end across the flow, not only per isolated config.

Principles:

- Designate a primary retry owner for each operation boundary.
- Avoid stacking uncoordinated retry policies.
- Use deadlines or message expiry to cap total duration.
- Use circuit breakers or dependency health signals to pause calls during broad outages.
- Reduce consumer concurrency when downstream is overloaded.
- Respect broker throttling and `Retry-After`.
- Never retry authentication failures or malformed payloads.
- Provide mechanisms to pause/resume consumers or halt redrives when needed.

Retries must help systems recover from transient faults rather than turning minor glitches into widespread outages.

## 5. Idempotency and handling side effects safely

At-least-once delivery means a message can be delivered multiple times. A consumer may commit to a database and crash before acking; the broker then redelivers the message. If the consumer repeats the side effect, data can be written twice.

### Idempotent consumers

A consumer needs to determine whether an operation has already been applied. A common pattern:

1. Extract a stable message ID or business operation ID.
2. Begin a database transaction.
3. Record the message/operation in an inbox or deduplication table with a unique constraint.
4. If it already exists, skip applying the side effect again.
5. If it does not exist, execute business updates and store the result.
6. Commit the transaction.
7. Ack the message after the commit succeeds.

The processed marker and business changes must share the same transaction if stored in the same database. Recording the marker first and failing later risks skipping the message even though no side effect occurred. Recording the marker afterwards in a separate transaction creates a crash window that can duplicate processing.

### Idempotency keys vs. message IDs

A message ID identifies a message; an idempotency key identifies a logical operation. When a producer emits a new message for the same operation, the message ID may change, yet the idempotency key must stay identical per the contract. For payments, provisioning, or notifications, define the deduplication key cleanly in the system performing the side effect.

### Retention of deduplication records

If deduplication records expire before an old message is replayed, side effects can run again. Retention must exceed the permitted redelivery, retry, DLQ, and replay windows. For long-lived transactions, persist durable business operation state rather than relying solely on short-lived deduplication caches.

### Side effects outside the database

Database transactions do not wrap payment provider APIs, email services, or partner systems. Use provider idempotency keys where supported, persist operation state, apply transactional outbox/inbox patterns, or use sagas/compensation. When a timeout leaves outcomes unknown, query status before resending.

## 6. Retry topics and delayed delivery

Retries can execute inline within a consumer or route messages to a delayed retry queue/topic. Retry topics free the primary consumer from holding messages while waiting, at the cost of added routing and ordering complexity.

### Inline retries in the consumer

Consumers can wait and retry within the same process. This is simple for very short delays, but holds workers, partitions, or leases and lowers throughput. Long inline blocks delay other messages.

Use inline retries only for short, bounded delays. For longer waits, use broker delays, retry topics, or durable schedulers.

### Retry queues/topics

One pattern:

1. Consumer receives a message from the primary topic.
2. A transient error is classified.
3. The message is forwarded to a retry topic with an appropriate delay, preserving original metadata.
4. After the delay, the message re-enters the consumer flow.
5. If attempts or windows expire, route to a DLQ or quarantine.

When moving messages between topics, confirm the retry publish succeeds before acking the source message. If publishing succeeds and acking fails, the message may appear twice—requiring idempotency. If acking happens before publishing succeeds, the message can be lost. Use broker transactions or outbox patterns where supported to handle atomicity.

### Delayed delivery and ordering

Retry queues can allow later messages to overtake earlier ones. If per-key or per-aggregate ordering matters, decide whether to block subsequent messages with the same key until the failing message resolves or allow progress to continue. Never assume retry topics preserve primary queue ordering.

## 7. Distinguishing poison messages from dependency outages

**Poison message:** a message that consistently fails consumers due to the message itself, its schema, or its processing preconditions. Examples include malformed payloads, unsupported event versions, values triggering deterministic exceptions, or invalid business data.

**Dependency outage:** failures caused by an unavailable downstream system. Many valid messages fail simultaneously during an outage. Routing all of them prematurely to a DLQ creates a massive backlog requiring redrive later.

How to tell them apart:

- If diverse messages fail at the same dependency, check dependency health and retry policies.
- If a single message fails repeatedly with the same error while others succeed, suspect a poison message or specific data issue.
- If errors occur before deserialization/validation, inspect schemas, encoding, and producer versions.
- If failures affect only one business key, check invariants, entity state, and event ordering.
- If errors start immediately after a deployment, check compatibility between producer and consumer versions.

Never conclude a message is a poison message solely from its delivery count; brokers can redeliver due to worker crashes or overly short visibility timeouts.

## 8. Isolating messages: DLQs, quarantine, and parking lots

Isolation removes unprocessable messages from the main flow to protect throughput and enable investigation. Several patterns exist; terminology varies across platforms.

- **Dead-letter queue (DLQ):** where the broker or application routes messages after exceeding delivery/retry policies or encountering unprocessable errors.
- **Quarantine queue/store:** storage for suspect, policy-violating, or review-required messages before any replay is allowed.
- **Parking lot queue:** storage holding messages awaiting manual resolution or long-term preconditions.
- **Error topic:** a topic recording failure envelopes containing the original message plus failure details.

You do not necessarily need every tier. Choose the model suited to your broker, audit needs, retention, and operational processes. What matters is that isolated messages remain traceable, protected, owned, and never arbitrarily deleted.

### When to move messages into isolation?

Examples:

- Maximum attempts or retry window exhausted.
- Payload cannot be deserialized.
- Unsupported schema version.
- Unrecoverable business validation failure.
- Invalid message signature or untrusted source per policy.
- Expired message with no remaining processing value.
- Consumer determines the error requires human or external workflow resolution.

For security errors, follow security incident procedures. Never automatically replay messages with invalid signatures or untrusted sources simply because they sit in a DLQ.

### Preventing the DLQ from becoming forgotten

DLQs need dashboards, alerts, owners, retention, triage procedures, and replay/discard decisions. Long-lived DLQ messages can represent stuck transactions or unfulfilled business obligations.

## 9. Metadata to preserve during isolation

When routing messages to a DLQ or quarantine, retain enough information for investigation without exposing secrets.

Typical metadata includes:

- Original message ID and business correlation ID.
- Causation ID or parent operation ID if present.
- Original topic/queue, partition, offset/sequence, and routing key where supported.
- Producer/service/version and schema version.
- Consumer/group/handler that processed it.
- First-seen time, last-attempt time, and quarantine time.
- Delivery count, application attempt count, and retry history.
- Normalized error category, error code, and sanitized error summary.
- Original trace context or trace reference.
- Expiry/deadline and business priority.
- Replay run ID, replay source, and approver when redriven.

Preserve the original payload unchanged if policy allows, storing a hash/checksum to detect tampering. If payloads hold sensitive data, encrypt them, restrict access, redact displayed copies, or store references to a secure vault. Never dump full payloads into logs merely for debugging convenience.

### Error envelopes

Original messages can be wrapped in an error envelope with processing metadata. Version the envelope, cap its size, and avoid nesting multiple payload copies across retries. Some brokers enforce message size limits; oversized error metadata can cause the DLQ send itself to fail.

## 10. Protecting ordering and progress per key

For aggregate- or account-ordered event streams, ordering can be part of correctness. If a second message processes while the first is still retrying, state can corrupt.

Options:

- **Block by partition/key:** pause subsequent messages on the same partition/key until the failing message resolves. Preserves order at the cost of throughput.
- **Isolated per-key retry:** route failing messages to a dedicated retry flow while preserving sequences/versions so consumers detect gaps.
- **Conditional continuation:** only when business rules allow out-of-order handling or events apply independently.
- **Rebuild state:** persist events/versions and reconstruct aggregate state once ordered events are complete.

Verify the broker's ordering guarantees: order may hold only within a partition or message group, not across a topic. Retry topics can alter delivery order. Consumers must check sequences/versions whenever missing or reordered events could corrupt data.

## 11. Timeouts, visibility leases, and acknowledgements

Retry policies must coordinate with processing timeouts and broker acknowledgement mechanics.

- On visibility-timeout/lease brokers, leases must cover legitimate processing durations or be extended via heartbeats.
- If a lease expires while a consumer is still working, the broker can hand the message to another worker, creating concurrent execution.
- Acking before committing side effects risks losing messages on crash.
- Committing before a failed ack allows broker redelivery; idempotency must handle this safely.
- Long-held messages require proper heartbeats, timeouts, and cancellation.
- For Kafka-like consumers, offset commits must align with processing outcomes; committing offsets before durable completion forfeits replayability.

No single ack/commit sequence fits every broker. Read platform semantics carefully and prove behavior with failure tests. The core rule is never to mark a message complete until required outcomes are committed or durably handed off.

## 12. Managing retries and DLQs during dependency outages

When a dependency goes down, many valid messages fail simultaneously. Avoid dumping everything into a DLQ or triggering retry storms.

Reference workflow:

1. Detect dependency degradation via error rates, latency, and health signals.
2. Reduce concurrency or pause consumers if needed to protect the dependency.
3. Use circuit breakers or longer retry delays to avoid hammering the target.
4. Retain messages in the broker/retry store within retention limits.
5. Monitor queue age, backlog, expiry, and capacity.
6. As the dependency recovers, ramp up concurrency/drain rates gradually.
7. Watch retry success, duplicates, lag, and business reconciliation.
8. Redrive DLQs only after root causes are identified and resolved.

For messages approaching deadlines, decide per business rules: skip, mark expired, route to compensation, or escalate. Never execute expired operations blindly just to shrink queue depth quickly.

## 13. Safe replay and redrive

Replays can mutate production data. Treat them as controlled release/operational procedures rather than ad-hoc button clicks.

Before replaying, verify:

- The root cause has been fixed.
- The current consumer version supports the schema/payload.
- Messages remain valid for business and have not expired.
- Idempotency/deduplication remains active.
- External side effects can be queried or protected by keys.
- Per-key/aggregate ordering is preserved or gaps are handled.
- Replay volume and rate fit within capacity.
- An approver and clear replay scope are documented.

### Selecting replay scope

Filter replays by message ID, time range, partition, business key, or error category. Start with a small scope to verify behavior. Never replay an entire DLQ indiscriminately if it contains mixed error types, schema versions, or business states.

### Recording replay runs

Assign a unique replay run ID and record requester, approver, message source, consumer version, expected count, rate, timestamps, and outcomes. Retain original message IDs and correlation IDs for traceability. Create new trace contexts linked back to the original traces if helpful.

### Handling replay outcomes

Messages replayed successfully should be marked resolved/processed per policy. Messages that still fail should return to quarantine or DLQ with updated attempt/error history—never loop infinitely between DLQ and primary queues. Messages no longer valid require terminal disposition: approved discard, compensation, or marking expired.

## 14. Observing retries, queues, and DLQs

Metrics must show operators whether messages are delayed, failing, retrying, or isolated.

Monitor at minimum:

- Queue depth/backlog and oldest message age.
- Consumer lag, processing rate, and in-flight counts.
- Success/failure rates by consumer, handler, error category, and schema version.
- Retry counts/rates, attempt distributions, and retry delays.
- Retry topic depth and age.
- DLQ/quarantine depth, ingress rate, and oldest message age.
- Rates of successful replays, failed replays, and terminal discards.
- Redelivery counts, visibility timeout expiries, ack/nack counts, and commit failures.
- Idempotency hit / duplicate suppression rates.
- Dependency error rates, latency, circuit breaker states, and rate-limit responses.
- Message expirations, retention headroom, and disk/storage capacity.

### Impact-based alerts

Alerts can trigger when:

- Critical flows enter the DLQ or DLQ counts surge sharply.
- Oldest message age breaches business SLAs.
- Retry rates climb while success rates drop.
- Queue backlogs grow and drain rates fall behind.
- A specific schema version starts failing en masse.
- Consumer lag or visibility timeout expiries spike abnormally.
- DLQ messages near retention limits or critical messages near deadlines.
- Replays fail repeatedly or trigger duplicate side effects.

Not every DLQ message requires immediate paging. Assign severities by event type, business criticality, age, and volume. However, an unowned or unmonitored DLQ is always an operational risk.

### Logs and traces

Logs should include message ID, correlation ID, consumer, attempt, error category, original topic, and replay run ID when applicable. Traces should show receive/process/ack spans and dependency calls. Never use high-cardinality message IDs as metric labels; keep IDs in logs/traces and use bounded label sets for metrics.

## 15. Runbook for quarantined messages

Runbooks must take on-call engineers from alert to resolution without guesswork.

Reference steps:

1. Identify affected queues/topics, consumers, start time, and business criticality.
2. Check DLQ depth, oldest age, error categories, and schema versions.
3. Sample representative messages; inspect metadata and sanitized payloads.
4. Use correlation/message IDs to locate producers, traces, logs, and related business steps.
5. Classify errors: transient, permanent, schema incompatibility, business validation, security, or unknown.
6. Check dependency health, recent consumer deployments, and changes near failure onset.
7. Verify whether messages are still valid or expired.
8. If transient, confirm dependency recovery and redrive at a bounded rate.
9. If payload/schema errors, patch producer/consumer or run a reviewed payload transformation.
10. If side effects may have occurred, query status and reconcile prior to replay.
11. Execute replay on a small scope with approvals and a replay run ID.
12. Verify business outcomes, duplicate suppression, and queue/DLQ draining.
13. Record final disposition, owner, and follow-up actions to prevent recurrence.

Runbooks must specify who is authorized to replay, who may discard/delete, how sensitive payloads are accessed, and when to declare a formal incident.

## 16. Example: consumer unable to process payment events

Payment Service emits `PaymentSucceeded` events to `payment-events`. Order Service consumes them to update orders. After a deploy, the new consumer changes schema expectations and fails to read `paymentReference` from an older event version.

If the consumer retries forever, the same message keeps failing and blocks the partition. If it skips the message, orders remain stuck pending despite successful payment.

Resolution workflow:

1. Consumer classifies the deserialization/schema error as permanent for the current build.
2. Messages route to quarantine/DLQ with original message ID, correlation ID, schema version, producer version, and sanitized error.
3. Alerts fire on error counts by schema version and oldest age.
4. The team confirms an older producer is still emitting valid contract payloads, while the new consumer dropped backward compatibility.
5. They deploy a consumer supporting both old and new schemas, tested on representative payloads.
6. They check the idempotency store and order state to see which events were already applied.
7. They replay a small batch by message ID, verifying order statuses and payment references.
8. Once criteria pass, they redrive the remainder with bounded concurrency and monitor duplicate suppression.
9. They reconcile the payment provider against order states and file a replay report.

The team does not issue new payment requests or change business correlation IDs during replay. Replay simply applies the emitted event with idempotency and state checks.

## 17. Pre-go-live testing for retries and isolation

Test transient errors, permanent errors, and unknown outcomes.

| Scenario | What to verify |
|---|---|
| Brief dependency timeout | Retries with backoff/jitter succeed once dependency recovers |
| Prolonged dependency outage | Retry budget, circuit breaker, queue retention, and pause behavior |
| HTTP 429/rate limit | Consumer honors `Retry-After` or throttling policies |
| Malformed payload | Message is isolated without infinite retries |
| Unsupported schema version | DLQ/quarantine retains schema metadata and payload safely |
| Business validation failure | Clear disposition and business owner, no pointless loops |
| Worker crash before commit | Message redelivers without duplicating side effects |
| Crash after commit before ack | Redelivery handled safely by idempotency |
| Visibility lease expiry | No unintended parallel execution or duplicate side effects |
| Retry topic publish/ack failure | No message loss; duplicates handled safely |
| DLQ storage unavailable | Protective fallback, alerting, and no message-losing acks |
| Replaying the same message repeatedly | Idempotency/deduplication preserves accurate outcome |
| Out-of-order messages | Sequence/version or ordering policies detect and handle properly |
| Expired messages | No invalid side effects executed |
| Replay after schema migration | Consumer compatibility and pre-redrive validation |

### Pass/fail criteria

Predefine criteria such as:

- Retries apply only to classified errors.
- Attempt counts and total retry windows stay within policy.
- Backoff/jitter spreads load when many messages fail simultaneously.
- Retries never breach retry budgets or overload dependencies.
- Poison messages are isolated under defined conditions.
- DLQ/quarantine retains sufficient metadata for investigation.
- Crashes before/after commits neither lose nor duplicate side effects.
- Replays enforce permissions, audits, rate limits, and traceability.
- Queue age, DLQ depth, and alerts accurately reflect system health.

## 18. Evidence required in Operational Readiness Review

ORR must prove failed messages are handled cleanly without silent loss, infinite retries, or unowned stalls.

| Evidence area | Contents | Review question |
|---|---|---|
| Error classification | Retryable/permanent/unknown error matrix and exception mapping | Does the consumer separate transient faults from poison messages? |
| Retry policy | Max attempts, backoff, jitter, retry windows, and budgets | Are retries bounded and free from load amplification? |
| Delivery semantics | Ack/commit, redelivery, visibility/lease, and ordering | Is broker behavior understood during crashes and timeouts? |
| Idempotency | Inbox/deduplication, idempotency keys, and retention | Do redeliveries/replays repeat side effects? |
| Retry routing | Retry topics/queues, delays, routing, and publish/ack atomicity | Can messages be lost or duplicated across queues? |
| DLQ/quarantine | Triggers, metadata, retention, encryption, access, and owners | Are failed messages safely preserved and owned? |
| Replay/redrive | Approvals, scope, rate limits, replay IDs, and dispositions | Can messages be replayed safely and traceably? |
| Observability | Backlog, oldest age, attempts, error categories, DLQ, and replay metrics | Can operators spot stuck messages or mass failures? |
| Resilience tests | Dependency outages, poison messages, crashes, duplicates, and replays | Have critical failure modes been exercised? |
| Runbook | Classification, investigation, replay, discard, escalation, and owners | Can on-call act without guessing? |

Evidence should include retry configs, broker policies, consumer code/config versions, idempotency designs, DLQ schemas, access policies, dashboards, alerts, test reports, and replay logs. Specify broker/version, consumer group, topic/queue, environment, test load, and untested limits.

### Pre-go-live review questions

- Are error types classified with matching retry/isolation actions?
- Do retries enforce max attempts, backoff, jitter, deadlines, and retry budgets?
- Are multi-layer retries coordinated to prevent load multiplication?
- Is the consumer idempotent and crash-safe before/after commits?
- Do ack/offset/visibility leases match processing durations?
- Do retry topics preserve metadata and handle publish/ack failures atomically?
- Are poison messages routed to DLQ/quarantine before blocking the main flow?
- Do DLQs have owners, retention, encryption, access controls, and alerts?
- Do replays require approvals, scope/rate limits, audits, and idempotency?
- Is per-key/partition ordering preserved or are gaps detected?
- Are backlog, oldest age, retry rate, DLQ depth, and expirations monitored?
- Does the runbook explain verifying side effects before replaying?

## 19. Common mistakes

- Retrying all exceptions: payload or business rule errors do not heal themselves.
- Retrying immediately: creates hot loops and overloads dependencies.
- Unbounded attempts: messages consume resources indefinitely.
- Omitting jitter: consumers retry in unison after outages.
- Retrying at every layer: effective attempts multiply exponentially.
- Sending all errors straight to DLQ: broad transient glitches create massive unnecessary isolation backlogs.
- Retrying poison messages forever: blocks partitions and drives up queue age.
- Acking before committing: crashes lose messages.
- Committing then acking without idempotency: redeliveries repeat side effects.
- Purging dedupe records too soon: old replays re-execute actions.
- Redriving an entire DLQ at once: creates load spikes, misordering, and duplicates.
- Dropping original IDs and error history: breaks root-cause reconstruction.
- Allowing any operator to replay/discard: risks unapproved data mutations.
- Treating DLQs as permanent storage: messages expire silently or stay unresolved.
- Ignoring oldest message age: shallow queues can still hide long-stalled critical transactions.
- Skipping reconciliation after replay: consumer success does not guarantee correct business state.

## 20. Pre-go-live retry and isolation checklist

1. Are transient, permanent, and unknown-outcome errors classified?
2. Does the retry policy enforce max attempts, backoff, jitter, deadlines, and retry budgets?
3. Are retry layers coordinated to avoid retry storms?
4. Does the consumer enforce idempotency/deduplication appropriate for its side effects?
5. Does idempotency record retention exceed retry/redelivery/replay windows?
6. Are ack/commit, visibility leases, heartbeats, and timeouts tested under worker crashes?
7. Do retry topics/queues have necessary delays, routing, and metadata?
8. Do retry publish and source ack handle failure windows safely?
9. Do poison messages, schema errors, and business validation failures have clear isolation paths?
10. Do DLQs/quarantines enforce metadata, encryption, retention, ownership, and access controls?
11. Do replays/redrives enforce approvals, replay run IDs, rate limits, idempotency, and audits?
12. Are ordering, sequences/versions, and message expiry handled per business rules?
13. Do dashboards/alerts track queue depth, oldest age, retry rate, DLQ depth, and replay outcomes?
14. Do runbooks cover investigation, side-effect verification, replay, and terminal disposition?
15. Have dependency outages, poison messages, crashes before/after commit, duplicates, and replays been tested?
16. Do remaining limits, exceptions, and residual risks have owners and formal sign-off?

Configuring retries and isolating unprocessable messages lets systems self-heal from transient faults while quarantining unrecoverable failures to protect other traffic. When retries are bounded, consumers are idempotent, DLQs are owned, and replays are verified with evidence, ORR can confirm asynchronous flows are safe for production operations.
