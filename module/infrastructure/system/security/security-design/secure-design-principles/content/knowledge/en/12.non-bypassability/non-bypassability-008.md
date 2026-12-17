# Protecting Event Consumer Paths

In an *event-driven architecture*, an API typically checks permissions strictly before allowing users to update orders, issue refunds, or export data. Yet the same action can be performed **indirectly** by a consumer when an event appears on a topic, queue, or event bus. If the consumer assumes "a message already inside the broker must be valid," a compromised producer, a replay path, or a message-republishing tool can **bypass the API's safety checks**.

Example: a refund API permits only staff authorized up to 5 million VND after request approval. A consumer receives a `PaymentRefundRequested` event and calls the payment gateway using service privileges. If any producer allowed to write to the topic can send `amount = 50 million` and `approved = true`, API protection fails to stop unauthorized refunds. This is a **bypass via the event consumer path**.

In the **Non-bypassability** chapter, the design requirement is that **no path may circumvent mandatory security controls**, including asynchronous paths, administrative paths, retries, replays, or dead-letter queues. This lesson focuses on defining trust boundaries, verifying event origin, enforcing permissions and context at consumers, minimizing workload privileges, controlling state, preventing replay abuse, and failing securely.

## 1. What Is an Event Consumer Path?

An event-processing system typically consists of:

- **Producer:** APIs, business services, automated schedules, or external integrations emitting events.
- **Transport:** topics, queues, event buses, or streaming systems responsible for delivering/retaining messages under specific guarantees.
- **Consumer:** processes or workers subscribing to events, verifying conditions, and performing processing.
- **Downstream resources:** databases, object storage, payment APIs, secret managers, or notification services used by the consumer.
- **Error paths:** retries, retry topics, dead-letter queues (DLQs), replay tools, manual recovery procedures, and reconciliation mechanisms.

A business path can branch across multiple routes:

~~~mermaid
flowchart LR
    USER["User"] --> API["Refund API: authenticate and check permissions"]
    API --> DB[("DB: transactions and requests")]
    DB --> OUT["Transactional outbox"]
    OUT --> BROKER["Topic / Queue"]
    BROKER --> CON["Refund consumer: verify event and state"]
    CON --> PAY["Payment provider"]
    CON --> AUD[("Audit")]
    BROKER --> RETRY["Retry / DLQ"]
    RETRY --> REVIEW["Authorized replay tool"]
    REVIEW --> CON
~~~

The attack surface is not limited to Internet-facing APIs. It includes **topic publish permissions, routing configuration changes, ability to emit schema-compliant messages, subscribe/consume permissions, DLQ replay permissions, DB state modification permissions, and consumer credentials**. Attackers may try reaching downstream operations via any of these paths.

### 1.1. Events Differ from Commands

- **Events** describe something that already happened according to an authoritative emitter, e.g., `OrderPaid`, `PaymentAuthorized`, or `InvoicePublished`.
- **Commands** express a request to perform an action, e.g., `RefundPayment` or `ExportReport`.

In practice, some systems name messages like events yet **consumers treat them as commands**. Whenever a message can directly trigger refunding money, granting permissions, or sending data externally, the consumer must check permissions and state commensurate with the **actual impact**, not rely on event-name suffixes.

### 1.2. Why Are Asynchronous Paths Easily Overlooked?

APIs typically sit behind authentication/authorization middleware; consumers may not pass through that middleware. Producers and consumers may be owned by different teams, run under different workload identities, process messages minutes or days later, and lack a live user session. Events arriving via retry/replay may follow a code path different from the original direct request.

**Invariant to protect:** every sensitive action a consumer performs must be authorized within the proper business and technical context, **whether the event came from the main API, an internal producer, a retry, a DLQ, or a replay tool**.

## 2. Non-bypassability in an Event Pipeline

**Non-bypassability** emphasizes that designed checkpoints cannot be evaded via an alternate execution route. For event systems, control at least three distinct layers:

1. **Send/receive permissions:** which producer may publish to which topic/queue; which consumer group may subscribe, ack, or forward; who may edit ACLs/routing?
2. **Event validity:** is the origin trusted, is the message the right type/schema/version, is data intact and contextualized, and is it replayed or spoofed?
3. **Side-effect execution permission:** is the specific action on the transaction, tenant, resource, or external API still allowed at execution time?

A call may pass the first layer and still need to be blocked at the second or third.

| Question | Control example | What it does not replace |
|---|---|---|
| Who published? | Broker ACLs, workload identity, origin auth, or signature/MAC when suitable | An authorized producer can still be compromised or emit bad business data |
| Is the message well-formed? | Parsers, schema/versioning, data limits, event-type allowlists | Valid schema does not prove the requester may issue a refund |
| Did the event actually happen? | Authoritative source records, transaction/outbox, business state | Record existence alone may not authorize a new side effect |
| May it execute? | Policy on action + resource + tenant, limits, state/approval | An `ALLOW` decision may need binding to object version and timestamp |
| Executed validly only once? | Idempotency keys, inbox/ledger, transactions, and reconciliation | Dedup does not prove authorization or eliminate all races |
| Auditable? | Independent audit, event origin, requester, consumer, outcome | Logs do not stop bad operations and must not contain secrets |

**Forbidding security shortcuts** does not mean calling the same policy service over the network at every step. Controls can be layered, cached with expirations and conditions, or rely on bound approvals/proofs. The goal is that **no operational path skips mandatory conditions**.

## 3. Threat Model: What Can Attackers Control?

Before picking technologies, outline realistic scenarios separating **knowing event structure** from **having permission to send messages**.

| Scenario | Attacker capability | Goal to prevent |
|---|---|---|
| Malicious user | Sends syntactically valid API requests, alters IDs/tenants/payloads | API must not emit events containing out-of-scope actions |
| Compromised low-privilege producer | Holds publish credentials on some topics, can craft unusual payloads | Must not trigger privileged consumers or cross tenant/scope boundaries |
| Leaked publish credentials | Sends messages directly bypassing business controllers | Block forged events; limit publish scope and side effects |
| Compromised consumer | Holds subscribe, DB, storage, or partner API permissions under service identity | Limit damage via least privilege, quotas, and downstream controls |
| Operator with replay permissions | Can select messages and request re-execution | Must not bypass approvals or re-run sensitive tasks against policy |
| Transport failures | Delivers duplicate, out-of-order, delayed messages, or drops responses | Idempotent handling; no state bypass and never open permissions on error |
| External integration producer | Sends webhooks or events signed with partner credentials | Accept only properly linked origins/event types and resources |
| Control-plane modifier | Alters topic policies, routing, consumer deployments, or secrets | Separate admin privileges, audit, and protect change paths |

Important: **an authenticated broker does not make message contents absolute truth**. A service authorized to publish can still have bugs or be breached. Consumers must separate what can be trusted as-is, what must be re-verified against authoritative sources, and which conditions must hold until side effects fire.

## 4. Mapping Trust Boundaries from Producer to Downstream

A pipeline typically crosses multiple boundaries:

~~~mermaid
flowchart TD
    U["User / partner"] -->|"Untrusted input"| P["Producer API"]
    P -->|"Check permissions and commit"| S[("Source of truth")]
    S --> O["Outbox / dispatcher"]
    O -->|"Producer identity"| B["Broker: topic ACLs"]
    B -->|"Message lacks implicit authority"| C["Consumer: validate + authorize"]
    C -->|"State + idempotency"| D[("DB / inbox ledger")]
    C -->|"Least-privilege workload IAM"| E["External API / KMS / Storage"]
    B --> L["DLQ / retry"]
    L -->|"Controlled replay"| C
    C --> A[("Audit and alerts")]
~~~

Path verification questions:

- **User → API:** is requester identity server-verified, and are resource and tenant permissions checked before creating the request?
- **API → DB/outbox:** is the event created from **committed state** and verified context, or from client-declared payloads?
- **Dispatcher → Broker:** does producer identity match the exact workload with publish rights only on needed topics?
- **Broker → Consumer:** does the consumer verify event type, schema, namespace/tenant, emitter, and identifiers at the needed trust level?
- **Consumer → DB/partner:** does the action bind to a still-valid record, idempotency, state, and approval? Are service credentials restricted?
- **DLQ → Replay:** who is authorized to resend, edit payloads, or reroute? Does it skip policy or trigger duplicate side effects?
- **Consumer → Audit:** are requester, producer, event, consumer, and outcome logged without leaking tokens or sensitive data?

**Avoid relying on a single shared assumption:** if producer, queue, and consumer all trust the same user-supplied `tenantId`, multiple control layers can fail together. Layers should verify information sources and enforce complementary, relatively independent constraints.

## 5. Authenticating Producers and Protecting the Broker

### 5.1. Granting Permissions by Topic and Workload Role

Broker ACLs/IAM should clearly answer:

- Which producer may **publish** to which topic or routing key?
- Which consumer group may **subscribe/consume**, ack, and manage offsets?
- Who may create/delete topics, alter retention, swap consumer groups, edit ACLs, or configure DLQs?
- Can a low-privilege service publish to topics triggering **payments, privilege grants, or data deletion**?
- Can dev/staging environments accidentally connect to production brokers or topics?

A notification service needing to send `NotificationRequested` should not have permission to publish `PaymentRefundApproved`. A reporting worker does not need cluster administration rights or routing control over financial streams.

Depending on the broker, topics can be segmented by business domain, sensitivity, environment, and emitter. Topic separation works only if **publish/subscribe policies and control-plane permissions** are configured to match.

### 5.2. Broker Authentication Differs from Business Authorization

A valid credential proves "service A may connect/publish" under broker policy. It does **not** prove:

- The user behind A's request holds permissions on the order.
- An `approved` field in the payload represents genuine approval.
- The event is non-duplicate, timely, and in-order.
- The side effect remains valid after business state changed.

Those checks belong to the authoritative emitter, the consumer, and downstream systems depending on architecture.

### 5.3. Message Integrity Across Boundaries

A trusted broker normally secures transport and enforces ACLs; across organizational boundaries, multiple transit channels, or payload-tampering risks, **signatures/MACs** or origin-authenticated envelopes can be used when suitable.

When applied, verify the exact key, issuer/channel, resource scope, schema version, timestamp/anti-replay, and payload canonicalization. Never verify a client-supplied signature field using a client-selected key or URL. **A valid signature confirms only origin/integrity per contract—it does not prove business permissions or execution-time validity.**

## 6. Designing Event Envelopes to Reduce Spoofing Risk

An event can carry metadata for tracing and verification:

~~~json
{
  "eventId": "evt-78421",
  "eventType": "PaymentRefundRequested",
  "schemaVersion": 2,
  "source": "refund-api-prod",
  "occurredAt": "2026-11-20T10:15:00Z",
  "tenantId": "tenant-a",
  "aggregateId": "refund-9501",
  "aggregateVersion": 7,
  "correlationId": "req-7412",
  "requesterId": "user-42",
  "payload": {
    "paymentId": "payment-884",
    "amountMinor": 1250000,
    "currency": "VND"
  }
}
~~~

This is an **illustrative format**, not a mandate that every event needs these exact fields or that metadata is automatically trusted. Consumers should recognize:

- **eventId:** message identifier for tracing and deduplication; requires a well-defined uniqueness scope.
- **eventType and schemaVersion:** dictate accepted parsers and handlers; reject unsupported versions rather than guessing structure.
- **source:** merely a string unless tied to an authenticated producer identity.
- **tenantId:** must be verified via source records, not taken as proof of authority just by appearing in the payload.
- **aggregateId and aggregateVersion:** help verify object state, ordering, or concurrency per model.
- **correlationId:** supports investigation; never substitutes for authorization.
- **requesterId:** records the initiator; not a self-authenticating credential.
- **payload:** holds only fields needed for processing; avoid putting raw access tokens, private keys, sensitive payment details, or unnecessary PII copies onto the broker.

If a consumer needs to reuse an **approval decision**, never trust `approved = true` filled in by arbitrary producers. Decisions must bind to an authoritative source record, approved content and version, or a tightly designed authorization mechanism.

## 7. Protecting Consumers at Execution Time, Not Only at Ingress

A side-effect-producing consumer should treat each event as **a processing request requiring verification**, even after successful broker delivery.

Reasoning sequence:

1. **Verify delivery channel:** subscriber is bound to the proper topic, workload permissions, and broker channel.
2. **Parse safely:** enforce size, schema, type, version, encoding, and unexpected-field limits.
3. **Verify origin and context:** message arrived from a producer authorized for this `eventType`; critical tenant/resource assertions cross-checked against authoritative sources.
4. **Verify action and state:** record is in a valid state with matching approval, limits, or permissions; enforce revocation policy.
5. **Deduplication and concurrency:** idempotency, locking/transactions, object versioning, and ordering handling.
6. **Execute with least service privilege:** invoke only necessary downstream operations, bounding resources and data scope.
7. **Record outcomes and audit:** persist success/failure status, event and requester trace; ack/retry per broker semantics.
8. **Fail securely:** never route invalid messages into a permission-skipping "legacy" branch.

### 7.1. An Insecure Consumer Example

~~~typescript
// UNSAFE: trusts any event reaching the topic and the approved field.
async function onRefundEvent(event: any) {
  if (event.approved) {
    await paymentGateway.refund({
      paymentId: event.paymentId,
      amount: event.amount
    });
  }
}
~~~

With an untrusted producer, replay tool, or leaked publish credentials, messages can trigger unauthorized refunds. The consumer checks neither tenant, approval records, limits, currency, idempotency, nor origin.

### 7.2. Controlled Consumer Pseudocode

~~~typescript
type RefundEvent = {
  eventId: string;
  eventType: "PaymentRefundRequested";
  schemaVersion: number;
  aggregateId: string;
  aggregateVersion: number;
  tenantId: string;
  paymentId: string;
};

async function consumeRefund(raw: unknown, delivery: DeliveryContext) {
  // Illustrates security logic; helpers require real implementation.
  // 1) Strictly verify channel/producer and schema.
  const event = refundSchema.parse(raw);
  if (event.eventType !== "PaymentRefundRequested" ||
      event.schemaVersion !== SUPPORTED_VERSION) {
    return await quarantine(delivery, "UNSUPPORTED_EVENT");
  }

  if (!trustedOrigin.allows(delivery.producerIdentity, event.eventType)) {
    return await quarantine(delivery, "UNTRUSTED_SOURCE");
  }

  // 2) Fetch authoritative record; DO NOT trust tenant/approved from event.
  const refund = await refundRepository.find(event.aggregateId);
  if (!refund || refund.paymentId !== event.paymentId ||
      refund.tenantId !== event.tenantId) {
    return await quarantine(delivery, "RESOURCE_MISMATCH");
  }

  // 3) Bind to real version, approval, and state.
  const decision = await refundPolicy.canExecute(refund, {
    expectedVersion: event.aggregateVersion
  });
  if (decision === "DENY") return await reject(delivery, "NOT_AUTHORIZED");
  if (decision !== "ALLOW") return await retrySafely(delivery, "POLICY_UNKNOWN");

  // 4) Reserve idempotently inside a concurrency-controlled transaction.
  const reservation = await refundLedger.reserveOnce({
    refundId: refund.id,
    version: refund.version,
    eventId: event.eventId
  });
  if (reservation.kind === "ALREADY_COMPLETED") return await ack(delivery);
  if (reservation.kind !== "RESERVED") return await retrySafely(delivery);

  // 5) Use only data read from the verified record.
  // Pass stable idempotency key downstream if provider supports it.
  const result = await paymentGateway.refund({
    paymentId: refund.paymentId,
    amountMinor: refund.amountMinor,
    currency: refund.currency,
    idempotencyKey: reservation.operationKey
  });

  await refundLedger.recordResult(reservation, result);
  await audit.recordRefundExecution(refund.id, event.eventId, result);
  return await ack(delivery);
}
~~~

**Do not use verbatim in production.** This snippet does not fully address crashes between external API calls and ledger writes, providers lacking idempotency support, eventual consistency, ambiguous timeouts, out-of-order delivery, transaction boundaries, or audit write failures. Real implementations require a **durable state machine**, concurrency controls, retry/reconciliation, and fault-injection tests. Especially if the consumer is not trusted to guarantee approvals on its own, the downstream payment service should enforce appropriate independent constraints as well.

## 8. Preserving Permission Context Between Producer and Consumer

### 8.1. User-Initiated Events

When a user creates a request capable of causing side effects:

- The producer API authenticates the user and checks permissions on action + resource + tenant at **request intake time**.
- Approval/delegation and scope are saved in authoritative server state; the event references that record.
- The consumer verifies state/approval at **execution time** per chosen policy.
- The consumer audits **both the initiating user and executing workload**.

Placing a raw user token into an event risks **expiration before execution, exposure to multiple subscribers, or mismatched audience**. Never use long-lived user tokens stored in a broker as the sole source for permission decisions. If delegating on behalf of users, explicitly design token exchange, audience, scope, TTL, and revocation.

### 8.2. Service-Initiated Events

Not every event has a live user. Scheduled reconciliation or expired-file cleanup jobs are emitted by approved services. Consumers then verify **workload origin, job type, task policy, data scope, and technical permissions**, rather than assuming an invisible admin user.

Service accounts must be bound to an owner and purpose. Never share human credentials or a single superuser token across all schedulers.

### 8.3. Permissions Changed While the Event Waited

An event can sit in a queue for hours; user permissions, limits, order states, or blocklists may change. Pick a concrete policy:

| Approach | When suitable | Controls needed |
|---|---|---|
| **Re-check permissions before execution** | Sensitive data, rapidly revocable operations | Available policy source, job state, handling when permissions are revoked |
| **Approved decision, immutably bound constraints** | Workflow must proceed even if user session ends post-approval | Approval record with scope, version, expiry, and policy-based cancellation |
| **Complete processing yet gate result access** | Output generation can proceed, while reading output needs live permissions | Download broker, TTL, temp result deletion, recipient checks |

No single answer fits every product. **What is mandatory is an intentional, evidenced decision applied consistently across all consumer/retry/replay paths.**

## 9. Transactional Outbox: Avoiding Out-of-Sync State and Events

Suppose the API writes "refund approved" to the database yet crashes before publishing the event. Conversely, if it publishes the event before the DB transaction commits and the transaction rolls back, the consumer may execute an action based on state that never legitimately existed.

The **transactional outbox** pattern lowers risk by recording **business mutations and an outbox event record in the same DB transaction**, after which a dispatcher pushes committed events to the broker:

~~~text
BEGIN TRANSACTION
  - verify version/state/approval;
  - update refund_request;
  - INSERT INTO outbox(event_id, aggregate_id, version, type, payload);
COMMIT

Dispatcher:
  - read committed outbox rows;
  - publish using granted producer permissions;
  - mark delivered after broker ack;
  - may resend if response is lost.
~~~

Outbox solves **consistency between DB state and event emission** under concrete assumptions. It **does not guarantee exactly-once side effects** on external systems, does not prove events are always authorized, and does not automatically prevent replays. Because dispatchers can emit the same event more than once, consumers still need idempotency.

### 9.1. Downstream Outputs Also Need Reliability Strategies

If a consumer must update a DB and emit a follow-up event, it may need its own transaction/outbox. If it must call a payment provider, a DB transaction and external API cannot be assumed atomic. Design state machines, operation IDs/idempotency keys, reconciliation, and ambiguous-outcome handling.

## 10. Duplicates, Replays, Ordering, and Idempotency

### 10.1. Do Not Assume the Broker Delivers Exactly Once

Many systems deliver **at-least-once** or provide transactional features within bounded scopes. In reality, consumers encounter:

- Duplicate messages from retries or redeliveries.
- Late messages arriving after state changed.
- Out-of-order events across partitions or streams.
- Consumers finishing work yet crashing before ack.
- External APIs succeeding yet timing out on response.
- Intentional replays from archives, DLQs, or operational tools.

Even if a broker advertises "exactly-once processing," verify **how far that guarantee reaches**. It rarely implies "calling an external refund API exactly once under all failures."

### 10.2. Idempotency by Business Impact

One refund request might emit multiple distinct events for the same action; deduplicating solely by `eventId` can be insufficient. Bind idempotency keys to **the logical operation**, e.g., `refundRequestId` + version or a durable operation ID, and persist processing status in a ledger.

| Case | Checking only eventId | Additional measures |
|---|---|---|
| Broker redelivers exact same event | Recognizes duplicate | Durable inbox/ledger, ack only after commit |
| Two events with different IDs for one refund | Both can slip past dedup | Key by logical refund operation, unique constraint/transaction |
| Consumer crashes after calling provider | Unsure whether provider executed | Provider-side idempotency key, status query or reconciliation |
| Stale event arrives after order state changed | `eventId` is unseen, yet action is no longer allowed | Verify version/state/approval at authoritative source |
| Replay from DLQ | Duplicate event may have incomplete history | Distinguish FAILED/IN_PROGRESS/COMPLETED, retry policy, and operator approval |

### 10.3. Ordering Is Not Always Globally Guaranteed

A topic may preserve order within a partition/key, not globally across the system. If business state demands ordering, choose proper partition/aggregate keys, store versions, and use conditional updates. Never assume "event A appeared first in the system" means every consumer processes A before B.

### 10.4. Replay Can Be a Protected Action

Replays are valuable for system recovery, yet can also cause **a second side effect** or reactivate revoked tasks. Replay tools must not arbitrarily rewrite payloads as "approved" and route them straight to privileged workers. Every replay requires origin checks, operator permissions, current state verification, idempotency, and audit trails.

## 11. Retries, DLQs, and Poison Messages Must Not Become Shortcuts

### 11.1. Classify Errors Before Deciding to Retry

| Error type | Example | Handling direction |
|---|---|---|
| **Malformed/unsupported data** | Invalid `schemaVersion`, missing required fields | Reject/quarantine; never fall back to permissive parsers or default ALLOW |
| **Untrusted origin** | Producer not permitted to emit this `eventType` | Reject, audit, and alert above thresholds |
| **Unauthorized or wrong state** | Unapproved refund, wrong tenant, canceled transaction | Do not execute; log exact reason, handle per policy |
| **Transient failures** | DB/KMS/policy service timeout | Retry with backoff, max attempts, and idempotency guarantees |
| **Ambiguous outcomes** | Payment provider timed out after possibly refunding | Reconcile state using operation ID before retrying call |
| **Poison messages** | Payloads that always crash consumers or exhaust resources | Enforce size/resource limits, quarantine/DLQ, prevent infinite loops |

**Never treat the DLQ as a "policy-free zone."** A message rejected for missing permissions does not become valid when an operator clicks retry. Before re-running, the system needs clear rules on eligibility and who may change source state.

### 11.2. Manual Replay Tools Require Dedicated Authorization

An ops dashboard may allow viewing the DLQ, fixing corrupted data, and re-submitting. This is a sensitive capability:

- Separate permissions for **viewing metadata**, **selecting messages**, **replaying**, **editing payloads**, and **changing routing/topics**.
- For financial or privilege-granting side effects, consider independent approvals and quotas.
- Route replays only into standard handlers enforcing permission checks and idempotency; never create a `forceExecute` route.
- Disallow arbitrary edits to tenant, amount, recipient, or approved status.
- Audit operator, original message, reason, edits, replay run, and outcome.

If an incident truly requires an override, it must follow **an explicit break-glass procedure**, bounded by time/permissions and monitored—not a `skipAuthorization=true` flag anyone can inject into payloads.

### 11.3. Rate Limiting and Backpressure

Malicious events may aim at denial of service rather than data leakage. Consumers should bound payload sizes, concurrency, retry counts, per-source/tenant throughput, and downstream resources. Circuit breakers, bulkheads, backpressure, and DLQs help isolate failures; never let one tenant or `eventType` starve all financial workers.

## 12. Service Permissions and Separation of Duties at Consumers

Consumers often hold stronger technical credentials than requesters. Least privilege must constrain what a compromised consumer can do with those credentials.

| Subject | Permissions it should have | Should not have |
|---|---|---|
| Refund API | Authenticate users, validate requests, write refund state and outbox | Directly call all payment operations or alter IAM per caller whim |
| Outbox dispatcher | Read committed outbox, publish to exact topic | Edit transactions, approve refunds, or publish to arbitrary system topics |
| Refund consumer | Consume exact topic, read refund state, call partner refund API under own identity, write ledger | Delete backups, edit policies, read all secrets, handle role-grant topics |
| DLQ observer | View error metadata and operational signals | Replay, edit payloads, read secrets, or alter consumer permissions |
| Replay operator | Scoped/approved replays per workflow | Skip policy, spoof other producers, or call external APIs directly as admin |
| Auditor | View logs and outcome history | Edit logs to hide actions or use producer credentials |
| CI/CD deployer | Deploy exact workload/environment via process | Self-escalate IAM/service accounts or disable production audit uncontrolled |

**Indirect privileges must also be evaluated:** a developer lacking direct permission to call the payment provider who can deploy arbitrary code into a consumer holding that permission can abuse runtime privileges. Separate deploy, IAM, secret, policy, audit, and operational permissions by risk level and monitor changes.

Also separate **data reads** from **write side effects** where possible: a reporting consumer needs no permission to alter balances, while a payment consumer needs no permission to read entire customer profiles.

## 13. Protecting Consumers Against Partner Events and Webhooks

Webhooks/partner events do not always traverse the internal broker under the same policies. For example, a payment gateway sends `paymentSucceeded`; a webhook receiver emits an event to an order consumer.

Required control layers:

1. **Verify webhook origin:** signature/MAC or authentication mechanism defined by the integrator; use distinct credentials per partner and environment.
2. **Anti-replay:** check timestamps, event IDs, or nonces per contract; persist processed state allowing reasonable clock skew.
3. **Verify data mapping:** `paymentId`/`orderId`/tenant from the webhook must match records stored by the system; never trust a self-declared `merchantId` field as proof of authority.
4. **Check state:** a payment-succeeded notice does not automatically authorize refunds or asset provisioning if the order was canceled or preconditions fail.
5. **Prevent SSRF and arbitrary callbacks:** never use URLs inside events to fetch internally or send credentials to unauthorized targets.
6. **Bind permissions by eventType:** partner A's webhooks must not generate tenant-admin events or user-role changes without appropriate workflows.

A properly signed payload can still be **a stale event or target the wrong resource**, so origin authentication and object-level authorization remain two separate problems.

## 14. Auditing, Sensitive Data, and Observing Consumer Behavior

Sensitive events should be traceable end-to-end via **correlation IDs / event IDs** and authoritative business records.

A useful audit record might contain:

~~~json
{
  "eventId": "evt-78421",
  "correlationId": "req-7412",
  "producerIdentity": "refund-api-prod",
  "consumerIdentity": "refund-worker-prod",
  "requesterId": "user-42",
  "tenantId": "tenant-a",
  "action": "payment.refund",
  "resourceId": "refund-9501",
  "authorizationResult": "ALLOW",
  "executionResult": "SUCCEEDED",
  "operationId": "op-9501"
}
~~~

In practice, include timestamps and policy versions when meaningful; avoid logging **private keys, tokens, raw payment data, card numbers, secret links, or payloads with unnecessary PII**. Logs are trustworthy only with appropriate read/edit/delete permissions and retention; a consumer runtime should not be able to delete its own evidence.

Key monitoring signals:

- Invalid event rates by source/`eventType` and consumer rejections for bad permissions/tenants.
- Counts of duplicates, replays, out-of-order messages, and unusual DLQ spikes.
- Operations stuck in `UNKNOWN`/`IN_PROGRESS` for too long.
- Frequency of ACL/topic routing edits, replay permissions, and deployments of sensitive consumers.
- Discrepancies between approved refund requests and successful provider calls.
- Policy service / KMS connection failures and retry rates exceeding thresholds.
- Sensitive messages emitted by unfamiliar workloads or wrong environments.

**Audit is not authorization.** If detected after the consumer already issued a wrong refund, the damage is done. Denial controls must sit appropriately before side effects.

## 15. Testing Consumer Paths to Prove Non-bypassability

Test suites should target **API producers, brokers, consumers, downstream targets, and retry/replay paths**, not just HTTP responses. Use synthetic tenants, messages, credentials, keys, and accounts in test environments.

| ID | Scenario | Test operation | Passing criteria |
|---|---|---|---|
| NB-01 | Unauthorized user | Tenant A user requests tenant B's refund via API | No valid request/outbox created leading to B's refund |
| NB-02 | Bypass API producer | Use unpermitted workload to publish `RefundRequested` directly | Broker denies or consumer rejects invalid origin; zero side effects |
| NB-03 | Valid producer, forged payload | Authorized producer sends `tenantId` or `amount` differing from source record | Consumer cross-checks authoritative record and refuses execution |
| NB-04 | Unpermitted `eventType` | Notification workload emits role-grant or refund event | Blocked by ACL/consumer policy |
| NB-05 | Invalid schema | Send message missing fields, wrong types, or unsupported `schemaVersion` | Quarantined/rejected; no fallback to permissive parser |
| NB-06 | Duplicate event with same ID | Re-send identical event after success | No second side effect created |
| NB-07 | Different event IDs, same operation | Send two events for the same refund request | Ledger/unique constraint blocks duplicate refund |
| NB-08 | Stale event arrives late | Cancel refund or alter state, then send earlier event | Consumer checks version/state; refuses wrong execution |
| NB-09 | Policy unavailable | Inject timeout into authorization service | Never fails open; bounded retries, no unauthorized refunds |
| NB-10 | Consumer crashes before ack | Crash after committing state but before ack | Redelivery handled idempotently, no doubled impact |
| NB-11 | Provider timeout with unclear result | Simulate provider completing refund yet dropping response | Reconciles/uses idempotency before retry, avoids blind re-call |
| NB-12 | DLQ replay | Replay event blocked for lacking approval | Never bypasses policy simply by routing via DLQ |
| NB-13 | Under-privileged replay operator | Use observer account to invoke replay tool or edit payload | Denied; behavior logged |
| NB-14 | Compromised consumer credentials | Use consumer test identity to access out-of-scope DB/KMS/Storage | Infrastructure permissions limit impact |
| NB-15 | Side effects before ALLOW | Inspect DB/provider/queue when authorization returns DENY | Zero unauthorized side effects occur |
| NB-16 | Signed webhook for wrong order | Send validly signed partner event whose order mismatches tenant/state | Origin + mapping + state checks block it |
| NB-17 | Poison messages and retry storms | Send huge payloads, trigger repeated errors or CPU spikes | Quotas, DLQ, retry limits protect consumer and downstream |
| NB-18 | Tampered control plane | Test deploy/topic ACL permissions of unrelated roles | Cannot open unauthorized publish/replay/impersonation paths |
| NB-19 | Permissions revoked in queue | Revoke permissions after job creation, before processing | Behavior aligns consistently with check-timing policy |
| NB-20 | Information leakage via audit | Trigger exception with payload containing test tokens | No tokens/secrets appear in logs or alerts |

### 15.1. Integration Testing on Final State

The pseudocode below checks not only that the consumer rejected the message, but also real outcomes:

~~~typescript
test("unprivileged producer cannot trigger refund via topic", async () => {
  const refund = await fixtures.createRefund({
    tenantId: "tenant-b",
    approved: false
  });

  await testBroker.publishAs("notification-worker", "refund-events", {
    eventType: "PaymentRefundRequested",
    aggregateId: refund.id,
    tenantId: "tenant-b",
    eventId: "event-for-test"
  }).catch(() => undefined);

  await testHarness.drainAuthorizedConsumers();

  expect(await paymentProvider.countRefunds(refund.paymentId)).toBe(0);
  expect(await refundRepository.getStatus(refund.id)).toBe("PENDING_APPROVAL");
  expect(await audit.hasUnauthorizedExecution(refund.id)).toBe(false);
});
~~~

This is a **test design example**, not a complete production test. In practice, also assert **that publishing was denied or the consumer recorded an explicit reject/quarantine event**. Checking solely that zero refunds occurred can miss a bug where the consumer never actually ran or another infrastructure failure caused a "false pass."

### 15.2. Fault Injection by Lifecycle Point

Inject failures at these moments:

1. After writing business state but before writing the outbox.
2. After committing the outbox but before publishing.
3. After the broker accepts the message but before the dispatcher records it.
4. After the consumer reserves the operation but before calling downstream.
5. After downstream succeeds but before the consumer persists the result.
6. After persisting the result but before acking the message.
7. When policy, DB, or KMS returns an indeterminate error.
8. When an operator replays a message after state/permissions changed.

For each failure, verify side-effect counts, ledger state, recovery path, reconciliation capability, and auditing. This validates **non-bypassability on failure paths**, not merely the happy path.

## 16. Event Consumer Architecture Review Process

Run a pre-deployment design session in eight steps:

1. **List sensitive side effects:** fund transfers, refunds, role changes, data deletions, file exports, token issuance, decryption, certificate issuance.
2. **Identify all entry points:** REST/GraphQL, webhooks, internal producers, schedulers, queues, streams, DLQs, replay tools, admin CLIs, migration jobs.
3. **Map producer → broker → consumer → downstream:** mark trust boundaries and permissions at every segment.
4. **Define event contracts:** `eventType`, `schemaVersion`, source, IDs, tenant, aggregate/version, minimal data, and integrity protection methods.
5. **Select authoritative sources:** which message fields must be cross-checked against the DB/state or approval decisions before execution?
6. **Design idempotency and recovery:** logical operation IDs, ledger/inbox/outbox, transactions, ack/retry, ordering, and external API reconciliation.
7. **Evaluate least privilege and control plane:** publisher/subscriber ACLs, consumer IAM, replay permissions, deployments, policy/secret edits, and auditing.
8. **Write anti-bypass and failure tests:** forged payloads, replays, compromised producers, stale events, timeouts, DLQs, duplicate side effects, and revocation paths.

A compact checklist per consumer:

| Item | Question to answer |
|---|---|
| **Impact** | What harm can the consumer cause if given bad messages? |
| **Origin** | Which producers may emit this message type and under what proof? |
| **Identity** | How are workload and requester identified and verified? |
| **Target** | At which source are tenant/resource/version authenticated? |
| **Policy** | Which approvals, permissions, and states must still hold before side effects? |
| **Duplicates & order** | Which logical operations are idempotent; which events can arrive late? |
| **Failures** | How are retries, unclear timeouts, poison messages, DLQs, and replays handled? |
| **Boundaries** | Are there direct paths or indirect privileges bypassing consumer controls? |
| **Evidence** | Which tests and audits prove invariants hold? |

## 17. Sample ADR for a Refund-Executing Consumer

~~~text
Decision:
  All refund requests must be verified at the emitting source and at the
  refund consumer before calling the payment provider.

Invariants:
  No refund without valid approval and state.
  Refunds belong to verified tenant and payment.
  Each logical refund operation never produces duplicate side effects.
  DLQ/replay never drops any mandatory control.

Producer:
  refund-api-prod may publish only appropriate event types;
  business logic writes refund request + outbox in one DB transaction.

Message:
  eventId, eventType, schemaVersion, refundId, aggregateVersion,
  correlationId and minimal metadata; no user tokens or secrets.
  Critical fields cross-checked against authoritative source records.

Consumer:
  Dedicated workload identity, least broker subscribe access;
  verifies eventType/schema/source, refund state/version, and policy;
  durably reserves operation and passes idempotency key to provider.

Downstream:
  Restricted refund-calling credentials, quotas, and scoped permissions;
  no IAM admin, arbitrary source-state edits, or audit deletion rights.

Errors and recovery:
  Policy unknown -> do not call refund, bounded retries.
  Unclear provider timeout -> query status/reconcile.
  Redelivery -> deduplicate by logical operation.
  DLQ -> authorized replay tool, never skips policy.

Observability:
  Event/correlation ID, producer, requester, consumer, refundId,
  action, authorization decision, operation status, reason.
  Never log tokens, card numbers, or sensitive payloads.

Testing:
  NB-01..NB-20; fault injection across outbox, publish, consume,
  provider, ledger, ack; verify DB state and final side effects.

Residual risks:
  Simultaneous compromise of producer and consumer; overly broad deploy rights;
  payment provider lacking full idempotency support.
  Mitigated by owners, extra controls, and reconciliation processes.
~~~

## 18. Common Misconceptions

**"With IAM on the queue, consumers need no checks."** Broker ACLs restrict who sends/receives; payloads from valid producers can still be wrong due to bugs, fraud, or compromise. Consumers must validate business data and state.

**"Authorized at the producer API means the worker can execute anything in the event."** Permissions can change; events can be altered or emitted from side paths; workers cause different side effects under separate infrastructure accounts. Define checks at execution points.

**"A unique `eventId` guarantees exactly-once."** Two different event IDs can still trigger the same refund; external APIs can succeed and then time out. Define logical operations, durable state, and reconciliation.

**"A signed message guarantees execution is authorized."** Signatures verify only origin/integrity within contract scope; they do not prove current approval, tenant, limits, or state.

**"The DLQ is for operations, so it can bypass policy for quick fixes."** DLQs/replays lead to the exact same side effects. Dropping permission checks there breaks non-bypassability right during incident handling.

**"The consumer runs on an internal network, so it won't be attacked."** Credentials leak, workloads get compromised, publishers get over-permissioned, or messages get spoofed via ops tools. Network isolation is only one layer.

**"Returning ACK means it was processed safely."** ACK communicates state to the broker per delivery semantics; it never proves external side effects were valid, unique, or audited.

**"Just keep retrying timeouts until success."** Timeouts can happen after downstream execution already occurred. Blind retries can refund twice without idempotency and reconciliation.

**"More event metadata makes it more trustworthy."** `requesterId`, `tenantId`, or `approved` fields in payloads remain untrusted data until origin and relation to authoritative state are verified. Never embed secrets just to look "complete."

**"Give one consumer broad permissions to avoid permission errors when adding features."** Broad permissions amplify damage upon compromise. Split consumers by task and policy, narrow DB/API/secret rights, and add tests before changes.

## 19. Self-Assessment Questions

1. A producer is authorized to publish to the refund topic. Why is a message from this producer still insufficient on its own to execute a refund?
2. Distinguish producer authentication, schema validation, and business authorization at the consumer.
3. If a consumer relies solely on `tenantId` and `approved` from the payload, what paths can an attacker take to bypass the main API?
4. Why can idempotency by `eventId` fail when two events with different IDs reference one logical refund request?
5. When the payment provider completes a refund yet times out, what must the consumer do before retrying?
6. What does a transactional outbox solve, and what does it not guarantee for external API side effects?
7. A DLQ replay operator only has permission to view metadata. Why must they not automatically hold permission to edit payloads and replay?
8. If an event arrives late after an order was canceled, what kinds of state/version checks are required?
9. If the broker enforces mTLS and ACLs, can the consumer skip tenant and limit checks? Why or why not?
10. A partner webhook event is validly signed yet carries a `paymentId` belonging to no active order. How should it be handled?
11. How do you ensure tests do not false-pass when a consumer has not run or the test payment provider received no request?
12. For jobs without an interactive user, what identities and policies decide what the consumer may do?
13. A developer is forbidden from issuing refunds directly yet can deploy code to the refund consumer. Which indirect privilege path needs protection?
14. When the policy service times out, what is the difference between safe retry and temporary allow?
15. How can a consumer restrict data access and event payloads to shrink the attack surface while preserving functionality?
16. When investigating abuse in multi-service systems, how should audits link requester, producer, consumer, and operation?
17. If a message has both a schema error and belongs to an expired payment, why must one not "fix the schema and re-run immediately" without business verification?
18. Which fault-injection points must be tested to prove no duplicate refunds or unauthorized actions occur?

**Conclusion:** **Protecting event consumer paths** ensures no message, producer, queue, DLQ, retry, or replay tool can bypass an action's mandatory safety preconditions. Consumers must verify event origin and structure, cross-check authoritative state, enforce resource-level permissions, handle duplicates/ordering/revocation, use least-privilege credentials, and fail securely. Combining transactional outboxes, durable idempotency, broker/consumer/downstream authorization, control-plane protections, and end-state testing makes non-bypassability effective even when systems are asynchronous, distributed, or experiencing failures.
