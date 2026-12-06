# Idempotency for Payments, Notifications, and Side Effects

In RabbitMQ, a message can arrive at a consumer **multiple times** even though the publisher only intends to perform a single business operation. This can happen when a consumer writes to the database but fails to send `basicAck` in time, a publisher retries after a publisher-confirm timeout, an outbox relay restarts, or an operator re-drives messages from a dead-letter queue (DLQ). If the message represents actions such as **charging money**, **sending an email/SMS**, **deducting inventory**, **issuing a voucher**, **calling a webhook**, or **writing data to another service**, uncontrolled reprocessing can cause hard-to-reverse consequences.

The concept of **idempotency** describes the ability to repeat *the same logical operation* without **duplicating the observable business outcome**. It is an application-level contract, not a feature automatically enabled by RabbitMQ through `durable`, `persistent`, publisher confirms, consumer acknowledgements, or quorum queues.

This lesson belongs to the **Business Consistency** chapter in the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module: implementing asynchronous messaging with exchanges, queues, bindings, and routing via Java or Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations. The focus here is *business side effects* when RabbitMQ and external systems do not share a single transaction.

> **Governing principle:** Every critical operation must have a **stable identity**, a **definition of what “once” means**, **barriers against concurrent execution**, a **result verification mechanism**, and a **recovery path for ambiguous states**. Only mark a message as processed after proving that the business effect is complete, or after transferring responsibility to a durable state capable of recovery.

## 1. What is a side effect and why can retries be harmful?

In an asynchronous application, a **side effect** is a change with impact beyond pure computation: writing to a database, charging money, sending an email, pushing an SMS, dispatching a webhook, updating inventory, creating a shipping order, or calling a partner API.

Example:

```text
Event: OrderPaid(orderId=order-42)

Consumer Billing:
  createInvoice(order-42)

Consumer Notifications:
  sendEmail("Payment succeeded", order-42)

Consumer Loyalty:
  grantRewardPoints(order-42)
```

If an event is processed twice:

- Billing may create **two invoices** for one billing period.
- Notifications may send **two emails or two SMS messages**.
- Loyalty may credit **two rounds of reward points**.
- A consumer performing payment capture may **charge twice**.

**Conversely**, sending two emails to the same user is not always an error. A person may receive payment reminders on two different days; what decides correctness is the **operation semantics** and the **idempotency key**, not merely `customerId`, `emailAddress`, or `orderId`.

### Distinguishing three scopes

| Scope | Primary question | Key example |
| --- | --- | --- |
| **Message/event identity** | Are two deliveries the same domain event? | `(consumerGroup, eventId)` |
| **Business-operation identity** | Are two events requesting an operation that must not repeat? | `(merchantId, CAPTURE, paymentRequestId)` |
| **External-effect identity** | Does the target system recognize two requests as one operation? | Gateway `Idempotency-Key`, provider-specific request ID |

Each scope may require its own guard. Two messages with different `messageId` values can still intend to capture the same payment. Two consumer groups receiving the same event may **legitimately produce two different side effects**.

## 2. RabbitMQ delivers messages, not “exactly-once business effects”

`basicPublish` sends a message through an exchange to a queue according to bindings. Publisher confirms reflect that the broker processed the publish according to the applicable semantics; consumer acknowledgements reflect that the client confirmed **a delivery**, not a distributed transaction with a database or a third party.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as RabbitMQ queue
    participant C as Payment consumer
    participant G as Gateway
    P->>Q: Publish CapturePayment(eventId=evt-42)
    Q-->>P: Publisher confirm ACK
    Q-->>C: Deliver evt-42 (tag=7)
    C->>G: Capture(pay-42)
    G-->>C: CAPTURED
    Note over C,Q: Consumer connection drops before ACK
    Q-->>C: Redelivery evt-42 (new tag)
    Note over C: If re-capturing is not idempotent: risk of double charge
```

Do not use `deliveryTag`, `redelivered`, `x-death.count`, or publisher confirm sequence numbers as business IDs. They describe message transport/delivery, not an authoritative instruction to charge money or send a notification.

### Fundamental failure windows

| Failure point | What can happen | Mitigation |
| --- | --- | --- |
| Before handler does anything | Broker redelivers | Idempotent consumer, bounded retries |
| After DB commit, before consumer ACK | Same message is redelivered | Processed marker + business effect in the same DB transaction |
| After external API succeeds, before saving result | Side effect occurred but DB does not know | External idempotency key + status reconciliation |
| After publish retry is accepted by broker, before source ACK | Both original and retry copies exist | Stable operation ID + deduplication |
| Publisher confirm is lost | Publisher does not know whether broker received it | Outbox replay with same event ID |
| DLQ is re-driven after a long time | Old event may repeat after marker retention expires | Business invariant + retention/reconciliation |

**At-least-once delivery** creates the possibility of redelivery; **at-most-once transport** can lose work if ACKs happen too early; **exactly-once business effect** requires solutions at the **business and state-storage level**, typically idempotent effects or reconciliation protocols. AMQP should not be described as an exactly-once transaction spanning RabbitMQ, PostgreSQL, and a payment gateway.

## 3. Defining idempotency via business invariants

A pure function \(f\) is idempotent if \(f(f(x))=f(x)\). For asynchronous processing, the practical meaning must be more specific: **repeating the same logical operation under valid conditions will not produce additional effects beyond the contract**.

Examples:

```text
CAPTURE paymentRequestId=pay-42 amount=125000 VND
  attempt #1 → captured transaction txn-91
  attempt #2 → return result txn-91, do not capture again

CREATE invoice key=(order-42, FINAL, 2026-11)
  attempt #1 → invoice INV-42
  attempt #2 → return INV-42, do not create a new invoice

SEND notification key=(user-7, campaign-2026, WELCOME)
  attempt #1 → provider accepted send-88
  attempt #2 → return send-88 only if provider truly accepted it
```

The final notification example depends on **whether the provider has an idempotency API or queryable status**. If an SMTP/email provider does not support reliable deduplication and the response is lost, the application **cannot always be certain** whether the email was sent. You must choose a policy biased toward **possible duplicate send** or **possible missed send**, then track `UNKNOWN`/reconciliation.

### 3.1. “Once” according to which key?

| Side effect | Business invariant | Typical idempotency key |
| --- | --- | --- |
| Capture a payment request | One request does not create two charges | `(merchantId, CAPTURE, paymentRequestId)` |
| Authorize payment | One authorize instruction does not issue two independent authorizations | `(merchantId, AUTHORIZE, authorizationRequestId)` |
| Refund | One refund request does not refund twice | `(merchantId, REFUND, refundRequestId)` |
| Issue final invoice | One final invoice per order/period if domain specifies | `(tenantId, orderId, invoiceType, billingPeriod)` |
| Send welcome email | Once per campaign/recipient/channel | `(tenantId, recipientId, campaignId, purpose, channel)` |
| Send per-event status notification | Once per specific event/effect | `(notificationType, eventId, recipientId)` |
| Send periodic reminder | Each scheduled occurrence is a separate operation | `(reminderId, scheduledOccurrenceId)` |
| Reserve/deduct inventory on order lock | One reservation/fulfillment operation does not deduct again | `(warehouseId, reservationId, operationType)` |
| Grant reward points | One reward grant per source business transaction | `(loyaltyAccountId, sourceTransactionId, grantRuleId)` |
| Process inbound webhook | One provider event applied once per consumer scope | `(provider, endpointAccount, providerEventId)` |
| Send webhook to subscription | One delivery intent per event and subscriber | `(subscriberId, eventId, webhookPurpose)` |

The keys above are **patterns to adapt to your domain contract**. For example, an order may legitimately have multiple captures or multiple partial refunds; using `orderId`/`paymentId` alone would **wrongly block** new valid operations.

### 3.2. Idempotency does not mean “ignore every repetition”

If a retry request arrives with the same key but a **different amount/currency**, the system must report a **conflict**, not treat it as a harmless retry. If a notification campaign has a new scheduled send, you must generate a **new occurrence ID** rather than reusing the previous key.

Therefore, you must define upfront:

1. **Operation identity:** what counts as the same operation?
2. **Payload equivalence:** which fields must match across retries?
3. **Result reuse:** when a duplicate arrives, return the previous result or the in-progress status?
4. **Retry window:** how long does the key remain valid?
5. **Unknown semantics:** if the external outcome is unclear, who reconciles it and when?
6. **Authorization:** who is authorized to request/retry/query that operation?

## 4. Distinguishing event dedup from operation idempotency

```mermaid
flowchart TD
    M["RabbitMQ delivery"] --> E{"(consumerGroup, eventId)<br/>already completed?"}
    E -->|Already completed| SKIP["Skip duplicate event<br/>valid ACK"]
    E -->|Not yet| B{"Business operation key<br/>already has state?"}
    B -->|COMPLETED same payload| RES["Reuse business result<br/>record event completion"]
    B -->|IN_PROGRESS| HOLD["Wait/claim with lease<br/>do not execute concurrently"]
    B -->|UNKNOWN| REC["Reconcile external effect"]
    B -->|CONFLICT| ERR["Quarantine/alert"]
    B -->|NEW| RUN["Claim + perform once<br/>durable result"]
    RES --> ACK["ACK after durable outcome"]
    RUN --> ACK
```

The **event layer** prevents the broker from redelivering the **same logical event**, such as `(billing-consumer,evt-42)`. The **operation layer** prevents **two different logical events** from both capturing `pay-42` or sending a WELCOME email for the same campaign/recipient.

| Scenario | `messageId` / `eventId` | Operation ID | Consequence |
| --- | --- | --- | --- |
| Consumer redelivery | Same | Same | Event dedup is helpful |
| Outbox relay replays same event | Same if publisher preserves ID | Same | Event dedup + operation invariant |
| HTTP client creates two new events from same payment request | Different | Same | **Operation idempotency is mandatory** |
| Order is paid then refunded | Different | Different operation type/key | Both actions are **valid** |
| Two welcome emails for different campaigns | Different | Different campaign | Both can be sent |
| A monthly recurring reminder | Different | Different occurrence | Can be sent every month |
| Billing and Audit both read one event | Same eventId | Different effect/consumer group | Each group performs its own work |

An in-memory `HashSet` holding `eventId` values is insufficient: it is lost on restart, is not shared across replicas, and cannot commit atomically with the business effect.

## 5. Choosing namespaced business keys and conflict rules

A key such as `pay-42` can collide between two merchants; `welcome-2026` can collide between two tenants. Deduplication needs scoping:

```text
Payment:
  tenantId = tenant-blue
  merchantId = merchant-12
  operationType = CAPTURE
  paymentRequestId = pay-42

Effective business key:
  (tenant-blue, merchant-12, CAPTURE, pay-42)
```

Do not concatenate columns with arbitrary delimiters and assume there are no collisions; prefer **unique composite constraints** across domain columns. If serialized as a string, define clear normalization/escaping/versioning rules.

### 5.1. Decision table when a key is reused

| Operation key | Canonical payload | Stored state | Response |
| --- | --- | --- | --- |
| New | Valid | Not present | Claim and process |
| Same | Equivalent | `COMPLETED` | Return old result, cause no new effect |
| Same | Equivalent | `PROCESSING` with valid lease | Do not run concurrently; return pending/wait bounded |
| Same | Equivalent | `UNKNOWN` | Reconcile, no blind retry |
| Same | **Different** amount/recipient/purpose | Any | `IDEMPOTENCY_CONFLICT`, create no effect |
| Same | Equivalent | `FAILED_FINAL` | Do not auto-retry without a re-drive decision |
| Same | Equivalent | `RETRY_READY` | Claim with budget and deadline |

An `Idempotency-Key` string **is not an access token**. Before returning a previous result, still verify that the tenant/merchant/principal is authorized to read that operation.

### 5.2. Canonical payloads must follow business rules

For payments, mandatory fields to match may include **merchant, account/payee, amount minor units, currency, operation type, and source transaction**. For emails, they may include **recipient, purpose, campaign, contract template family/version, locale, and key content**.

`SHA-256(raw JSON)` should not be the default business operation ID because two independent intents can have identical bodies, while the same intent can differ in timestamps or tracing fields. A hash/canonical fingerprint is only **conflict-check evidence for the chosen key**; it must be versioned and protected if payloads contain sensitive data.

## 6. State machine for external side effects

When an effect lives in **a system outside the database**, do not use a single boolean `processed=true` set right before the API call. You need states expressive enough to represent progress and uncertainty:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING: Atomic claim + lease
    PROCESSING --> COMPLETED: External outcome verified + commit result
    PROCESSING --> RETRY_READY: Confirmed retryable and budget remaining
    PROCESSING --> UNKNOWN: Timeout / lost reply / ambiguous outcome
    PROCESSING --> FAILED_FINAL: Permanent failure, no effect
    UNKNOWN --> RECONCILING: Query status / reconcile
    RECONCILING --> COMPLETED: External effect succeeded
    RECONCILING --> RETRY_READY: Verified safe to retry
    RECONCILING --> MANUAL_REVIEW: Insufficient evidence
    RETRY_READY --> PROCESSING: Claim new generation
    FAILED_FINAL --> MANUAL_REVIEW: Operator triage
    MANUAL_REVIEW --> PENDING: Approved re-drive
    COMPLETED --> [*]
```

**`UNKNOWN` is a first-class state**, not `FAILED` by default. If the gateway captured the funds but the HTTP response was lost, retrying with a new request ID can double charge. If the email provider accepted the message but the API timed out, you cannot assume “not sent” from the timeout alone.

### 6.1. Which outcome counts as completed?

For payments, only mark `COMPLETED` when there is **evidence from the gateway/ledger** for the exact `paymentRequestId` and amount/currency; an HTTP 202 `ACCEPTED` does not necessarily mean funds were captured. For notifications, you must define whether **"completed" means recorded send, provider accepted, delivered, or read by user**. These are distinct milestones.

### 6.2. The crash window still exists

```text
Worker calls external API → external effect succeeds
Worker crashes before saving COMPLETED
Queue message redelivered / job claimed again
```

No PostgreSQL transaction can **roll back a charge or an already sent email**. The remedies are provider idempotency keys, status lookups, correlation, durable intent, and reconciliation/compensation within the target system's capabilities.

## 7. Recommended architecture: Inbox → business transaction → Outbox → effect worker

For external side effects, a practical approach is to **decouple event acceptance from calling the external API**. The RabbitMQ consumer performs only a short, durable transaction. A separate worker continues the external operation with a stable operation ID.

```mermaid
flowchart LR
    P["Publisher + outbox relay"] --> MQ["RabbitMQ"]
    MQ --> C["Spring AMQP consumer"]
    C --> DB["PostgreSQL transaction<br/>inbox + business operation + outbox intent"]
    DB -->|"COMMIT then ACK"| MQ
    DB --> R["Outbox/effect worker"]
    R -->|"Idempotency-Key=pay-42"| API["Payment / notification provider"]
    API -->|"result / status query"| R
    R --> DB
    DB --> OBS["Status API / metrics / reconciliation"]
```

### 7.1. Which invariants must be preserved?

1. An event is ACKed only when **responsibility for continuing processing has been durably stored**, or the business effect has committed.
2. For a given `(tenant, effectType, operationId)`, **one logical operation** is recorded; all duplicate events for the same operation reference that state.
3. An outbox intent is created **in the same transaction** as the business operation/processed marker; there is never a case where the message is ACKed while the effect intent is lost.
4. The external worker uses the **same external idempotency key** across retries, never issuing a new key after a timeout.
5. A stale worker whose lease expired **cannot overwrite** newer state; use a fencing token/generation.
6. `UNKNOWN` has a path to **status query, conditional retry, or manual review**, never ending silently.
7. State/attempts/retention have quotas, metrics, and owners; do not retain queues or RAM unboundedly.

### 7.2. Inbox and outbox do not replace each other

| Component | Written when | Benefit |
| --- | --- | --- |
| `consumer_inbox` / `processed_events` | When accepting an event and creating business intent in the same transaction | Prevents the same event from recreating intent |
| `business_operations` | When a business operation is accepted or updates state | Prevents two events with different IDs from creating the same effect |
| `effect_outbox` | Same transaction as the requested operation | Makes calling the external system durable |
| `effect_attempts`/audit (optional) | When claiming/calling provider/reconciling | Diagnoses retries and uncertain states |
| Business ledger/projection | When result is proven | Internal source of truth for business state |

If the side effect is purely **updating tables in the same PostgreSQL database**, you can omit the external worker and execute the marker + business update directly in one transaction. Separating an outbox is especially useful for **payment APIs, email providers, webhooks, or multiple service databases**.

## 8. PostgreSQL: sample schema for idempotent side effects

The example below intentionally simplifies the domain while keeping the essentials for discussing crashes and duplicates. IDs are **business identifiers**, not derived from RabbitMQ delivery tags.

```sql
CREATE TABLE consumer_inbox (
    tenant_id        VARCHAR(80) NOT NULL,
    consumer_group   VARCHAR(120) NOT NULL,
    event_id         VARCHAR(160) NOT NULL,
    received_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, consumer_group, event_id)
);

CREATE TABLE business_operations (
    tenant_id         VARCHAR(80) NOT NULL,
    effect_type       VARCHAR(80) NOT NULL,
    operation_id      VARCHAR(160) NOT NULL,
    request_reference VARCHAR(160) NOT NULL,
    payload_digest    VARCHAR(128) NOT NULL,
    status            VARCHAR(40) NOT NULL,
    provider_key      VARCHAR(200) NOT NULL,
    provider_result   VARCHAR(200),
    attempts_used     INTEGER NOT NULL DEFAULT 0,
    next_attempt_at   TIMESTAMPTZ,
    deadline_at       TIMESTAMPTZ,
    lease_owner       VARCHAR(120),
    lease_until       TIMESTAMPTZ,
    generation        BIGINT NOT NULL DEFAULT 0,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, effect_type, operation_id),
    CHECK (attempts_used >= 0)
);

CREATE TABLE effect_outbox (
    intent_id        UUID PRIMARY KEY,
    tenant_id        VARCHAR(80) NOT NULL,
    effect_type      VARCHAR(80) NOT NULL,
    operation_id     VARCHAR(160) NOT NULL,
    status           VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, effect_type, operation_id)
);

CREATE INDEX ix_effect_ops_retry
ON business_operations (next_attempt_at, status);
```

This is a **teaching schema**; it omits full FKs, multi-tenant indexes, encryption, retention partitioning, authorization, foreign-key business data, and audit constraints. `request_reference` must point to an **immutable committed payment request record in the business database** (storing merchant, authorization, amount/currency, operation type, and fields needed to call the provider); the effect worker loads data from there. If there is no separate request table, store a **protected immutable request snapshot** in the transaction creating the operation. **Never** assume an already ACKed delivery still holds the payload for the worker. In production, add verification of provider results and payload digests, `FAILED_FINAL` handling, and appropriate schema migrations.

### 8.1. Inbox insert and effect intent must share a transaction

```sql
BEGIN;

INSERT INTO consumer_inbox (tenant_id, consumer_group, event_id)
VALUES (:tenant_id, 'payment-capture', :event_id)
ON CONFLICT (tenant_id, consumer_group, event_id)
DO NOTHING;

-- If inbox insert affected_rows = 1, continue:
-- 1. Validate requestId/amount/currency/schema and authorization.
-- 2. INSERT business_operations with unique business operation key.
-- 3. If operation already exists: check payload_digest/result.
-- 4. Only if operation is genuinely new: INSERT effect_outbox.
-- 5. Commit all in the same transaction.

COMMIT;
-- Only ACK RabbitMQ after COMMIT.
```

However, a new `eventId` may request an **already existing operation**. Even then, you still need to persist the inbox marker for the new event (after verifying operation/payload validity) so future redeliveries do not repeat work; do not insert a **new outbox intent** merely because the event ID differs.

### 8.2. Unique constraints are an atomic gate under concurrent workers

Suppose A and B simultaneously process two different event IDs that both carry `(merchant-1,CAPTURE,pay-42)`. Both might see `SELECT` return “not found”, yet only one transaction can insert the single business operation row. The other worker must inspect the **committed row's state and payload equivalence**; if there is a conflict, it must not call the API.

**Do not do `SELECT exists → call gateway → INSERT marker`**. Under two concurrent threads, both can pass `SELECT` and both call the gateway before the unique constraint detects the race.

### 8.3. `PROCESSING` is not `COMPLETED`

A committed marker with `status=PROCESSING` only proves **a worker claimed it**, not that the side effect succeeded. If a duplicate consumer sees the row and ACKs the event after a durable outbox exists, that ACK acknowledges **processing responsibility handed off to the outbox**, not telling the client API that funds have been captured. Distinguish clearly:

```text
EVENT_ACCEPTED      → inbox/outbox transaction committed
EFFECT_PROCESSING   → worker claimed
PROVIDER_ACCEPTED   → provider received request (not necessarily settled/delivered)
EFFECT_COMPLETED    → contract-defined outcome proven
EFFECT_UNKNOWN      → insufficient evidence
```

An API caller or downstream consumer should only receive **business completed** when the state truly reaches that status.

## 9. Payment idempotency: Authorization, Capture, and Refund are distinct operations

A payment lifecycle may include:

```mermaid
flowchart LR
    ORDER["Order placed"] --> AUTH["AUTHORIZE<br/>authorizationRequestId=auth-42"]
    AUTH --> CAP1["CAPTURE<br/>captureRequestId=cap-1"]
    AUTH --> CAP2["CAPTURE<br/>captureRequestId=cap-2<br/>(if partial capture valid)"]
    CAP1 --> REF["REFUND<br/>refundRequestId=ref-9"]
```

Do not use a single `orderId=order-42` key for authorization, capture, and refund. One order can have **multiple valid captures or refunds** under the provider/business contract. Using `(merchantId, paymentId)` for all refunds would wrongly block a valid second partial refund.

### 9.1. Payment key contract

```json
{
  "eventId": "evt-42",
  "commandId": "cmd-capture-42",
  "merchantId": "merchant-7",
  "paymentRequestId": "cap-42",
  "operationType": "CAPTURE",
  "authorizationReference": "auth-provider-991",
  "amountMinor": 125000,
  "currency": "VND",
  "deadlineAt": "2026-11-28T12:00:00Z"
}
```

Internal key example: `(merchant-7,CAPTURE,cap-42)`. Provider key example: `"merchant-7:CAPTURE:cap-42"` **only if the provider allows** that format and scope. `commandId`/`eventId` deduplicate messages, whereas the **business effect** is also bound by `paymentRequestId`.

### 9.2. `amountMinor` and canonical request

Store monetary amounts in the smallest currency unit **matching the currency** and provider rules, avoiding binary floating point. Do not assume every currency has two decimal places. The same key with a different amount/currency/merchant/payee must be a **conflict**, not returning “success” simply because a row exists.

### 9.3. Provider idempotency semantics must be verified

Providers vary in:

- Key scope (account, endpoint, merchant, API operation).
- Cache or request history TTL/retention.
- Status returned when the same key is `IN_PROGRESS`.
- Behavior when the same key is sent with a different payload.
- Retries after timeouts or network interruptions.
- Status query support by provider request ID.
- Meanings of `ACCEPTED`, `AUTHORIZED`, `CAPTURED`, `SETTLED`, `REFUNDED`.

You cannot claim “sending the same header is exactly-once” without verifying the provider contract. A provider's idempotency cache may expire **before** a DLQ is re-driven; the application must retain records/ledgers and reconcile on late retries.

## 10. Payment timeouts: why `UNKNOWN` is a real outcome

A payment example:

```mermaid
sequenceDiagram
    participant W as Capture worker
    participant G as Payment gateway
    participant DB as Application DB
    W->>DB: Claim op (merchant,CAPTURE,cap-42)
    DB-->>W: generation=12, status=PROCESSING
    W->>G: POST capture, key=cap-42
    G->>G: Execute CAPTURE successfully
    Note over W,G: HTTP response lost
    W->>DB: Persist UNKNOWN, reason=RESPONSE_LOST
    W->>G: Query status by key/reference
    G-->>W: CAPTURED, txn=txn-88
    W->>DB: Complete op with txn-88 (fenced)
```

If a worker catches `SocketTimeoutException`, there are at least three possibilities:

1. The request **never reached the gateway**.
2. The gateway received it but **has not executed it yet** or is still processing it.
3. The gateway **captured successfully**, and only the response failed to return.

A Java client exception alone **cannot distinguish the three cases**. To avoid double charging:

- Durably persist `UNKNOWN` with `providerKey`, `operationId`, request correlation, and deadline.
- Query the provider status API or reconcile verified ledger/webhook data.
- Retry with the **same idempotency key** only if the provider allows it and within retention/contract bounds.
- If insufficient evidence exists, escalate to **manual review** rather than issuing a new request with a different UUID.
- Once the final outcome is confirmed, update `COMPLETED`/`FAILED_FINAL` with the provider transaction ID and unique constraints.

**`UNKNOWN` is not `FAILED_FINAL`**, nor is it a reason to ACK and drop ownership. A worker may ACK a RabbitMQ delivery **after** `UNKNOWN` has been saved in the durable inbox/outbox owned by the reconciliation worker.

### 10.1. Gateway webhooks may arrive before the HTTP response

Some gateways return results asynchronously via webhooks. A `CAPTURED` webhook may arrive before the worker receives the HTTP response, or may be retried multiple times. Use `(provider, providerEventId)` to deduplicate webhooks, while transitioning payment operation state based on **paymentRequestId/provider transaction reference** with transactional/transition guards. A single webhook event ID does not guarantee business-operation correctness if the provider emits **two different events reporting the same state**.

### 10.2. Do not issue an automatic refund just because you suspect a double charge

When suspecting duplicate captures, do not automatically refund an arbitrary transaction without reconciling first. A refund is **a separate side effect**, with its own business/refund request ID and checks on amount, beneficiary, authorization, and ledger. Compensation must also be idempotent and audited.

## 11. Idempotent payment result: from provider to business ledger

A payment operation record should tie directly to **domain state**, not merely cache an HTTP response:

```text
operationId=cap-42
effectType=CAPTURE
state=COMPLETED
providerTransactionId=txn-88
amountMinor=125000
currency=VND
merchantId=merchant-7
resultVersion=1
```

Example invariants:

1. `(merchant, CAPTURE, captureRequestId)` is unique.
2. `providerTransactionId` is not wrongly mapped to two internal captures when the provider guarantees uniqueness.
3. Results for the same operation ID share the same **amount, currency, payee, authorization**.
4. Duplicate consumers only return/record the **previous result**.
5. A new refund command has its **own refundRequestId**, never reusing the capture key.
6. `COMPLETED` cannot be overwritten back to `PENDING` or `FAILED` by a stale worker timing out on an old HTTP attempt.

For financial systems, maintain an **append-only ledger/audit trail** for key state transitions; a single boolean “paid” column cannot explain two captures, partial captures, or reversals.

## 12. Java/Spring AMQP: consumer accepts capture command without calling gateway immediately

The example uses Spring Boot, Spring AMQP, Spring JDBC, and PostgreSQL; Java 17+ for records/text blocks. The RabbitMQ layer only **verifies identity and durably records intent** before returning. A separate worker layer executes the side effect (Section 13).

### 12.1. DTO and event identity

```java
public record CaptureRequested(
        String eventId,
        String tenantId,
        String merchantId,
        String paymentRequestId,
        String authorizationReference,
        long amountMinor,
        String currency) {}
```

This is an illustrative DTO; real data requires validating non-blank/format, currency/minor units per ISO 4217/provider, authorization, and order/payment relationships. In production, `tenantId`/`merchantId` must be verified against an authorized sender, rather than blindly trusting unauthenticated headers/body as data-isolation keys.

### 12.2. Service transaction: event marker + business operation + outbox intent

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

@Service
public class CaptureIngressService {
    private final JdbcTemplate jdbc;

    public CaptureIngressService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    // Fingerprint must canonicalize business fields accurately and be
    // versioned. This is a domain function the app must define itself.
    private String payloadDigest(CaptureRequested command) {
        return CanonicalPaymentFingerprint.sha256v1(command);
    }

    @Transactional
    public void acceptOnce(CaptureRequested command) {
        String tenant = command.tenantId();
        String eventId = command.eventId();
        String operationId = command.paymentRequestId();
        String digest = payloadDigest(command);

        int inboxInserted = jdbc.update("""
            INSERT INTO consumer_inbox(tenant_id, consumer_group, event_id)
            VALUES (?, 'payment-capture', ?)
            ON CONFLICT DO NOTHING
            """, tenant, eventId);

        if (inboxInserted == 0) {
            // With marker + intent in the same transaction, a committed
            // marker means event acceptance responsibility is saved.
            // Production: also check event payload digest to detect
            // the same eventId with modified content.
            return;
        }

        String providerKey = command.merchantId()
                + ":CAPTURE:" + operationId;
        int opInserted = jdbc.update("""
            INSERT INTO business_operations(
                tenant_id, effect_type, operation_id, request_reference,
                payload_digest,
                status, provider_key, attempts_used
            )
            VALUES (?, 'CAPTURE', ?, ?, ?, 'PENDING', ?, 0)
            ON CONFLICT (tenant_id, effect_type, operation_id)
            DO NOTHING
            """, tenant, operationId, command.paymentRequestId(),
            digest, providerKey);

        if (opInserted == 0) {
            String oldDigest = jdbc.queryForObject("""
                SELECT payload_digest FROM business_operations
                WHERE tenant_id=? AND effect_type='CAPTURE'
                  AND operation_id=?
                """, String.class, tenant, operationId);
            if (!digest.equals(oldDigest)) {
                throw new IdempotencyConflictException(
                    "Same payment request, different payload");
            }
            // Same operation already accepted; do not create a new outbox row.
            return;
        }

        jdbc.update("""
            INSERT INTO effect_outbox(
                intent_id, tenant_id, effect_type, operation_id, status
            )
            VALUES (?, ?, 'CAPTURE', ?, 'PENDING')
            """, UUID.randomUUID(), tenant, operationId);
    }
}
```

`CanonicalPaymentFingerprint` and `IdempotencyConflictException` are classes **you must implement yourself**. `payloadDigest` must reflect merchant/account, operation, authorization, amount/currency, and the fields defining the same payment request; the code only shows the integration point and **does not provide the fingerprint implementation itself**.

**Why does a new event for the same operation not create another outbox row?** Because the operation key (business identity) already exists. The transaction still inserts the new event marker into the inbox so redeliveries do not repeat work, while not increasing the number of capture tasks executed.

**Important notes:** `command.paymentRequestId()` is only a valid `request_reference` if **an immutable payment request record already exists and is verified** under the corresponding tenant/merchant; in a real application, enforce an FK/business key or store a snapshot in the same transaction. The sample code also does not compare **same eventId with a different event payload**: production should add a canonical event digest to the inbox and verify on conflict, rather than ignoring conflicting payloads. `IdempotencyConflictException` must be an unchecked exception (or configured in `rollbackFor`) so Spring intentionally rolls back the transaction. An outbox row may be processed multiple times by workers (due to crashes/leases); the operations table and external key remain the guards for the side effect. If `acceptOnce` throws an exception, the transaction must roll back the inbox marker as well; never mark an event as received while losing the intent.

### 12.3. Spring `@RabbitListener`

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class CaptureRequestedListener {
    private final ObjectMapper mapper;
    private final CaptureIngressService ingress;

    public CaptureRequestedListener(
            ObjectMapper mapper, CaptureIngressService ingress) {
        this.mapper = mapper;
        this.ingress = ingress;
    }

    @RabbitListener(queues = "payments.capture.commands")
    public void handle(Message message) throws Exception {
        String messageId =
                message.getMessageProperties().getMessageId();
        CaptureRequested command = mapper.readValue(
                message.getBody(), CaptureRequested.class);

        if (messageId == null ||
                !messageId.equals(command.eventId())) {
            throw new InvalidEventException(
                    "Missing/mismatching stable eventId");
        }

        // Separate bean method: @Transactional proxy applies.
        ingress.acceptOnce(command);
        // Spring AcknowledgeMode.AUTO: returns after transaction commit;
        // container then ACKs delivery when method succeeds.
    }
}
```

`InvalidEventException` is an application error type. The example assumes Spring `AcknowledgeMode.AUTO`, appropriate Jackson converter/configuration, and a listener on the correct vhost. For unparseable or invalid messages, the container needs a **bounded error handler/retry policy** or `AmqpRejectAndDontRequeueException` to route them to a configured quarantine; never use infinite `requeue=true`.

Spring **`AcknowledgeMode.AUTO` differs from AMQP `autoAck=true`**. In AUTO mode, the container decides to ACK when the listener returns successfully; do not call `basicAck` manually inside the same listener. If a listener dispatches fire-and-forget async work and returns early **before DB commit**, the system can lose work if the Pod dies; keep the transaction short and complete before returning.

### 12.4. Pattern without outbox when the effect shares the same DB

If the consumer only updates an invoice table in the same PostgreSQL database containing the inbox:

```sql
BEGIN;
INSERT INTO processed_events(consumer_group, event_id)
VALUES ('invoice', :event_id)
ON CONFLICT DO NOTHING;

-- If new marker:
--   INSERT invoice with unique business key;
--   validate amount/currency;
--   update projection if version matches;
-- all inside the SAME transaction.

COMMIT;
-- ACK after commit.
```

When the effect and marker share a DB transaction, a duplicate redelivery after commit sees the marker and does not create a new invoice. But if the invoice insert and marker commit **separately**, a crash between the two transactions can still cause lost or duplicated side effects.

## 13. Effect worker calls payment gateway with a stable key

An outbox worker picks a `PENDING`/`RETRY_READY` operation, performs an **atomic claim**, and then calls the gateway. Never call the API without holding a claim, and never hold a DB transaction open across the HTTP request.

### 13.1. Atomic claim with lease and generation

```sql
-- PostgreSQL, conceptual :bind params.
-- Production must add maxAttempts/deadline/nextAttemptAt constraints.
UPDATE business_operations
SET status = 'PROCESSING',
    attempts_used = attempts_used + 1,
    lease_owner = :worker_id,
    lease_until = now() + INTERVAL '45 seconds',
    generation = generation + 1,
    updated_at = now()
WHERE tenant_id = :tenant_id
  AND effect_type = 'CAPTURE'
  AND operation_id = :operation_id
  AND (
      status IN ('PENDING', 'RETRY_READY')
      OR (status = 'PROCESSING' AND lease_until < now())
  )
  AND (next_attempt_at IS NULL OR next_attempt_at <= now())
  AND (deadline_at IS NULL OR deadline_at > now())
RETURNING provider_key, attempts_used, generation, status;
```

If no row is returned, the worker has no right to run the side effect. If a row is returned, `generation` acts as a fencing token. **Incrementing `attempts_used` at claim time** means crashing immediately after claim still consumes an attempt: this is a safety/liveness choice that must be documented explicitly.

### 13.2. Provider interface with four outcomes

```java
public interface PaymentGateway {
    GatewayResult capture(
            String authorizationReference,
            long amountMinor,
            String currency,
            String idempotencyKey) throws Exception;

    GatewayResult lookup(
            String idempotencyKey) throws Exception;
}

public record GatewayResult(
        GatewayState state,
        String providerTransactionId) {}

public enum GatewayState {
    CAPTURED, PENDING, NOT_FOUND, FAILED_PERMANENT
}
```

These APIs are **illustrative domain interfaces**, not a specific payment SDK. `NOT_FOUND` **does not always prove a capture never happened**: the provider may update status lazily, the lookup API may be eventually consistent, or the key may have exceeded retention. Only retry when the provider contract makes that conclusion safe.

### 13.3. Worker pseudocode: do not equate timeout with failure

```java
void runCapture(OperationKey key) {
    Lease lease = operations.claimIfReady(key);
    if (lease == null) {
        return;  // already done / leased / not due / deadline
    }
    try {
        GatewayResult result = gateway.capture(
                lease.authorizationReference(),
                lease.amountMinor(),
                lease.currency(),
                lease.providerKey()); // unchanged across retries

        switch (result.state()) {
            case CAPTURED ->
                operations.completeIfGenerationMatches(
                        lease, result.providerTransactionId());
            case PENDING ->
                operations.markUnknownForReconciliation(lease);
            case NOT_FOUND ->
                operations.markUnknownForReconciliation(lease);
            case FAILED_PERMANENT ->
                operations.failFinalIfGenerationMatches(lease);
        }
    } catch (java.net.SocketTimeoutException
             | java.net.SocketException ambiguous) {
        operations.markUnknownForReconciliation(lease);
    } catch (Exception failure) {
        // Classify each gateway exception:
        // not every 5xx guarantees no side effect occurred.
        operations.scheduleOrReconcileIfCurrent(lease, failure);
    }
}
```

`OperationKey`, `Lease`, `operations`, and `gateway` are application components **you must implement** with timeouts, retry/backoff, `maxAttempts`, durable states, payload validation, metrics, error classification, and transactions. The pseudocode emphasizes **invariant idempotency keys, fencing, and the `UNKNOWN` state**.

**Important note:** if the same key was `PROCESSING` and its lease expired, the next-generation worker must **query external status before re-issuing** if the previous attempt might have reached the provider. Fencing only blocks **stale worker DB updates**, not an already dispatched HTTP request; external idempotency is therefore still required.

### 13.4. Stale worker after lease timeout

```text
Worker A claims pay-42 generation=12, calls slow gateway.
Lease expires; Worker B claims generation=13.
Worker A receives CAPTURED result, tries DB update generation=12 → 0 rows.
Worker B queries provider status using same key and records CAPTURED with gen=13.
```

Do not let B **capture with a new key**, because the gateway may already have executed A's capture. B needs idempotency/status query; if the provider lacks that guarantee, transition to `UNKNOWN`/manual reconciliation per policy.

## 14. Retries, DLQs, and the payment operation lifecycle

Retrying a **message delivery** and retrying an **external capture operation** are not the same thing. An event may be delivered twice by the broker while only one business operation needs processing; an external capture operation may require multiple **status queries** rather than multiple capture calls.

### 14.1. Bounded retry rule

```text
retry(paymentOperation) when:
  error is classified retryable
  AND operation is not COMPLETED/FAILED_FINAL
  AND attemptsUsed < maxAttempts
  AND now < deadline
  AND provider idempotency is still valid / reconcilable
  AND retry scheduler has capacity
```

If a gateway HTTP request times out, that is **ambiguity**, which typically requires **reconciliation** first. If the business deadline expires while the outcome remains UNKNOWN, assign a manual owner; do not assume it was uncharged and submit a new payment.

### 14.2. Dead-lettering is failure routing, not proof that no effect happened

A source queue may declare `x-dead-letter-exchange` and `x-dead-letter-routing-key` so `basicReject(tag,false)` routes messages to a DLQ. However:

- A DLQ holding a failed message **does not prove** the gateway has not charged.
- An ACKed source message **does not prove** it has charged.
- A publisher confirm ACK **does not prove** the consumer executed the payment.
- `x-death.count` **is not** the number of payment capture attempts.
- Re-driving the same event must preserve the **business operation key** and reconcile state.

Default dead-lettering also has **reliability limits on internal republish**; for critical data, consider durable error cases or quorum at-least-once dead-lettering under supported conditions/versions. Never mix terminal `FAILED_FINAL` with `UNKNOWN`.

### 14.3. Audited manual re-drive

A `FAILED_FINAL` operation may only be retried if approved by an owner after fixing the root cause. Record `retryEpoch`, policy version, operator, and reason, and preserve the **business operation ID**; if a **genuinely new operation is valid** (such as a refund), create a **new operation ID/type** per domain contract rather than reusing the capture ID to obscure history.

## 15. Notifications: defining “send once” by purpose, recipient, and occurrence

Notifications span multiple channels (email, SMS, mobile push, in-app). An `OrderShipped` event may produce **one email**, **one push notification**, and a record in the **notification center**. One user receiving these three effects is valid; sending the same welcome email twice for the same campaign may be invalid.

### 15.1. Never use `userId` alone as the dedup key

```text
user-42:
  WELCOME campaign=2026-Q4, channel=EMAIL
  PASSWORD_RESET requestId=reset-77, channel=EMAIL
  ORDER_SHIPPED eventId=evt-99, channel=PUSH
  PAYMENT_REMINDER scheduledOccurrence=2026-11-28, channel=SMS
```

Blocking all subsequent notifications because `userId=user-42` is **business-incorrect**. Conversely, deduplicating solely by `messageId` can let two events with different IDs both trigger the same campaign welcome email.

### 15.2. Operation key design table for notifications

| Purpose | Suggested operation key | Notes |
| --- | --- | --- |
| Campaign welcome email | `(tenant, user, campaign, WELCOME, EMAIL)` | Define whether template changes warrant resending |
| Password reset | `(tenant, resetRequestId, EMAIL)` | Two distinct reset requests can both be valid |
| Order shipped | `(tenant, orderId, shipmentId, SHIPPED, channel, recipient)` | One order may have multiple shipments |
| Payment receipt | `(tenant, paymentRequestId, RECEIPT, channel, recipient)` | Do not resend on broker redelivery |
| Daily reminder | `(tenant, reminderId, occurrenceDate, channel)` | A new scheduled date/occurrence is a new operation |
| SMS OTP | `(tenant, challengeId, channel, recipient)` | Short expiry; never log raw OTP codes |
| Web push campaign | `(tenant, campaignId, audienceMemberId, pushType)` | Retries across multiple devices need device/message scoping |
| In-app activity record | `(tenant, eventId, notificationType, recipientId)` | Unique DB row protects insertion |

**Do not collapse all channels into one marker** when email and push are separate obligations; equally, **do not mint a new `notificationId`** on every retry of the same email send.

### 15.3. “Sent” has multiple outcome levels

```text
PENDING → SENDING → PROVIDER_ACCEPTED → DELIVERED (if receipt exists)
                   ├───────────────→ BOUNCED
                   └───────────────→ UNKNOWN (timeout/lost receipt)
```

- `PROVIDER_ACCEPTED`: the provider accepted the request, not guaranteeing the email/SMS reached the user.
- `DELIVERED`: callback/receipt received per provider semantics; for email, some providers only confirm handoff to the receiving mail server.
- `OPENED`/`READ`: tracking or user behavior, **not** proof across all users.
- `UNKNOWN`: unknown whether the provider received the send request; do not blindly retry with a new send ID.

If the business requirement is **“issue at most one email send request”**, completion can be marked at `PROVIDER_ACCEPTED`. If the requirement is **“ensure delivery”**, you need receipts/reconciliation and a dedicated retry policy while accepting channel uncertainty. Never record `DELIVERED=true` merely from a RabbitMQ ACK.

## 16. Email/SMS without idempotency: conscious risk choices

Some providers offer message-ID idempotency APIs; some only provide `send` returning a **provider message ID**; raw SMTP has no end-to-end business deduplication protocol. When the network loses the response after `send`, **you cannot simultaneously guarantee zero duplicates and zero missed sends** without a way to verify whether the provider received it.

### 16.1. Distinct policies

| Policy | Behavior on UNKNOWN send result | Benefit | Risk |
| --- | --- | --- | --- |
| **At-most-once bias** | Do not auto-resend without reconciliation | Reduces duplicate notifications | May miss notifications |
| **At-least-once bias** | Bounded retry after timeout | Increases send probability | May send duplicates |
| **Provider idempotency + status API** | Query/retry same key per contract | Better balance | Depends on provider semantics/retention |
| **Manual review** | Keep `UNKNOWN` and assign human handling | Suits sensitive content | Higher operational latency/effort |

For example, promotional notifications may tolerate occasional duplicates better than OTP messages; OTPs additionally require **expiry, rate limiting, attempt budgets, and secret protection**. No single policy fits every notification.

### 16.2. Do not confuse an RFC Message-ID with a provider dedup contract

Setting the same email `Message-ID` header can aid correlation/tracing, but **does not guarantee** mail servers or providers will automatically drop a second delivery. Treat an API as idempotent only when the **documentation/provider contract explicitly confirms it**.

### 16.3. Internally safe notification workflow pattern

```mermaid
flowchart TB
    E["RabbitMQ OrderShipped"] --> T["DB transaction"]
    T --> U["UNIQUE notification intent<br/>recipient+shipment+purpose+channel"]
    U --> O["Notification outbox"]
    O --> W["Send worker"]
    W --> P{"Provider outcome"}
    P -->|Accepted + providerId| A["Persist PROVIDER_ACCEPTED"]
    P -->|Permanent reject| F["Persist FAILED_FINAL"]
    P -->|Lost response| Q["Persist UNKNOWN"]
    Q --> R["Status lookup / reconcile<br/>or bounded retry policy"]
    R --> A
    R --> F
```

Do not ACK the input before the DB transaction saves the notification intent. If the outbox worker sends an email and crashes before persisting the provider result, the intent stays pending/UNKNOWN; without external idempotency, never promise zero duplicates.

### 16.4. Notification content changing across retries

An `ORDER_SHIPPED` message queued today but retried three days later might render a different template or updated shipping details. You must decide:

- **Snapshot content when creating the intent** and retry **the exact same content**.
- Or **render fresh content** from current state, treated as a **new operation** with explicit semantics.

Invoices and receipts generally need an **exact content snapshot/version** for audit; state-based reminders can cancel stale tasks when no longer relevant. Never silently change payloads under the same idempotency key without a business decision.

## 17. Java/Spring AMQP: creating notification intents with unique constraints

PostgreSQL example identifying a specific notification:

```sql
CREATE TABLE notification_intents (
    notification_id     UUID PRIMARY KEY,
    tenant_id           VARCHAR(80) NOT NULL,
    recipient_id        VARCHAR(120) NOT NULL,
    source_reference    VARCHAR(160) NOT NULL,
    purpose             VARCHAR(80) NOT NULL,
    channel             VARCHAR(30) NOT NULL,
    template_version    VARCHAR(60) NOT NULL,
    payload_reference   VARCHAR(160),
    status              VARCHAR(40) NOT NULL DEFAULT 'PENDING',
    provider_message_id VARCHAR(160),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (
        tenant_id, recipient_id, source_reference, purpose, channel
    )
);
```

`source_reference` can be `shipmentId`, `paymentRequestId`, or `scheduledOccurrenceId` depending on the purpose. If business requires **sending a new template version as a distinct notification**, redefine the unique key carefully; do not simply add `template_version` to the constraint and accidentally duplicate emails during deployments.

### 17.1. Spring service creating an intent

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

@Service
public class NotificationIntentService {
    private final JdbcTemplate jdbc;

    public NotificationIntentService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void scheduleOrderShipped(
            String tenant, String eventId,
            String recipientId, String shipmentId,
            String templateVersion) {

        int marker = jdbc.update("""
            INSERT INTO consumer_inbox(tenant_id, consumer_group, event_id)
            VALUES (?, 'shipment-notifications', ?)
            ON CONFLICT DO NOTHING
            """, tenant, eventId);
        if (marker == 0) {
            return; // same event already created a durable intent
        }

        jdbc.update("""
            INSERT INTO notification_intents(
                notification_id, tenant_id, recipient_id,
                source_reference, purpose, channel, template_version
            )
            VALUES (?, ?, ?, ?, 'ORDER_SHIPPED', 'EMAIL', ?)
            ON CONFLICT (
                tenant_id, recipient_id, source_reference, purpose, channel
            ) DO NOTHING
            """,
            UUID.randomUUID(), tenant, recipientId,
            shipmentId, templateVersion);
    }
}
```

`notification_intents` itself acts as a **durable work queue** for the send worker, or inserts an additional outbox row **in the same transaction** if a separate relay architecture is used. Retrying the email does not require creating a new notification intent ID. The code only demonstrates dedup logic; production implementations must **check same-key payload conflicts**, customer preferences, privacy, templates/snapshots, indexes, due-times, and leases/fencing.

### 17.2. Should opt-out be checked before sending?

Respect notification categories and legal/business rules:

- Marketing emails/SMS: check opt-in/opt-out and suppression lists under current policy **at send time** when required.
- Transactional notifications: check mandatory notice rules, locale, channel selection, and retention.
- OTP/password reset: verify the **challenge is still valid**, apply rate limits, and never expose OTPs in logs.
- Customer webhooks: verify the subscription/callback URL is still active and passes security checks.

If the user has unsubscribed, the worker can complete the intent in state **`SUPPRESSED`**, a valid terminal business result rather than “email sent successfully”. Duplicate events should return the `SUPPRESSED` state instead of attempting to send again.

### 17.3. Consumer ACKs after creating the intent, not after email delivery

```text
RabbitMQ OrderShipped
  → Spring @RabbitListener
  → notification_intents INSERT ... ON CONFLICT
  → COMMIT
  → Spring AUTO ACK delivery
  → Send worker processes notification intent afterward
```

The system has **durably transferred ownership** to the database. Tracking/UX APIs should distinguish `NOTIFICATION_SCHEDULED`, `PROVIDER_ACCEPTED`, `DELIVERED`, `FAILED_FINAL`, and `UNKNOWN`.

## 18. Webhooks: one event can have multiple subscribers and multiple delivery attempts

A service dispatching webhooks to customers has two idempotency dimensions:

1. **Receiving webhooks from providers**: the same provider event may be delivered multiple times → deduplicate when applying business changes.
2. **Sending webhooks to subscribers**: the same domain event may need delivery to multiple subscriptions; a single subscriber may receive multiple retries.

### 18.1. Inbound webhooks

```text
Provider: payments-gateway-A
Account: merchant-7
ProviderEventId: gateway-event-991
```

A reasonable inbound processing key: `(provider, account, providerEventId)`. However, if the provider emits two different event IDs both reporting `CAPTURED` for `providerTransactionId=txn-42`, the business operation must check capture state so it does not write the ledger twice.

**Security:** verify the provider signature/timestamp/replay window before trusting the event ID and account. A valid signature **does not automatically provide** durable dedup or business idempotency; DB uniqueness/transition guards are still required.

### 18.2. Outbound webhooks

```text
domainEventId=evt-42
subscriptionId=sub-A -> deliveryIntentId=(sub-A,evt-42)
subscriptionId=sub-B -> deliveryIntentId=(sub-B,evt-42)
```

These are **two valid effects**, not duplicates. When `sub-A` returns HTTP 503, retries apply only to **A's delivery intent**; never redeliver to B just because A is retrying. Keep `deliveryId` stable across HTTP attempts while attaching separate `attemptNumber`/timestamps for tracing; do not arbitrarily mutate the domain event ID.

### 18.3. Bilateral webhook contract

| Webhook contract | Verification |
| --- | --- |
| Sender provides stable delivery ID | Retries keep the same `deliveryId` |
| Receiver deduplicates | Unique `(sender, deliveryId)` or `(provider,eventId)` |
| Receiver HTTP ACK | Return success only after durable inbox/commit as appropriate |
| Payload authenticity | Signature/TLS/secret rotation |
| HTTP timeout | Sender may retry; receiver must be idempotent |
| Permanent 4xx | Stop/quarantine/manual review policy, no infinite retries |
| Backoff/rate limit | Bounded retries, jitter, dead-letter delivery intent |
| Multiple subscribers | Per-subscriber scope, never dedup across subscriptions |

**An HTTP 200 from a webhook receiver does not necessarily mean “business processing completed”** if the receiver ACKs right after persisting to a durable inbox. Both sides must agree explicitly on semantics.

### 18.4. SSRF, access control, and retries

A webhook sender must not allow unauthorized users to register callback URLs pointing to internal addresses. Enforce DNS/IP allowlists/validation, TLS, secret management, and timeouts, and never relax these checks on retries. A retry storm can also exhaust outbound sockets or starve other subscribers; apply **per-subscription concurrency/rate caps**.

## 19. Other side effects: inventory, loyalty points, quotas, files, and analytics

Not every effect resembles a payment. Some state assignments are naturally idempotent; additions/subtractions are generally **not idempotent** if re-executed.

### 19.1. State assignment vs. accumulation

```sql
-- Can be idempotent if version/state matches the exact contract:
UPDATE shipping_projection
SET status = 'DELIVERED'
WHERE shipment_id = :shipment_id
  AND current_version = :expected_version;

-- Not idempotent if the message is reprocessed:
UPDATE loyalty_wallet
SET points = points + 100
WHERE account_id = :account_id;
```

Running `SET status='DELIVERED'` twice may look idempotent, yet it can **regress state** if `DELIVERED` arrives after `RETURNED`. True correctness requires version/transition guards, not relying blindly on repeated `SET` statements.

### 19.2. Loyalty grants: use a ledger and unique source constraints

```sql
CREATE TABLE loyalty_grants (
    grant_id         UUID PRIMARY KEY,
    account_id       VARCHAR(120) NOT NULL,
    source_type      VARCHAR(80) NOT NULL,
    source_id        VARCHAR(160) NOT NULL,
    rule_id          VARCHAR(80) NOT NULL,
    points           INTEGER NOT NULL,
    UNIQUE (account_id, source_type, source_id, rule_id)
);
```

Perform **grant ledger insert + aggregate wallet update** in the same DB transaction, and add points only when the insert actually creates a new row. If the consumer redelivers `OrderPaid`, the unique row already exists so points are not added again. If the business allows **two separate grants** on the same order from two promotions, `rule_id`/grant occurrence must distinguish them accurately.

### 19.3. Inventory reservation/fulfillment

An order may reserve stock (`RESERVE`), commit fulfillment (`COMMIT`), and release stock (`RELEASE`) across distinct steps. Keys:

```text
(warehouseId, RESERVE, reservationId)
(warehouseId, COMMIT, fulfillmentId)
(warehouseId, RELEASE, releaseRequestId)
```

Do not use a single `productId` or `orderId` key for all stock increases and decreases. For source versions and concurrent reservations, add optimistic locking/stock invariants (`available >= requested`) and transactions. Idempotency does not replace **non-negative inventory** checks or preventing concurrent reservations from exceeding capacity.

### 19.4. Analytics counters

When an event is redelivered twice, a consumer executing `counter++` each time double-counts it. You can store a `(consumerGroup,eventId)` unique marker and update the aggregate in the **same transaction**, or use a stream processor with verified state-store/dedup semantics. Rebuildable metrics should be scoped separately from irreversible side effects.

### 19.5. Large files, search indexes, and document systems

When a message only carries an `objectKey` pointing to object storage:

- `PUT` to the same object key may **overwrite** older content; this is safe only when version/ETag/content digest guards apply.
- `CREATE` with a random filename on every retry can leave orphaned copies.
- Search indexing keyed by `(documentId, version)` with conditional upsert/version checks can allow idempotent replay.
- Deleting objects or issuing cancellations may need to verify **current state** and ownership before repeating.

An HTTP `PUT` method described as protocol-idempotent does not guarantee the business side effect is **correct** if the server increments counters/bills usage per call or object versions drift unexpectedly. Verify idempotency **at the target system and business invariant**.

## 20. Operation keys and event ordering: two independent problems

Preventing duplicates does not guarantee causal ordering. Consider:

```text
order-42 version 8 = PAID    (eventId=evt-8)
order-42 version 9 = SHIPPED (eventId=evt-9)
```

If `evt-9` arrives before `evt-8`, both are **new events** to event deduplication. A consumer checking only the inbox marker might apply `SHIPPED` and then `PAID`, regressing the order. For order-sensitive projections:

```sql
UPDATE order_projection
SET status = :incoming_status,
    version = :incoming_version
WHERE order_id = :order_id
  AND version = :incoming_version - 1;
```

### 20.1. Handling version gaps

If the DB is at version 7 and version 9 arrives:

1. Do not apply 9 onto state 7.
2. Persist 9 in a **durable hold/inbox** keyed by `(orderId, version)` inside a DB transaction.
3. ACK the RabbitMQ delivery **after durable handoff**.
4. When version 8 arrives, apply 8 and then replay 9 from the inbox.
5. If 8 stays missing too long, reconcile against the source/outbox by deadline rather than hot-requeuing forever.

If a consumer keeps version 9 unacked with `prefetch=1` while version 8 sits **behind it in the same queue**, it can deadlock itself. A durable hold avoids head-of-line blocking without losing events.

### 20.2. Rebuilding projections does not mean resending payments

When building a new projection from history, you can use:

```text
projectionScope = orders-report-v2-rebuild
eventId = evt-8
```

Reapplying events into a **new projection scope** is valid. However, **never re-run already completed captures/emails** simply because of a rebuild; external effect scopes must stay intact or be isolated from the replay pipeline.

### 20.3. Single Active Consumer is not enough to protect business effects

SAC only restricts a queue to **one active consumer registration**. `prefetch>1`, async workers, and external APIs can still execute concurrently. Failovers still cause redeliveries. Therefore, **unique operation keys, state machines, version checks, and idempotency** remain necessary even with SAC enabled.

## 21. Retention: how long idempotency evidence must live

If `business_operations` or `processed_events` is purged too early, a message re-driven from a DLQ weeks later may be treated as a **brand-new operation**.

```text
T0     Capture cap-42 completes, marker committed.
T0+7d  Cleanup deletes marker.
T0+21d Operator re-drives DLQ containing evt-42.
        Consumer has no marker → risk of re-capturing.
```

Size retention to match the **replay window and business lifecycle**, not just the work queue's TTL.

### 21.1. Timeframes to compare

| Source | When can an old operation reappear? |
| --- | --- |
| RabbitMQ redelivery | On consumer crash/reconnect or queue failover |
| Publisher outbox | On unknown confirm/replay after outage |
| Retry queues | After TTL/backoff/deadline |
| DLQ/manual re-drive | After days, weeks, or support workflows |
| Batch import/rebuild | Potentially months or years later |
| External provider | Provider idempotency retention, settlement/audit window per contract |
| Legal/compliance requests | Governed by dedicated retention/retrieval policies |

**You do not always need to keep every processed marker forever.** You can retain the **business operation ledger** longer, archive/tombstone scoped keys, or enforce manual review for old messages beyond the supported replay window. Marketing notifications may use shorter retention than financial operations, though campaign reruns and post-incident DLQ re-drives must still be considered.

### 21.2. Provider key TTL differs from idempotency DB TTL

A payment gateway may retain request idempotency keys only for a fixed duration. If your DB remembers `cap-42` for 180 days while the provider deduplicates for only 24 hours under its contract, retrying an external call on day 30 **is no longer protected by the provider**. The application must rely on **ledger/status lookup/reconciliation or manual approval**, rather than sending a request and assuming the provider cache will block it.

### 21.3. Key scope changing across service upgrades

If the database key is `(consumerGroup,eventId)` and a release renames the consumer group, old markers will no longer match. Decouple **stable effect identity** from Pod/deployment names. Using a new scope intentionally makes sense when rebuilding a projection, but class/queue renames must never silently reset payment idempotency.

## 22. Duplicate deliveries, retries, and backpressure

A broker resource alarm or downstream outage can drive retry rates sharply upward. Duplicates alone do not always corrupt data when consumers are idempotent, yet they still consume **network bandwidth, CPU, DB unique-index locks, provider API quotas, and queue replication storage**.

### 22.1. Bounded concurrency limits

| Component | Required limit |
| --- | --- |
| RabbitMQ consumer | Prefetch and thread concurrency sized to DB/provider capacity |
| Outbox/effect worker | Claim batch size, leases, in-flight provider calls |
| Gateway adapter | Connection pool, timeouts, rate limit, circuit breaker |
| Retry scheduler | Max attempts, deadline, exponential backoff + jitter |
| Outbox/inbox | Count/bytes quotas, oldest-age alerts |
| DLQ/quarantine | Retention, owner triage, max backlog age |
| Publisher | Publisher confirms, bounded in-flight publishes and returns |

Never open unbounded connections when RabbitMQ sends `connection.blocked`. Throttle intake/publishing rates, hold accepted work inside a quota-bounded durable store, and ramp back up gradually as the broker recovers.

### 22.2. Limit nested retries

```text
Spring Retry: 3 attempts / listener invocation
HTTP client: 3 attempts / gateway call
Broker delayed retry: 4 message rounds

Worst-case requests if layers are independent:
  3 × 3 × 4 = 36 outbound attempts
```

If an operation needs `maxBusinessAttempts=5`, define **which layer counts attempts** and bound the total; do not let each layer count independently while ignoring cumulative cost.

### 22.3. Stopping retries does not mean deleting the event

When attempts/deadline are exhausted or a permanent conflict occurs:

- Record `FAILED_FINAL`, `UNKNOWN`, or `MANUAL_REVIEW` per semantics.
- Notify the owner, preserving correlation/provider IDs and reason.
- Only ACK the source after the result/terminal state/handoff is durable.
- Never run infinite `basicNack(tag,false,true)` on poison events.
- Do not purge DLQs merely to quiet dashboard alerts.

## 23. Multi-consumer-group architecture: each side effect has its own owner

```mermaid
flowchart TB
    EX["orders.events<br/>OrderPaid(evt-42)"] --> BQ["billing.jobs"]
    EX --> NQ["notification.jobs"]
    EX --> LQ["loyalty.jobs"]
    BQ --> B["Invoice effect<br/>key=(order,FINAL,period)"]
    NQ --> N["Receipt email effect<br/>key=(paymentRequest,RECEIPT,EMAIL)"]
    LQ --> L["Reward grant effect<br/>key=(account,sourceTransaction,rule)"]
```

All consumer groups receive the **same eventId**, yet own **different business effects**. If unique markers are keyed solely by `eventId` in a system-wide table, Billing processing first can cause Notification/Loyalty to skip valid work.

Key event deduplication by `(consumerGroup, eventId)` or `(tenant, consumerGroup, eventId)`; business operation keys use **each effect's own scope**.

### 23.1. DLQ re-drives may replay to multiple groups

If only Notifications failed, yet an operator republishes `OrderPaid` to the **original exchange**, Billing and Loyalty can also receive the message again. When all consumers are idempotent, they skip already completed side effects. Still, design **per-group re-drives** to limit load and avoid waking unrelated consumer groups.

### 23.2. Sagas and compensation also require idempotency

A workflow may look like:

```text
Reserve inventory → Capture payment → Arrange shipping
                         |
                         +-- shipping failed → issue refund
```

A refund is a **compensating side effect**, not an automatic reversal guaranteed by RabbitMQ ACKs. Assign a stable `refundRequestId`, track `UNKNOWN`, use provider idempotency, and keep an audit trail. If the refund command is redelivered, never issue **two refunds** for the same compensation intent.

## 24. Observability: measure business effects instead of counting ACKs alone

Suppose RabbitMQ Management shows `payments.capture.commands` is empty with a high ACK rate. That is **not enough** to conclude all captures succeeded without duplicates. Consumers may have ACKed after writing to the outbox while the external gateway sits at `UNKNOWN`.

### 24.1. Minimum metrics across three layers

| Layer | Signal | Question answered |
| --- | --- | --- |
| RabbitMQ | `messages_ready`, `messages_unacknowledged`, deliver/redeliver rate | Is the message on the broker or delivered/ACKed? |
| Inbox/event | Dedupe hits, malformed events, message ID mismatches | Was the event redelivered or misidentified? |
| Business operations | `PENDING`, `PROCESSING`, `UNKNOWN`, `COMPLETED`, `FAILED_FINAL` | Where does the real side effect stand? |
| Concurrent workers | Lease owner/generation, stale writes rejected | Did two workers claim the same operation? |
| External API | Captures/sends attempted, provider accepted, timeouts | Did the provider receive the request or is it ambiguous? |
| Reconciliation | Status-query successes, oldest UNKNOWN age | How long to resolve ambiguous outcomes? |
| Notification | Scheduled, accepted, delivered, bounced, suppressed | At which layer does “sent” apply? |
| Conflict | Same operation key, different payload | Is there a bug or client key misuse? |
| Retention | Age of oldest replay, provider idempotency expiration | Is there risk of old duplicates slipping past markers? |
| Business invariant | Double charges, duplicate invoices, duplicate loyalty grants | Was business correctness violated? |

### 24.2. Illustrative application-side metric names

```text
business_effect_requested_total{effect_type}
business_effect_completed_total{effect_type}
business_effect_unknown_current{effect_type}
business_effect_failed_final_total{effect_type,reason}
business_effect_duplicate_skipped_total{effect_type}
idempotency_payload_conflict_total{effect_type}
external_provider_requests_total{provider,operation,outcome}
external_reconciliation_total{effect_type,outcome}
external_reconciliation_oldest_age_seconds{effect_type}
notification_intents_current{channel,status}
notification_provider_accepted_total{channel}
notification_delivery_receipt_total{channel,outcome}
business_effect_lease_expired_total{effect_type}
```

These are **application-specific metric names**, not built-ins from RabbitMQ or Spring AMQP. Avoid using `eventId`, `paymentRequestId`, emails, phone numbers, or `orderId` as Prometheus labels due to unbounded cardinality; emit IDs in structured logs/traces with appropriate retention and access controls.

### 24.3. Logging a payment operation

```text
INFO event-accepted eventId=evt-42 consumerGroup=payment-capture
INFO capture-intent-created operationId=cap-42 status=PENDING
INFO capture-claimed operationId=cap-42 generation=12
WARN provider-timeout operationId=cap-42 providerKey=merchant-7:CAPTURE:cap-42
INFO capture-status-unknown operationId=cap-42
INFO reconciliation-started operationId=cap-42
INFO reconciliation-result operationId=cap-42 state=CAPTURED txn=txn-88
INFO capture-completed operationId=cap-42 generation=12
```

Sample logs **exclude card/account numbers, tokens, OTPs, and raw payloads**. Do not treat `consumer ACK` as `capture-completed`; the two milestones have independent semantics.

### 24.4. Critical alerts

- `business_duplicate_charge_detected > 0`: investigate immediately under financial incident procedures.
- `UNKNOWN` payments exceeding the reconciliation SLA.
- Rising payload conflicts for the same operation key.
- Notifications in `PROVIDER_ACCEPTED` without receipts within provider SLA/capabilities.
- Growing outbox pending age or stale lease counts.
- Retry amplification exceeding quotas, broker `connection.blocked`.
- DLQ re-drives older than marker retention or provider idempotency TTL.
- High consumer ACK rate alongside dropping business completion rate.

Alerts must route to an **owner and runbook**, never auto-purging/re-driving/canceling transactions without reconciliation.

## 25. Runbook: suspected double charge despite an idempotency key

This is a financially impacting incident. Do not automatically refund, reverse, or delete ledger entries simply because an alert fired; first gather evidence and work with the owner/gateway through authorized procedures.

### Step 1 — Scope the business context

Collect:

- Merchant/tenant, `paymentRequestId`, `operationType`, amount/currency, provider reference.
- Domain `eventId`, AMQP `messageId`, `correlationId`, outbox intent ID.
- Related `providerTransactionId` values, gateway/ledger states.
- `status`, `generation`, `attemptsUsed`, and provider key of the operation.
- Timestamps for HTTP send, timeout, webhook receipt, DB commit, and consumer ACK.

Never post secrets or full payment payloads into public incident channels.

### Step 2 — Determine duplicate event vs. duplicate operation

| Evidence | Likely cause |
| --- | --- |
| Same `eventId`, same provider key, one gateway transaction | Broker redelivery/outbox replay with idempotent effect |
| Two different `eventId`s, same `paymentRequestId` | Multiple messages for one business request; operation dedup needed |
| One `paymentRequestId` but different provider keys across attempts | Bug generating a fresh external idempotency key |
| Same key, different amount/currency | Payload conflict / identity reuse |
| Same provider key yet two gateway transactions | Check provider scope/TTL/API semantics and reconcile |
| Two partial captures with different captureRequestIds | Potentially two valid operations; verify contract |
| One CAPTURE and one REFUND | Two distinct operation types; do not classify as duplicate |

### Step 3 — Inspect DB states distinguishing `PROCESSING`/`UNKNOWN`/`COMPLETED`

Read-only SQL example matching the lesson schema:

```sql
SELECT tenant_id, effect_type, operation_id,
       status, provider_key, provider_result,
       attempts_used, lease_owner, generation, updated_at
FROM business_operations
WHERE tenant_id = :tenant_id
  AND operation_id = :payment_request_id;

SELECT tenant_id, consumer_group, event_id, received_at
FROM consumer_inbox
WHERE tenant_id = :tenant_id
  AND event_id = :event_id;
```

If `PROCESSING`/`UNKNOWN`, never treat row existence as business success. If `COMPLETED`, cross-check the exact provider transaction ID and business ledger rather than trusting a value recorded from an unverified request.

### Step 4 — Inspect the RabbitMQ and retry path

- Was there a publisher confirm timeout followed by outbox relay replay?
- Was a consumer ACK lost after DB commit?
- Did a message enter the DLQ and get manually re-driven with a new event ID?
- Did an `@Async void` handler ACK before durable commit?
- Did two replicas claim the operation when `lease_until` expired without fencing?
- Did internal Spring Retry / HTTP client retries issue multiple requests with different keys?

Do not purge queues to “remove duplicates”, as they may contain unfinished work. To halt further side effects safely, perform a controlled **pause of effect workers/admission** while preserving durable intents.

### Step 5 — Reconcile with the provider

Query the gateway by **idempotency key/merchant/payment request/provider transaction IDs** via authorized APIs/procedures. Distinguish `AUTHORIZED`, `CAPTURED`, `SETTLED`, `REVERSED`, `REFUNDED`, `NOT_FOUND`, and `PENDING`. Never assume `NOT_FOUND` proves no transaction occurred if the provider is eventually consistent or past retention.

If **two captures** are verified, execute compensation per approval, provider contract, and accounting workflow. A refund is a new side effect requiring its own **refundRequestId and key**.

### Step 6 — Fix root cause and add regression coverage

1. Mint stable business request IDs at the API entrypoint.
2. Preserve `eventId` and `messageId` across all outbox retries.
3. Share a transaction between the consumer inbox marker and business operation unique key.
4. Pass the same provider key to the gateway; route timeouts to `UNKNOWN`.
5. Implement status queries/reconciliation and deadlines/manual review.
6. Enforce atomic worker claims, leases/fencing, and failover idempotency.
7. Account for provider retention and old re-drives.
8. Inject crash tests at every boundary (before/after HTTP, DB commit, RabbitMQ ACK).

### Step 7 — Close the incident by business result

Close only when every related operation reaches `COMPLETED`, `FAILED_FINAL`, `UNKNOWN` with an assigned owner, or evidenced compensation; ledger and gateway reconcile cleanly; and no worker can emit invalid requests. `queue ready = 0` **is not enough**.

## 26. Runbook: duplicate or missing email/SMS notifications

Notification incidents often require checking **the reverse direction**: did the provider really send twice, or did the application merely receive two callbacks? A broker may deliver twice while the provider sent once; conversely, the provider may have sent while the HTTP response dropped, prompting a retry.

### Step 1 — Identify a single send

Collect `notificationId`, `tenantId`, `recipientId`, `purpose`, `campaignId` or `scheduledOccurrenceId`, channel, `templateVersion`, provider message ID, `eventId`, and timestamps.

If two emails have **different scheduled occurrences** or different business purposes, they may be **two valid notifications**, and must not be suppressed solely by `userId`.

### Step 2 — Check unique intents and provider records

```sql
SELECT tenant_id, recipient_id, source_reference,
       purpose, channel, COUNT(*) AS intents
FROM notification_intents
GROUP BY tenant_id, recipient_id, source_reference,
         purpose, channel
HAVING COUNT(*) > 1;
```

This query only detects **duplicate notification intents under the current schema**; it cannot prove the provider sent two emails. Cross-check `provider_message_id`, responses/callbacks, message acceptance, and actual delivery states per contract.

### Step 3 — Separate the failure categories

| Symptom | Interpretation | Action |
| --- | --- | --- |
| Two intents with same key | Broken unique key/transaction | Fix DB constraint/creation flow |
| One intent, two provider message IDs | Possible retry after timeout | Check external idempotency/status, UNKNOWN policy |
| One provider ID, two delivery receipts | Likely duplicate provider callback | Deduplicate callback/event ID |
| Provider accepted yet user did not receive | Delivery/bounce/spam/address issue | Inspect receipts/provider suppression |
| User opted out yet message still sent | Broken compliance/pre-send check | Throttle worker, investigate policy |
| `SUPPRESSED` yet user received email | Sent outside intended workflow | Check another worker or marketing provider |
| Duplicate `OrderShipped` yet one intent | Internal idempotency likely worked | Do not conclude duplicate send from broker metrics alone |

### Step 4 — Choose a recovery policy

- For important emails with low duplicate harm, bounded retry may fit.
- For OTPs/sensitive notifications, never blindly resend expired content.
- If the provider lacks idempotency and the outcome is ambiguous, route to **manual review** or an owner-approved duplicate/miss policy.
- For marketing, re-verify consent/suppression per policy before any re-drive.

### Step 5 — Prevent recurrence

Add unique notification intent keys, provider message status tracking, retry budgets, outbox/leases, `UNKNOWN` age alerts, payload snapshots/versions, and duplicate-callback tests. Never change `notificationId` when retrying the same send intent.

## 27. Failure matrix: what idempotency protects vs. what it does not

| Failure scenario | Proper barrier | What cannot be inferred |
| --- | --- | --- |
| Consumer dies before ACK after DB commit | Marker + effect in same transaction | That RabbitMQ knows business completed |
| Publisher confirm lost | Stable event ID + outbox | That the first publish attempt definitely failed |
| Two different event IDs for same capture request | Unique operation key + gateway idempotency | That messageId-only dedup is enough |
| Two different captures allowed for partial payment | Distinct captureRequestIds | That each order may only capture once |
| Gateway timeout after side effect | UNKNOWN + status query | That timeout means no charge |
| Gateway idempotency key retention expired | Local ledger + reconcile | That provider remembers keys forever |
| Worker lease expires while HTTP is in flight | DB fencing + external idempotency | That fencing stops an already sent HTTP request |
| Email provider lacks dedup API | Risk-tier policy + UNKNOWN | That strict send-once can be guaranteed |
| Provider webhook fires twice | Unique provider event key | That two real side effects happened |
| Same key, different payload | Conflict validation/quarantine | That it is a valid retry |
| Notifications to same user for different campaigns | Purpose/occurrence-scoped key | That user ID alone suffices as key |
| Loyalty points event redelivered | Unique grant ledger + transaction | That `points += 100` is naturally idempotent |
| Version 9 arrives before version 8 | Conditional update + durable gap inbox | That event dedup preserves ordering |
| DLQ re-drive after cleanup | Retention/business constraints | That short-lived markers protect forever |
| Multiple queues receive same event | Per-consumer effect scope | That a global eventId marker fits all groups |
| Quorum queue/SAC | Availability/consumer delivery semantics | That the broker deduplicates by business ID |
| HTTP 202 from provider | Provider status reconciliation | That the side effect settled/delivered |
| Broker `connection.blocked` | Backpressure/outbox quotas | That opening new connections clears the alarm |
| Compensation refund | RefundRequest ID + provider idempotency | That RabbitMQ rolls back captures |

### Test a counterexample before claiming “idempotent”

If a design claims “at most one payment”, ask:

- What if two **different messageIds** request the same capture?
- What if two **consumer Pods concurrently** claim the operation?
- What if the HTTP gateway **succeeds but the response is lost**?
- What if Worker A's lease expires and Worker B runs while A still has HTTP in flight?
- What if the provider idempotency key **expires** and the DLQ is later re-driven?
- What if the same operation key arrives with a **different amount**?
- What if a retry arrives after the payment was already **refunded**?

Without answers grounded in the **business contract and durable state**, do not claim the workflow is truly idempotent.

## 28. Hands-on exercises for testing idempotent side effects

**Required environment:** Isolated development/test RabbitMQ or container/broker; test PostgreSQL; **mock** payment gateway/email provider. Do not test real charges/refunds, send emails/SMS to real users, delete production queues, or break quorum on serving clusters. Each exercise uses dummy `eventId`, `operationId`, and `providerKey` values and logs the timeline **delivery → claim → external request → state commit → ACK**.

### Exercise 1 — RabbitMQ redelivery after DB commit

1. Publish `PaymentCaptureRequested(eventId=evt-1, paymentRequestId=cap-1)`.
2. Listener inserts inbox + business operation + outbox in one DB transaction.
3. Let the DB commit, then **close the test consuming connection before ACK**.
4. Let RabbitMQ redeliver on another channel/consumer.
5. Verify the inbox unique marker causes the listener to skip creating a **second outbox intent**.
6. ACK the new delivery on the **new channel**.

**PASS:** the broker may deliver twice; business operation and outbox intent each have only 1 row.

### Exercise 2 — Publisher confirm timeout produces two message copies

1. Write `evt-2` into the transactional outbox.
2. Mock publish attempt #1 reaching the broker without the publisher seeing the confirm.
3. Outbox relay retries with the **same `messageId=evt-2`**.
4. Let the consumer receive both deliveries.
5. Verify `consumer_inbox(consumerGroup,evt-2)` and intent uniqueness accept only one logical event.

**PASS:** do not mint a fresh `UUID.randomUUID()` for the same event on each publish attempt.

### Exercise 3 — Two different event IDs, same paymentRequestId

1. Publish `evt-A` and `evt-B`, both carrying `(merchant-7,CAPTURE,cap-42)`.
2. Let two consumer Pods receive them concurrently.
3. Verify the unique business operation row prevents creating two outbox intents.
4. Verify the effect worker calls the mock gateway for **one business operation**, not two.
5. Confirm the inbox still records two valid event rows.

**PASS:** event dedup and business-operation idempotency are two distinct barriers.

### Exercise 4 — Same key, different amount

1. Send `(merchant-7,CAPTURE,cap-42,125000 VND)`.
2. Resend the same key with amount `150000 VND`.
3. Fingerprint/business validation must detect the conflict.
4. Create no new effect and do not report the second request as captured.
5. Persist an `IDEMPOTENCY_CONFLICT` case/quarantine with an owner.

**PASS:** reusing a key does not turn conflicting content into a “successful duplicate”.

### Exercise 5 — Gateway capture succeeds, then response is lost

1. Mock gateway receives `key=merchant-7:CAPTURE:cap-42` and executes capture.
2. Mock HTTP client throws `SocketTimeoutException` before receiving the response.
3. Worker writes `UNKNOWN`, not `FAILED` or a new capture ID.
4. Reconciliation queries the mock gateway by key and receives `CAPTURED, txn-88`.
5. Worker writes `COMPLETED` and reconciles the ledger.
6. Replay the message; verify the gateway capture count remains 1.

**PASS:** payment does not double charge even when the HTTP outcome is ambiguous.

### Exercise 6 — Lease expires, stale worker returns late

1. Worker A claims operation generation=12.
2. Keep A's HTTP request running past lease expiration.
3. Worker B claims generation=13.
4. A attempts to commit `COMPLETED` with generation=12 → DB `UPDATE 0 rows`.
5. B looks up the provider using the **same key** and completes generation-13 state.
6. Verify no request is sent with a new key and no worker overwrites another's result.

**PASS:** fencing protects the DB; provider idempotency protects the external effect.

### Exercise 7 — Single refund per compensation request

1. Mock capture `cap-42` as completed.
2. Generate `refundRequestId=refund-42` for a refund decision.
3. Publish the refund command twice with the same request ID.
4. Verify the refund operation uses its own key `(merchant,REFUND,refund-42)`.
5. Gateway processes only one corresponding refund.
6. Create another **contract-valid** refund request to prove you did not lock solely on `captureId`.

**PASS:** duplicate refunds do not happen, while valid partial refunds are not wrongly blocked.

### Exercise 8 — Notification intent republished

1. Create `OrderShipped(evt-8,shipment-8,recipient-8)`.
2. Publish the event twice (simulated redelivery).
3. Listener writes a notification intent unique per recipient+shipment+purpose+channel.
4. Verify only one email intent exists.
5. Test send-worker retries keeping the same `notificationId` without creating a new intent.

**PASS:** one logical notification intent regardless of delivery duplicates.

### Exercise 9 — One user with two valid notifications

1. Create WELCOME campaign A and WELCOME campaign B for user-42.
2. Verify two distinct operation keys are both scheduled.
3. Create two password-reset requests with different IDs for the same email address.
4. Verify deduplication does not key solely on userId/email address.
5. Replay the same resetRequestId and verify only one intent exists for that request.

**PASS:** dedup keys do not block distinct valid operations.

### Exercise 10 — Email provider without an idempotency API

1. Mock provider receives email then **drops response**.
2. Worker writes `UNKNOWN` and does not conclude `PROVIDER_ACCEPTED=false`.
3. Test the “no auto-resend on UNKNOWN” policy (at-most-once bias).
4. Test the “bounded resend” policy (at-least-once bias).
5. Measure potential duplicates/missed sends in the mock.
6. Document the tradeoff and escalation/manual review path.

**PASS:** never promise “exactly-once email” when the provider lacks a dedup/status contract.

### Exercise 11 — Duplicate provider callbacks

1. Mock provider invokes `DELIVERED` callback twice with the same provider event ID.
2. Webhook receiver validates signature/timestamp.
3. Insert unique `(provider, account, providerEventId)` inside a DB transaction.
4. Apply the notification state transition once.
5. Send a second callback with a different ID reporting DELIVERED; verify idempotent transition.

**PASS:** two callbacks neither create two business effects nor corrupt state.

### Exercise 12 — Outbound webhook with two subscribers

1. Create domain event `evt-12` and subscribers A/B.
2. Persist two delivery intents `(A,evt-12)` and `(B,evt-12)`.
3. B succeeds; A receives HTTP 503.
4. Retry **only A's intent**, keeping the same delivery ID.
5. Verify B does not receive extra deliveries due to A's retries.

**PASS:** per-subscriber scope; never let a global event ID block or retrigger all deliveries.

### Exercise 13 — Loyalty points credited twice

1. Create reward grant `sourceTransactionId=order-paid-13`.
2. Consumer processes the event twice.
3. Execute `UPDATE points += 100` only when `INSERT loyalty_grants` creates a new row.
4. Keep both statements in the same transaction.
5. Verify the wallet increases by **100, not 200**.
6. Create another valid `grantRuleId` to verify new rewards still credit normally.

**PASS:** non-idempotent addition is protected by grant-ledger uniqueness.

### Exercise 14 — Inventory with separate reserve/release keys

1. Create reservation `res-14`; process `RESERVE` twice.
2. Verify available stock decreases by only one operation.
3. Process `RELEASE(release-14)` twice; stock increases only once.
4. Create a new valid reservation for another order.
5. Verify the non-negative stock invariant and consistent ledger records.

**PASS:** never use `productId` or `orderId` alone as the key for every stock change.

### Exercise 15 — Version 9 arrives before version 8

1. DB projection for order-42 is at version=7.
2. Publish `evt-v9` before `evt-v8`.
3. Verify event dedup alone does not prevent out-of-order commits without a version guard.
4. Apply SQL conditional update requiring currentVersion=N-1.
5. Persist v9 in a durable inbox, ACK after inbox commit, process v8 then v9.

**PASS:** business ordering and event idempotency are enforced separately.

### Exercise 16 — DLQ re-drive after marker retention expires

1. Create completed `cap-16` and inbox marker `evt-16`.
2. Simulate old-marker cleanup while keeping the business operation ledger.
3. Re-drive `evt-16` from the test DLQ.
4. Verify the business operation key still blocks re-capture.
5. Simulate expired provider idempotency retention in the mock; verify the system **does not blindly retry**.
6. Require reconciliation/manual review if the business outcome can no longer be verified.

**PASS:** never hinge long-term safety on short-lived processed-event markers.

### Exercise 17 — Chaos: crash around every transaction boundary

1. Inject crash **before inbox commit**: RabbitMQ redelivers, no lost intent.
2. Inject crash **after inbox commit before ACK**: redelivery does not create a second outbox row.
3. Inject crash **after worker claim before external HTTP**: bounded lease recovery.
4. Inject crash **after provider success before DB result commit**: `UNKNOWN`/status lookup, no double effect.
5. Inject crash **after DB COMPLETED commit**: worker/consumer restart does not re-execute effect.
6. Test everything under two consumer replicas and two worker replicas.

**PASS:** business effect count stays bounded; every pending/UNKNOWN operation has an owner/recovery path.

### Exercise 18 — Capacity and retry storms

1. Set small quotas on the effect outbox and worker in-flight concurrency.
2. Mock provider returning sustained 503/429 responses.
3. Verify backoff/jitter and bounded `maxAttempts`.
4. When quotas fill up, throttle admission or pause scheduling **without dropping accepted jobs**.
5. When the provider recovers, ramp worker throughput gradually within rate limits.
6. Monitor oldest pending/UNKNOWN age and DLQ depth.

**PASS:** retries do not amplify load unboundedly; accepted work stays durable.

### Practical acceptance matrix

| Category | Acceptance criterion |
| --- | --- |
| Message identity | Stable eventId/messageId across publisher retries |
| Business identity | Same paymentRequestId never creates two captures |
| Conflict | Same key/different payload is never treated as success |
| Database atomicity | Inbox + operation + outbox commit together |
| Consumer ACK | ACK only after DB commit/durable handoff |
| External API | UNKNOWN has reconciliation; key remains unchanged |
| Concurrent workers | Atomic claim/lease/fencing prevents stale writes |
| Email/SMS | Provider accepted separated from delivered; dedup limits known |
| Webhooks | Per-provider inbound and per-subscriber outbound scopes |
| Ledger/counts | Rewards/inventory never double-applied |
| Causal ordering | Version gate in addition to event dedup |
| Retention | Old DLQ replays create no new effects |
| Overload | Quotas/backpressure/bounded retry budgets |
| Recovery | Chaos tests at every commit/ACK boundary |

## 29. Case study: one checkout, two charges, and three emails

An e-commerce platform uses RabbitMQ to decouple Order API, Payment Service, and Notification Service. Each payment command flows through exchange `payments.commands`; outcome events fan out to `orders.projection` and `notifications`.

**Initial design:**

- When an HTTP client clicks pay, Order API generates `messageId=UUID.randomUUID()` before each publish attempt.
- The Payment consumer calls the gateway with `idempotencyKey=UUID.randomUUID()` on every handler execution.
- Only after the gateway returns HTTP 200 does the consumer write to the DB and ACK RabbitMQ.
- The Notification consumer sends the email directly before setting an `emailSent=true` flag.
- There is no business operation key, no outbox/inbox, and no `UNKNOWN` state.

### 29.1. Simulated incident timeline

```text
10:00:00.000  Client Pay(order-42, paymentRequestId=cap-77, 125000 VND).
10:00:00.050  API publishes msg-A, broker receives it; publisher confirm response lost.
10:00:00.500  API retries publishing msg-B (new messageId).
10:00:01.000  Payment worker A receives msg-A, calls gateway key=random-A.
10:00:01.100  Gateway CAPTURED txn-A.
10:00:01.101  Worker A crashes before DB commit and consumer ACK.
10:00:01.200  Payment worker B receives msg-B, calls gateway key=random-B.
10:00:01.300  Gateway CAPTURED txn-B.
10:00:01.400  Worker B writes payment COMPLETED, ACKs msg-B.
10:00:01.500  Broker redelivers msg-A; worker C calls gateway key=random-C.
10:00:01.600  Gateway may capture again unless contract blocks it.
10:00:02.000  Notifications receives outcome event and sends email.
10:00:02.050  Notification provider accepted, worker loses response.
10:00:02.100  Worker retries with a new send ID and resends email.
10:00:03.000  An outcome event is re-driven, potentially sending the email again.
```

These timestamps/outcomes are **simulated** to analyze mechanics rather than asserting every gateway allows three captures; providers may enforce additional invariants on authorization amount, partial captures, or transaction limits. The structural defect is that the application **did not preserve stable identities** and **did not reconcile external outcomes**.

### 29.2. Why did each control layer fail?

| Component | Failure | Solution |
| --- | --- | --- |
| Publisher | Minted fresh UUID for same command per retry | Transactional outbox, stable event ID |
| Broker | Can deliver two published copies plus redelivery | Treat duplicates as normal, do not blame broker |
| Payment consumer | Deduped messageId only, no business operation ID | Unique `(merchant,CAPTURE,paymentRequestId)` |
| Gateway adapter | Each retry used a different external idempotency key | Stable provider key and status reconciliation |
| Payment state | No `UNKNOWN` | Persist UNKNOWN, query provider |
| Consumer ACK | DB commit and ACK were non-atomic | Inbox/outbox, ACK after durable handoff |
| Notification | Sent directly, set flag afterward | Unique notification intent + outbox |
| Email provider | Missing/unused dedup API | Explicit duplicate-risk contract, status reconciliation |
| Observability | Counted only ACKs and queue depth | Measure provider transactions, operation states, dedup/conflicts |

### 29.3. Redesigned architecture

```mermaid
flowchart TD
    API["PayOrder<br/>requestId=cap-77"] --> DB["Order DB transaction<br/>unique capture intent + outbox"]
    DB --> R["Publisher relay<br/>eventId=evt-cap-77 stable"]
    R --> MQ["RabbitMQ"]
    MQ --> P["Payment inbox transaction"]
    P --> OP["Business operation<br/>CAPTURE cap-77 + effect outbox"]
    OP --> W["Payment worker<br/>lease + generation"]
    W --> G["Gateway idempotency<br/>merchant:CAPTURE:cap-77"]
    G --> STATE["COMPLETED / UNKNOWN + reconcile"]
    STATE --> EV["PaymentCaptured(evt-result-77)"]
    EV --> N["Notification inbox + unique intent"]
    N --> E["Email worker / provider"]
    E --> NS["ACCEPTED / DELIVERED / UNKNOWN"]
```

**Guards:**

1. Request `cap-77` creates only one business capture intent per merchant scope.
2. Outbox event `evt-cap-77` keeps the same `messageId` across all publish attempts.
3. Inbox + business operation + effect outbox commit in one transaction; message is ACKed after commit.
4. The payment worker uses a **stable provider idempotency key**, status queries, and `UNKNOWN` handling.
5. If the provider processed the request but the response was lost, reconciliation records the existing result rather than creating another capture.
6. The `PaymentCaptured` domain event has its own ID, **emitted only after the capture result is proven**; the relay can still replay that same event ID.
7. Notification intent is unique by `(recipient, paymentRequestId, RECEIPT, EMAIL)`; sending maintains separate status/retention.
8. If the email provider lacks idempotency, the system documents the tradeoff explicitly and uses an `UNKNOWN` policy instead of promising strict zero duplicates.

### 29.4. Acceptance test outcomes

| Test | Expectation |
| --- | --- |
| Publisher confirm lost, replay outbox | Single capture operation |
| Two different messageIds, same cap-77 | Single capture operation |
| Gateway capture success, HTTP timeout | UNKNOWN → reconcile → single provider transaction |
| Worker crash before ACK | Consumer redelivery creates no new intent/effect |
| Two worker leases overlap | Fencing prevents DB overwrite; external idempotency preserves single effect |
| Notification event redelivery | Single notification intent |
| Email provider timeout | Policy-driven UNKNOWN/retry, never fake delivered status |
| Payment refund compensation | Single refund per refundRequestId, distinct from capture |
| Manual DLQ re-drive past retention | Protected by local business ledger and provider reconciliation |

**Lesson:** “a message is processed once” is too vague. Distinguish **event accepted**, **payment captured**, **email send provider-accepted**, and **recipient delivered**; each milestone needs its own ID, status, and evidence.

## 30. Review questions and design exercises

1. What does idempotency mean in a RabbitMQ consumer? Does it mean the broker never redelivers?
2. Why does `publisher confirm ACK` not prove a payment was captured?
3. Why can a message still be redelivered even when the consumer ACKs after DB commit?
4. What is the difference between `eventId` and `paymentRequestId` in deduplication?
5. When an order allows two valid partial captures, what is the risk of using `orderId` as the sole idempotency key?
6. Same `CAPTURE` key with a different amount: should the system return the old result, create a new capture, or raise a conflict?
7. When does `UNKNOWN` arise? Why does a timeout not mean the side effect never happened?
8. Why can a PostgreSQL transaction not roll back a payment gateway capture?
9. Which part of the ACK/commit failure window do transactional inbox and outbox resolve?
10. Should you hold a DB transaction open during a 30-second payment API call?
11. What do leases and fencing generations protect? What can they not protect?
12. Across which situations must a provider idempotency key remain unchanged?
13. Why must you know the provider's idempotency retention window when re-driving a DLQ weeks later?
14. Can `AUTHORIZED`, `CAPTURED`, `SETTLED`, and `REFUNDED` be treated as the same state?
15. Can a refund reuse a capture's idempotency key? Why or why not?
16. If a user receives both a WELCOME email and a PASSWORD_RESET email, should you deduplicate on user ID alone?
17. Which field must distinguish a November reminder from a December reminder in the operation key?
18. Does email provider accepted equal the email reaching the user's inbox?
19. Does an SMTP `Message-ID` guarantee the user will not receive duplicate emails?
20. If an email provider drops the response after accepting a send, can the app simultaneously guarantee zero duplicates and zero missed sends?
21. When the same `notificationId` is retried multiple times, should you mint a new notification ID per attempt?
22. Why must user opt-out/suppression be checked at send time according to policy?
23. Does an inbound webhook's provider event ID require signature verification before being trusted?
24. Why must outbound webhook delivery intents be scoped per subscriber?
25. How should state handle two `DELIVERED` callbacks with different provider event IDs for the same notification?
26. Why is `wallet.points += 100` not idempotent? How is a grant ledger used?
27. Should `RESERVE` and `RELEASE` commands on the same reservation share one ID?
28. Is updating a projection with `status=SHIPPED` always idempotent and properly ordered?
29. Do SAC and quorum queues automatically provide exactly-once business effects?
30. Can `x-death.count` serve as the payment capture attempt counter?
31. Why does `FAILED_FINAL` differ from `UNKNOWN`?
32. When an effect worker crashes after external success before committing the DB result, what must happen?
33. If a notification is already `SUPPRESSED`, should redelivery automatically send the email?
34. When a publisher retries with a new eventId, what role does business-operation uniqueness play?
35. Why should you not use `eventId` as a system-wide unique marker across all consumer groups?
36. Can a DLQ re-drive back to the original exchange affect consumer groups that already succeeded?
37. When `processed_events` is purged after 7 days and manual replay happens on day 30, what still protects the effect?
38. Which metrics distinguish broker duplicates from business double charges?
39. Which resources besides consumer CPU can retry storms exhaust?
40. What tradeoff must a workflow choose and document when calling an external API that supports neither status queries nor idempotency?

**Key answer pointers:** (1) repeating the same logical operation does not multiply business effects; (2) confirms belong to publishing; (3) lost ACKs trigger redelivery; (4) event identity differs from operation identity; (5) blocks valid partial captures; (6) conflict; (7) lost response, never blind-retry; (8) external side effect sits outside DB transaction; (9) durable handoff; (10) no; (11) DB stale writes, not in-flight HTTP calls; (12) every retry/replay of the same operation; (13) provider caches expire; (14) distinct business states; (15) refund is a different operation; (16) no; (17) scheduled occurrence; (18) no; (19) no; (20) not without a provider contract; (21) no; (22) consent/compliance accuracy; (23) yes; (24) each subscriber is independent; (25) idempotent state transition; (26) unique grant ledger + transaction; (27) separate operation types/IDs; (28) needs a version transition guard; (29) no; (30) no; (31) ambiguous outcome differs from terminal failure; (32) status reconciliation; (33) no unless a new decision occurs; (34) blocks duplicate operations across event IDs; (35) distinct effects; (36) yes; (37) operation ledger/retention/reconciliation; (38) provider transaction counts, operation states, dedup/conflict/UNKNOWN; (39) DB/network/provider quotas/disk; (40) at-most-once vs. at-least-once and manual review.

## 31. Production checklist: idempotency across RabbitMQ and external systems

| Question | Acceptance criterion |
| --- | --- |
| Is “one business operation” explicitly defined? | Has operation ID, type, scope, and outcome |
| Are message/event IDs separated from business operation IDs? | Yes, never conflated unconditionally |
| Do publisher retries keep stable event IDs? | Transactional outbox and messageId policy in place |
| Are two different event IDs with the same paymentRequestId blocked from duplicating effects? | Unique business operation key enforced |
| Do captures and refunds use separate IDs/types? | Yes, allowing valid partial operations |
| Are amount/currency/payee validated on key reuse? | Canonical payload conflict handling enforced |
| Are tenant/merchant ownership and authorization checked? | Yes, keys never replace authorization |
| Does the inbox marker have a unique composite key per consumer effect? | Yes, avoiding cross-blocking Billing/Audit |
| Do inbox + operation + outbox intent commit in one transaction? | Yes, eliminating ACK windows that lose intent |
| Are Spring AUTO ACK or Java manual ACK used properly? | Yes, ACK after commit/durable handoff |
| Do workers call external APIs outside DB transactions? | Yes, no open DB transactions across network calls |
| Do workers claim operations atomically with leases? | Yes, no uncontrolled concurrent execution |
| Is a fencing generation enforced on lease expiry? | Yes, stale writes rejected |
| Are external provider keys invariant across retries? | Yes, never randomized per HTTP attempt |
| Have provider semantics/retention been verified? | Documented clearly, with status lookup where available |
| Is there an `UNKNOWN` state with an owner and deadline? | Reconciliation/manual review in place |
| Is ACCEPTED separated from COMPLETED/SETTLED/DELIVERED? | Explicit contract per side effect |
| Do retries enforce max attempts, deadline, and backoff/jitter? | Yes, avoiding storms |
| Is there a stop policy for permanent/ambiguous errors? | Yes, no blind retries |
| Do payments have an audit/ledger and unique external transaction mapping? | Yes, reconcilable |
| Do notification intents have unique keys per purpose/channel/recipient? | Yes, never blocking valid notifications |
| Is the notification template/content snapshot policy clear? | Yes, same key never silently changes payload |
| Are email/SMS providers lacking idempotency modeled honestly? | Owner-approved at-most/at-least-once tradeoff |
| Is notification provider accepted stored separately from delivered? | Separate states maintained |
| Are consent/suppression/OTP expiry checked at send time? | Enforced per notification type and policy |
| Do inbound webhooks verify signatures and deduplicate? | Dedicated provider/account/event keys |
| Are outbound webhooks scoped per subscription? | Stable deliveryId and per-subscriber retries |
| Do loyalty/inventory increments/decrements have ledger uniqueness? | Marker + effect inside a transaction |
| Do ordering/projections enforce version guards? | Yes where business requires ordering |
| Are SAC/quorum not used as substitutes for idempotency? | Duplicate/failover tests present |
| Do DLQ re-drives use proper scoping and stable identities? | Audited, never silently resetting business operations |
| Does marker/ledger retention match the replay window? | Checks oldest DLQ age/provider key TTL |
| Do outbox/inbox/worker quotas apply backpressure? | Yes, bounded RAM and in-flight work |
| Are external-effect metrics and UNKNOWN age tracked? | Alerts aligned with SLOs |
| Do double-charge and duplicate/missing-email runbooks exist? | Assigned owners and reconciliation procedures |
| Are there chaos tests dropping publisher confirms/consumer ACKs/HTTP results? | Business effect counts verified |
| Have side effects been verified across restarts/rolling deploys? | Proper lease recovery confirmed |
| Are RBAC, TLS, secret rotation, and sensitive-payload redaction active? | Idempotency data protected |
| Is a compensation/partial-refund workflow approved? | Yes, compensation is also idempotent |
| Are guarantee limits documented in API/SLO docs? | No overclaiming exactly-once beyond provider capabilities |

### Review checklist for a pull request introducing a new side effect

A reviewer should ask in order:

1. **What identifies the operation that must not repeat?** Can it change across retries?
2. **If two different event IDs request the same effect**, what constraint blocks duplication?
3. **If the consumer crashes after DB commit, before RabbitMQ ACK**, what happens?
4. **If the provider succeeds but the response is lost**, does the code retry with a different key?
5. **If two workers both claim or a lease expires**, who is allowed to commit the result? Could an old HTTP call still be running?
6. **Which milestone counts as success**: intent persisted, provider accepted, captured, settled, or delivered?
7. **If the same key arrives with a different payload**, does it raise conflict/quarantine instead of faking success?
8. **If re-driven 30 days later**, do the ID/ledger and provider contract still protect the effect?
9. **If the provider lacks idempotency**, are the duplicate/missed-send risks accepted and documented?
10. **Are there metrics and tests proving exact effect counts under crashes and duplicates?**

If any answer is unclear, the side effect cannot yet be considered idempotent for production.

## 32. Summary

**Idempotency in RabbitMQ is a property of your business workflow**, not of `basicAck`, publisher confirms, delivery tags, durable queues, or quorum queues. RabbitMQ may redeliver and publishers may retry; the system must tolerate duplicate events without **multiplying side effects beyond the contract**.

For **payments**, use a stable business operation key for each `AUTHORIZE`, `CAPTURE`, `REFUND`, and other valid operation; validate payload conflicts; apply database unique constraints, outbox/inbox, external idempotency keys, and an `UNKNOWN` state when gateway responses are lost. Never blindly retry charges; reconcile with the provider/ledger before deciding to resend.

For **notifications**, key send intents by recipient, purpose, campaign/occurrence, and channel. Persist durable notification intents before ACKing RabbitMQ, track `PROVIDER_ACCEPTED` separately from `DELIVERED`, verify suppression/expiry, and respect limits when email/SMS providers **do not support idempotency**. For webhooks, keep event/delivery IDs stable, deduplicate inbound events, and retry independently per subscriber.

For side effects such as **inventory adjustments, loyalty points, invoicing, or analytics**, use ledgers/unique business keys and atomic transactions. Furthermore, event deduplication alone does not solve version ordering, retention, or stale-worker hazards: add version guards, leases/fencing, durable gap inboxes, backpressure, and runbooks.

**Final criterion:** every logical business operation must reach a **correct, durable, observable, and reconcilable** outcome — whether the message is delivered once, multiple times, or returns after an incident.

### References

- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/confirm boundaries, unacknowledged deliveries, and redelivery.
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability): failure windows, publisher confirm uncertainty, and recovery.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): message properties, manual acknowledgements, and channel recovery.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queues, durability, queue types, and delivery semantics.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replicated queue behavior, delivery-limit, and failover.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering, retry routing, and reliability of internal republishing.
- [RabbitMQ – Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): outstanding deliveries and consumer throughput.
- [RabbitMQ – Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): publisher blocking/backpressure under broker resource pressure.
- [Spring AMQP – Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `@RabbitListener`, acknowledgement modes, and lifecycle.
- [Spring AMQP – Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): reject/requeue/recovery handling.
- [Spring AMQP – RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publishing, publisher confirms, and returns.
- [Spring Framework – Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): `@Transactional` and transaction boundaries.
- [PostgreSQL – INSERT/ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): atomic inserts and unique-conflict handling.
- [PostgreSQL – Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): primary keys, composite unique constraints, and invariants.
- [PostgreSQL – Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): concurrency/locking for designing state claims.
