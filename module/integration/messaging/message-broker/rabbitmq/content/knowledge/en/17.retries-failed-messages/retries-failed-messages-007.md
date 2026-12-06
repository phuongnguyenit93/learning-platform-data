# Poison Messages and Quarantine Queues for Investigation

> **Chapter:** Retries and Failed Messages  
> **Lesson:** Poison Messages and Quarantine Queues for Investigation  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` — building asynchronous messaging systems with RabbitMQ: exchanges, queues, bindings, and routing; publishing and consuming with Java/Spring AMQP; publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

## 1. Problem Statement, Objectives, and Boundaries

A service processing `order.created` receives a message with `schemaVersion=99`, while the system only supports version 1. This error **will not resolve itself** after 10 retries. If the consumer repeatedly calls `basicNack(requeue=true)`, the same message can return immediately, filling consumer slots, increasing CPU/network usage, generating log noise, and slowing down valid messages behind it.

In a reliable system, a **poison message** needs to be classified, **quarantined** into a monitored queue, and handled through an investigation workflow. It should neither be silently ACKed and discarded nor retried infinitely.

After this lesson, learners can:

1. Define a **poison message**, and distinguish permanent data errors, unrecoverable business errors, transient infrastructure errors, and **unknown outcomes**.
2. Explain why hot requeuing can create a **redelivery loop** and degrade the throughput of healthy messages.
3. Choose `basicAck`, `basicReject(tag,false)`, `basicNack(tag,false,false)`, and `basicNack(tag,false,true)` according to data responsibility.
4. Design a **work queue → DLX → quarantine DLQ** flow with backoff retries and a bounded retry budget.
5. Understand the default quorum queue `delivery-limit` since RabbitMQ 4.0, and the **counting change for `basic.nack`/`basic.reject` in 4.3**.
6. Distinguish `x-death`, `x-delivery-count`, `x-acquired-count`, the AMQP `redelivered` flag, and application retry counters.
7. Build an **investigatable quarantine queue**: storing event ID, message ID, reason, schema version, timestamps, correlation ID, and sanitized error context.
8. Practice with **Java 17 + RabbitMQ Java Client + H2** using valid messages, malformed JSON, unsupported schemas, simulated DB errors, and idempotent processing.
9. Use **Spring AMQP** to classify exceptions, configure listeners, and avoid infinite default requeuing.
10. Observe using the Management UI/CLI/HTTP API, and design alerts, safe redrive, retention, security, and a testing checklist.

**Acceptance criteria:** on the same source queue, valid JSON messages are committed and then ACKed; malformed JSON or unsupported schemas are **rejected with `requeue=false`**, routed by DLX to the quarantine queue, and have `x-death.reason=rejected`; transient errors perform only **one controlled requeue in the lab**, without running an automatic loop; reading quarantine must be recognized as an operation that can change state.

> **Scope:** only operate on queues/exchanges named `lab.poison.007.*` in the test vhost. Do not delete/purge production queues, do not modify shared policies, and do not put personal data or secrets into demo messages or logs.

## 2. What Is a Poison Message, and What Is NOT Poison?

A **poison message** is a message that cannot be processed successfully by the consumer under the current contract/logic; when repeatedly redelivered, it keeps failing and risks blocking other messages. Not every exception or every redelivery proves a message is poison.

| Scenario | Initial Classification | What Should You Do? |
|---|---|---|
| Unparseable JSON; invalid encoding | **Permanent / poison** | Reject without requeue → quarantine, record coded reason. |
| Unsupported `schemaVersion` | **Permanent for current consumer** | Quarantine, check producer rollout/schema registry; can redrive after upgrading consumer. |
| Missing required `eventId`/`orderId` | **Permanent / invalid contract** | Quarantine, do not hot retry. |
| Event ID already exists with different payload | **Integrity/collision** | Quarantine, alert; do not treat as a valid duplicate. |
| DB unavailable/connection timeout | **Transient** | Retry with delay/backoff/budget, pause source during widespread outage. |
| DB deadlock/serialization conflict | **Bounded transient** | Retry transaction safely, control concurrency/budget. |
| External API returns HTTP 429/503 | **Transient or overloaded** | Backoff/jitter, respect `Retry-After` if applicable. |
| External API returns 400 due to invalid request | **Usually permanent** | Classify by contract; quarantine, do not retry infinitely. |
| HTTP timeout after a money transfer command | **Unknown outcome** | Query status by idempotency key; do not blindly retry with a new operation ID. |
| Consumer crashes after DB commit, before ACK | **Valid redelivery** | Dedupe by event ID in DB, ACK the new delivery once the committed effect is confirmed. |
| Message TTL expired | **Transport expiration** | Dead-letter with reason `expired` if DLX is valid; data is not necessarily bad. |
| Queue exceeded `max-length` | **Overflow** | Dead-letter/drop per policy, reason `maxlen`; not necessarily a consumer/producer error. |

### 2.1 Do Not Equate “Message Sent to DLQ” with “Poison Message”

A DLQ can also contain **expired**, **maxlen**, and **delivery_limit** messages. Permanent contract errors usually produce reason `rejected` if the consumer actively rejected them. Read `x-death` **and** application logs/validation outcomes before concluding the root cause.

### 2.2 Characteristics of an Unrecoverable Error

Example message:

```json
{
  "eventId": "evt-bad-0001",
  "eventType": "job.created",
  "schemaVersion": 999,
  "jobId": "job-0001"
}
```

The consumer only supports `schemaVersion=1`; retrying the message 100 times without changing the payload or consumer code **has no basis to succeed**. You must upgrade schema compatibility, fix the producer, or isolate the data for review.

Conversely, a valid event that fails due to a DB timeout can succeed once the database recovers. Investigate the **determinism of the failure**, recoverability, and commit state rather than choosing an action solely by exception count.

## 3. Consequences of Poison Messages Without a Quarantine Queue

```mermaid
flowchart LR
    P["Producer"] --> X{"Exchange"}
    X --> Q[("Work queue")]
    Q --> C["Consumer"]
    C -->|"Poison: parse failed"| R["basicNack\nrequeue=true"]
    R --> Q
    Q --> V["Queue may stall\nother messages slow down"]
```

Main risks:

- **Redelivery storm:** receive → fail → requeue → immediately receive again; wastes CPU, network, broker scheduling, and log ingestion.
- **Head-of-line interference:** broken messages occupy delivery slots, causing high tail latency for healthy messages; across multiple consumers, failures can bounce back and forth.
- **Prefetch saturation:** many Unacked messages with stuck/requeuing handlers prevent consumers from receiving new messages.
- **Manual intervention without evidence:** if immediately ACKed/dropped, there is no message/body left to inspect producer schema or mapping bugs.
- **Duplicate business effects:** partial processing or committing before ACK followed by redelivery risks repeating side effects.
- **Uncontrolled operations:** dead letters accumulate without ownership/SLA/redrive, turning the DLQ into a permanent dumping ground.
- **Data loss:** missing DLX on the source or misrouted DLX; `requeue=false` can delete the message without routing it to any queue.

A **quarantine queue** does not fix bugs automatically. It establishes a **controlled handoff and investigation point**, separating unprocessable messages from the normal consumption stream so the system keeps serving valid messages.

## 4. Retry and Quarantine Architecture

```mermaid
flowchart TD
    P["Publisher\nconfirm + outbox if needed"] --> X{"Work exchange"}
    X --> W[("Work queue\nmanual ACK")]
    W --> C["Consumer\nvalidate + business TX"]
    C --> K{"Outcome"}
    K -->|"Commit or dedupe"| A["ACK"]
    K -->|"Permanent"| R["REJECT\nrequeue=false"]
    R --> DLX{"Quarantine DLX"}
    DLX --> DLQ[("Quarantine queue")]
    DLQ --> OP["Controlled investigation\nfix, audit, redrive"]
    K -->|"Transient"| B["Bounded retry\nbackoff + jitter"]
    B -->|"Budget left"| W
    B -->|"Exhausted"| R
    K -->|"Commit outcome unknown"| I["Reconcile eventId\nbefore retrying"]
```

### 4.1 Work Queue, Retry Queue, and Quarantine Queue Are Not the Same

| Component | Responsibility | Typical Policy |
|---|---|---|
| **Work queue** | Normal task delivery. | Durable per SLA; consumer ACKs after transaction. |
| **Retry queue/delay state** | Wait for next attempt on transient errors. | Delayed retry, TTL+DLX, or scheduled backoff with limits. |
| **Quarantine DLQ** | Hold failed messages for investigation. | Few or no automatic consumers; restricted access; alert on oldest age. |
| **Error registry** | Record error classification/investigation logs tied to event ID. | Sanitized metadata, audit trail, error code, and version. |
| **Publisher outbox** | Hold uncertain publishes. | Mark sent only on confirm ACK per contract; timeout is unknown. |
| **Consumer inbox** | Record events committed by business logic. | Unique `(handler,eventId)` in the same transaction as the effect. |

If a retry queue expires via TTL and its DLX routes back to the work queue, that is a **delayed retry schedule**, not a terminal DLQ. Do not assign the same queue to both forensic quarantine and automatic immediate routing back to work.

### 4.2 Decision Flow Upon Receiving a Delivery

1. **Validate syntax/contract** before calling DB/API: JSON parse, version, IDs, required fields, enums, size, signatures.
2. **Check idempotency**: event ID already committed with the same payload/meaning → ACK again without repeating business effects.
3. **Execute business logic in a transaction** and ACK only after commit.
4. If **permanent**, reject without requeue; log sanitized failure reason + event ID.
5. If **transient**, use retry with budget/backoff or pause the consumer; do not hot-loop.
6. If **UNKNOWN** (DB commit/network timeout, ambiguous external API outcome), reconcile before retrying.
7. Once a message is in quarantine, do not auto-redrive without remediation and proper approval.

## 5. Consumer Acknowledgements: One Boolean Can Change the Entire Strategy

RabbitMQ manual acknowledgements provide key commands:

| Java Client Call | Meaning | Dead-Lettered Immediately? |
|---|---|---|
| `channel.basicAck(tag,false)` | Complete delivery; remove from work queue. | No. |
| `channel.basicReject(tag,false)` | Reject **one** delivery, do not requeue. | Possibly, if DLX and binding are valid. |
| `channel.basicNack(tag,false,false)` | Reject delivery, do not requeue. | Can dead-letter like reject. |
| `channel.basicNack(tag,false,true)` | Return delivery to queue. | **Not immediately**; depends on delivery-limit/other TTL later. |
| `channel.basicReject(tag,true)` | Return delivery to queue with AMQP reject semantics. | Not immediately; important for quorum 4.3 delivery counters. |
| `basicAck(tag,true)` | ACK multiple deliveries up to tag. | Dangerous if some earlier deliveries have not committed. |

**Do not swap the order** of `multiple` and `requeue` in `basicNack(long tag, boolean multiple, boolean requeue)`. If you only want to settle one message, default to `multiple=false`.

### 5.1 Do Not Use `autoAck=true` for Durable Responsibilities

In the Java Client, `basicGet(queue,true)` and `basicConsume(queue,true,...)` tell the broker to consider the message processed upon dispatch, before the application commits. If parsing or a crash happens afterward, the message can be lost. The lab uses `basicGet(queue,false)` followed by explicit ACK/REJECT.

In Spring AMQP, `AcknowledgeMode.AUTO` is normally ACKed by the container **after the listener succeeds**, which is not equivalent to Java Client `autoAck=true`. Spring `AcknowledgeMode.NONE` corresponds to no-ack at the broker.

### 5.2 A Delivery Tag Is Not an Event ID

A delivery tag is meaningful only **on the channel that received it**; do not use it to dedupe across restarts or another consumer. When a channel closes before ACK, the message may be redelivered on a new channel with a **new tag**. Business idempotency requires a stable `eventId` + DB unique constraint.

### 5.3 ACK-Before-COMMIT vs. COMMIT-Before-ACK

```text
Wrong (risk of losing work):
  basicAck -> DB transaction -> crash before commit

Correct for at-least-once + idempotency:
  DB transaction COMMIT -> basicAck

Unavoidable window:
  COMMIT succeeds -> crash before broker receives ACK
  -> redelivery -> inbox dedupe -> ACK new delivery
```

Quarantine does not bypass this boundary either: if the consumer already committed the job and then throws an exception, it must **not** reject a message with an already-applied effect as poison without reconciliation.

## 6. Exception Classification and Retry Budgets

### 6.1 Application Taxonomy

You can establish a clear classification table:

| Application Error Code | Category | Suggested Retry Budget | Action When Budget Exhausted |
|---|---|---|---|
| `INVALID_JSON` | Permanent | 0 | Quarantine immediately. |
| `UNSUPPORTED_SCHEMA` | Permanent for current consumer | 0 | Quarantine, await consumer/compatibility upgrade. |
| `MISSING_REQUIRED_FIELD` | Permanent | 0 | Quarantine. |
| `EVENT_ID_COLLISION` | Integrity | 0 | Quarantine and raise critical alert. |
| `DB_DEADLOCK` | Transient | 2–5 with backoff | Quarantine or delayed manual review if persistent. |
| `DB_UNAVAILABLE` | Widespread transient | Rate limit/pause rather than per-message hot retry | Retain messages durably, alert. |
| `UPSTREAM_503` / `429` | Transient | Per `Retry-After`/budget | Quarantine or compensation workflow. |
| `UNKNOWN_EXTERNAL_OUTCOME` | Unknown | **Query status first** | Reconcile/saga, do not invoke side effect with new ID. |
| `BUG_NULL_POINTER` | Unknown: possibly deterministic | Classify and alert | Quarantine with context; do not retry infinitely. |

These retry numbers are **design illustrations**, not RabbitMQ defaults. Each domain must define deadlines, latency budgets, cost, and whether retries cause side effects.

### 6.2 Backoff Formula

One approach is capped exponential backoff:

\[
d_n=\min(d_{\max},d_0\cdot 2^{n-1})
\]

Where `n` is the retry attempt after the initial failure; add **jitter** so multiple consumers do not wake up simultaneously. For example, `d0=1s`, `dmax=30s`: 1s, 2s, 4s, 8s ... up to 30s. Do not call `Thread.sleep` for minutes directly inside a consumer when thousands of deliveries are present; instead use delayed queues, schedulers, or appropriate broker delayed retry.

### 6.3 Which Source Should Count Attempts?

- **Application retry counter**: stored in a durable attempt registry or application-managed message header with stable semantics across republishes; must be protected from client input and duplicates.
- **`x-death.count`**: records **dead-letter events per queue/reason pair**; not equal to total `basicNack(requeue=true)` calls in general.
- **Quorum `x-delivery-count`**: counts failed delivery attempts per broker/version semantics; does **not** cover all business retries.
- **`redelivered` flag**: indicates redelivery occurred, not an attempt count, and **cannot** prove “business logic has not run yet”.
- **Publisher attempt count**: number of publish attempts to the broker (which may produce independent duplicates); differs from consumer delivery count.

Do **not** blindly substitute any single header in this table for all counters. Manual republishes may be treated as **new messages by the broker**, while the business `eventId` and operation ID must remain stable.

## 7. Quorum Queues: Version-Dependent Poison-Message Handling

RabbitMQ quorum queues have a **delivery limit** to handle messages repeatedly received and returned unsuccessfully. Configuration and counting have changed significantly across versions—always check the actual RabbitMQ version before writing logic.

| RabbitMQ Version | Default Delivery Limit | Does `basic.nack(requeue=true)` Count Toward Limit? | Does `basic.reject(requeue=true)` Count as Failure? |
|---|---|---|---|
| **3.13 and pre-4.0** | No default limit like 4.x | Depends on legacy semantics/configured limit | Check docs for exact version; do not infer from 4.3. |
| **4.0–4.2** | **20** | **Yes**; requeues count toward the limit under earlier semantics | Yes. |
| **4.3+** | **20** | **No**; NACK return does not mark a failed delivery | **Yes**; reject marks a failed delivery. |

**Important in 4.3:** if a consumer repeatedly calls `basicNack(tag,false,true)` and relies solely on `delivery-limit=20` to send a poison message to the DLQ, it **can loop indefinitely** because NACK requeue does not increment the failed-delivery count. If you want the broker to count a failure, use `basicReject(tag,true)` where appropriate; if the message is already known to be permanently poison, use `basicReject(tag,false)` to quarantine immediately.

Since RabbitMQ 4.3:
- `x-delivery-count` reflects **failed deliveries**.
- `x-acquired-count` reflects how many times the broker assigned the delivery to a consumer, which can be higher and **does not prove the callback actually executed**.
- Consumer/channel crashes with Unacked messages can count as failed deliveries; non-failure returns may not increment delivery count.
- The `redelivered` flag remains a boolean, not an attempt counter.

References: [RabbitMQ Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues), [RabbitMQ 4.2 Quorum Queues](https://www.rabbitmq.com/docs/4.2/quorum-queues), [RabbitMQ 4.3 Release](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release).

### 7.1 Configuring delivery-limit via Policy

Example **on a single lab quorum queue only**:

```bash
rabbitmqctl set_policy -p / lab-poison-007-quorum-limit \
  '^lab\.poison\.007\.quorum\.work\.q$' \
  '{"delivery-limit":3,"dead-letter-exchange":"lab.poison.007.quarantine.dlx","dead-letter-routing-key":"quarantine"}' \
  --apply-to quorum_queues --priority 5
```

After exceeding the delivery limit under running semantics, the broker dead-letters the message if DLX/binding are valid; **if DLX is missing, it can drop the message**. `delivery-limit=3` is only for convenient lab testing; production needs business-appropriate sizing.

Since RabbitMQ 4.0, if no DLX is configured, messages exceeding the default limit of 20 can be **dropped**, so you should configure DLX/quarantine for quorum work queues and monitor reason `delivery_limit`.

### 7.2 `x-delivery-limit=-1` Is Not a Cure for Poison Messages

`x-delivery-limit=-1` (or equivalent policy limit depending on version support) disables the limit. This easily leads to infinite retries and queue instability; do **not** use it merely to prevent dead-lettering unless you have a controlled, approved alternative strategy.

Quorum `delivery-limit` differs from an application retry budget. If a worker republishes a new message each time instead of requeuing the old delivery, the broker delivery count can reset, so the application still needs a **stable event ID** and durable attempt policy.

### 7.3 Prefetch > 1 and Unacked Batches

When a consumer with a large prefetch crashes repeatedly, multiple Unacked deliveries can be requeued as a group and hit the delivery limit together, **even when some messages are not poison**. Therefore, do not treat `delivery_limit` as definitive proof that every individual message's JSON/business logic is bad.

### 7.4 Quorum 4.3 Native Delayed Retry

RabbitMQ 4.3+ supports **quorum delayed retry** with policy keys:

```bash
rabbitmqctl set_policy -p / lab-poison-007-quorum-delay \
  '^lab\.poison\.007\.quorum\.delay\.q$' \
  '{"delayed-retry-type":"all","delayed-retry-min":1000,"delayed-retry-max":30000}' \
  --apply-to quorum_queues
```

`delayed-retry-type` supports modes such as `disabled`, `all`, `failed`, `returned`. This example targets a **different queue** from section 7.1 to avoid overlapping regular policy patterns. Delayed retry uses **linear backoff based on delivery count**, capped at max; do not confuse it with the application exponential backoff formula in section 6.

**This feature does not exist before 4.3.** Do not hand-roll a TTL/DLX loop if your broker version and requirements allow a simpler native mechanism; conversely, do not assume every NACK in 4.3 increments `x-delivery-count`: repeated identical returns may stay at the minimum delay.

## 8. Quarantine DLX/DLQ: Topology and Reliability

```mermaid
flowchart LR
    P["Publisher"] -->|"default exchange"| W[("lab.poison.007.work.q\nclassic durable")]
    W -->|"permanent reject / maxlen / expired"| X{"lab.poison.007.quarantine.dlx\ndirect"}
    X -->|"routing key quarantine"| D[("lab.poison.007.quarantine.q\nclassic durable")]
    D --> F["Forensic inspect\napproval-based redrive"]
```

### 8.1 Configuration via Queue Arguments for the Lab

```java
Map<String, Object> args = Map.of(
    "x-queue-type", "classic",
    "x-dead-letter-exchange",
        "lab.poison.007.quarantine.dlx",
    "x-dead-letter-routing-key", "quarantine"
);

channel.queueDeclare(
    "lab.poison.007.work.q",
    true, false, false, args);
```

### 8.2 Configuration via Regular Policy for Production

RabbitMQ recommends policies to change DLX dynamically:

```bash
rabbitmqctl set_policy -p / lab-poison-007-dlx \
  '^lab\.poison\.007\.policy\.work\.q$' \
  '{"dead-letter-exchange":"lab.poison.007.quarantine.dlx","dead-letter-routing-key":"quarantine"}' \
  --apply-to queues --priority 5
```

This uses a **different queue name** for the policy example. Do **not** apply a policy to `lab.poison.007.work.q`, which already hardcodes `x-dead-letter-exchange`, and expect the policy to override it; client x-arguments take precedence over regular policies for matching DLX keys. If you need to switch a running queue from x-arguments to a policy, plan a cutover/migration.

### 8.3 Declaration Order and Permissions

**Suggested provisioning:** declare DLX exchange → declare quarantine queue → bind target → declare source queue → start consumer.

The DLX lives in the **same vhost** as the source queue; the user declaring the source needs configure permission on the queue, read on the source, and write on the DLX. The binding key must match `quarantine` in this example. If the exchange does not exist, there is no binding, or the target rejects/is missing, at-most-once dead-lettering can **lose messages**.

### 8.4 Classic At-Most-Once vs. Quorum At-Least-Once

Default dead-lettering usually does not use internal publisher confirms to guarantee the target accepted the message before the source removes it. With a **quorum source queue**, you can configure at-least-once DLX to retain messages at the source until the target confirms:

```bash
rabbitmqctl set_policy -p / lab-poison-007-safe-dlx \
  '^lab\.poison\.007\.quorum\.safe\.q$' \
  '{"dead-letter-exchange":"lab.poison.007.quarantine.dlx","dead-letter-routing-key":"quarantine","dead-letter-strategy":"at-least-once","overflow":"reject-publish"}' \
  --apply-to quorum_queues --priority 5
```

For this to take effect, broker version/feature flags must be met, along with **quorum source**, `overflow=reject-publish`, valid DLX, and target confirms. When the target is unavailable, pending messages stay in the source, increasing resource usage/backlog; this strategy **can still produce duplicates** in quarantine when confirms are lost.

Do **not** change strategy to at-most-once or overflow to `drop-head` while retained dead letters exist without a data plan; changing it can discard pending messages. Quorum does not support `overflow=reject-publish-dlx`; do not confuse it with `dead-letter-strategy=at-least-once`.

## 9. Forensic Data: Messages and Supplementary Logs

### 9.1 Useful RabbitMQ Headers

| Field | Meaning | What NOT to Infer |
|---|---|---|
| `messageId` | Message ID supplied by publisher. | Does not guarantee global uniqueness by itself; requires producer contract. |
| `eventId` in payload | Stable business event ID for dedupe. | Do not substitute delivery tag for it. |
| `correlationId` | Links trace/request/workflow. | Do not attach PII/credentials as ID. |
| `x-death` | Dead-letter events, compacted per queue/reason pair. | Does not equal total retries/callbacks. |
| `x-first-death-queue/reason/exchange` | Info from the first death. | Applications should not spoof this to alter broker history. |
| `x-last-death-*` | Info from the most recent death. | Does not necessarily explain business root cause. |
| `x-delivery-count` (quorum) | Broker-side failed delivery count per version. | Does not equal how many times a business API was called. |
| `x-acquired-count` (quorum 4.3+) | Number of times assigned to a consumer. | Does not prove the consumer ran its callback. |
| `redelivered` | Whether delivery was redelivered. | `false` does not prove the business event was never published twice. |
| `schemaVersion` | Schema contract version. | Does not by itself identify which app caused the error. |

Example when a consumer rejects a message from the work queue:

```text
messageId: evt-poison-001
body: {"eventId":"evt-poison-001","schemaVersion":99,...}
x-first-death-queue: lab.poison.007.work.q
x-first-death-reason: rejected
x-last-death-reason: rejected
x-death:
  - queue: lab.poison.007.work.q
    reason: rejected
    count: 1
```

This is a **conceptual illustration**, not exact JSON from the Java Client or Management API. In AMQP 0-9-1, headers are returned as tables/lists and client-library AMQP types.

### 9.2 `x-death` Is Not the Source of Truth for All Retries

- `basicNack(...,true)` / `basicReject(...,true)` keeps the message in the source and does not immediately create a dead-letter record.
- An application-level republish may be treated by the broker as a **new message** with different counters/history.
- RabbitMQ 4.x applies protective rules to client-sent `x-*` headers; **do not send/spoof `x-death`** as a way to “increment retry count”.
- Store application `retryCount` in a dedicated field/header or controlled durable record; newer Spring AMQP versions support a dedicated retry-count field.
- For reliable forensics, combine broker headers, logs, and the business DB rather than relying on a single counter.

### 9.3 What Should a Quarantine Record Contain?

One way to store investigative metadata (alongside the original message, with access control):

```json
{
  "incidentId": "inc-poison-007-0001",
  "eventId": "evt-poison-001",
  "sourceQueue": "lab.poison.007.work.q",
  "errorCode": "UNSUPPORTED_SCHEMA",
  "schemaVersion": 99,
  "consumerVersion": "consumer-v2",
  "attemptsObserved": 1,
  "firstSeenAt": "2026-11-28T10:20:00Z",
  "lastSeenAt": "2026-11-28T10:20:00Z",
  "status": "QUARANTINED",
  "ownerTeam": "integration",
  "redriveApproved": false
}
```

These values are **synthetic sample data**. Not every system needs a separate database; an audited log/incident record can work too. However, **do not expect the DLQ itself to know** the exception class or stack trace: the broker only records the technical reason why the message left the queue.

### 9.4 Security and Retention

A DLQ may retain failed payloads longer than the main queue, including customer details, tokens, or malicious requests. Ensure you have:

- Separate permissions for **read DLQ** and **redrive**, distinct from normal consumers.
- TLS between clients and broker, a secrets manager, and least-privilege vhost permissions.
- Dedicated retention/quotas and alerts before `max-length`/disk alarms trigger.
- Logging of error code, safe event ID, schema version, and exception class; **do not** log raw PII, tokens, payment cards, authorization headers, or full stack traces into message headers.
- Payload hashes/checksums for reconciliation **without exposing full content** where appropriate.
- Scanning of file attachments or binary payloads before exporting to an operator machine; never execute code/scripts from quarantined messages.

## 10. Lab: Keeping Failed Messages for Investigation, Processing Valid Ones Once

The lab uses **Java 17 + RabbitMQ Java Client + Jackson + file-backed H2 database** to combine two goals:

- **Poison isolation:** unparseable JSON, unsupported schema, or conflicting `eventId` → `basicReject(tag,false)` → quarantine DLX → quarantine queue, with `x-death` metadata.
- **No repeated business effects:** valid events are committed to H2 along with an inbox marker, then ACKed; redelivering the same event ID + payload does not create another job.

### 10.1 Topology

```mermaid
flowchart TB
    P["Java publisher\nconfirmSelect()"] -->|"default exchange"| W[("lab.poison.007.work.q\nclassic durable")]
    W -->|"basicGet(autoAck=false)"| C["Java consumer\nvalidate + H2 TX"]
    C -->|"Valid/deduped"| A["DB COMMIT → basicAck"]
    C -->|"Invalid"| R["basicReject(requeue=false)"]
    C -->|"Transient DB error"| NR["basicNack(requeue=true)\nonce only in lab"]
    NR --> W
    R --> X{"lab.poison.007.quarantine.dlx\ndirect"}
    X -->|"binding quarantine"| Q[("lab.poison.007.quarantine.q\nclassic durable")]
    Q --> V["Review one message\nNACK requeue=true\ndoes not delete from DLQ"]
```

| Resource | Configuration | Role |
|---|---|---|
| `lab.poison.007.work.q` | Classic durable, manual ACK, DLX arguments. | Receives valid/invalid work from publisher. |
| `lab.poison.007.quarantine.dlx` | Direct durable exchange. | Receives dead letters from source. |
| `lab.poison.007.quarantine.q` | Classic durable, binding key `quarantine`. | Holds messages for investigation. |
| H2 `processed_events` | Primary key `(handler_name,event_id)`. | Deduplicates business events. |
| H2 `business_jobs` | Primary key `(handler_name,event_id)`. | Stores simulated side effects in the same transaction. |

**Design note:** the H2 database is persisted to disk in the lab directory. Restarting the Java process does not clear inbox or business records, allowing you to observe duplicate suppression after reconnect/retry. This is a **single-process-at-a-time** lab, not an HA topology.

### 10.2 Commands

| Command | Effect |
|---|---|
| `setup` | Creates exchange, source/quarantine queues, binding, and H2 schema; does not purge. |
| `publish valid <eventId> <jobId>` | Sends valid JSON with schema version 1. |
| `publish malformed <eventId> <jobId>` | Sends intentionally broken JSON while keeping message ID. |
| `publish unsupported <eventId> <jobId>` | Sends parseable JSON with `schemaVersion=99`. |
| `receive-one` | Fetches **one** message, classifies it, and ACKs/REJECTs/NACKs. |
| `inspect` | Displays Ready counts for work/quarantine and H2 row counts. |
| `review-quarantine` | Fetches **one** delivery from quarantine to print metadata, then `NACK requeue=true` (does not delete, but alters delivery state). |

To simulate a transient infrastructure failure, set environment variable `LAB_SIMULATE_DB_DOWN=true` **for a single `receive-one` run**. The code calls `NACK requeue=true` and exits; running again without the variable commits and ACKs successfully. Do **not** put a `while(true)` retry loop in the lab.

### 10.3 Prerequisites

- RabbitMQ AMQP listener on `127.0.0.1:5672` or an authorized test broker.
- Java 17+, Maven 3.9+.
- RabbitMQ user with configure/read/write permissions on the target exchange/queues in the test vhost.
- No other consumer reading from the work queue during testing.
- Access to Management UI (typically `127.0.0.1:15672`) to view Ready/Unacked.
- Lab queue names must not already exist with incompatible arguments; if they do, check before declaring to avoid `406 PRECONDITION_FAILED`.

**Do not use real payloads.** All sample commands generate synthetic event IDs/job IDs. Never run `review-quarantine` against a production DLQ because it can alter delivery state, prefetch/metrics, and ordering.

## 11. Maven Project for the Java Lab

### 11.1 Directory Structure

```text
poison-quarantine-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── PoisonQuarantineLab.java
```

### 11.2 `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>poison-quarantine-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>

        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.19.2</version>
        </dependency>

        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Dependency versions are merely clear syntax examples for the lesson, **not** a recommendation to pin them permanently in production. Real projects should use dependency management/BOMs and a security patching process. While authoring this module, **no Maven or Gradle build was executed**; the code below is provided for learners to run independently.

## 12. Complete Java Code with Transactional Inbox + Quarantine

Save **the three Java blocks in sections 12.1, 12.2, and 12.3** sequentially into **one file** `src/main/java/demo/PoisonQuarantineLab.java`. The first block opens the class and the last block closes it; do not put the three blocks into three separate classes of the same name.

### 12.1 Imports, Topology, and Publisher

```java
package demo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HexFormat;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public final class PoisonQuarantineLab {

    private static final String PREFIX = "lab.poison.007.";
    private static final String WORK = PREFIX + "work.q";
    private static final String DLX = PREFIX + "quarantine.dlx";
    private static final String QUARANTINE = PREFIX + "quarantine.q";
    private static final String QUARANTINE_KEY = "quarantine";
    private static final String HANDLER = "lab-job-processor";

    private static final String JDBC_URL =
            "jdbc:h2:file:./poison-007-h2-db";
    private static final ObjectMapper MAPPER =
            new ObjectMapper();

    private record Event(String eventId, String jobId) {}

    private static class InvalidEvent extends RuntimeException {
        InvalidEvent(String message) {
            super(message);
        }
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank()
                ? fallback : value;
    }

    private static ConnectionFactory factory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "guest"));
        cf.setPassword(env("RABBITMQ_PASS", "guest"));
        cf.setRequestedHeartbeat(30);

        // Lab runs one command at a time; intentional recovery.
        cf.setAutomaticRecoveryEnabled(false);
        return cf;
    }

    private static void setup(Channel channel) throws Exception {
        channel.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);
        channel.queueDeclare(
                QUARANTINE, true, false, false,
                Map.of("x-queue-type", "classic"));
        channel.queueBind(
                QUARANTINE, DLX, QUARANTINE_KEY);

        channel.queueDeclare(
                WORK, true, false, false,
                Map.of(
                        "x-queue-type", "classic",
                        "x-dead-letter-exchange", DLX,
                        "x-dead-letter-routing-key",
                        QUARANTINE_KEY
                ));

        try (java.sql.Connection db =
                     DriverManager.getConnection(
                             JDBC_URL, "sa", "")) {

            try (java.sql.Statement st =
                         db.createStatement()) {

                st.execute("""
                    CREATE TABLE IF NOT EXISTS processed_events(
                      handler_name VARCHAR(80) NOT NULL,
                      event_id VARCHAR(100) NOT NULL,
                      job_id VARCHAR(100) NOT NULL,
                      body_sha256 VARCHAR(64) NOT NULL,
                      PRIMARY KEY(handler_name, event_id)
                    )
                    """);

                st.execute("""
                    CREATE TABLE IF NOT EXISTS business_jobs(
                      handler_name VARCHAR(80) NOT NULL,
                      event_id VARCHAR(100) NOT NULL,
                      job_id VARCHAR(100) NOT NULL,
                      PRIMARY KEY(handler_name, event_id)
                    )
                    """);
            }
        }

        System.out.println(
                "Topology and persistent H2 schema ready.");
    }

    private static void validateId(
            String label, String value) {

        if (value == null
                || !value.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException(
                    label + " must be safe 1..100 chars");
        }
    }

    private static void publish(
            Connection connection,
            String kind,
            String eventId,
            String jobId) throws Exception {

        validateId("eventId", eventId);
        validateId("jobId", jobId);

        if (!kind.equals("valid")
                && !kind.equals("malformed")
                && !kind.equals("unsupported")) {
            throw new IllegalArgumentException(
                    "kind must be valid|malformed|unsupported");
        }

        String body;
        if (kind.equals("malformed")) {
            body = "{\"eventId\":"; // intentionally invalid JSON
        } else {
            int schemaVersion =
                    kind.equals("unsupported") ? 99 : 1;

            body = """
                {"eventId":"%s","eventType":"job.created",
                 "schemaVersion":%d,"jobId":"%s"}
                """.formatted(
                    eventId, schemaVersion, jobId).trim();
        }

        try (Channel publisher = connection.createChannel()) {
            publisher.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);

            publisher.addReturnListener(message -> {
                returned.set(true);
                System.err.println(
                        "BASIC.RETURN messageId="
                        + message.getProperties().getMessageId());
            });

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .type("job.created")
                            .contentType("application/json")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2)
                            .build();

            publisher.basicPublish(
                    "", WORK, true, props,
                    body.getBytes(StandardCharsets.UTF_8));

            publisher.waitForConfirmsOrDie(5_000);

            if (returned.get()) {
                throw new IllegalStateException(
                        "Publish was unroutable");
            }

            System.out.println(
                    "PUBLISH CONFIRMED kind=" + kind
                    + " eventId=" + eventId);
        }
    }
```

**Explanation:** `setup` creates the DLX and DLQ/binding before the source queue, avoiding missing routing upon rejection. `publish` uses one channel per message with confirms and `mandatory` enabled. A confirm ACK only indicates **initial publication**; it is not proof that the consumer processed the message or that it was later moved to quarantine.

### 12.2 Validation, Durable Transaction, and Processing a Single Delivery

```java
    private static Event parseEvent(
            byte[] raw, String messageId) {

        final JsonNode root;

        try {
            root = MAPPER.readTree(raw);
        } catch (JsonProcessingException invalidJson) {
            throw new InvalidEvent("INVALID_JSON");
        } catch (Exception invalidEncoding) {
            throw new InvalidEvent("INVALID_PAYLOAD");
        }

        if (root == null || !root.isObject()) {
            throw new InvalidEvent("INVALID_JSON_ROOT");
        }

        if (root.path("schemaVersion").asInt(-1) != 1) {
            throw new InvalidEvent("UNSUPPORTED_SCHEMA");
        }

        if (!"job.created".equals(
                root.path("eventType").asText())) {
            throw new InvalidEvent("UNSUPPORTED_EVENT_TYPE");
        }

        String eventId = root.path("eventId").asText("");
        String jobId = root.path("jobId").asText("");

        if (!eventId.matches("[A-Za-z0-9._-]{1,100}")
                || !jobId.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new InvalidEvent("INVALID_REQUIRED_ID");
        }

        if (!eventId.equals(messageId)) {
            throw new InvalidEvent("EVENT_ID_MESSAGE_ID_MISMATCH");
        }

        return new Event(eventId, jobId);
    }

    private static String sha256(byte[] raw) throws Exception {
        byte[] digest = MessageDigest
                .getInstance("SHA-256").digest(raw);
        return HexFormat.of().formatHex(digest);
    }

    private static boolean commitOnce(
            Event event, byte[] raw) throws Exception {

        String hash = sha256(raw);

        try (java.sql.Connection db =
                     DriverManager.getConnection(
                             JDBC_URL, "sa", "")) {

            db.setAutoCommit(false);

            try {
                try (PreparedStatement marker =
                             db.prepareStatement("""
                                 INSERT INTO processed_events(
                                     handler_name, event_id,
                                     job_id, body_sha256
                                 ) VALUES (?, ?, ?, ?)
                                 """)) {

                    marker.setString(1, HANDLER);
                    marker.setString(2, event.eventId());
                    marker.setString(3, event.jobId());
                    marker.setString(4, hash);
                    marker.executeUpdate();
                }

                try (PreparedStatement job =
                             db.prepareStatement("""
                                 INSERT INTO business_jobs(
                                     handler_name, event_id, job_id
                                 ) VALUES (?, ?, ?)
                                 """)) {

                    job.setString(1, HANDLER);
                    job.setString(2, event.eventId());
                    job.setString(3, event.jobId());
                    job.executeUpdate();
                }

                // Inbox marker + business effect in same transaction.
                db.commit();
                return true;

            } catch (SQLException sql) {
                db.rollback();

                if (!"23505".equals(sql.getSQLState())) {
                    throw sql;
                }

                // Could be duplicate event, or DB integrity issue.
                try (PreparedStatement find =
                             db.prepareStatement("""
                                 SELECT job_id, body_sha256
                                 FROM processed_events
                                 WHERE handler_name=? AND event_id=?
                                 """)) {

                    find.setString(1, HANDLER);
                    find.setString(2, event.eventId());

                    try (ResultSet rs = find.executeQuery()) {

                        if (!rs.next()) {
                            throw new InvalidEvent(
                                    "DB_INTEGRITY_CONFLICT");
                        }

                        String oldJob = rs.getString(1);
                        String oldHash = rs.getString(2);

                        if (!oldJob.equals(event.jobId())
                                || !oldHash.equals(hash)) {
                            throw new InvalidEvent(
                                    "EVENT_ID_COLLISION");
                        }

                        // Marker valid, also confirm business
                        // record exists.
                        try (PreparedStatement check =
                                     db.prepareStatement("""
                                         SELECT COUNT(*)
                                         FROM business_jobs
                                         WHERE handler_name=?
                                           AND event_id=?
                                           AND job_id=?
                                         """)) {

                            check.setString(1, HANDLER);
                            check.setString(2, event.eventId());
                            check.setString(3, event.jobId());

                            try (ResultSet count =
                                         check.executeQuery()) {
                                count.next();

                                if (count.getInt(1) != 1) {
                                    throw new InvalidEvent(
                                            "MISSING_BUSINESS_EFFECT");
                                }
                            }
                        }

                        // Valid duplicate; do not insert another job.
                        return false;
                    }
                }

            } catch (RuntimeException e) {
                db.rollback();
                throw e;
            }
        }
    }

    private static void receiveOnce(Channel channel)
            throws Exception {

        GetResponse delivery = channel.basicGet(
                WORK, false); // manual acknowledgement

        if (delivery == null) {
            System.out.println("Work queue has no Ready message");
            return;
        }

        long tag = delivery.getEnvelope().getDeliveryTag();
        String messageId =
                delivery.getProps().getMessageId();

        System.out.println(
                "RECEIVED messageId=" + messageId
                + " redelivered="
                + delivery.getEnvelope().isRedeliver());

        try {
            Event event = parseEvent(
                    delivery.getBody(), messageId);

            // Simulate dependency down ONLY for a single run.
            if ("true".equalsIgnoreCase(
                    env("LAB_SIMULATE_DB_DOWN", "false"))) {
                throw new SQLException(
                        "Simulated transient DB outage",
                        "08006");
            }

            boolean created = commitOnce(
                    event, delivery.getBody());

            System.out.println(
                    "DB COMMIT/dedupe complete. "
                    + "new job created=" + created);

            channel.basicAck(tag, false);
            System.out.println("ACK after DB commit/dedupe");

        } catch (InvalidEvent invalid) {
            // Do not requeue poison; source queue will DLX.
            System.err.println(
                    "QUARANTINE messageId=" + messageId
                    + " errorCode=" + invalid.getMessage());
            channel.basicReject(tag, false);

        } catch (SQLException dbError) {
            // One NACK for illustration; no while-loop!
            System.err.println(
                    "TRANSIENT messageId=" + messageId
                    + " sqlState=" + dbError.getSQLState());
            channel.basicNack(tag, false, true);
            System.out.println(
                    "Requeued ONE time; use delayed retry "
                    + "with budget in production.");
        }
    }
```

**Idempotency explanation:**

- `processed_events` and `business_jobs` are written in **the same transaction**.
- If the same `eventId` + exact raw bytes already committed, subsequent processing returns `created=false` and ACKs without adding a job.
- If the same `eventId` arrives with a different body, the code classifies it as `EVENT_ID_COLLISION` and quarantines it rather than treating it as a harmless duplicate.
- Simulating `LAB_SIMULATE_DB_DOWN=true` triggers before the transaction; the consumer calls `NACK requeue=true` exactly **once per command invocation**, creating no automatic hot loop.
- The **DB COMMIT done but ACK lost** window still exists; the inbox makes redelivery safe. `basicAck` on a channel has no “ack of consumer ACK” mechanism.
- In multi-consumer integrations, the unique constraint guards races, but you must also design isolation/transaction retries and only ACK after confirmed results; the lab does not simulate network partitions or uncertain DB commits.

**Forensic limitation:** SHA-256 here hashes the **raw body**, so two JSON payloads differing only in whitespace with the same meaning will be classified as a collision. This is an intentional lab choice to detect republishing the same event ID with different byte contents. Production can use canonical payloads or contract hashing rather than raw byte comparison if JSON formatting validly varies.

### 12.3 Inspecting Work/Quarantine, Reviewing Metadata, and CLI

```java
    private static void inspect(Channel channel)
            throws Exception {

        for (String queue : new String[] {
                WORK, QUARANTINE
        }) {
            AMQP.Queue.DeclareOk info =
                    channel.queueDeclarePassive(queue);

            System.out.printf(
                    "%s: Ready=%d, Consumers=%d%n",
                    queue,
                    info.getMessageCount(),
                    info.getConsumerCount());
        }

        try (java.sql.Connection db =
                     DriverManager.getConnection(
                             JDBC_URL, "sa", "");
             java.sql.Statement st =
                     db.createStatement()) {

            for (String table : new String[] {
                    "processed_events", "business_jobs"
            }) {
                try (ResultSet rs = st.executeQuery(
                        "SELECT COUNT(*) FROM " + table)) {
                    rs.next();
                    System.out.println(
                            table + " rows=" + rs.getInt(1));
                }
            }

            try (ResultSet rs = st.executeQuery("""
                    SELECT event_id, job_id
                    FROM business_jobs ORDER BY event_id
                    """)) {

                while (rs.next()) {
                    System.out.println(
                            "COMMITTED eventId=" + rs.getString(1)
                            + " jobId=" + rs.getString(2));
                }
            }
        }

        System.out.println(
                "Ready != Total; use UI/CLI for Unacked.");
    }

    private static void reviewOneQuarantine(
            Channel channel) throws Exception {

        // Do NOT auto-ACK. This command is only for lab inspection.
        GetResponse msg = channel.basicGet(
                QUARANTINE, false);

        if (msg == null) {
            System.out.println(
                    "Quarantine has no Ready message");
            return;
        }

        long tag = msg.getEnvelope().getDeliveryTag();

        try {
            System.out.println(
                    "QUARANTINE messageId="
                    + msg.getProps().getMessageId());
            System.out.println(
                    "redelivered="
                    + msg.getEnvelope().isRedeliver());

            // Only print synthetic body in the lab.
            System.out.println("Synthetic body="
                    + new String(
                        msg.getBody(),
                        StandardCharsets.UTF_8));

            Map<String, Object> h =
                    msg.getProps().getHeaders();

            if (h != null) {
                System.out.println(
                        "x-death=" + h.get("x-death"));
                System.out.println(
                        "first-death-queue="
                        + h.get("x-first-death-queue"));
                System.out.println(
                        "first-death-reason="
                        + h.get("x-first-death-reason"));
                System.out.println(
                        "last-death-reason="
                        + h.get("x-last-death-reason"));
            }

        } finally {
            // NACK requeue=true keeps the message in quarantine.
            // Not strictly a peek: delivery state changes.
            channel.basicNack(tag, false, true);
        }
    }

    private static void usage() {
        System.out.println("""
            Usage:
              PoisonQuarantineLab setup
              PoisonQuarantineLab publish valid <eventId> <jobId>
              PoisonQuarantineLab publish malformed <eventId> <jobId>
              PoisonQuarantineLab publish unsupported <eventId> <jobId>
              PoisonQuarantineLab receive-one
              PoisonQuarantineLab inspect
              PoisonQuarantineLab review-quarantine

            Transient failure simulation:
              LAB_SIMULATE_DB_DOWN=true + receive-one
              (then unset variable and call receive-one again)
            """);
    }

    public static void main(String[] args)
            throws Exception {

        if (args.length < 1 || args.length > 4) {
            usage();
            return;
        }

        String mode = args[0];

        if ((mode.equals("publish") && args.length != 4)
                || (!mode.equals("publish")
                    && args.length != 1)) {
            usage();
            return;
        }

        try (Connection broker =
                     factory().newConnection();
             Channel channel =
                     broker.createChannel()) {

            switch (mode) {
                case "setup" -> setup(channel);

                case "publish" -> publish(
                        broker, args[1], args[2], args[3]);

                case "receive-one" -> receiveOnce(channel);

                case "inspect" -> inspect(channel);

                case "review-quarantine" ->
                        reviewOneQuarantine(channel);

                default -> usage();
            }
        }
    }
}
```

### 12.4 What the Lab Code Does NOT Guarantee

- **No production retry scheduler/budget**: `receive-one` handles only one delivery. `NACK requeue=true` is just to observe the effect, not a policy for prolonged outages.
- **No automatic quarantine repair**: permanent-error consumption relies on the broker DLX, while operators must fix the root cause and decide on redrive.
- **No SQL connection pool/HA**: local file H2 persists state across processes, not a substitute for PostgreSQL/clustered DBs in production.
- **No end-to-end exactly-once**: publisher confirms, broker DLX transfer, DB commit, and consumer ACK are independent steps.
- **No guarantee duplicate payload bytes always match**: raw-byte hashing suits the lab; production needs business contract/canonicalization and a content-signature strategy.
- **No error stack traces stored in message headers** to avoid payload bloat and data exposure. Log only error codes, event IDs, and required state.
- **No DLQ governance mechanism**: `review-quarantine` returns messages to the queue instead of deleting them; real operations need UI/forensic pipelines/approvals.

## 13. Running the Lab Step by Step and Verifying Evidence

### 13.1 Environment Configuration

By default, the Java code uses `127.0.0.1:5672`, vhost `/`, `guest/guest`. RabbitMQ's `guest` user is normally only allowed to connect from loopback. For a dedicated test user:

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**Windows PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

Do not commit credentials to `pom.xml` or Git. If TLS/credential management is available, add appropriate TLS configuration for the RabbitMQ server instead of copying cleartext examples to production.

### 13.2 Setup

From the directory containing `pom.xml`:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=setup

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=inspect
```

Expected on first run with no backlog:

```text
Topology and persistent H2 schema ready.
lab.poison.007.work.q: Ready=0, Consumers=0
lab.poison.007.quarantine.q: Ready=0, Consumers=0
processed_events rows=0
business_jobs rows=0
```

If queues already exist with different arguments, the broker may close the channel with `406 PRECONDITION_FAILED`; **do not delete queues containing other people's data**. Use a new test vhost or rename the prefix in a separate lab copy. If run previously, H2 may retain old records; verify by **event ID and incremental changes** rather than expecting all counts to be 0.

### 13.3 Scenario A — Malformed JSON Message Is Quarantined

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args="publish malformed evt-poison-001 ignored-job"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=receive-one

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=inspect
```

Example logs:

```text
PUBLISH CONFIRMED kind=malformed eventId=evt-poison-001
RECEIVED messageId=evt-poison-001 redelivered=false
QUARANTINE messageId=evt-poison-001 errorCode=INVALID_JSON
lab.poison.007.work.q: Ready=0
lab.poison.007.quarantine.q: Ready=1
processed_events rows=0
business_jobs rows=0
```

**Verification:** the broken message does not enter H2; the work queue can continue accepting new messages; quarantine holds the message for investigation. Do not rely solely on Ready count if other consumers exist.

### 13.4 Scenario B — Parseable JSON with Unsupported Schema

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args="publish unsupported evt-schema-001 job-unknown"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=receive-one
```

Expected error code `UNSUPPORTED_SCHEMA`. Quarantine receives **one more** message; the technical `x-death.reason` is still `rejected`, not `UNSUPPORTED_SCHEMA`—to find that root cause, check application logs or incident metadata by event ID.

### 13.5 Scenario C — Valid Message Is Committed Then ACKed

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args="publish valid evt-good-001 job-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=receive-one

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=inspect
```

Expected:

```text
RECEIVED messageId=evt-good-001 redelivered=false
DB COMMIT/dedupe complete. new job created=true
ACK after DB commit/dedupe

processed_events rows=1
business_jobs rows=1
COMMITTED eventId=evt-good-001 jobId=job-001
```

This example assumes no prior records. If earlier events were run, total H2 rows may be higher; simply confirm `evt-good-001` created **one** job.

### 13.6 Scenario D — Same Event ID/Payload Does Not Create a Duplicate Business Job

Republish the **exact same** valid event:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args="publish valid evt-good-001 job-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=receive-one
```

Expected:

```text
DB COMMIT/dedupe complete. new job created=false
ACK after DB commit/dedupe
```

H2 does not create a second business job. **Do not treat this as a poison message:** the same event ID and committed content is a valid duplicate that only needs an ACK after reconciliation.

### 13.7 Scenario E — Same Event ID with Different Payload Requires Investigation

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args="publish valid evt-good-001 job-CONFLICT"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=receive-one
```

Expected:

```text
QUARANTINE messageId=evt-good-001 errorCode=EVENT_ID_COLLISION
```

The original `job-001` remains intact and no new job is created. This is an **integrity** error requiring investigation of the producer/event ID contract; do **not** immediately auto-redrive.

### 13.8 Scenario F — Transient DB Outage, One NACK, Then Recovery

Publish a new valid message:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args="publish valid evt-temp-001 job-temp-001"
```

**Bash:** simulate outage for a single receive:

```bash
LAB_SIMULATE_DB_DOWN=true \
  mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=receive-one
```

**PowerShell:**

```powershell
$env:LAB_SIMULATE_DB_DOWN = "true"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=receive-one"

Remove-Item Env:LAB_SIMULATE_DB_DOWN
```

Expected on first run:

```text
TRANSIENT messageId=evt-temp-001 sqlState=08006
Requeued ONE time; use delayed retry with budget in production.
```

Without `LAB_SIMULATE_DB_DOWN`, run again:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=receive-one
```

Expected on the next run: `new job created=true` and ACK. The simulated failure is not poison and does not enter quarantine. **Do not write an automatic loop** calling `receive-one` repeatedly while the DB is still down; this part of the lab demonstrates why retry policies require delay and budget.

### 13.9 Reviewing Quarantine and Inspecting `x-death`

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=review-quarantine
```

Example output:

```text
QUARANTINE messageId=evt-poison-001
redelivered=false
Synthetic body={"eventId":
x-death=[{reason=rejected, queue=lab.poison.007.work.q, count=1, ...}]
first-death-queue=lab.poison.007.work.q
first-death-reason=rejected
last-death-reason=rejected
```

**Important:** the program fetches a delivery from quarantine with `autoAck=false`, prints the synthetic data, and calls `basicNack(tag,false,true)` to return it to quarantine. This is **not a side-effect-free peek**: `redelivered` and queue position can change, and on quorum queues delivery counters have their own semantics. For production DLQs, prefer forensic tools with proper permissions and read-only auditing rather than repeated `basicGet` calls.

### 13.10 PowerShell Commands Without Bash Line Continuation

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=publish malformed evt-poison-001 ignored-job"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=receive-one"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=publish unsupported evt-schema-001 job-unknown"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=receive-one"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=publish valid evt-good-001 job-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=receive-one"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=inspect"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=review-quarantine"
```

If backlog messages remain from an earlier run, `receive-one` order will depend on current queue Ready order; do not immediately assume the code is broken. The safe approach is to use a new lab vhost/queue prefix or process existing lab messages sequentially **with the data owner's permission**.

### 13.11 Clean-Run Acceptance Table

| Scenario | New H2 Business Job | Quarantine Delta | Source Action | Reason |
|---|---:|---:|---|---|
| Malformed JSON | 0 | +1 | REJECT(false) | `INVALID_JSON` |
| Schema 99 | 0 | +1 | REJECT(false) | `UNSUPPORTED_SCHEMA` |
| First valid event | +1 | 0 | COMMIT → ACK | Success |
| Same ID + same body | **+0** | 0 | Dedupe → ACK | Valid duplicate |
| Same ID + different body | 0 | +1 | REJECT(false) | `EVENT_ID_COLLISION` |
| Simulated DB down (first run) | 0 | 0 | NACK(true) once | Transient |
| Retry after DB recovers | +1 | 0 | COMMIT → ACK | Recovered |
| Review quarantine | 0 | 0 | NACK(true) on DLQ | Investigation record not deleted |

These are **incremental changes per event ID** for each scenario, not fixed totals if previous runs exist. Do not confuse `x-death.reason=rejected` for a malformed JSON message with the app error code `INVALID_JSON`: the broker only knows the consumer rejected it and does not parse payloads itself.

## 14. Spring AMQP: Error Classification, Bounded Retries, and Quarantine

Spring AMQP processes messages through `@RabbitListener` and listener containers. **Do not assume** throwing an exception will automatically send a message to the DLQ: `defaultRequeueRejected` defaults to `true` in many listener container configurations, which can requeue forever without a recovery policy.

### 14.1 Approach 1: Permanent Exception → Reject Without Requeue

With `AcknowledgeMode.AUTO`, the container ACKs after the listener succeeds (per configuration) and rejects/NACKs when the listener throws an exception. Spring provides `AmqpRejectAndDontRequeueException` to request **no requeue**:

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PoisonListener {

    private final EventValidator validator;
    private final TransactionalJobService jobs;

    public PoisonListener(
            EventValidator validator,
            TransactionalJobService jobs) {

        this.validator = validator;
        this.jobs = jobs;
    }

    @RabbitListener(
            queues = "lab.poison.007.spring.work.q",
            containerFactory = "poisonListenerFactory")
    public void onMessage(byte[] body) {

        final Event event;

        try {
            event = validator.validate(body);
        } catch (InvalidPayloadException permanent) {
            throw new AmqpRejectAndDontRequeueException(
                    "INVALID_PAYLOAD", permanent);
        }

        // jobs is a SEPARATE bean using a @Transactional proxy.
        // Transaction COMMITs before the method returns.
        jobs.commitOnce(event);
    }
}
```

In this snippet, `EventValidator`, `InvalidPayloadException`, `Event`, and `TransactionalJobService` are **application-defined types** that must be explicitly implemented in a real project. `TransactionalJobService.commitOnce` must write the inbox marker and business effect in the same transaction, without self-invocation within the same bean bypassing Spring transaction advice.

Without retry advice, `AmqpRejectAndDontRequeueException` triggers `basic.reject(requeue=false)` so the source DLX routes the message to quarantine. If **retry advice wraps the listener**, how the interceptor classifies exceptions determines whether permanent exceptions are retried a few times before rejection; do not assume this special exception bypasses every retry interceptor.

### 14.2 Approach 2: Bounded Retries Followed by Final REJECT

Example listener container using a Spring Retry interceptor with **3 max attempts** (one initial attempt plus retries per policy). Once exhausted, `RejectAndDontRequeueRecoverer` rejects without requeue:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.interceptor.RetryOperationsInterceptor;

@Configuration
public class PoisonConsumerConfig {

    @Bean("boundedPoisonRetry")
    RetryOperationsInterceptor boundedPoisonRetry() {
        return RetryInterceptorBuilder.stateless()
                .maxAttempts(3)
                .backOffOptions(250, 2.0, 1000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
    }

    @Bean("poisonListenerFactory")
    SimpleRabbitListenerContainerFactory poisonFactory(
            ConnectionFactory connectionFactory,
            RetryOperationsInterceptor boundedPoisonRetry) {

        SimpleRabbitListenerContainerFactory f =
                new SimpleRabbitListenerContainerFactory();

        f.setConnectionFactory(connectionFactory);
        f.setAcknowledgeMode(AcknowledgeMode.AUTO);
        f.setPrefetchCount(5);

        // Fallback: if the listener ultimately fails,
        // do not requeue the message in an endless loop by default.
        f.setDefaultRequeueRejected(false);

        // Short, bounded retries inside the consumer thread.
        f.setAdviceChain(boundedPoisonRetry);
        return f;
    }
}
```

**Key considerations when choosing Spring Retry:**

- `maxAttempts(3)` means at most three listener invocations in one recovery cycle in this example; this is **short in-process retry**, not three delayed broker redeliveries.
- `backOffOptions(250,2.0,1000)` specifies delays in milliseconds between attempts; it **blocks the consumer thread**, making it unsuitable for long outages or thousands of concurrently failing messages.
- `RejectAndDontRequeueRecoverer` sends exhausted messages to the **broker DLX/quarantine** if the source DLX topology is valid.
- If no recoverer is configured, the default recoverer may **log and consume** the failed message; check your actual framework version and configuration.
- This builder example also retries permanent exceptions unless an exception classifier is configured. In production, classify/skip retries for `InvalidPayloadException`, or run validation before the retryable business layer and manage retry policy separately.
- When transactions span outside the callback and need rollback/retry keyed by message identity, consider **stateful retry** with a stable message ID requirement. Do not default to stateless for every transaction context.
- If using `AcknowledgeMode.MANUAL` instead of AUTO, application code must **explicitly ACK/NACK/REJECT each delivery**; test recoverer/container behavior separately rather than assuming automatic settlement like AUTO.

### 14.3 `RepublishMessageRecoverer` Is Not the Same as Broker DLX

Spring AMQP provides `RepublishMessageRecoverer` so an **application publisher sends a copy** to an error exchange after retries are exhausted. It can attach error and original routing metadata. However:

- The broker does not necessarily populate `x-death` for **application-republished** messages the way it does for broker dead-lettering.
- Once the recoverer succeeds, the container normally **ACKs the source delivery** rather than issuing a broker `reject(false)` as on the DLX path.
- If the error publish fails or its confirm outcome is UNKNOWN, message loss or duplication can occur unless designed carefully.
- When confirms are required, consider `RepublishMessageRecovererWithConfirms` and correlated publisher confirms/returns per your Spring AMQP version.
- Do not copy large stack traces or secrets into oversized headers; traces can leak PII/bodies and exceed frame limits.

Choose **broker DLX** when you want `x-death` and server-side routing; choose **application republish** when you need enriched incident metadata or custom exchange routing and have safely handled publisher confirms and ACKs.

### 14.4 Spring Topology for Source and Quarantine

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PoisonTopologyConfig {

    static final String DLX =
            "lab.poison.007.spring.quarantine.dlx";
    static final String DLQ =
            "lab.poison.007.spring.quarantine.q";
    static final String WORK =
            "lab.poison.007.spring.work.q";

    @Bean
    DirectExchange springQuarantineDlx() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue springQuarantineQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding quarantineBinding(
            Queue springQuarantineQueue,
            DirectExchange springQuarantineDlx) {

        return BindingBuilder
                .bind(springQuarantineQueue)
                .to(springQuarantineDlx)
                .with("quarantine");
    }

    @Bean
    Queue springWorkQueue() {
        return QueueBuilder.durable(WORK)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("quarantine")
                .build();
    }
}
```

`RabbitAdmin`/`AmqpAdmin` can declare these beans when the app is configured for auto-declaration and holds appropriate permissions. Do not deploy different apps declaring the same queue name with differing attributes; this can cause `406 PRECONDITION_FAILED`. In production, prefer **RabbitMQ policies** for DLX so changes can be applied dynamically without hardcoded x-arguments hindering migration.

## 15. Observing Poison/Quarantine: UI, CLI, HTTP API

### 15.1 Management UI

In the RabbitMQ Management UI (usually `http://127.0.0.1:15672`), select **Queues and Streams**, choose the right vhost, and open `lab.poison.007.work.q` and `lab.poison.007.quarantine.q`.

| What to Check | Meaning |
|---|---|
| Queue type | Classic vs. quorum; delivery-limit and poison counting depend on version. |
| Source arguments/policy | Are `dead-letter-exchange` and `dead-letter-routing-key` valid? |
| Ready / Unacked / Total | Source backlog, in-flight deliveries, and quarantine backlog. |
| Publish / deliver / ack / redeliver rates | Detect hot loops and degraded consumer throughput. |
| Quarantine Ready / oldest age | Rate of poison generation and unresolved age. |
| DLX exchange bindings | Does direct key `quarantine` route to the right DLQ? |
| Quorum delivery limit | Failure attempt threshold and dead-letter policy. |
| Quorum delayed retries (4.3+) | Delayed message counts/backoff state and consumer impact. |

**Do not confuse `quarantine Ready=0` with “no poison”**: a DLQ consumer may have pulled messages into Unacked, an operator may have ACKed them, messages may have expired/hit a limit, or routing may have failed.

### 15.2 CLI on the Test Broker/Vhost

```bash
rabbitmqctl version

rabbitmqctl list_queues -p / \
  name type arguments policy messages_ready \
  messages_unacknowledged messages consumers

rabbitmqctl list_exchanges -p / name type durable

rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key

rabbitmqctl list_policies -p /
rabbitmqctl list_operator_policies -p /
```

CLI fields can differ across versions. If the broker runs inside a Docker container named `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged messages
```

**Consumers=0** is normal when the lab code uses one-shot `basicGet`; this API does not create a long-lived `basic.consume` subscription.

### 15.3 Management HTTP API

Vhost `/` must be URL-encoded as `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.poison.007.work.q"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.poison.007.quarantine.q"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/policies/%2F"
```

Abbreviated **sample response, not a live snapshot**:

```json
{
  "name": "lab.poison.007.quarantine.q",
  "vhost": "/",
  "type": "classic",
  "messages_ready": 2,
  "messages_unacknowledged": 0,
  "messages": 2,
  "consumers": 0
}
```

To inspect message headers, use the `review-quarantine` consumer in a **dedicated lab**, or an observability tool approved by operations. The Management API `/api/queues/.../get` endpoint is a **GET message operation** even though its HTTP method is POST; depending on parameters, it can requeue/ACK/delete or alter delivery state and is **not a read-only query**. Never call it casually to “peek” a production DLQ.

### 15.4 Four Layers of Evidence

1. **Producer**: event ID, schema version, publish confirm ACK/NACK/UNKNOWN, routing key.
2. **Consumer**: error code, exception class (without leaking PII), transaction outcome, ACK/NACK/REJECT, `redelivered` flag.
3. **Broker**: source queue Ready/Unacked, DLX/target binding, `x-death`, quorum `delivery-count`/`acquired-count`, and broker version.
4. **Business/incident**: inbox/business record, remediation owner, correction version, redrive approval, and SLA.

**RabbitMQ does not know Java exception root causes**: `x-death.reason=rejected` only states the consumer rejected the message, not whether it was due to schema 99, invalid DB state, or a business rule.

## 16. Operational Metrics and Alerts

| Recommended Metric | What It Detects |
|---|---|
| `quarantine_ready_total` / `quarantine_unacked_total` | Unprocessed backlog in the DLQ. |
| `quarantine_oldest_age_seconds` | Quarantined messages older than the incident SLA. |
| `poison_classification_total{error_code}` | Spike in JSON/schema/collision failures by error type. |
| `source_redelivery_rate` | Requeue hot loops or consumer crashes. |
| `consumer_permanent_reject_total` | Rate of permanently failing messages. |
| `consumer_transient_retry_total` | DB/API outages and retry budget consumption. |
| `consumer_retry_budget_exhausted_total` | Failures not recovering within budget. |
| `quorum_delivery_limit_deadletter_total` | Broker dead-lettering upon exceeding limit. |
| `quarantine_redrive_attempt_total` | Volume of controlled replay traffic. |
| `quarantine_redrive_unknown_total` | Redrive publishes with UNKNOWN outcome requiring reconciliation. |
| `consumer_duplicate_suppressed_total` | Valid duplicates caught by inbox dedupe. |
| `consumer_event_id_collision_total` | Integrity issues requiring urgent investigation. |
| `source_oldest_ready_age_seconds` | Source queue stalls not yet producing DLQ poison. |
| `dlx_transfer_error_total` / broker logs | Missing DLX, unroutable messages, target rejection/unavailability. |
| `dlq_bytes` / node disk alarms | Quarantine retention and capacity risks. |

These metric names are **naming suggestions for exporters/applications**; RabbitMQ does not emit all of them natively. Avoid high-cardinality labels like event ID or trace ID; use structured logs/traces with proper retention and access controls.

### 16.1 Example Alert Thresholds

- **Critical:** any `EVENT_ID_COLLISION` or security-critical message quarantined.
- **Warning:** `quarantine_ready_total` rising continuously for 15 minutes or `poison_rate` exceeding baseline.
- **SLA:** `quarantine_oldest_age_seconds` exceeding the owning team's resolution deadline.
- **Source:** sharp rise in redelivery rate, drop in consumer ACK rate, and concurrent spike in DB errors.
- **Quorum:** jump in `delivery_limit` dead letters after a rollout/restart, especially with high prefetch.

Thresholds and windows must reflect real workloads and business SLOs. Do not treat raw DLQ count as the only signal: 1 integrity-failed payment message can matter far more than 100 droppable telemetry samples.

## 17. Runbook for Investigating a Poison Message

### 17.1 Identification and Isolation

1. **Verify vhost/source/queue type**; capture Ready/Unacked/Total, dead-letter rates, and DLQ backlog.
2. Check recent deploys, schema changes, producer/consumer versions, database migrations, and broker upgrades.
3. Separate **message-specific** failures from widespread outages: if 90% of valid messages also fail because the DB is down, that is not 90% poison.
4. Record event ID, error code, first/last seen timestamps, retry counters with clear semantics, and message age.
5. Verify DLQ capacity, proper routing/bindings, and that no automated consumer is deleting evidence.

### 17.2 Non-Destructive Forensic Collection

- Prefer logs/traces, Management queue metadata, and sanitized incident records.
- If inspecting raw bodies, use restricted permissions, isolated environments, and masking; avoid printing tokens/PII to shared terminals.
- Record SHA-256/payload hashes for comparison; do not mistake hashing for data encryption.
- Check `x-death.reason`: `rejected` usually indicates a consumer decision; `expired`, `maxlen`, and `delivery_limit` may point to configuration or load issues.
- On quorum 4.3, compare `x-acquired-count` and `x-delivery-count`; do not assume `basicNack(requeue=true)` consumed the delivery limit.
- **Never** call `basicGet(queue,true)` to “take a look,” because `autoAck` deletes the message from quarantine.

### 17.3 Classification and Root-Cause Fix

| Finding | Action Before Redrive |
|---|---|
| Schema mismatch | Upgrade consumer, fix producer/backward compatibility, add contract tests. |
| JSON malformed | Fix serialization/encoding, consider issuing an audited corrected event. |
| Event ID collision | Investigate producer identity/idempotency; do not overwrite existing jobs. |
| DB deadlock | Improve transactions/isolation/lock ordering, add bounded retry. |
| Downstream outage | Restore capacity, rate limit, backoff, and circuit breaker. |
| Unknown external outcome | Reconcile provider status/idempotency key to prevent duplicate side effects. |
| Delivery limit after restart | Inspect consumer prefetch and channel shutdowns; do not assume payloads are bad. |
| Missing DLX/wrong binding | Fix topology and alerts first; assess messages lost under at-most-once. |

### 17.4 Closing the Incident

Close the incident record with root cause, affected count, remaining DLQ backlog, the **redrive/discard/retain** decision, approver, patched version, and consumer commit/dedupe evidence. Compensation tasks may be required if messages were lost and cannot be replayed from a publisher outbox or source of truth.

**Never automatically “succeed” every poison message by ACKing inside the work consumer.** Dropping an event must involve domain owner approval and auditing—especially for payments, inventory, audits, and legal notifications.

## 18. Safe Redrive: Moving Messages from Quarantine Back to Source

A typical replay workflow:

```mermaid
flowchart LR
    Q[("Quarantine DLQ")] --> R["Redrive worker\napproval + budget"]
    R --> P["Publish corrected/original event\npublisher confirms + mandatory"]
    P --> W[("Work queue")]
    P -->|"Confirmed and valid route"| A["ACK DLQ delivery"]
    P -->|"NACK/timeout/UNKNOWN"| U["Keep in DLQ or durable unknown state\nreconcile then retry"]
    W --> C["Idempotent consumer"]
```

### 18.1 Mandatory Steps

1. Know **why the message failed**; if code/schema is still unfixed, immediate redrive only starts another poison cycle.
2. Distinguish **replaying the original event** from **modifying the payload**. If changing meaning, do not silently reuse the old event ID while the system dedupes by raw hash; define a clear contract for a corrected event ID/version linked to the old incident.
3. Check whether the business DB already processed the event; an inbox unique constraint guards side effects during replay.
4. Publish to the proper exchange/routing key/new queue with publisher confirms + mandatory returns enabled.
5. **Only ACK the DLQ delivery after the redrive publish is durably handed off**; a timeout is an UNKNOWN outcome, not proof that the publish failed.
6. If a confirm is lost even though the source accepted the message, the next redrive can create a duplicate; the consumer must be idempotent.
7. Limit redrive rate, concurrency, and retry budget while monitoring downstream capacity.
8. Audit the operator, ticket, original message ID, any new/corrected event ID, timestamp, outcome, and pending count.

### 18.2 Common Pitfall

```java
// WRONG: deletes DLQ delivery before knowing the source received it.
channel.basicAck(dlqTag, false);
publisher.basicPublish(
        "", "work.queue", props, body);
```

If publishing fails after ACKing the DLQ, the message is lost from quarantine. Reverse the order with proper control and handle confirmed/unknown outcomes. However, **publishing first then ACKing the DLQ still does not form an atomic transaction** across both steps; consumer deduplication remains mandatory.

### 18.3 Do Not Republish Spoofing `x-death`

`x-death` is broker-managed dead-letter metadata; newer RabbitMQ versions restrict or disallow client-supplied `x-*` headers under protective rules. When redriving, do not copy broker history headers as a reliable retry budget or manually edit counts. Use **application retry metadata** and a separate audit record, ensuring no sensitive details leak from exception stack traces.

### 18.4 When NOT to Redrive

- The message has passed its business deadline and replaying it would cause wrong effects (e.g., expired coupon, already-refunded transaction).
- Malicious payload or PII violates retention/security policy.
- Consumers have not yet been upgraded to understand the schema.
- Downstream systems are still overloaded or in outage.
- Event ID collisions or unknown outcomes remain unreconciled.
- No business owner has approved an action that can trigger side effects.

Redrive is not the end goal; the goal is to **bring the system into a correct state** with evidence that work was completed, compensated, or discarded on an informed decision.

## 19. Diagnosing Difficult Scenarios

| Symptom | Possible Cause | Proper Action |
|---|---|---|
| Single message delivered repeatedly per second | Immediate `basicNack(requeue=true)` with no backoff. | Classify errors; pause consumption during outages; use delayed retry/budget. |
| Quarantine spikes right after deploy | Incompatible schema/version/validator, buggy producer rollout. | Compare producer/consumer versions, contract tests, incident remediation. |
| Quarantine Ready stays flat despite consumer rejections | Missing DLX/binding, ineffective source policy, target being consumed. | Check source args/policy, exchange/binding, DLQ Ready+Unacked. |
| `x-death.reason=expired` called poison by everyone | Message TTL expired, not a parse error. | Inspect TTL/queue age and business deadlines. |
| `x-death.reason=maxlen` | Queue length overflow, not necessarily a consumer bug. | Review capacity/overflow policy, ingress throttle, confirm outcomes. |
| Quorum 4.0–4.2 message enters DLQ after several `basicNack(true)` calls | Requeues count toward delivery-count under legacy semantics. | Check broker version and `delivery-limit`. |
| Quorum 4.3 poison never reaches `delivery-limit` on `basicNack(true)` | NACK return does not mark failure in 4.3. | Choose `basicReject(true)` if broker should count failures, or `reject(false)` if known permanent; add app budget. |
| Quorum 4.3 `x-acquired-count` high, `x-delivery-count` low | Multiple acquisitions/returns not counted as failed deliveries. | Do not assume message was never assigned; inspect outcome policy. |
| `delivery_limit` hits right after repeated consumer crashes | Unacked deliveries can be requeued/counted as a batch; not all are necessarily poison. | Check prefetch and shutdown/failover logs before classifying. |
| One event ID has two messages in quarantine | Producer retry/republish or source dead-letter duplicates. | Compare payload hash, `x-death`, event ID, and broker confirms. |
| Committed event ID reprocessed by consumer | Missing inbox/unique key or lost ACK. | Atomic unique marker + business transaction; ACK after dedupe. |
| Job created yet message quarantined as poison | Catch-all caught an exception after DB commit and rejected. | Verify DB outcome before rejecting; handle COMMIT→ACK window properly. |
| Quarantine holds malformed message without error code | Broker `x-death` only logs technical reason; app didn't log error code. | Emit structured logs/incident records with sanitized error code. |
| All valid messages rejected after DB outage | Retry budget/circuit breaker failed to separate outage from permanent. | Shed load, backoff, recover; don't turn DLQ into an outage dumping ground. |
| `basicAck`/`basicReject` closes channel with `406` | Wrong delivery tag/channel or double settlement. | Settle on exact owning channel/tag with `multiple=false` per message. |
| Reading DLQ with `basicGet` makes message vanish | Likely used `autoAck=true` or mistakenly ACKed. | Enforce policy-based forensic reads, avoid `autoAck`, audit actions. |
| Spring listener throws and spins forever | `defaultRequeueRejected=true` or missing retry recoverer. | Add classification, bounded retry, and reject-without-requeue. |
| Spring retries exhausted yet broker DLQ is empty | Recoverer **logs and discards** or `RepublishMessageRecoverer` ACKs source and routes to app error exchange, not broker DLX. | Check recoverer, error exchange/target, confirms, and post-exhaustion behavior. |
| DLQ retains messages endlessly, disk alarm fires | Missing retention, ownership, capacity, or oldest-age alerts. | Set retention policy, triage SLA, decision audit, and capacity. |
| Quorum source pending dead letters grow | At-least-once DLX target not confirming, full, or lost quorum. | Restore target and bindings; do not switch strategy and drop pending items. |
| Quarantine contains PII/credentials | Logging/body retention exceeds security policy. | Redact, restrict access, enforce TLS, retention, and incident data handling. |
| Redrive causes double-charge or duplicate email | Unknown external outcome or retry with new operation ID. | Stable idempotency key, provider status query, reconciliation/saga. |
| Redriven event goes straight back to quarantine | Root cause unfixed or corrected event with old ID collided. | Stop batch, verify schema/contract and identity mapping. |

### 19.1 Decision Tree for Sudden Quarantine Growth

```mermaid
flowchart TD
    A["Quarantine depth/rate spikes"] --> B{"x-death.reason?"}
    B -->|"rejected"| C{"Application error code?"}
    C -->|"INVALID_JSON / SCHEMA"| D["Producer/consumer contract\nfix + canary"]
    C -->|"DB / 503 / timeout"| E["Outage/transient\nbackoff + circuit breaker"]
    C -->|"EVENT_ID_COLLISION"| F["Integrity incident\nreconcile before redrive"]
    B -->|"delivery_limit"| G["Broker version\nprefetch + failure counters"]
    B -->|"expired"| H["TTL + backlog age\nbusiness deadline"]
    B -->|"maxlen"| I["Queue limit + overflow\ncapacity and load shedding"]
```

**Classify using both broker reason and application error.** `rejected` does not necessarily mean malformed payload; the consumer may reject a transient error after exhausting its retry budget.

## 20. Design and Implementation Checklist

### 20.1 Consumer Correctness

- [ ] Clear classification into permanent, transient, and unknown; never catch-all and requeue forever.
- [ ] Validate syntax/schema/required fields and payload size limits before side effects.
- [ ] Assign stable message ID/event ID by contract, never relying on delivery tags.
- [ ] Use consumer manual ACK (or properly configured Spring AUTO) after **transaction commit**.
- [ ] Write inbox marker and business effect in the same transaction, guarded by a unique constraint.
- [ ] Dedupe and ACK duplicates with the same event ID and payload without creating duplicate jobs.
- [ ] Investigate integrity on same ID/different payload; never overwrite a committed job.
- [ ] Never ACK or REJECT as poison when database commit outcome is unknown.
- [ ] Transient retries have **budget, backoff/jitter, timeout**, and breaker/pause on widespread outage.
- [ ] Never hot-loop `basicNack(...,true)` without bounds.
- [ ] Use the exact owning channel and delivery tag for ACK/NACK/REJECT.

### 20.2 RabbitMQ Topology

- [ ] DLX **exchange** exists before any message is rejected; DLQ target/binding are valid.
- [ ] Source queue defines `dead-letter-exchange` via policy or proper `x-dead-letter-*` arguments.
- [ ] Policy regex matches only the intended vhost/queue, never accidentally applying `.*` to production.
- [ ] Least-privilege permissions granted for configure/read source, write DLX, and DLQ access.
- [ ] Actual queue type and RabbitMQ broker version are known, not just client library version.
- [ ] Default quorum `delivery-limit` of 20 (since 4.0) is factored into quarantine design.
- [ ] On quorum 4.3, `basicNack(requeue=true)` does not consume `delivery-limit` as in 4.2; test `basicReject(true)` separately.
- [ ] Quorum at-least-once DLX has `overflow=reject-publish`, feature prerequisites, and target capacity.
- [ ] Do not switch at-least-once → at-most-once or overflow to `drop-head` while pending items exist without risk assessment.
- [ ] Retry/DLX routing does not form an infinite forwarding cycle among source, retry, and quarantine.
- [ ] Quarantine has retention and storage protection, without auto-purging unreviewed messages.

### 20.3 Monitoring, Incident Response, and Security

- [ ] Broker metrics cover Ready/Unacked, redeliveries, quarantine depth, oldest age, and dead-letter reasons.
- [ ] Structured logs record event ID, error code, schema version, consumer version, and commit outcome.
- [ ] Never log raw PII, tokens, passwords, or full exception stack traces into shared logs.
- [ ] Quarantine read/replay actions have separate permissions and auditing.
- [ ] Investigation tooling does not auto-ACK/delete messages via `basicGet(autoAck=true)`.
- [ ] Incident ownership and triage SLAs exist for critical messages.
- [ ] Redrive includes approvals, publisher confirms, stable IDs, idempotency, throttling, and rollback.
- [ ] Fault-injection tests cover DB down, malformed JSON, unsupported schema, lost ACK, unavailable DLX target, and broker failover.
- [ ] Integration tests run against the real queue type/version before broker upgrades or Spring retry policy changes.

## 21. Hands-On Exercises and PASS Criteria

### Exercise A — Identifying Poison vs. Transient Errors

Classify six events: invalid JSON; schema 99; DB deadlock; external timeout after payment; committed duplicate with same ID/body; same ID with different payload.

Choose **ACK, REJECT(false), delayed retry, or reconcile** for each case and explain why. Write a table mapping error code and owner.

**PASS:** not all exceptions are treated as poison; valid duplicates create no second business effect.

### Exercise B — Isolating Two Kinds of Poison Messages

1. Run `setup`.
2. `publish malformed evt-homework-bad-001 test`.
3. `receive-one` → work Ready decreases, quarantine increases.
4. `publish unsupported evt-homework-schema-001 job-001`.
5. `receive-one` → another message is quarantined.
6. Run `review-quarantine` on the synthetic messages and inspect `x-first-death-reason`/queue.
7. Confirm the DLX exchange/binding in the Management UI or CLI.

**PASS:** quarantined messages preserve event IDs with reason `rejected`, and H2 has zero business jobs from both events.

### Exercise C — Not Blocking the Consumer During Transient DB Errors

1. Publish `valid evt-homework-db-001 job-db-001`.
2. Run one `receive-one` with `LAB_SIMULATE_DB_DOWN=true`.
3. Verify work Ready, quarantine did not increase, and H2 has no job yet.
4. Unset the simulation variable and run `receive-one` again.
5. Prove the job committed exactly once.

**PASS:** retry does not hot-loop and succeeds once the outage ends; propose a delayed retry policy for production.

### Exercise D — Dedupe and Integrity

1. Publish `valid evt-homework-ok-001 job-ok-001` and receive once.
2. Publish the **exact same** payload and receive again.
3. Publish the same ID with `jobId=job-DIFFERENT` and receive again.
4. Compare `business_jobs`, `processed_events`, and quarantine.
5. Explain why payload conflicts must not be ACKed as duplicates.

**PASS:** business job remains singular, identical duplicate is ACKed, and collision is quarantined.

### Exercise E — Quorum 4.2 vs. 4.3

On the **corresponding lab broker** (never on production):

1. Identify the default quorum `delivery-limit` since RabbitMQ 4.0.
2. Describe how `basicNack(tag,false,true)` is counted in 4.2.
3. Describe the change in 4.3 and distinguish `x-acquired-count` from `x-delivery-count`.
4. Choose how to handle messages already known to be permanently invalid.
5. Apply `delivery-limit=3` and DLX to a **dedicated lab quorum queue**; discuss how high prefetch can cause multiple messages to hit the limit together after crashes.
6. Test the 4.3 delayed retry policy only if your version supports it.

**PASS:** never claim `basicNack(true)` in quorum 4.3 will automatically move poison messages to the DLQ after 20 deliveries.

### Exercise F — Forensics and Security

A quarantined message has `x-death.reason=rejected`, an event ID, and a full user profile including email and access token in the body.

Design:

- Who is authorized to read the message body vs. metadata only.
- How to record a sanitized error record, payload hash, and retention SLA.
- How to triage without printing raw tokens to shared logs.
- When a security incident is warranted separately from a business poison incident.
- How to audit review/redrive actions and handle messages past retention.

**PASS:** forensics expose no secrets and do not destroy evidence before an authorized decision.

### Exercise G — Lossless, Duplicate-Safe Redrive

Quarantine holds 500 events; the root cause is fixed. Write redrive pseudocode:

1. Select a small approved batch.
2. Verify whether each event is unprocessed or already business-deduped.
3. Republish to the correct route with confirms and mandatory returns enabled.
4. Only on publish ACK and valid routing, ACK the DLQ delivery.
5. On NACK/timeout/UNKNOWN, hold an investigative state and retry with a stable event ID.
6. Rate-limit to downstream capacity; audit PASS/FAIL.

**PASS:** never ACK the DLQ before publishing, never assume a publisher confirm timeout guarantees message loss, and never promise exactly-once across two systems.

### Exercise H — Post-Upgrade Incident

After upgrading quorum queues from 4.2 → 4.3, `delivery_limit` dead letters drop sharply while redeliveries surge. Workers routinely emit `basicNack(requeue=true)` during DB outages.

Requirements:

- Explain the `delivery-count` change starting in 4.3.
- Identify why poison messages can now loop longer than before.
- Choose a combination of consumer pause, circuit breaker, delayed retry, and bounded budget.
- Propose metrics and regression tests.
- Document a rollback/forward-fix plan to protect uptime.

**PASS:** version-accurate explanation, and never “fix” it by raising `delivery-limit` indefinitely.

### Acceptance Report Template

```text
Timestamp:
RabbitMQ version, queue type, node/vhost:
Source queue / DLX / quarantine queue:
Source DLX arguments / regular policy / operator policy:
Bindings and routing key:
Event ID / message ID / schema version:
Publisher confirm/return outcome:
Classification errorCode:
Consumer action (ACK / REJECT(false) / NACK(true)):
DB transaction outcome / inbox marker:
Ready/Unacked/Total before:
Ready/Unacked/Total after:
Quarantine count / oldest age:
x-death queue/reason/count:
Quorum x-delivery-count / x-acquired-count (if applicable):
Application retry count / retry budget:
Payload hash / sanitized error record present?:
Needs redrive? owner, approval, deadline:
CLI/UI/API/logs evidence:
PASS/FAIL and uncertainties:
```

## 22. Self-Check Questions

1. What is a poison message?
2. Why is a database timeout insufficient to conclude a message is poison?
3. Should JSON parse errors be hot-requeued indefinitely?
4. How can a `schemaVersion=99` error be handled?
5. Why can one broken message slow down valid messages?
6. How does a quarantine queue differ from a retry queue?
7. Is a DLX an exchange or a special queue type?
8. What does `basicAck(tag,false)` do?
9. Does `basicReject(tag,false)` requeue the message?
10. Does `basicNack(tag,false,true)` dead-letter immediately?
11. What is the parameter order of `multiple` and `requeue` in `basicNack`?
12. Why should a consumer ACK after DB commit?
13. What risk arises if COMMIT succeeds but ACK is lost?
14. How must the inbox marker be scoped transactionally relative to the business effect?
15. Can a delivery tag serve as a business event ID?
16. What should the consumer do when an already-processed event ID/body arrives?
17. What should happen when the same event ID arrives with a different body meaning?
18. Does `x-death.reason=rejected` prove the JSON was malformed?
19. Does `x-death.reason=expired` prove the message is poison?
20. Does `x-death.count` count every `basicNack(true)` call?
21. Does `redelivered=false` prove the producer never published a duplicate event?
22. Since which version do quorum queues have a default `delivery-limit=20`?
23. Does quorum 4.2 count `basicNack(requeue=true)` toward the limit?
24. Does quorum 4.3 count `basicNack(requeue=true)` toward the failed-delivery count?
25. Which new header in quorum 4.3 tracks how many times a message was assigned to a consumer?
26. How does `x-delivery-count` differ from `x-acquired-count`?
27. In quorum 4.3, which call should be considered to mark a failure when requeuing?
28. When a message is known to be permanently invalid, how do you move it straight to quarantine?
29. What can happen if a quorum queue exceeds `delivery-limit` with no DLX?
30. Does quorum 4.3 support native delayed retry?
31. Does a default DLX guarantee at-least-once transfer?
32. Which `overflow` mode is normally required for quorum at-least-once DLX?
33. Can at-least-once DLX create duplicates?
34. What happens if a DLX exchange exists without a binding to quarantine?
35. Why is `basicGet(queue,true)` dangerous when investigating a DLQ?
36. Is Spring `AcknowledgeMode.AUTO` equivalent to Java Client `autoAck=true`?
37. Are `RejectAndDontRequeueRecoverer` and `RepublishMessageRecoverer` identical?
38. Can a short-wait stateless retry interceptor resolve a 3-hour DB outage?
39. Why shouldn't you manually copy `x-death` to act as an application retry counter?
40. How must redrive handle a publisher confirm timeout?
41. Can redrive produce duplicates if a confirm is lost?
42. When must you stop redrive and re-investigate?
43. Should a DLQ store PII payloads long-term?
44. Which metric detects a poison loop, and which detects a quarantine backlog?
45. Why might a `delivery_limit` message not necessarily have a broken payload?
46. Does an empty queue prove all business effects completed?

**Suggested answers:** (1) A message that repeatedly causes consumer failures and cannot be processed under the current contract. (2) It is a transient error. (3) No. (4) Quarantine it and fix compatibility/producer/consumer before replay. (5) Occupies consumer slots and causes hot redelivery. (6) Retry queues delay re-attempts; quarantine holds messages for investigation. (7) An exchange. (8) Completes the delivery. (9) No. (10) Not immediately; it requeues. (11) `(tag,multiple,requeue)`. (12) Prevents losing business work. (13) Redelivery, requiring idempotency. (14) In the same transaction. (15) No, tags are channel-scoped. (16) Dedupe and ACK. (17) Integrity quarantine. (18) No, it only indicates consumer rejection. (19) No, TTL expired. (20) No. (21) No. (22) 4.0. (23) Yes. (24) No. (25) `x-acquired-count`. (26) Acquired assignments vs. failed deliveries. (27) `basicReject(tag,true)` under 4.3 semantics. (28) `basicReject(tag,false)` with a valid DLX. (29) Message drop/loss. (30) Yes, 4.3+. (31) Not by default. (32) `reject-publish` along with its prerequisites. (33) Yes. (34) Unroutable dead letters can be lost. (35) AutoAck deletes the delivery. (36) No. (37) No: broker DLX vs. app republish. (38) Unsuitable; requires async delay/pause. (39) The broker owns dead-letter history; apps should maintain their own counter. (40) UNKNOWN; reconcile/retry idempotently. (41) Yes. (42) Root cause persists, collisions occur, or downstream overloads. (43) Only under strict retention and security controls. (44) Redelivery rate vs. DLQ depth/oldest age. (45) Crashes/high prefetch can trigger group requeues. (46) No; there can still be Unacked items, outbox backlog, or dropped/lost messages.

## 23. References

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — poison message handling, `x-delivery-count`, `x-acquired-count`, delivery limit, delayed retry since 4.3, and at-least-once dead-lettering.
- [RabbitMQ — Quorum Queues 4.2](https://www.rabbitmq.com/docs/4.2/quorum-queues) — delivery-limit and requeue semantics prior to 4.3 changes.
- [RabbitMQ — 4.3 Release Highlights (2026-04-23)](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release) — acquired/delivery counters and unlimited returns via NACK.
- [RabbitMQ — 4.0 Quorum Queue Features](https://www.rabbitmq.com/blog/2024/08/28/quorum-queues-in-4.0) — default delivery-limit 20 and why a DLX should be configured.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — `rejected`, `expired`, `maxlen`, `delivery_limit`, DLX policy/arguments, `x-death`, and routing.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — consumer ACK/NACK/REJECT, redelivery, requeue loops, and publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — Unacked in-flight limits and consumer capacity.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength) — overflow and loss risk, not to be confused with poison.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl) — expiry does not by itself prove poison.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies) — `delivery-limit`/DLX and operator/regular policy precedence.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — queue metrics, incidents, broker alarms.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — `basicGet`, delivery tags, ACK/NACK, queue/exchange declaration.
- [Spring AMQP — Resilience and Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html) — bounded retry, stateful/stateless, `RejectAndDontRequeueRecoverer`, `RepublishMessageRecovererWithConfirms`, and recovery.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html) — `AmqpRejectAndDontRequeueException` and container error handling.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — atomic inbox dedupe during redelivery/replay.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox) — ensuring publishers do not lose events when broker outcomes are uncertain.

> **Takeaway:** **Poison messages must be quarantined and investigated, not hot-requeued infinitely.** Separate permanent errors from transient failures and unknown outcomes; ACK after commit, record an idempotent inbox entry, reject permanent failures with `requeue=false` to a **validly bound quarantine DLX/DLQ**, and monitor `x-death`, error codes, and oldest age. On quorum queues, **RabbitMQ 4.3 changes how `basicNack(requeue=true)` is counted compared to 4.0–4.2**, so never blindly rely on `delivery-limit` to stop a poison loop. Only redrive after fixing the root cause, with publisher confirms, stable IDs, auditing, and duplicate handling.
