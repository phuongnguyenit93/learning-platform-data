# Webhook duplicate delivery — Handling duplicate webhooks without multiplying effects

## 1. Objectives and scope

In the **Webhooks** chapter, duplicate delivery occurs when the receiver receives multiple notifications related to the same event or the same business meaning. The sender may retry due to timeouts, lost responses, or redelivery actions; multiple distinct valid events may also describe the same completed object.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, focusing on protecting business invariants, state machines, object-level authorization, transactions, and idempotency. For webhooks, the goal is to authenticate notifications and process business logic accurately even when notifications arrive duplicated, concurrently, or out of order.

After this lesson, you can:

- Distinguish delivery, event, provider object, and business effect.
- Define deduplication key scopes without dropping legitimate events.
- Persist webhooks durably before returning an intake acknowledgment.
- Coordinate inbox, transactions, business effects, and outbox to prevent duplicate effects.
- Handle conflicting payloads, late-arriving events, crashes, retries, and intentional replays.

## 2. Scenario: a single payment grants service entitlement twice

A system grants service access upon receiving a payment success event. The initial handler performs:

```text
Receive webhook
  -> verify signature
  -> add service duration
  -> return HTTP success
```

However, execution may unfold as follows:

```text
10:00:00  Receive event E for payment P
10:00:01  Successfully add 30 days of service
10:00:02  HTTP response is lost
10:01:00  Provider resends E
10:01:01  Handler adds another 30 days
```

The user paid once yet received 60 days. No signature forging or database attack was needed; normal retry behavior triggered the logic flaw.

Someone could also intentionally induce timeouts, replay a leaked notification, or click redeliver repeatedly to exploit the same bug. A valid signature proves origin and integrity under the protocol; it does not prove the notification has never been processed.

Core principle throughout this lesson:

> A webhook may be received many times; the number of deliveries must not dictate how many times a business effect occurs.

## 3. Four identifier layers to distinguish

| Layer | Meaning | Example |
| --- | --- | --- |
| Delivery | A specific send attempt or HTTP request | Initial delivery and retry |
| Event | An event identified by the provider per protocol | Event that payment P completed |
| Provider object | The object described by the event | Payment P or subscription S |
| Business effect | The effect your system permits executing | Granting entitlement for an order or service period |

Do not assume delivery ID equals event ID. A provider may issue a new delivery ID on each retry, or omit a separate delivery identifier. Know the semantics from the specific integration contract.

### 3.1. Same event delivered multiple times

```text
Delivery D1 -> event E1 -> payment P1
Delivery D2 -> event E1 -> payment P1
```

Event-level deduplication prevents E1 from being processed again as a new event.

### 3.2. Multiple events related to the same effect

```text
Event E1: payment P1 completed
Event E2: payment P1 captured
```

In a hypothetical model, both might satisfy the condition "order is fully paid". Deduplicating only by E1 and E2 will not stop the handler from granting entitlement twice unless there is a lock on the business effect.

Not every provider emits both event types or treats them as equivalent. The system must define which event types are authorized to trigger which effects.

### 3.3. Same object with multiple legitimate effects

A subscription may renew monthly. If deduplication keys only on `subscription_id`, subsequent periods could be wrongly skipped.

A payment may have multiple partial refunds. If deduplication keys only on `payment_id` for all refund actions, the system could also drop legitimate refunds.

Therefore, deduplication keys must reflect **business meaning**, such as a fulfilled order, a specific service period, a specific invoice, or a specific refund operation. Do not pick an ID merely because it is easy to grab from the payload.

## 4. Threat model and business invariants

### 4.1. Scenarios to withstand

- Legitimate retries because the sender never received a response.
- Two concurrent HTTP requests carrying the same event.
- Events with different IDs leading to the same effect.
- Old events redelivered after object state has moved further.
- Tampered payloads, spoofed sources, or abused event identifiers.
- Valid provider account that does not belong to the requested tenant or payment.
- Replay tools generating new messages and accidentally bypassing deduplication.
- Process crashes between writing business state, marking processed, and returning a response.

### 4.2. Invariant on effect multiplicity

In the single-grant order example:

```text
Each valid order and fulfillment_kind
  -> at most one corresponding granting business effect.
```

If a product sells recurring service periods, the key must include the corresponding period or obligation. Do not collapse distinct legitimate purchases into an overly broad key.

### 4.3. Invariant on authorization and object relationships

```text
provider identity is verified
AND provider account is bound to tenant
AND provider payment is linked to internal payment
AND internal payment belongs to the right order and tenant
AND event type is authorized to supply facts for that action
```

A validly signed event from another account does not authorize updating an arbitrary order mentioned in the payload. The relationship between a provider object and an internal object should be established when creating the transaction or through a controlled workflow.

Do not simply look up the order via a free-form `order_id` field in metadata and trust that everything else matches. Cross-check account, payment reference, amount, currency, and required facts from authoritative sources.

### 4.4. Invariant on state

- An old webhook must not move an order from a terminal state back to an earlier state.
- A success notification does not automatically authorize granting entitlement if the order was cancelled and policy requires reconciliation.
- A refunded payment must not be treated as a new payment merely because an old success event arrives again.
- Successfully accepting an event does not mean external effects are finished.
- A failure at one step must not leave a gap enabling duplicate effects on retry.

## 5. Two deduplication layers that must work together

### 5.1. Event deduplication in the inbox

Example key:

```text
event_key = (provider, verified_provider_account_ref, event_id)
```

This example assumes the provider defines event IDs as unique per account. If the protocol has a different scope, use the scope actually guaranteed. Do not take an unverified client-supplied tenant as a trusted key component.

The inbox stores accepted events and processing state. A unique constraint in the data store prevents two concurrent requests from both creating canonical records for the same event.

### 5.2. Effect deduplication at the business layer

Example key for completing an order:

```text
effect_key = (tenant_id, order_id, fulfillment_kind)
```

This key prevents two different events from both creating two entitlement grants for one order. For other models, add period, invoice, shipment, or operation as dictated by the invariant.

Event deduplication protects an event from being re-applied. Business idempotency protects a business intent from being duplicated across multiple events or processing paths.

### 5.3. Do not rely on caches or check-then-write

The following flow has a race:

```text
Request A: does not see E in cache
Request B: does not see E in cache
Request A: grants entitlement
Request B: grants entitlement
```

An expired cache or data loss after restart must also never make the system forget already-executed effects. Caches may help reduce load, but effect-creation decisions must be protected by durable state, unique constraints, locks, or conditional updates.

## 6. Verify the webhook before trusting deduplication data

### 6.1. Authenticate over exact protocol data

Signature validation must use the exact data specified by the provider. Many protocols sign the raw body; parsing and re-serializing can alter bytes and break verification.

Enforce body size limits, processing timeouts, content types, and parsing rules. Do not treat event IDs, accounts, or event types as facts before verifying origin and endpoint bindings.

Examples in this lesson assume provider P has stable event IDs, immutable business event payloads, and per-delivery variable transport metadata. This is a hypothetical contract for illustration; real integrations must use the specific provider's rules.

### 6.2. Time checks do not replace deduplication

An allowed signature time window can limit replaying an old request if the timestamp is protected by the protocol. However, multiple valid deliveries within that window can still carry the same event.

Distinguish when the event was created from when the delivery was signed. An old event can be redelivered via a new delivery with valid authentication. Whether processing an old event is still permitted depends on state and business contract.

Do not skip authentication checks merely because the event ID already sits in the inbox. Conversely, do not invent timestamp rules that reject all valid retries. If the protocol cannot authenticate an overly old notification under current policy, use appropriate query or recovery workflows instead of loosening intake rules arbitrarily.

### 6.3. Key rotation must not create a bypass

Accepting old and new keys must follow rotation policy and the configured account identity. Do not try every secret of every tenant and assign the event to whichever tenant verifies without checking related bindings.

Do not log secrets, full signatures unnecessarily, bearer tokens, or full sensitive data merely to diagnose duplicates.

## 7. Detecting same ID with different content

### 7.1. Keep raw digest and semantic fingerprint separate

`raw_digest` enables comparing received bytes. `semantic_fingerprint` enables comparing business meaning against a defined schema.

Two bodies differing in whitespace or JSON field order can carry the same meaning. Conversely, two bodies with the same event ID but differing amount, currency, account, or object reference must not be treated as safe duplicates.

An illustrative fingerprint computed from a normalized projection:

```text
provider
verified_provider_account_ref
event_id
event_type
provider_object_ref
business_amount_and_currency
event_business_version_if_defined
other_fields_that_affect_the_decision
```

Do not include delivery attempt or HTTP reception time in the semantic fingerprint if they can legitimately vary across retries. Nor omit a business-impacting field just to make all retries look alike.

The fingerprint is computed server-side after verification and schema parsing. Do not trust a request-supplied hash as proof of duplicate content.

### 7.2. Versioning the comparison algorithm

Store the canonicalization and fingerprint version. When deploying a new algorithm, do not compare two hashes from two different canonicalizations and conclude the payload was tampered with.

Have a compatibility comparison path, recompute from protected stored data if available, or route inconclusive cases to reconciliation. Variable delivery envelope attributes must be distinguished from event content the provider guarantees immutable.

### 7.3. Same event key with different meaning

Do not overwrite the canonical inbox record. Keep references to both deliveries and conflict facts per policy, alert, and quarantine the new delivery. If the original event is not yet processed, pause processing for reconciliation rather than arbitrarily picking one payload.

If the effect has already been created, do not automatically reverse it solely because a new delivery conflicts. Investigate the source, query the provider, and use an independently authorized remediation flow.

An HTTP response for this situation must follow the intake contract and operational policy. Returning errors repeatedly can cause a retry storm; returning success after durable quarantine means accepted for policy handling, not applied with the conflicting data.

## 8. Inbox architecture and HTTP acknowledgment

### 8.1. Durable intake followed by asynchronous processing

```mermaid
sequenceDiagram
    participant Provider as Provider
    participant Ingress as Webhook ingress
    participant DB as Database
    participant Relay as Outbox relay
    participant Worker as Business worker

    Provider->>Ingress: Authenticated delivery
    Ingress->>Ingress: Limit, verify, parse, and bind account
    Ingress->>DB: Register inbox by event key, write payload and outbox
    DB-->>Ingress: Commit success or confirm existing event
    Ingress-->>Provider: HTTP intake acknowledgment
    Relay->>Worker: Inbox reference, may redeliver
    Worker->>DB: Lock inbox, payment, and order
    Worker->>DB: Check invariants and effect key
    Worker->>DB: Write internal effect + inbox state + audit + outbox
    Worker->>DB: Commit
```

Do not merely push work into memory and return HTTP success. If the process crashes, the provider may stop retrying even though the system persisted nothing durably.

Do not commit the inbox and then publish directly once without a recovery mechanism. If publishing fails after commit, an event can be acknowledged yet forgotten. An outbox or durable inbox sweeper can ensure work is recovered per design contract.

### 8.2. Response is not the business outcome

| Scenario | Response semantics to preserve |
| --- | --- |
| Valid event durably persisted | Confirm intake per protocol |
| Valid duplicate, same meaning, inbox exists | Can confirm intake without creating new business work |
| Cannot persist inbox or required evidence | Do not report durable intake; return appropriate error so source can retry |
| Invalid authentication | Reject per protocol; do not use event ID to bypass |
| Conflicting content durably quarantined | Respond per policy while handling incident and not applying new content |
| Business ineligible or needing reconciliation | Internal state must reflect clearly; HTTP intake does not prove entitlement granted |

Exact HTTP codes and how providers retry depend on the protocol. Do not assume every `4xx`, `5xx`, or `2xx` behaves identically across all providers.

## 9. Java example: registering the inbox before responding

Java examples in this lesson illustrate architecture. Repositories, verifiers, and domain classes are hypothetical application components, not drop-in standard APIs.

The HTTP layer verifies the raw body and produces trusted data:

```java
public IngressReceipt receiveWebhook(
        RouteBinding route, Headers headers, byte[] rawBody) {

    inputLimits.requireAllowed(rawBody, headers);
    VerifiedWebhook event = verifier.verifyAndParse(route, headers, rawBody);
    return inboxService.acceptVerified(route, event, rawBody);
}
```

The persistence service uses an actual transaction activated by the application:

```java
@Transactional
public IngressReceipt acceptVerified(
        RouteBinding route, VerifiedWebhook event, byte[] rawBody) {

    AccountBinding account = bindings.requireVerifiedAccount(route, event);
    EventKey key = EventKey.of(
            event.provider(), account.providerAccountRef(), event.eventId());

    Fingerprint fingerprint = fingerprints.fromVerifiedBusinessEvent(event);

    // Unique constraint protects event key; never overwrite on conflict.
    InboxRegistration registration = inbox.registerOrGet(
            key, account.tenantId(), event, fingerprint, rawBody);

    if (!registration.created()) {
        WebhookInbox existing = registration.existing();

        if (!fingerprints.sameMeaning(existing, event, fingerprint)) {
            conflicts.recordProtectedObservation(existing, event, rawBody);
            inbox.blockUnprocessedForConflict(existing.id());
            audit.appendWebhookContentConflict(existing, event);
            return IngressReceipt.quarantined(existing.id());
        }

        return IngressReceipt.accepted(existing.id());
    }

    WebhookInbox created = registration.createdInbox();
    audit.appendWebhookAccepted(created, event);
    outbox.appendWebhookReady(created.id());
    return IngressReceipt.accepted(created.id());
}
```

Accompanying contracts:

- `VerifiedWebhook` is only produced by a trusted verifier; never deserialize a request body directly into this type and treat it as verified.
- `registerOrGet` uses a unique constraint and reads appropriate to the isolation level to handle two concurrent requests. The repository must return the committed record or raise a handleable error, rather than silently swallowing conflicts and leaving the application with a nonexistent object.
- Fingerprint comparison must apply the right canonicalization version and provider event semantics.
- Payloads or data needed for processing are stored in the same transaction in the illustrative model. If moved to object storage, define staging states and separate durability contracts; do not assume object storage and the database share a transaction.
- The conflict branch preserves separate evidence and does not alter the canonical event content. If a worker has already applied the event, do not replace that result with the new content.
- The duplicate branch does not need to emit another initial outbox item, because the new inbox row and outbox committed atomically. If the design lacks this guarantee, add a sweeper for orphaned events.
- The controller returns intake acknowledgment only after the transactional call commits. If commit fails or the response is lost, later deliveries must still process safely.

## 10. Java example: applying the effect once

The next example assumes each order has one pre-linked expected payment and is granted entitlement once. The illustrative event `PAYMENT_SETTLED` is normalized by the application's adapter from a hypothetical protocol.

```java
@Transactional
public ProcessingOutcome applySettlement(
        WorkerIdentity worker, InboxId inboxId) {

    WebhookInbox received = inbox.lockById(inboxId);
    workerPolicy.requireCanProcess(worker, received);

    if (received.isAppliedOrIgnored()) {
        return ProcessingOutcome.alreadyHandled();
    }
    if (received.isBlocked()) {
        return ProcessingOutcome.blocked();
    }
    received.requireProcessableState();

    VerifiedBusinessEvent event = received.verifiedEvent();
    event.requireSupportedType("PAYMENT_SETTLED");

    Payment payment = payments.lockByProviderReference(
            received.provider(),
            received.providerAccountRef(),
            event.providerObjectRef());

    Order order = orders.lockByIdAndTenant(
            payment.orderId(), received.tenantId());

    settlementRules.requireMatchingSourceAndFacts(
            received, event, payment, order);

    EffectKey key = EffectKey.forPaidOrder(
            order.tenantId(), order.id(), "GRANT_PURCHASED_ENTITLEMENT");

    var existing = effects.findByKey(key);
    if (existing.isPresent()) {
        existing.get().requireSameBusinessMeaning(order, payment);
        inbox.markAppliedUsingExistingEffect(received, existing.get());
        audit.appendWebhookEffectReused(received, existing.get());
        return ProcessingOutcome.reused(existing.get().id());
    }

    var decision = settlementRules.assessCurrentState(event, payment, order);
    if (decision.requiresReconciliation()) {
        inbox.markWaitingForReconciliation(received, decision.reasonCode());
        audit.appendWebhookReconciliationRequired(received, decision);
        outbox.appendSettlementReconciliationRequested(received.id());
        return ProcessingOutcome.waitingForReconciliation();
    }
    decision.requireGrantAllowed();

    BusinessEffect effect = effects.insertUnique(key, payment, received.id());

    // Grant values come from the server-committed order, not arbitrary fields.
    payments.recordSettlement(payment, event);
    entitlements.applyPurchasedGrant(order, effect);
    orders.markFulfilled(order, effect.id());

    inbox.markApplied(received, effect.id());
    audit.appendPurchasedGrantApplied(received, order, payment, effect);
    outbox.appendPurchasedGrantApplied(effect.id());
    return ProcessingOutcome.applied(effect.id());
}
```

Important conditions:

- The worker processes only data verified and persisted at ingress per contract. It still checks event type, account, tenant, and provider object relationships at the application step.
- `requireMatchingSourceAndFacts` checks the order's expected payment, reported payment status, amount, and currency per rules. Do not use a free-form amount in the payload to calculate entitlement days.
- Other fulfillment paths must use the same effect key or an equivalent coordination mechanism. Locking the inbox serializes only the same event; locking the order, unique effect, and invariants protect across multiple different events.
- All paths handling multiple objects must use a consistent lock ordering to minimize deadlocks. Deadlock errors are retried per policy and still create no duplicate effects.
- `effects.insertUnique`, updating payment, entitlement, order, inbox, audit, and outbox share the same transaction. If any step fails, the entire transaction rolls back.
- On a unique conflict from a competing path, the losing transaction must roll back, then re-read the effect and verify semantic consistency; never swallow the error and mark the inbox applied.
- Old effects must not be deleted to "let a retry run again". If entitlement was subsequently revoked by a later operation, receiving the old payment webhook again must not re-grant via the duplicate branch.
- The effect-reuse branch does not roll order or payment states backward; it merely records that the event needs no new effect.
- Do not call providers or send emails inside a transaction holding locks. Outbox dispatches external requests using a stable operation identifier.

### 10.1. Crash before and after commit

```text
Crash before commit:
  effect, entitlement grant, and inbox state roll back together;
  a subsequent attempt can retry from durable data.

Crash after commit:
  effect and entitlement grant already exist;
  a subsequent attempt recognizes the prior result and grants no more.
```

If business logic committed yet the HTTP response never reached the provider, the inbox and business effect still protect the system when the provider retries. A distributed transaction spanning provider, HTTP, and database is unnecessary for recovery, but these boundary gaps must be handled properly.

## 11. Duplicates differ from out-of-order events

### 11.1. A new event can carry an old state

```text
Already processed a refund event for payment P
Later received the old payment-succeeded event for P
```

The success event may have a previously unseen ID, so inbox event deduplication cannot decide on its own whether to ignore or apply it. The state machine must block backward state transitions and determine when reconciliation is required.

Do not use "last arriving event wins" for all state types. HTTP arrival order is not business order at the provider.

### 11.2. Use versions when the protocol actually guarantees them

If the provider supplies clearly defined object versions or sequences, use them to detect stale copies or gaps per contract. Do not assume monotonically increasing event IDs or timestamps suffice to order all changes.

Event creation time is only one data point. Two events may share a timestamp, arrive delayed, or reflect change types incomparable along a single linear order.

When evidence is insufficient, escalate to reconciliation via the provider API or an authoritative source. Calling APIs requires configured credentials and endpoints; never call an arbitrary URL taken from the payload.

### 11.3. Keep recording facts separate from causing effects

A new event may need recording without granting extra entitlement. A refund event may need to create a revocation or clawback operation per policy, using a different effect key.

Do not deduplicate all events of a payment as the same action type. Nor allow arbitrary event types to invoke the same entitlement-granting function.

Example effect model:

```text
PAYMENT_SETTLED -> evaluate grant for committed order
REFUND_CONFIRMED -> evaluate entitlement adjustment per refund operation
SUBSCRIPTION_RENEWED -> evaluate grant for specific period
```

Each type has its own preconditions, service authority basis, and invariants. A valid signature does not let a provider event bypass object relationships or internal state.

### 11.4. Inbox states must reflect true progress

| State | Meaning |
| --- | --- |
| `RECEIVED` | Event durably stored, business logic not yet applied |
| `APPLIED` | Applied or linked to appropriate effect within transaction |
| `IGNORED` | Explicit decision that the event produces no change per policy |
| `WAITING_FOR_RECONCILIATION` | Needs more evidence before deciding |
| `BLOCKED` | Source, content, or invariant issue that must not auto-proceed |
| `RETRYABLE` | Transient failure per policy, no unauthorized new decision created yet |

Do not mark `APPLIED` merely for publishing a message or starting an external call. Retry workers may run only from permitted states and must coordinate with reconciliation evidence when needed.

## 12. Effects in other services need their own deduplication layer

### 12.1. Outbox items can be redelivered

In this example, the granting transaction also writes an outbox event to send notifications or sync another system. The relay may deliver successfully and crash before recording acknowledgment, so downstream may receive the event again.

```text
Webhook event E applied once at service A
  -> outbox event O delivered multiple times
  -> service B must still process O or its corresponding effect safely
```

Do not assume deduplicating at ingress automatically protects every downstream service. Downstream needs an inbox, effect key, or API idempotency suited to its own effect.

### 12.2. External effect identifiers must be stable

When sending emails, provisioning licenses elsewhere, or calling an effect-causing API, use an operation or effect ID stable with business meaning. Do not mint a new key per HTTP retry or per relay claim.

If a partner does not support idempotency or reliable status lookup, you cannot strictly guarantee an external effect happens once using only your application's transaction. State the limitation, design reconciliation, or choose a mechanism suited to the requirements.

### 12.3. Timeout does not prove an external effect failed

A timed-out external call may already have been processed by the receiver. Keep the operation and key used, move to an indeterminate outcome state if needed, and reconcile or retry per the receiver's protocol.

Do not delete an internal business effect to "let the webhook run from scratch" when an external step has not completed. That can re-grant existing entitlements and spawn multiple new effects.

## 13. Replay, retention, and data recovery

### 13.1. Replays must pass through the same invariants

Provider redeliveries, dead-letter queue replays, and operational tools must preserve appropriate event keys and business meaning. Operational permissions do not grant permission to skip ingress signatures or bypass unique effects in workers.

If re-processing a durably stored and already verified inbox record, tooling can reference that trusted record via a separately authorized workflow. That is reprocessing accepted data, not accepting arbitrary old HTTP requests without authentication.

A replay endpoint must not accept arbitrary flags like `skipDeduplication`, `forceGrant`, or `runAsAdmin` and pass them straight to the effect-creating function. If extra entitlement is needed due to a business error, that is a new operation with its own reason, permission, and approval.

### 13.2. Do not edit payloads under an old event ID

If an event arrives with the wrong amount or wrong object reference, do not edit the body inside the inbox while keeping the same event ID to impersonate a valid retry. Use reconciliation, adjustment evidence, and an authorized workflow linked to the original event.

Schema migrations of stored data must also preserve semantics and versions. Never lose the ability to distinguish raw original data from adapter-transformed data.

### 13.3. Deleting the inbox too early can reopen duplicate effects

Providers or operators may redeliver days later. If the inbox is retained for only a few minutes and business effects were also purged, the same request can look brand new.

Distinguish retention periods:

- Raw bodies and sensitive data used for investigation.
- Event keys, fingerprints, and deduplication status.
- Business effects and operations serving long-lived invariants.
- Audit, outbox, and reconciliation evidence.

When deleting raw bodies per policy, minimal event or effect records may still need retention. Design must balance deduplication, retention, and data protection; do not keep all payloads forever by default.

When using a provider's or downstream's idempotency API, know how long they retain keys. Resending the same key after that window does not guarantee no new effect is created.

### 13.4. Recovery from backups requires reconciliation

Restoring a database to an earlier point in time can lose inbox entries or effects created after that point, while effects in external systems remain. A redelivered webhook at this time can trigger duplicate processing if looking only at restored data.

Recovery runbooks must assess rolled-back data scope, outbox, downstream state, and reconciliation evidence before resuming normal processing. Do not treat a technically successful restore as having preserved all distributed invariants.

## 14. Auditing and observability

### 14.1. Data that should be linkable

- Provider, verified account, and tenant determined from trusted sources.
- Event key, inbox ID, delivery reference if any, and correlation ID.
- Raw digest, semantic fingerprint, and canonicalization version.
- Event type, provider object, and linked internal object.
- Verification decision, business decision, and safety reason.
- Effect key, operation or effect ID created or reused.
- Inbox status, observation count, processing attempts, and reconciliation reference.
- Source event timestamp, intake time, and decision time per contract.

Do not log secrets or full sensitive data into audit merely to count duplicates. Read permissions for inbox, raw bodies, audit, and exports must also be restricted by tenant or appropriate operational role.

### 14.2. Operational metrics

| Metric | What to monitor |
| --- | --- |
| Duplicate delivery rate per event key | Is the provider retrying heavily or is intake acknowledgment slow? |
| Reused effects across multiple events | Are multiple event types converging on one effect? |
| Event keys with conflicting content | Is there a contract bug, adapter bug, or payload tampering signal? |
| Intake latency and inbox save errors | Is the provider at risk of retrying due to missed acknowledgments? |
| Age of unprocessed inbox and undispatched outbox | Are accepted events being orphaned? |
| Events awaiting reconciliation or blocked | Are out-of-order states, wrong accounts, or unmet invariants occurring? |
| Unique conflicts and deadlocks | Are competing paths functioning properly or causing contention bottlenecks? |
| External effects with indeterminate outcomes | Is there blind-retry risk or reconciliation backlog? |

Do not judge health solely by HTTP success counts. Ingress can return success because it persisted the inbox while workers are stuck or all events are blocked due to mapping bugs.

Bound metric label cardinality to avoid uncontrolled value growth. Looking up by event ID or order ID should use logs, traces, or role-restricted investigation UIs.

### 14.3. Detecting invariant violations

Reconcile the effect ledger against business data. In a single-grant-per-order model, look for signs of one order having multiple operations granting the same entitlement or total entitlements mismatching valid orders.

Seeing more deliveries than effects is not an error; that may be normal retry activity. Effects exceeding authorized business intents is the signal requiring investigation.

## 15. Logic attack and failure test matrix

| Scenario | How to reproduce | Outcome to prove |
| --- | --- | --- |
| Same event redelivered | Send two validly authenticated deliveries for the same event | One canonical inbox, no additional effect created |
| Same event concurrently | Two requests both pass initial checks | Unique constraint and transaction prevent duplicate effect |
| Changing delivery ID | Retry same event under new transport ID | Still recognizes existing event or business effect |
| Two events for same effect | Two valid notification types for same expected payment | Only one entitlement grant for the order |
| Distinct valid periods | Two distinct invoices or service periods | Not wrongly dropped due to overly broad key |
| Multiple partial refunds | Distinct valid refund operations | Do not collapse all refunds by payment ID into one |
| Same ID, formatting changed | Change field order or whitespace per contract allowance | Matches semantic meaning while preserving distinct raw evidence |
| Same ID, meaning changed | Change amount, currency, or object reference | Does not overwrite inbox and does not apply new content |
| Account belonging to another tenant | Authenticated event with mismatched payment binding | Blocked by object relationship |
| Spoofed metadata order ID | Payload mentions an order not linked to payment | Does not grant entitlement based solely on metadata |
| Bad signature with known ID | Use event ID present in inbox with invalid content | Cannot bypass authentication via duplicate branch |
| Valid redelivery of old event | New delivery meeting protocol for an old event | Handled per state machine; does not arbitrarily re-grant |
| Refund arrives before old settlement | Control arrival ordering | Does not transition state backward; reconciles when needed |
| Order already cancelled | Settlement arrives after order change | Does not bypass invariants due to valid signature |
| Crash before inbox commit | Stop before persistence completes | Does not confirm durable intake |
| Crash after inbox commit | Stop before response or before dispatch | Later delivery is safe; outbox or sweeper recovers work |
| Crash between grant and inbox update | Inject failure before business transaction commits | Grant and processing state roll back together |
| Crash after effect commit | Re-run worker | Reuses effect; grants no extra entitlement |
| Competing admin path | Admin fulfillment and webhook process together | Shared invariant and effect key prevent double action |
| Outbox redelivered | Relay resends same effect | Downstream does not duplicate effect per its contract |
| Entitlement revoked afterward | Re-receive old settlement webhook | Does not restore revoked entitlement merely due to retry |
| Inbox payload pruned | Replay after raw body retention expires | Deduplicates using remaining retained data; never fabricates payload |
| Fingerprint version change | Compare old event using new algorithm | Does not raise false conflict due to canonicalization difference |
| Old backup restored | Part of inbox or effect missing after backup point | Runbook detects and reconciles before opening new effects |

Tests must verify actual counts and states of effects, entitlements, orders, inbox, and outbox. Asserting only that HTTP returned success twice does not prove entitlement was not granted twice.

Unit tests suit fingerprint normalization, account mapping, and state transitions. Integration tests must prove unique constraints, locks, and rollbacks on a real database. End-to-end tests from HTTP to worker must verify raw bodies, signatures per simulated protocol, and commit-response boundaries.

Use barriers, latches, or fault-injection points to control concurrency and crashes. Do not rely on long `sleep` calls hoping two requests collide.

## 16. Investigating suspected duplicate effects

1. **Pin down the business intent.** Identify which order, period, or operation is permitted to cause how many effects.
2. **Link the identifiers.** Trace delivery, event, provider account, payment, inbox, and effect along trusted relationships.
3. **Identify which layer duplicated.** Multiple deliveries, multiple events, or multiple actual effects are different situations.
4. **Inspect transactions and shortcut paths.** Look for entitlement granted before writing the effect, replay branches skipping checks, or admin actions using a different key.
5. **Reconcile external effects.** Check confirmed results, timeouts, and idempotency keys used; do not rely solely on "sent" logs.
6. **Preserve evidence.** Do not delete inbox or effect records to start over; keep history and needed data under proper access control.
7. **Remediate under control.** Block the erroneous effect path, use an independently authorized adjustment operation if needed, and add regression tests.

If there are many deliveries yet one accurate effect, the system may be working as designed. If one order received extra entitlement because the same intent was applied multiple times, fix the invariant at the business layer, even if provider retries can also be reduced.

## 17. Practice exercise

Design a webhook endpoint for a simulated provider. The provider may redeliver the same event, emit two events for the same payment, and deliver events out of order. Each order in the exercise has one expected payment and one server-committed entitlement grant.

Requirements:

1. Verify notifications on the exact data per protocol; bind the provider account to the tenant and internal payment.
2. Create an inbox with a durable event key, raw digest, and versioned fingerprint.
3. Acknowledge intake only after the inbox and work-recovery mechanism have committed.
4. Use an effect key reflecting the order's grant meaning, not only the event ID.
5. Persist effect, entitlement, order status, inbox, audit, and outbox in the same transaction.
6. Same event ID with different meaning is quarantined; valid events for other periods are not dropped.
7. Late events do not transition state backward and do not re-grant revoked entitlements.
8. Replays and downstream preserve deduplication invariants; define clear retention and reconciliation policies.

Self-assess with these questions:

- If entitlement was granted yet the provider missed the HTTP response, which data prevents the next delivery from granting again?
- If two different event IDs both describe the same completed payment, what protection layer is missing from event deduplication alone?
- If a subscription has two valid billing periods, which key prevents duplicates while keeping both periods?
- If a completed event is redelivered after entitlement was revoked, why must the system not automatically restore entitlement?
- If the outbox sent a message yet failed to record acknowledgment, which component protects the effect in the next service?

A compliant design answers with properly scoped identifiers, durable state, and concrete transaction boundaries. Multiple webhook deliveries are something the system must tolerate; business effects must still obey their permitted multiplicity.
