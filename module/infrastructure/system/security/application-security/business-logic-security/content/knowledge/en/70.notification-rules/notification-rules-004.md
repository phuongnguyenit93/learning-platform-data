# Notification deduplication — Preventing duplicate notifications while preserving business rules

## 1. Objectives and scope

In the **Notification Rules** chapter, *notification deduplication* is the mechanism for recognizing when multiple processing attempts refer to **the same notification intent**, and preventing the recreation or re-execution of unintended effects.

A single payment confirmation may pass through webhooks, reconciliation jobs, and queues multiple times. The system must still produce the right notification for the right recipient, without turning every message redelivery into a new email or SMS. Conversely, two valid reminders or two distinct verification requests must not be merged by mistake.

Within business-logic security, deduplication helps:

- Curb bulk-sending abuse, SMS costs, and alert fatigue.
- Prevent event replays from creating extra links, permissions, or unintended business actions.
- Prevent a forged request from claiming the key and causing legitimate notifications to be lost.
- Isolate notifications per tenant, object, and recipient.
- Preserve recoverability when transactions, workers, or providers fail.

This lesson focuses on business invariants, object-level authorization, state machines, transactions, and idempotency. Table names, states, and rules below are **illustrative designs** that must be adapted to each notification type and provider contract.

## 2. "Duplicate" must be defined by business semantics

Suppose the system has a rule: when a payment obligation is fully confirmed, send a confirmation email to the order owner.

Timeline:

```text
t0: Webhook confirms obligation O has been paid.
t1: Worker creates email for recipient U.
t2: Worker finishes processing but crashes before ACKing the queue.
t3: Message is redelivered.
t4: Reconciliation job also confirms the same obligation O.
```

At `t3`, the message may carry the same event ID as the first attempt. At `t4`, the event ID may differ while the notification intent remains identical. Deduplicating solely by event ID will not cover both cases.

At least four cases must be distinguished:

| Case | Example | Handling |
| --- | --- | --- |
| Redelivering the same message | Worker didn't ACK and receives event E again | Deduplicate at inbox/consumer |
| Two events for the same business occurrence | Webhook and reconciliation both confirm obligation O | Use a shared notification-intent identifier |
| Two distinct valid notifications | Approval reminder 1 and reminder 2 | Keep separate occurrences |
| Multiple coalescible updates | Continuous progress updates | Apply intentional coalescing policy; do not lump under "duplicates" |

A pragmatic definition:

> Two requests are duplicates if they invoke the same notification rule, for the same business occurrence, the same recipient scope, and the same channel/resend scope defined by policy.

Do not use "looks-identical content" as the sole criterion. Two notifications using the same template can belong to different transactions; conversely, the same notification can render differently due to locale or template updates.

## 3. Invariants to protect

| Invariant | Meaning | Common mistake |
| --- | --- | --- |
| One intent is not recreated by retries | Event redelivery does not create a new notification | Generating a fresh UUID and sending immediately on each consume |
| One tenant never affects another tenant's keys | No blocking or reading notifications across tenants | Keys containing only order codes can collide |
| Recipients are selected by policy | Never take arbitrary destination emails from requests | Resend endpoint sends order data to an attacker's address |
| Do not lose notifications due to premature marking | Received is not sent | Recording `SENT` before calling the provider |
| Do not treat unknown as definitely not sent | Timeouts can occur after provider acceptance | Generating a new key and sending again |
| Valid new notifications are not wrongly merged | A new approval round or challenge has distinct meaning | Key contains only user and notification type |
| Notification sending does not dictate source business state | Failed email does not reverse payment | Provider reports delivered so order is auto-approved |
| Never grant authority from delivery state | Delivered/opened is neither approval nor identity proof | Auto-verifying an account because an email was sent |

In particular, **deduplication does not replace authorization**. An unauthorized send request executed only once is still a security incident.

## 4. Designing keys around business occurrences

### 4.1. Start from a stable occurrence

`businessOccurrenceId` is the server-determined identifier of one business-meaningful occurrence.

| Rule | Illustrative occurrence | When does a new occurrence arise? |
| --- | --- | --- |
| Full payment confirmation | `payment-confirmed:obligation-42` | A different payment obligation is confirmed |
| Approval request | `approval-request:req-17:round-2` | A new approval round is created |
| Approver reminder | `approval-reminder:req-17:round-2:reminder-1` | A scheduled/policy reminder is created |
| Login alert | `login-alert:login-event-91` | A different login event occurs |
| Verification code send | `challenge-delivery:challenge-73` | A new challenge or authorized resend occurs |
| Recurring report | `daily-summary:account-8:period-2026-11-22` | A different reporting period per defined schedule |

The strings above merely illustrate distinction. Never let clients pick `obligation-42`, approval rounds, or reminder ordinals without validation.

If the source event already has a canonical event ID unique to that exact business occurrence, use it directly. If webhooks and reconciliation generate different event IDs for the same fact, normalize them to a shared occurrence.

A "partial payment received" event and an "obligation fully paid" event are not inherently the same occurrence. The rule for per-installment receipts differs from the rule for full payment confirmation.

### 4.2. Recommended key scope

In a model with one delivery record per channel:

```text
dedupIdentity = (
    tenantId,
    ruleCode,
    businessOccurrenceId,
    recipientScope,
    channel,
    deliveryGeneration
)
```

Where:

- `tenantId`: server-resolved tenant context.
- `ruleCode`: stable business-meaningful rule, e.g. `PAYMENT_CONFIRMATION`.
- `businessOccurrenceId`: normalized business occurrence.
- `recipientScope`: recipient and recipient role, not merely an email string.
- `channel`: email, SMS, push, or in-app per design.
- `deliveryGeneration`: defaults to 0; incremented only when creating an intentional, authorized resend.

Example for the same obligation and recipient:

```text
tenant-A | PAYMENT_CONFIRMATION | obligation-42 | user-7:OWNER | EMAIL | 0
tenant-A | PAYMENT_CONFIRMATION | obligation-42 | user-7:OWNER | PUSH  | 0
```

Both rows can be valid if policy requires both email and push. If the product requires success on only one channel, model a delivery group and fallback rules explicitly; do not accidentally enforce a key that treats "one channel succeeded" as making all other channels duplicates.

### 4.3. Components that should not automatically change the key

| Component | Why it easily causes bugs |
| --- | --- |
| Fresh UUID on each attempt | Retries always become new notifications |
| Delivery tag or retry count | Transport attempt metadata, not business intent |
| Current timestamp | Processing at a different time yields a different key |
| Hash of rendered HTML | Template or formatting changes break deduplication |
| Template version | Upgrading templates can automatically resend all old notifications |
| Raw email as full recipient identity | Fails to distinguish tenant, principal, and recipient role |
| User ID and rule alone | Legitimate new transactions/challenges get blocked by mistake |

If a rule version changes semantics and genuinely requires a new notification, create a new occurrence or generation per policy. Never use deployment versions as an automatic replay switch.

## 5. Deduplication keys, fingerprints, and send payloads are three different things

**Deduplication key** answers: is this the same intent?

**Intent fingerprint** answers: is that same identifier being reused with conflicting business content?

**Finalized send payload** answers: which exact data will this retry send to the provider?

Example:

```text
Identity:
  tenant-A / PAYMENT_CONFIRMATION / obligation-42 / user-7:OWNER / EMAIL / 0

Intent fingerprint:
  canonical representation of the obligation, policy-selected recipient,
  confirmed amount, and currency

Delivery snapshot:
  policy-resolved address, template version,
  locale, subject, body, links, and provider route
```

Recommended rules:

- Same identity, same intent: retrieve the existing record; do not arbitrarily create new work.
- Same identity, different intent: flag conflict and investigate; do not overwrite old data.
- Retrying a provider request: reuse the finalized payload and stable provider key.
- Changing destination or content after potential transmission: use an authorized adjustment/resend workflow, rather than silently altering the payload of the same logical attempt.

Do not treat a fingerprint as proof of a trusted source. A forged payload can still be hashed. Verify source and permissions before allowing it to claim a key.

Do not place OTPs, secrets, or access tokens into logs or easily observable keys. If content holding sensitive data must be stored for retries, apply appropriate protection and retention limits; fingerprinting does not make sensitive data safe.

## 6. Check authorization before allowing key claim

A specific risk is **deduplication poisoning**: an attacker tries to pre-create the deduplication record so that the subsequent legitimate notification is treated as already processed.

Example ingestion endpoint:

```json
{
  "orderId": "order-42",
  "recipientId": "user-7",
  "dedupKey": "payment-confirmation-order-42",
  "status": "SENT"
}
```

If the application writes the key before checking authorization and the source event, an unauthorized user can suppress the order owner's email without ever sending an email.

A safe flow must:

1. Authenticate the caller or event source.
2. Resolve tenant and object from server-controlled data.
3. Check permission to perform the action on that exact object.
4. Verify the business condition for emitting the notification.
5. Select recipient and rule from policy.
6. Derive identity server-side before persisting the durable record.

A client-supplied `Idempotency-Key` helps deduplicate repeated submissions of the same API request. It does not replace business identity: rotating client keys must not allow infinite notifications for the same occurrence.

Rejected requests should be audited separately when appropriate. Never let a forged request place a "sent" marker in the namespace of valid events.

For internal messages, a topic name or `trusted=true` field is insufficient if unauthorized parties can write there. Consumers need authoritative sources and links to accepted business events.

## 7. Persist intents and send tasks transactionally

### 7.1. Two common boundaries

If the source domain and notification service use separate databases, split into:

**Business service transaction**

- Confirm valid state transition, e.g., obligation fully paid.
- Write source event to outbox in the same transaction.
- Commit before the relay emits the message.

**Notification service transaction**

- Check and record the source event in the inbox.
- Create or fetch the stable recipient plan for the occurrence.
- Insert deliveries under the unique identity.
- Write send tasks to outbox for newly created deliveries.
- Mark planning complete.
- Commit before ACKing the source message.

If sharing the same database, persist related records in one appropriate transaction. Either way, never send an email before the source transaction commits.

Transactional outbox binds database changes with event records in the same transaction, closing the gap between persisting data and emitting notifications. Relays can still redeliver, so consumers need idempotency. [Source: AWS Transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

### 7.2. Why not just store a "processed" flag?

Both naive approaches fail:

```text
Approach A:
  mark sent -> call provider
  crash in between -> lost notification

Approach B:
  call provider -> mark sent
  crash in between -> retry may send duplicate
```

A `READY` record created before sending is valid: it represents intent to execute, not a claim of having sent. Workers can recover from this record.

Distinguish:

- Event received.
- Notification planned.
- Delivery created.
- Calling provider.
- Provider accepted.
- Subsequent delivery evidence.

Mark the inbox complete only once required plans/tasks are durable. For very large recipient lists, persist the fan-out plan and paginated progress durably; do not mark complete and rely on an in-memory loop to create millions of deliveries.

### 7.3. Freeze recipient scope so replays do not alter intent

The first execution can persist the recipient plan tied to the occurrence and policy. Subsequent duplicate events reuse that plan rather than recomputing and sending to everyone newly added to a group.

If the product needs to notify a new approver when an old approver is replaced, model that as a separate business change. Do not let replays of an old event accidentally add new recipients.

Recipient plan and contact destination need not be finalized at the same moment for all notification types. Address-change alerts may need to pin the old destination immediately when the event occurs; ordinary notifications may resolve the address per policy right before the first send. State the finalization point explicitly and never change it silently on retries.

## 8. Unique constraints instead of "check then insert"

### 8.1. Common race condition

```java
// Anti-pattern: two workers can both see it does not exist yet.
if (!repository.exists(identity)) {
    repository.insert(identity);
    provider.send(message);
}
```

An in-memory lock or `synchronized` on one JVM does not protect across instances. The database must enforce uniqueness on the business identity.

Minimal PostgreSQL table example:

```sql
CREATE TABLE notification_delivery (
    notification_id     uuid PRIMARY KEY,
    tenant_id           uuid NOT NULL,
    rule_code           text NOT NULL,
    occurrence_id       text NOT NULL,
    recipient_scope     text NOT NULL,
    channel             text NOT NULL,
    delivery_generation integer NOT NULL DEFAULT 0
                        CHECK (delivery_generation >= 0),
    intent_fingerprint  text NOT NULL,
    send_state          text NOT NULL DEFAULT 'READY',
    version             bigint NOT NULL DEFAULT 0,
    created_at          timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT uq_notification_identity UNIQUE (
        tenant_id,
        rule_code,
        occurrence_id,
        recipient_scope,
        channel,
        delivery_generation
    )
);
```

This is not yet a complete production schema: add snapshots, attempts, expiration, provider routes, delivery states, and relevant keys. Columns participating in identity are `NOT NULL` so unexpected scope omissions cannot occur.

Insert by identity:

```sql
INSERT INTO notification_delivery (
    notification_id,
    tenant_id,
    rule_code,
    occurrence_id,
    recipient_scope,
    channel,
    delivery_generation,
    intent_fingerprint
)
VALUES (
    :notification_id,
    :tenant_id,
    :rule_code,
    :occurrence_id,
    :recipient_scope,
    :channel,
    0,
    :intent_fingerprint
)
ON CONFLICT ON CONSTRAINT uq_notification_identity DO NOTHING
RETURNING notification_id;
```

The `:` parameters illustrate bound parameters via a data-access library, not standalone variable syntax to paste verbatim into psql.

PostgreSQL supports `ON CONFLICT` for handling constraint conflicts; `RETURNING` returns only rows actually inserted under `DO NOTHING`. [Source: PostgreSQL INSERT](https://www.postgresql.org/docs/current/sql-insert.html).

### 8.2. Handling the insert result

- ID returned: this delivery was just created; write the corresponding outbox entry in the same transaction.
- No ID returned: read back the delivery by identity, verify the intent fingerprint matches, and use the existing state.
- Same identity but different fingerprint: record a conflict; do not overwrite the payload and do not auto-generate a new generation.
- Record is `READY`: does not mean sent; let worker/recovery mechanisms handle it.
- Record is `ACCEPTED`: do not create a new send request merely because the source event arrived again.

Never use the UUID of the failed insert to create outbox entries or provider keys. Always use the real ID of the existing delivery.

Reading after conflict must match the isolation level. Under PostgreSQL `READ COMMITTED`, a subsequent SELECT can see the row just committed by a concurrent transaction; under stricter isolation levels or serialization errors, use bounded transaction retries. Do not assume every combined INSERT-and-SELECT CTE in one snapshot returns the concurrent row. [Source: PostgreSQL Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

Do not use `ON CONFLICT DO UPDATE` to unconditionally replace address, template, or reset state to `READY`. That can let duplicate events reactivate already-sent deliveries.

## 9. Java pseudocode for the planning step

The snippet below illustrates the application flow, not complete framework code. The input event has passed source verification; tenant and occurrence are still cross-checked against business data.

```java
void planNotifications(TrustedDomainEvent event) {
    database.inTransaction(() -> {
        BusinessOccurrence occurrence =
            occurrences.requireValidAndBound(event);

        InboxDecision inboxDecision = inbox.registerOrFind(event);

        if (inboxDecision.sameEventAlreadyPlanned()) {
            return;
        }
        if (inboxDecision.identityConflict()) {
            securityAudit.recordConflict(event);
            return;
        }

        NotificationPlan plan =
            plans.getOrCreateCanonicalPlan(occurrence);

        for (PlannedDelivery item : plan.deliveries()) {
            NotificationIdentity identity = new NotificationIdentity(
                occurrence.tenantId(),
                item.ruleCode(),
                occurrence.id(),
                item.recipientScope(),
                item.channel(),
                0 // Retries never increment generation.
            );

            DeliveryInsert result = deliveries.insertIfAbsent(
                identity,
                item.intentFingerprint()
            );

            if (result.created()) {
                sendOutbox.enqueueOnce(result.persistedNotificationId());
            } else {
                requireSameIntent(
                    result.existingDelivery(),
                    item.intentFingerprint()
                );
            }
        }

        inbox.markPlanned(event, plan.id());
    });
}
```

Requirements to implement:

- Plans include only objects and recipients allowed by policy.
- Fingerprint checks for events and deliveries are never skipped under concurrency.
- Deliveries and outbox commit together; on error, both roll back.
- If a conflict-detecting helper throws an exception that rolls back the transaction, critical security audits must use an appropriate separate durable write rather than assuming in-transaction logs survived.
- Never call SMTP or provider APIs inside the planning transaction.
- Large plans need checkpointed fan-out; never force an entire huge list into a single giant transaction.

This code protects intent creation. It does not by itself resolve the gap between provider acceptance and database outcome persistence.

## 10. Outbound dispatch state machine

### 10.1. Separate send state from delivery receipt state

An outbound state machine can be:

```mermaid
stateDiagram-v2
    [*] --> READY: Intent and task committed
    READY --> DISPATCHING: Valid claim
    READY --> SUPPRESSED: No longer permitted per policy
    READY --> EXPIRED: Useful lifetime expired
    DISPATCHING --> ACCEPTED: Provider confirmed acceptance
    DISPATCHING --> READY: Definitely not accepted and retry allowed
    DISPATCHING --> UNKNOWN: Outcome undetermined
    DISPATCHING --> PERMANENT_FAILURE: Final rejection per contract
    UNKNOWN --> ACCEPTED: Lookup or safe replay confirms
    UNKNOWN --> READY: Evidence of non-acceptance and still valid
    UNKNOWN --> REVIEW: Exhausted automatic clarification
```

`SUPPRESSED`, `EXPIRED`, and `PERMANENT_FAILURE` must not be displayed as successfully delivered.

Separate another dimension to track delivery receipts such as `NOT_REPORTED`, `DELIVERED`, `BOUNCED`, or channel-appropriate values. Not every channel has reliable receipts.

For example, FCM explicitly notes that receiving a message ID means the message was accepted for delivery, not that the device has received it. [Source: FCM message lifespan](https://firebase.google.com/docs/cloud-messaging/customize-messages/setting-message-lifespan).

Similarly, provider email acceptance does not mean the user read or approved the content. If the product requires confirmation, there must be a separate authorization-checked operation.

### 10.2. Claim in short transactions, call network externally

Recommended execution flow:

1. Worker locks/compare-and-sets an eligible delivery.
2. Re-check deadline, recipient, and ongoing send eligibility.
3. Finalize destination, template, content, and provider route snapshots if not yet finalized.
4. Persist stable provider idempotency key, attempt, and lease/version.
5. Commit `DISPATCHING` state.
6. Call provider with a bounded deadline outside the transaction.
7. In a separate transaction, record known outcome and transition state conditionally.

Leases coordinate workers, but a lease-expired worker may already have sent the request. A new worker must not conclude "not sent" merely because the prior lease expired.

Fencing/versioning prevents stale local updates from old workers. It does not cancel in-flight provider requests unless the provider supports cancellation. When losing track of an attempt, default to accounting for potential acceptance.

If a receipt callback arrives before the synchronous response is saved, use provider-supported correlation and stored metadata to match. Never accept a callback and arbitrarily update notifications by a self-declared ID.

### 10.3. The critical gap: provider accepts then response is lost

```text
Worker -> Provider: send email with key K
Provider: accepts email
Provider -> Worker: response lost
Worker: times out
```

Having a single delivery row in the database does not stop the provider from accepting a second email when the worker retries.

If the provider supports idempotency, retain the same K and payload across all retries of the same delivery within the guarantee window. For example, Resend documents retaining idempotency keys for 24 hours and returning the original result for identical requests rather than sending another email. [Source: Resend Idempotency Keys](https://resend.com/docs/dashboard/emails/idempotency-keys).

Check for your specific provider:

- Is the key scoped by account, endpoint, or operation type?
- How long is the deduplication window computed and retained?
- How are concurrent requests with the same key handled?
- What happens if different content is sent with the same key?
- Is there a lookup API by client reference or provider message ID?
- Which errors strictly prove non-acceptance?

Do not rotate keys to "escape a timeout". Do not re-render a body with a fresh timestamp and retry as if it were the same request.

If the provider lacks strong idempotency or lookup, you cannot deduce an external exactly-once guarantee from a local transaction. Choose an explicit policy balancing duplicate risk vs. miss risk by notification criticality, with monitoring. Never advertise a guarantee the protocol does not provide.

### 10.4. Switching providers can also cause duplicates

Provider A timing out does not prove A did not accept. Immediately sending via B can cause the recipient to get two copies. Key K used at A and B does not implicitly share deduplication state.

Fallback policy must distinguish:

- Definitely not sent/accepted at A.
- Outcome unknown at A.
- A accepted but later reported final delivery failure.
- An emergency case accepting duplicate risk under approved policy.

The same business identity must still retain history across all attempts and provider routes. Never delete record A to make it look like only one send occurred.

## 11. Deduplication retention differs from notification validity

There are at least three kinds of expiration:

| Kind | Question answered | Example bug if confused |
| --- | --- | --- |
| Notification validity | Is it still useful/permitted to send? | Sending an expired OTP or invitation |
| Internal marker retention | Must we still recognize old occurrences? | Replay after cleanup resends old emails |
| Provider/broker idempotency window | Does the external side still block duplicates? | Retrying past expiry assuming old key still protects |

Marker retention must cover the supported replay horizon, event delays, outage recovery, and system buffers. Do not treat an arbitrary cache TTL as final policy.

If historical data replays are permitted, choose among:

- Retaining markers durably long enough.
- Keeping compact traces in another queryable store.
- Blocking overly old replays from automatic send paths.
- Requiring separate, authorized, audited re-planning for resends.

Deleting PII payloads need not erase all deduplication traces. You can keep minimal records or protected identifiers per retention policy, while still evaluating whether the identifier itself constitutes sensitive data.

An expired marker is not a license to resend old notifications. Likewise, an expired notification does not allow resetting a challenge or reopening an approval round.

## 12. Broker deduplication and push collapse do not replace business keys

Amazon SQS FIFO has a 5-minute deduplication window for messages sharing a deduplication ID. That scope does not become the business deduplication window for a notification in your database or at your email provider. [Source: SQS MessageDeduplicationId](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/using-messagededuplicationid-property.html).

Brokers only see identifiers or payloads placed on the broker. They do not know that two events with different IDs represent the same payment obligation, or that two notifications using the same template are two valid reminders.

For push, collapse is a different concept. FCM describes collapsible messages where a newer message can replace a pending older one before device delivery. This fits cases where only the latest state matters. [Source: FCM collapsible messages](https://firebase.google.com/docs/cloud-messaging/customize-messages/collapsible-message-types).

Illustrative distinctions:

| Mechanism | Goal | Must not assume |
| --- | --- | --- |
| Inbox dedup | Do not reprocess the same source event | Prevented all duplicate notification intents |
| Delivery unique identity | Do not recreate the same send intent | Provider certainly accepted only once |
| Provider idempotency | Do not repeat requests within stated guarantee | Infinite window or cross-provider sharing |
| Push collapse | New message replaces pending old one when appropriate | Prevented all duplicate displays or preserved all events |
| Digest/coalescing | Combine multiple occurrences per policy | Those occurrences became a single event |
| Rate limiting | Limit frequency/cost | Any two requests within limit are valid and non-duplicate |

Do not apply collapse to every critical alert merely to reduce volume without deciding which information may be dropped. Source events and audits must still be preserved per policy even when the UI displays one summary.

## 13. Retries, resends, reminders, and new challenges must stay separate

### 13.1. Four distinct actions

| Action | Identity/generation | Content and authorization |
| --- | --- | --- |
| Technical retry | Keeps existing delivery and generation | Reuses finalized request within permitted guarantees |
| User-requested resend | Server-issued new generation if permitted | Checks permission, state, quota, and recipient |
| Scheduled reminder | New reminder occurrence with stable ID | Created only while reminder conditions still hold |
| New verification challenge | New challenge ID | Runs issuance and invalidates prior challenge per policy |

Never let clients pass `generation=999` or `force=true` to bypass deduplication.

A resend API must verify:

1. Caller has **resend permission**, not merely knowledge of the notification ID.
2. Object and recipient still qualify for that notification type.
3. Current state permits sending; there is no unresolved unknown-outcome send disallowed by policy.
4. Quotas remain across tenant, subject, object, destination, and time.
5. Issuing the new generation is coordinated atomically.
6. Network retries of the same resend request do not issue additional generations.

You can use API request idempotency for the resend request to return the same outcome. However, permissions and quotas must still be enforced; different client keys must not create infinite generations.

### 13.2. OTPs and verification links

A transport retry must not generate a new OTP or token. If retries both rotate tokens and resend payloads, the user can receive the old code after the new one while the system continually invalidates active codes.

Specify clearly whether the product is:

- Resending the same still-valid challenge.
- Creating a new challenge and handling old challenge validity.
- Rejecting because the challenge was already used or expired.

Do not deduplicate using `userId + OTP` or `userId + currentDate` across all requests. The first leaks or couples to secrets; the second can block valid new challenges for the entire day.

Token redemption must still check expiry, subject, purpose, object binding, and single-use semantics atomically. "Email sent", "link opened", or "message delivered" do not replace those checks.

A notification replay must never reset verification attempt counts, extend challenge expiry, or reinstate a consumed token. Those effects belong to the verification flow, not the notification worker.

### 13.3. Security alerts and anti-noise controls

If every anomalous login is a new occurrence, accurate deduplication can still produce many alerts. Use rate limits, aggregation policies, or source-stream abuse controls.

Do not solve this with a user-only key that drops all subsequent alerts. An attacker could trigger a low-severity alert first and exploit the suppression window to hide a more severe event.

If using an aggregation policy, specify:

- Which event types may be aggregated.
- Which severity levels force separate sending or escalation.
- Which events users can see in history.
- Whether summaries continue updating accurately on retries.

## 14. Recipients, multiple devices, and batch sending

### 14.1. Recipient is a business scope

Two accounts sharing an email address are not automatically the same business recipient. Merging by email can drop one account's notifications or mix private content.

Conversely, one user appearing twice in a recipient list for the same role may need normalization into one recipient scope.

For contact changes, policy may require notifying both old and new destinations. Create two intentional scopes, such as `PREVIOUS_CONTACT` and `NEW_CONTACT`, bound to server-managed contact bindings. Never use an email edit to silently redirect an already-retrying delivery.

Do not blindly apply dot-stripping or `+tag` stripping to every email address to merge recipients. Use the system's principal/contact binding identifiers and verified routing rules.

For pending sensitive content, check current sharing rules per notification purpose. A recipient whose permissions were revoked may no longer view document details. A security alert to an old address may be a separate permitted case. Never apply one contextless blanket rule.

### 14.2. In-app and push

For in-app notifications, use identity to insert a single notification record. Clients receiving duplicate WebSocket pushes should deduplicate by notification ID rather than incrementing unread counters twice or rendering extra cards.

Replays must not mark a read notification unread unless an action or content version is intentionally modeled by the product.

For multi-device push, "one logical notification" may legitimately deliver to multiple devices of the same user. Distinguish the notification record from child deliveries per permitted device/contact binding. Retrying one child delivery must not rebroadcast to the entire device set arbitrarily.

A rotated device token does not create a new business event. Routing to the new token requires a clear policy for destination resolution and send state, especially if the old destination may already have accepted.

### 14.3. Batches do not remove per-recipient uniqueness

If sending 100 emails in a batch loses the response:

- Do not assume none of the 100 were sent.
- Do not generate a new batch ID and resend all 100 "to be sure".
- Check the batch endpoint's idempotency guarantees and lookup capabilities.
- Store links between each recipient delivery and the batch request.
- Retry only the portion proven retryable under contract; keep uncertain items in the appropriate state.

Batch keys do not replace per-delivery identities. Re-chunking batch sizes on rerun must not turn each recipient into a new intent.

## 15. Observing both deduplication and completion

A metric showing "many duplicates blocked" does not prove the system is correct. It may mask a stuck record that never actually sent.

| Group | Metrics or traces | Questions to answer |
| --- | --- | --- |
| Source | Accepted events, rejected events | Is an unauthorized source trying to claim keys? |
| Planning | Occurrences, recipient plans, new deliveries | Is the same fact spawning multiple identities? |
| Deduplication | Identity conflicts, event duplicates, fingerprint mismatches | Normal duplicates or inconsistency/abuse? |
| Progress | Age of `READY`, `DISPATCHING`, `UNKNOWN` | Are valid notifications getting stranded? |
| Tasks | Unpublished outbox, expired leases, retry budgets | Do workers have recovery paths? |
| Provider | Accepted, errors, lookup results, receipts | How much external effect is actually confirmed? |
| Resend | New generations, requesters, reasons, quotas | Are there uncontrolled resend paths? |
| Suppression/expiry | Suppressed, expired, and reasons | Are mandatory notifications wrongly blocked by policy? |

Logs should link occurrence ID, notification ID, attempt ID, and provider reference. Use these identifiers for per-incident investigation rather than as unbounded-cardinality metric labels.

Never log verification codes, full tokens, provider secrets, or sensitive contents. Notification-status lookup endpoints also need object-level authorization; they must not expose another person's addresses or order details.

Operational replay paths should record operator, scope, reason, and outcome. Default replays reuse existing identities; intentional resends must go through appropriate occurrence/generation issuance workflows.

## 16. Testing abuse and failure scenarios

Tests must assert both durable data and simulated external provider effects.

| Scenario | Setup | What to assert |
| --- | --- | --- |
| Event redelivery | Deliver same event multiple times | One corresponding plan and delivery, no arbitrary extra tasks |
| Two events for same fact | Webhook and reconciliation with different event IDs | Normalized to same occurrence and identity |
| Multi-worker contention | Insert same identity concurrently | Unique constraint allows only one delivery |
| Crash after planning commit | Commit then stop before ACK | Redelivery does not duplicate; prior task recovers |
| Crash before commit | Stop between inbox and outbox writes | No completion marker without durable send intent |
| Provider accepts, response lost | Stub records acceptance then drops connection | Keeps `UNKNOWN`; does not arbitrarily rotate key |
| Retry with idempotency | Repeat same key and request within guarantee | Stub/provider creates no new acceptance effect |
| Provider window expired | Retry unknown notification past window | Does not assume old key still protects |
| Worker lease expired | Old worker still has in-flight request | Does not treat lease expiry as proof of non-send |
| Template change during retry | Upgrade template between attempts | Does not create new identity or silently mutate finalized request |
| Same identity, different intent | Change amount, currency, or recipient | Conflict; neither overwrites nor sends |
| Unauthorized key claim | User A sends request for B's order before real event | Does not create marker blocking B's valid notification |
| Two tenants with similar codes | Same order code/user code across two tenants | Identities and permissions isolated by tenant |
| Two valid reminders | Reminder 1 and reminder 2 | Two occurrences per policy, not wrongly merged |
| New challenge | Same user, different challenge ID | Not blocked by old challenge's marker |
| Replay old challenge | Redeliver event after code already used | Does not reinstate or extend token |
| Resend spam | Rotate client keys continuously | Permissions and quotas still block infinite generations |
| Repeated same resend request | Lose response then resend identical request | Returns same issued generation |
| Change recipient email | Swap destination in retry request | Does not send data to unauthorized destination |
| Replay after cleanup | Replay old event beyond payload retention | Marker/history/replay policy still blocks unintended sends |
| Two valid channels | Email and push planned | Does not wrongly suppress required channel |
| Duplicate in-app events | Receive WebSocket push multiple times | One card; unread counter does not double-increment |
| Batch with unknown result | Provider partially accepts or drops response | Does not blindly resend entire batch with new ID |

Response-loss tests must make the mock provider **record acceptance first**, and only then trigger a timeout. Simply throwing an exception before the request goes out fails to test the critical gap.

Concurrency tests should run genuinely overlapping transactions; calling the same function sequentially proves nothing about race handling. Likewise, internal send-task counts and provider acceptance counts must be measured separately, because a single internal unique row does not guarantee a single external effect.

Properties to verify across the event chain:

- Unauthorized requests cannot create, read, or claim keys for others' notifications.
- The same identity never spawns two intents treated as distinct.
- Unfinished valid intents always retain state and a recovery path.
- Policy-permitted new notifications are never wrongly blocked by old keys.
- Retries never alter prices, permissions, approvals, or challenge validity.
- Every new generation traces back to an authorized decision.

## 17. Applied exercise

Design a flow to send a confirmation email when a payment obligation completes. There are two event sources (webhook and reconciliation), workers may crash, and the provider may accept and then lose the response.

Specify:

1. Normalized occurrence and delivery identity.
2. Where and when the recipient is resolved.
3. Records committed together in the planning step.
4. Behavior when `INSERT` hits an existing identity.
5. Provider key, finalized payload, and `UNKNOWN` handling.
6. Permissions and quotas for resend operations.
7. Marker retention and historical replay policy.
8. How to prove no duplicate sends while never dropping notifications.

A suitable design for a simple model might use:

```text
Occurrence: payment-confirmed:<obligationId>
Identity: tenant + rule + occurrence + recipientScope + EMAIL + generation
Initial generation: 0
Provider key: stable delivery identifier, scoped to chosen provider
Technical retry: preserve identity, generation, and finalized request
Intentional resend: new generation atomically issued after authorization check
```

Then test this scenario: the provider accepted, the worker crashed, the template version was upgraded, and then the reconciliation event arrived. Your solution must not generate a new email merely because of a different worker, different event ID, or newer template.

## 18. Decisions to finalize before implementation

- How is "the same notification" defined by occurrence, recipient, and channel?
- Which events are mere redeliveries, and which represent the same fact with different IDs?
- Who may create identities, select destinations, and issue new generations?
- Which unique constraints and transactions protect send intents?
- Are there distinct states for accepted, unknown outcome, and delivered?
- Within what scope and duration does the provider/broker actually deduplicate?
- Are retries, resends, reminders, new challenges, and coalescing clearly separated?
- During data cleanup or replays, what prevents old notifications from resending unintentionally?

A complete deduplication mechanism both bounds repeated side effects and preserves completion paths for valid notifications. Keys, states, and permissions must reflect business intent; a retry counter or a "seen" flag is not enough to replace them.
