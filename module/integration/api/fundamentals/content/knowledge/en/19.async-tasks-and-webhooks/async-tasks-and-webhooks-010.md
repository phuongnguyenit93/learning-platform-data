# Duplicate Notifications, Out-of-Order Deliveries, and Late Events

An integration API may return `202 Accepted` when accepting long-running work and then send **webhooks** to report progress or outcomes. This avoids forcing the caller to hold HTTP connections open for long periods, yet introduces a new problem: **asynchronous notifications are not guaranteed to arrive exactly once, in order, or immediately after an event occurs**.

For example, a payment gateway emits `payment.authorized`, `payment.captured`, and `payment.refunded`. If the `refunded` callback arrives before `captured`, or `captured` is redelivered after the refund already completed, a consumer updating state via "write whatever arrives" could display the transaction as captured even though it was actually refunded. Similarly, processing a webhook twice could send two emails, grant permissions twice, or credit balances twice.

This lesson belongs to the chapter **Long-Running Tasks, Asynchronous Processing, and Webhooks** of module **INTEGRATION_API_FUNDAMENTALS**. Under the mindset of designing APIs as **communication contracts between systems**, we must align on event semantics, identifiers, HTTP acknowledgments, retries, business states, and reconciliation when unsure which notification is newest. These decisions directly affect security, reliability, performance, observability, and system compatibility.

After this lesson, learners will be able to explain why webhooks typically carry *at least once* delivery semantics, design consumers resilient to duplicates and out-of-order arrivals, handle late updates using versions or state machines, build safe inboxes/outboxes, verify webhook signatures, and test real-world data races.

## 1. Three Distinct Problems That Must Be Solved Separately

Consider a payment `pay_810` producing three events in business order:

```text
Provider emits:
  E101: payment.authorized    (version 1)
  E102: payment.captured      (version 2)
  E103: payment.refunded      (version 3)
```

At the consumer, the **arrival** order may differ:

```text
Processing timeline at consumer →
  E102      E101      E103      E102
    |         |         |         |
 captured  authorized refunded  captured (redelivered)
```

| Phenomenon | Definition | Common Mistake |
|---|---|---|
| **Duplicate notification** (*duplicate delivery*) | The same logical event is delivered multiple times | Crediting balance, sending email, or posting ledger entries twice |
| **Out-of-order delivery** | Processing order differs from business or creation order | State moves forward then gets pulled backward |
| **Late event** | An event generated/effective earlier arrives after newer updates | Overwriting newer results or triggering stale actions |

A single system can experience all three on the same transaction. **Deduplicating by `eventId` only solves part of the first problem**—it does not fix ordering or lateness, nor replace business effect checks.

### 1.1. Why Are These Phenomena Normal?

Webhooks travel over HTTP; providers retry when not receiving `2xx`, on connection timeouts, or on internal errors. Message brokers also redeliver if a consumer crashes before acknowledging a message.

In a distributed system:

- Multiple workers process the same event types in parallel.
- Two events from the same resource traverse different partitions or queues.
- One webhook fails and retries after a newer webhook already succeeded.
- A provider suffers a temporary outage and backfills older notifications.
- Clock differences, network delays, batching, and backoff schedules alter observed order.
- A consumer completes business logic yet drops the connection **before returning HTTP acknowledgment**, causing the provider to resend.

Therefore, consumers must never equate "received once so far" with "will arrive only once" unless the provider's contract offers stronger guarantees.

## 2. Distinguishing Event, Delivery, and Business Effect

A webhook may carry several types of identifiers:

| Identifier | Answers What Question? | Example |
|---|---|---|
| `eventId` | Which logical event is this? | `evt_102` |
| `deliveryId` | Which HTTP delivery attempt is this? | `del_102_retry_2` |
| `resourceId` / `aggregateId` | Which object does the event concern? | `pay_810` |
| `operationId` / `businessReference` | Which business intent/task is this? | `op_checkout_810` |
| `eventVersion` / `sequence` | What position in an ordered stream is this update? | `2` for `pay_810` |
| `requestId` | Which specific HTTP request/trace is this? | `req_7ad` |

**Never use `deliveryId` in place of `eventId`** when deduplicating an event redelivered with a new delivery ID. Nor can you treat `resourceId` as unique per event: one payment can legitimately emit multiple distinct events.

An illustrative payload defined by an integration API:

```json
{
  "eventId": "evt_102",
  "eventType": "payment.captured",
  "eventVersion": 2,
  "resourceId": "pay_810",
  "operationId": "op_checkout_810",
  "occurredAt": "2026-11-27T09:00:05Z",
  "data": {
    "paymentId": "pay_810",
    "amountMinor": 450000,
    "currency": "VND",
    "status": "captured"
  }
}
```

These fields are **illustrative** only. Not every webhook provider supplies versions, operation IDs, delivery IDs, or this schema. Consumer designers must read the **provider's real contract** rather than inventing global ordering when the provider does not guarantee it.

### 2.1. Deduplication Keys Must Be Scoped

A common inbox key:

```text
deduplication_identity = (
    provider_identity,
    provider_account_or_tenant,
    event_id
)
```

Derive scope from configuration and verified webhook metadata. If event IDs are unique only per merchant account, using a bare global `eventId` key can cause two customers to collide.

If a provider lacks a stable ID for **logical events**, build a business key from event type, transaction ID, and version or a provider-published message ID. Never hash the entire body if delivery metadata or retry timestamps change across deliveries of the same event.

### 2.2. Different Event IDs Can Still Represent the Same Business Effect

A provider might emit **two differently ID'd events about the same captured transaction**, such as one event describing the status transition and another describing settlement. Event-ID deduplication must still pair with business constraints like **each charge reference is booked once**.

Conversely, two distinct events for the same resource must not be dropped merely because an earlier event ran. Separate **message deduplication** from **preventing duplicate business effects**.

## 3. At-Least-Once Does Not Mean Exactly-Once

Common webhook delivery offers **at-least-once semantics within the provider's retry/retention window**: providers resend the same event until acknowledged. This is not a promise every webhook always succeeds; deliveries can expire after retry limits and must be detected via reconciliation.

```mermaid
sequenceDiagram
  participant P as Provider
  participant A as Webhook API
  participant D as Database
  P->>A: POST event E102
  A->>D: Write E102 and update state (COMMIT)
  D-->>A: Succeeded
  Note over A,P: HTTP response lost on network
  A--xP: 204 fails to reach provider
  P->>A: Retry event E102 (same eventId)
  A->>D: Check E102 already exists
  D-->>A: Already accepted/processed
  A-->>P: 204 No Content
```

Here, the provider only knows it received no acknowledgment, not whether the consumer committed. Retrying is rational provider behavior, while the consumer must handle **receiving it again without duplicating side effects**.

If the consumer persists `eventId` **after** sending an email or posting a ledger entry, crashing in between causes the retry to send/book a second time. Design **write order and atomicity** carefully rather than adding an in-memory `if (seen(eventId)) return`.

### 3.1. Two Sides of Acknowledgment

There are two confirmation layers:

1. **HTTP acknowledgment to the provider:** "Webhook durably accepted or processed per policy."
2. **Consumer business completion:** "The associated business effect finished."

If a webhook handler writes the event to a **durable inbox/queue** and returns `204`, that is valid when **internal guarantees ensure a worker processes it later**. It does not mean business completion already happened. Monitor backlogs and build recovery when workers fail.

Never return `2xx` before durable persistence or safe processing if losing progress at that point drops the event permanently.

## 4. Designing the Webhook Ingestion Pipeline

A pipeline can include:

```mermaid
flowchart TD
  A["POST webhook"] --> B["Check TLS, size, origin, and signature"]
  B --> C{"Valid?"}
  C -->|No| X["Reject + safe log"]
  C -->|Yes| D["Parse schema and map account/tenant"]
  D --> E["Persist durable inbox by unique event identity"]
  E --> F{"Commit succeeded?"}
  F -->|No| Y["Temporary error; provider can redeliver"]
  F -->|Yes| G["Fast 2xx acknowledgment"]
  E --> H["Worker processes event"]
  H --> I["Check version, state machine, and business idempotency"]
  I --> J["Transaction: update state + outbox"]
  J --> K["Send notification / sync downstream"]
```

A system can run business logic synchronously inside the HTTP handler if very brief, provided provider timeout/retry limits are respected and connections are not held open long. For heavier workflows, **durable inbox + async processing** usually controls overload better.

Responsibilities by layer:

| Layer | Should Do | Should Not Do |
|---|---|---|
| Edge/gateway | TLS, byte/header caps, rate limiting | Rely on IP allowlists as sole authentication |
| Webhook handler | Verify signature on raw body, parse, identify provider | Trust unverified event JSON |
| Inbox | Unique keys and durable persistence; idempotent intake | Buffer in instance memory and ACK |
| Worker | Check ordering, permissions, state transitions, and effects | Blindly increment balances on every delivery |
| DB transaction | Persist event/business state/outbox consistently | Update disconnected tables and assume atomicity |
| Reconciliation | Query source of truth on missing or conflicting states | Re-trigger side effects just because webhook didn't arrive |
| Monitoring | Track duplicates, lag, gaps, retries, dead letters | Log raw secrets while debugging |

## 5. Recording Duplicates via Inbox and Unique Constraints

An **inbox table** stores received events so workers can deduplicate and recover:

```sql
CREATE TABLE webhook_inbox (
  provider          TEXT NOT NULL,
  provider_account  TEXT NOT NULL,
  event_id          TEXT NOT NULL,
  resource_id       TEXT NOT NULL,
  event_type        TEXT NOT NULL,
  event_version     BIGINT,
  payload           JSONB NOT NULL,
  state             TEXT NOT NULL,
  received_at       TIMESTAMPTZ NOT NULL,
  processed_at      TIMESTAMPTZ,
  attempts          INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (provider, provider_account, event_id)
);
```

Upon receiving a valid webhook, attempt to insert using an **INSERT with a uniqueness constraint** inside a transaction:

```sql
INSERT INTO webhook_inbox (
  provider, provider_account, event_id, resource_id,
  event_type, event_version, payload, state, received_at
)
VALUES (
  :provider, :account, :event_id, :resource_id,
  :event_type, :version, :payload, 'RECEIVED', :now
)
ON CONFLICT DO NOTHING;
```

For the same key, two concurrent requests race to insert; database uniqueness decides one winner. On conflict, verify it matches **the same logical event** and processing state rather than blindly ignoring everything.

A clean intake sequence:

1. Verify webhook, enforce size caps, and parse schema.
2. Compute trusted dedup identity.
3. Insert event into durable inbox with unique constraint.
4. On conflict, confirm metadata/core fields match without creating new effects.
5. Only after the intake transaction commits, return `200` or `204` per contract.
6. Workers process unsettled rows, guarding business effects with transactions and constraints.

### 5.1. "Saved to Inbox" Does Not Necessarily Mean "Processed"

Suppose event E102 has `state=RECEIVED`. A duplicate arrives and sees E102 exists: the handler can return `204` if the record is durable and workers will resume it. Yet the system must not mark the payment `captured` merely because the event was accepted.

Similarly, if the inbox row is `FAILED_RETRYABLE`, a duplicate webhook **should not create a second event row**, while workers must still retry the existing row. Avoid naive `if exists then return` logic that breaks recovery.

### 5.2. Two Workers Processing the Same Inbox Row

With multiple workers, having two processes read `state=RECEIVED` and execute concurrently introduces another race. You need:

- Atomic job claims via transactions, row locks, or compare-and-swap.
- Single-owner selection with timeouts/leases for longer work.
- Attempt counters and next-retry scheduling.
- Downstream fencing/idempotency in case an expired-lease worker still emits side effects.
- Never revert `PROCESSED` back to `RECEIVED` on duplicate callbacks.

Queue delivery locks can assist, yet **queue locks alone do not protect DBs and external services** when handlers crash before acknowledging.

## 6. Applying Business Effects Atomically With Event Processing

Suppose E102 indicates a captured payment. If the handler does:

```text
UPDATE orders SET paid = true
COMMIT
INSERT webhook_inbox(event_id = E102)
COMMIT
```

Crashing after step one leaves retries seeing no inbox record. If the action adds/subtracts values, it runs twice.

When **business state shares the same DB**, run both inside **one transaction**:

```text
BEGIN TRANSACTION

  claim inbox row E102 with appropriate locking/condition
  verify E102 is not PROCESSED

  validate event_type and business preconditions
  verify payment reference has not already produced duplicate effect
  update payment/order state per policy
  insert ledger/event with unique business reference
  insert required outbox notifications

  UPDATE inbox SET state = PROCESSED, processed_at = now()

COMMIT
```

Advantage: on rollback, both business changes and inbox state roll back cleanly so retries work on the same row. If commit succeeds yet the worker crashes before queue ACK, reprocessing sees `PROCESSED` and skips side effects.

**Limitation:** This transaction covers only operations inside the **same DB boundary**. To send emails or call third-party HTTP APIs, use outboxes, references, and destination idempotency—never make HTTP calls inside DB transactions claiming everything is atomic.

### 6.1. Unique Business References Complement Event Deduplication

Two distinct event IDs may represent one payment capture. When updating ledgers, enforce business constraints:

```sql
CREATE TABLE captured_payments (
  payment_id          TEXT PRIMARY KEY,
  provider_reference  TEXT NOT NULL UNIQUE,
  amount_minor        BIGINT NOT NULL,
  currency            TEXT NOT NULL,
  captured_at         TIMESTAMPTZ NOT NULL
);
```

With the same provider reference, two `captured` events cannot create two capture records. If a provider permits multiple partial captures under one authorization, use **capture ID** or an accurate business key rather than collapsing valid captures. **Unique keys must reflect real business rules**, never mechanically borrowing coarse resource IDs.

## 7. Out-of-Order Events: Ask "Ordered by What?"

Suppose the provider emits:

```text
Version 1: payment.authorized
Version 2: payment.captured
Version 3: payment.refunded
```

The consumer may receive version `3` before version `2`. To handle it right, you must know **what scope and meaning `version` carries**.

Possible cases:

| Provider Metadata | What Can Be Inferred | What Must Not Be Inferred |
|---|---|---|
| Monotonic `version` **per payment** | Version 3 is newer than 2 on that payment | Version 3 is newer than an event for another payment |
| Sequence **per partition** | Order within that specific partition | Global order across different partitions |
| `occurredAt` | When publisher recorded event | Absolute total order across events without ties/clock skew |
| `deliveredAt` | When provider/gateway sent notification | Business execution order |
| `receivedAt` | When consumer observed callback | Source creation order |
| No sequence/version | Only type, ID, payload, and accompanying fields | Never assume arrival order equals business order |

**Using timestamps instead of versions is usually unreliable** when clocks differ, precision is coarse, or events replay later. `receivedAt` is great for lag metrics, not for determining which update is newest.

### 7.1. Versioned Snapshot State Updates

If each event carries a **current-state snapshot** post-change and the provider guarantees per-resource monotonic versions, consumers can apply only versions **greater than** stored:

```sql
UPDATE payment_projections
SET status = :incoming_status,
    source_version = :incoming_version,
    updated_at = :now
WHERE payment_id = :payment_id
  AND source_version < :incoming_version;
```

This is the *monotonic version update* pattern. It works when:

- `source_version` strictly increases per payment.
- The payload truly suffices to update the projection at that version.
- Versions come from an **authoritative source**.
- Skipping older versions **does not drop mandatory incremental side effects**.

If no row exists yet, use atomic insert/upsert scoped by version and tenant. The `UPDATE` above illustrates **preventing regression** once the row exists.

### 7.2. Never Use Higher Versions to Skip Mandatory Delta Events

A **delta** event like `inventory.decremented(quantity=2)` or `ledger.entry.created(amount=...)` cannot safely use "highest version wins." Receiving version 3 before version 2 and discarding version 2 loses an inventory deduction or ledger posting.

Distinguish:

- **State snapshot events:** carry full state at version N; can jump to newest snapshot when contracted.
- **Delta events:** carry incremental changes; may require applying every delta once in order.
- **Irreversible facts/events:** e.g., "payment captured" must still be recorded as a fact even if current projection already moved to refunded.

For deltas, buffer out-of-order versions, detect gaps and request replay, or **read the authoritative snapshot/ledger** and rebuild the projection. Never resolve missing events by silently taking the highest version unless data completeness is guaranteed.

## 8. Handling Missing Versions and Stream Gaps

Suppose a consumer is at version 5 and receives version 8:

```text
Local projection: version 5
Incoming event:   version 8
Missing:          version 6, version 7 (unreceived or lost)
```

The decision depends on event type:

| Stream Kind | What Can Be Done? |
|---|---|
| Full snapshot where v8 holds all needed state | May jump straight to 8, while checking mandatory side effects of skipped events |
| Sequential deltas | Hold 8 in pending, fetch/replay 6 and 7, or rebuild from trusted snapshot |
| Immutable facts needing ledger entries | Record event in event store, reconcile source to catch missing facts |
| Provider lacks replay API | Query current resource state, combine with business records and manual review if incomplete |

Not all systems emit contiguous versions. Providers may increment versions only on specific field changes or have internal versions without webhooks. **Gap detection makes sense only when the contract guarantees sequence semantics and full intermediate visibility.**

### 8.1. Preventing Regression Under Concurrent Workers

Example:

```text
Worker A: event version 7, running slowly
Worker B: event version 8, finishes and writes state=REFUNDED
Worker A: writes state=CAPTURED from version 7
```

Without concurrency control, A overwrites B. Beyond version filtering, use:

- Transactions and row locks enforcing source invariants.
- Optimistic concurrency checking current `version`.
- Conditional updates succeeding only when incoming version is newer.
- Business-valid state-transition guards.
- Partitioning queues by aggregate key to reduce races (still not replacing idempotency).

Processing in *arrival order* on individual workers fails as soon as multiple workers run or consumers restart.

## 9. Late Events and Business State Machines

A **late event** differs from a "duplicate event." A late event may never have been seen before—carrying a brand-new `eventId`, yet reflecting a past state.

Example:

```text
09:00  Payment captured (E102)
09:05  Payment refunded (E103)
09:06  Consumer receives E103
09:10  Consumer finally receives E102 via retry
```

If every callback simply runs `payment.status = event.status`, at 09:10 the system displays `captured` even though funds were refunded. A policy allowing only valid transitions blocks such regression.

### 9.1. Illustrative State Transition Matrix

| Current State | Incoming Event | Behavior |
|---|---|---|
| `PENDING` | `payment.authorized` | Move to `AUTHORIZED` if valid |
| `AUTHORIZED` | `payment.captured` | Move to `CAPTURED`, record capture once |
| `CAPTURED` | `payment.refunded` | Move to `REFUNDED` once refund verified |
| `REFUNDED` | Stale `payment.captured` | Do not regress; optionally store fact/history if absent |
| `CAPTURED` | Stale `payment.authorized` | Do not regress |
| `FAILED_FINAL` | `payment.captured` | Never blindly overwrite; investigate contradiction or state model bug |
| Any state | Unknown event / incompatible schema | Quarantine and alert; never update blindly |

This is a **simplified lesson model**, not a standard state machine for all payment providers. Real systems handle partial captures, multiple refunds, authorization reversals, chargebacks, settlements, and richer transitions. With multiple refunds, a single `REFUNDED` status may be insufficient; model **each refund transaction**.

### 9.2. Record Facts Before Updating Projections

A good rule separates:

1. **Fact:** Provider confirmed `capture_01` occurred.
2. **Projection:** Current payment status is `refunded`.
3. **Action:** Should access be granted, ledgers posted, notifications sent, or inventory returned?

When E102 `captured` arrives late after E103 `refunded`, the consumer can record the capture fact if missing **without reverting the projection to captured**, and avoid sending a late "payment succeeded" email once the workflow already confirmed a refund and policy suppresses that notice.

In many domains, **recording older facts** remains vital for audits and ledgers even when not applied as the latest projection update. Hence "stale event → discard everything" is not a universal rule.

## 10. Event Time, Processing Time, and Lateness Windows

Common timestamps:

```json
{
  "eventId": "evt_103",
  "resourceId": "pay_810",
  "occurredAt": "2026-11-27T09:05:00Z",
  "publishedAt": "2026-11-27T09:05:01Z",
  "receivedAt": "2026-11-27T09:10:30Z"
}
```

Meaning:

- `occurredAt`: when the business fact occurred at the source, per provider definition.
- `publishedAt`: when the publisher placed the event onto the emission channel.
- `receivedAt`: when the consumer received it.
- `processedAt`: when the consumer applied or skipped the event per policy.
- `effectiveAt` (if any): when a business rule/effect takes force, which can differ from `occurredAt`.

You can compute **delivery lag** via `receivedAt - occurredAt` if clocks and definitions are reliable. Never treat that delta as proof of absolute ordering across unsynchronized sources.

### 10.1. Watermarks and Allowed Lateness Windows

In stream processing or analytics, pipelines can use **watermarks** and *allowed lateness* to decide when to close aggregation windows—for example, hourly reports accepting events up to 15 minutes late before running restatements or reconciliations.

However, **event-time watermarks for analytics** must never be misapplied to drop late financial transactions. A payment callback arriving hours late remains valid evidence. Depending on the domain, correct historical reports, emit compensating updates, or run manual reconciliation.

**Data retention windows** and **allowed lateness** are separate policies: event dedup has TTLs, analytics has watermarks, and ledgers have dedicated retention/audit requirements.

## 11. When No Reliable Sequence or Version Exists

Many providers send only `eventType`, `resourceId`, and timestamps without committing to per-object increasing versions. In that case, **never assume `createdAt` sorts every event accurately**.

A safer strategy for "object changed" events:

1. Verify and save the event to the inbox.
2. Use the event to mark the resource as needing sync, rather than treating its payload as final state.
3. Call **GET resource/status** from the authoritative provider using a trusted reference.
4. Update the local projection from the authoritative response inside a local transaction/version.
5. If the provider still returns inconsistent or unavailable status, mark `RECONCILING` and perform bounded retries.

```mermaid
sequenceDiagram
  participant P as Provider
  participant W as Webhook receiver
  participant D as Inbox/DB
  participant R as Reconciler
  P->>W: payment.updated (no version)
  W->>D: Save event id, resourceId
  W-->>P: 204
  R->>D: Fetch resourceId needing reconciliation
  R->>P: GET /payments/{resourceId}
  P-->>R: Current authoritative status
  R->>D: Update projection per state policy
```

This strategy works well when the source provides a **reliable status-read API**. If status GET itself has eventual consistency, understand observation windows, retry policies, and avoid marking failure on a transient `404`.

### 11.1. Not Every Provider Offers Historical Replay

If a provider has neither sequences nor an event-listing endpoint, consumers cannot prove **completeness** from webhooks alone. Accurate ledger sync requires reconciling against transactions, references, statements, or a checkpointed change feed.

Webhooks deliver fast notifications, yet are not always the ultimate source of business truth.

## 12. Pattern: Inbox + Versioned Projection Handling

Pseudocode for **snapshot** events with strictly increasing per-resource `eventVersion`:

```javascript
async function handlePersistedWebhook(inboxId) {
  const event = await inbox.getForProcessing(inboxId);

  await database.transaction(async (tx) => {
    await tx.lockInboxRow(event.identity);

    if (await tx.isInboxProcessed(event.identity)) {
      return;
    }

    const resource = await tx.lockPaymentProjection(
      event.providerAccount,
      event.resourceId
    );

    if (event.eventVersion == null) {
      throw needsReconciliation("VERSION_NOT_AVAILABLE");
    }

    if (resource && event.eventVersion <= resource.sourceVersion) {
      // Stale event: keep history if needed, never regress projection.
      await tx.markInboxProcessed(event.identity, {
        result: "STALE_PROJECTION_EVENT"
      });
      return;
    }

    if (!isAllowedTransition(resource?.status, event.data.status)) {
      await tx.markInboxPendingReview(event.identity, {
        reason: "ILLEGAL_STATE_TRANSITION"
      });
      return;
    }

    await tx.upsertPaymentProjection({
      providerAccount: event.providerAccount,
      paymentId: event.resourceId,
      sourceVersion: event.eventVersion,
      status: event.data.status
    });

    await tx.insertOutboxIfAbsent({
      businessKey: event.resourceId + ":" + event.eventVersion,
      type: "payment_state_changed"
    });

    await tx.markInboxProcessed(event.identity, {
      result: "APPLIED"
    });
  });
}
```

This is **pseudocode**, not a drop-in library. Critical assumptions apply:

- The event already passed signature verification and belongs to a trusted provider account.
- `eventVersion` is the **snapshot** version for that resource, not an arbitrary delivery number.
- Business policies know how to handle late events and invalid transitions.
- `lockPaymentProjection`/`upsert` run under sufficient transaction isolation to prevent races when rows do not exist yet.
- Outbox uses a **real business key**; one event version does not always correspond one-to-one with one email or accounting posting.
- If events are deltas or facts needing complete processing, **never use this skip-older-version algorithm**; use per-event ledgers and gap recovery.

### 12.1. Marking `PROCESSED` Must Reflect Actual Scope

An event treated as **stale for projection** can be marked processed for state syncing, yet if it carries an unrecorded ledger fact, split handling into:

- Record the fact if absent by business key.
- Verify which business effects remain unapplied.
- Only then decide whether to update the current projection.

Never treat `PROCESSED` as proving all downstream consumers finished if outbox items remain unsent or jobs are still pending.

## 13. Producer-Side Outbox: Reducing Lost Notifications

Receiver deduplication alone is insufficient if the producer loses events between committing business data and sending webhooks.

An anti-pattern:

```text
UPDATE payments SET status='CAPTURED'
COMMIT
POST webhook to subscriber
```

If the process crashes after commit before POST, subscribers may never hear of the event. A **transactional outbox** records the event to emit inside the same transaction as the business mutation:

```text
BEGIN TRANSACTION

  UPDATE payments SET status='CAPTURED'
  INSERT INTO webhook_outbox(event_id, aggregate_id, payload, state='PENDING')

COMMIT

Publisher worker:
  reads PENDING
  sends HTTP webhook
  if subscriber acknowledges per contract -> marks DELIVERED
  if timeout/5xx -> schedules retry with backoff
```

This guarantees **events persist atomically with business state in the DB**, though publishers can still resend if HTTP acknowledgments drop. That is why consumers still need inboxes/dedup and business idempotency.

For third-party external providers you do not control, you cannot force them to use outboxes; you must understand their delivery guarantees and build matching consumer and reconciliation logic.

## 14. HTTP Acknowledgment, Retries, and Webhook Error Responses

Some senders treat any `2xx` as success, while others follow specific rules. Webhook receivers must **follow the provider's contract** rather than applying an unverified generic retry table.

A typical policy:

| Condition at Receiver | Usable Response | Condition |
|---|---|---|
| Valid event, durably persisted in inbox | `200 OK` or `204 No Content` | Provider treats as successful acknowledgment |
| Redelivered event, already in inbox | `200`/`204` | Verified and produces no duplicate effects |
| Invalid signature or invalid origin | `401`/`403` per policy | Never admit payload into business flow |
| Unparseable malformed payload | `400 Bad Request` | Alert and safely log incident metadata |
| DB/inbox unavailable, not durably persisted | `500`/`503` | Lets provider retry if contract allows |
| Receiver temporarily overloaded | `429` or `503` per contract | Backpressure and resource limits |
| Valid yet unsupported event type | Optionally ACK then quarantine | Explicit policy prevents infinite provider retries |

**Never return `500` merely because an event was already processed.** Seeing 5xx causes senders to keep redelivering in a loop. Conversely, never return `204` before ensuring the event will survive process crashes.

### 14.1. Fast Processing Avoids Self-Inflicted Duplicates

If a receiver processes payments, generates reports, or sends emails inline inside the webhook HTTP handler, slow work easily exceeds provider timeouts. The provider resends the same event while the first request is still running.

**Fast intake pattern:** validate → durable inbox → `204` → async worker. This shortens connection duration and reduces timeout-driven duplicates, though it does not eliminate duplicates completely; deduplicate regardless of response speed.

### 14.2. Retries and Dead-Letter Queues

For transient internal processing errors:

- Retry **the same inbox record** with backoff and jitter.
- Record reason code, attempt count, and next attempt time.
- Avoid tight loops that overload CPU/DB.
- Once automatic budget runs out, move to **dead-letter/quarantine** while retaining protected payloads/evidence for inspection.
- Support authorized redrive checking prior completion.
- When redriving, preserve event identity/business keys; **never trigger new side effects merely because redrive assigned a new job ID**.

Dead-letter is a **state needing attention**, not proof the event is void or business effects failed.

## 15. Authenticating Webhooks Before Trusting Data

Webhook endpoints accept internet traffic. Attackers may send provider-looking JSON or replay captured payloads if they know the URL.

A common defense has providers sign webhooks with **HMAC** over the raw request byte stream using a shared secret. Receivers must:

1. Read **raw body bytes** within size limits before parsing/re-serializing.
2. Identify the provider/account from the endpoint or trusted metadata.
3. Reconstruct signing input per the **provider's exact algorithm and format** (often including timestamp).
4. Compute HMAC using a securely managed secret and compare signatures using timing-safe functions.
5. Check protocol timestamp/freshness windows and anti-replay policy.
6. Only after verification passes, trust event fields and admit into the inbox.
7. Enforce rate limits, size limits, TLS, and secret rotation procedures.

Example signature headers:

```http
POST /v1/webhooks/payment-provider HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Webhook-Timestamp: 1795770000
X-Webhook-Signature: sha256=<example-hmac>

{"eventId":"evt_102","eventType":"payment.captured"}
```

Headers and algorithms here **are illustrative only**. Real providers use varying signature headers, signing strings, and canonicalization rules. Never blindly apply `HMAC(timestamp + rawBody)` if the provider specifies another structure.

### 15.1. Why Verify Raw Body Bytes?

If a receiver parses JSON and re-serializes it to compute signatures, key order, whitespace, or number formatting can alter bytes, causing valid payloads to fail verification. Providers sign a specific byte sequence; receivers must verify **those exact signed bytes**.

Even after verification, still:

- Validate schemas, required fields, and bounds.
- Verify provider account/merchant and resource mappings belong to authorized tenants.
- Cross-check amount/currency/references against business records where needed.
- Never trust a self-declared `payment.captured` webhook if signature or ownership checks fail.

**IP allowlists** add defense-in-depth if the provider publishes stable ranges, yet never replace strong authentication/signatures for sensitive data. Never log raw signatures, webhook secrets, or sensitive financial data.

## 16. Blocking Stale Replays Without Dropping Legitimate Retries

A timestamp/signature window blocks copied HTTP requests replayed too long afterward. However, legitimate providers can also resend an **older logical event** hours later with a **new delivery** and fresh signature/timestamp.

Separate:

| Concept | Mechanism |
|---|---|
| HTTP replay reusing old signature/timestamp | Verify signature, timestamp window, and provider nonce/delivery rules |
| Provider retry of old logical event via new valid delivery | Authenticate, deduplicate by `eventId`, and protect business side effects |
| Old yet never-processed event | Handle via state machine/version/reconciliation; never discard solely due to old `occurredAt` |
| Duplicate past inbox TTL | Rely on durable business references/unique constraints and sufficient retention |

A dangerous bug is **dropping every event whose `occurredAt` is over 10 minutes old** as "anti-replay." That drops valid provider redeliveries after outages. Freshness policies apply to **request signing timestamps**, while business staleness is handled separately.

### 16.1. Dedup Data Lifecycle

If the inbox retains event IDs for 7 days while the provider can retry over 30 days, a late redelivery may look brand new. You need to:

- Match retention to the provider's real delivery/replay guarantees.
- Keep business uniqueness longer for sensitive effects like ledgers, credits, and fulfillment.
- Differentiate cleanup policies for completed records vs. unresolved error records.
- Never purge evidence of ambiguous operations merely because TTL elapsed.
- Factor in privacy, encryption, and minimum necessary retention.

## 17. Late Events May Arrive After Terminal States: Keep History, Never Regress

Suppose a payment is currently `REFUNDED` when a late `CAPTURED` webhook arrives. Ask three independent questions:

1. **Is the event genuine?** Verify signature and references.
2. **Was the fact recorded?** If missing, add capture history or a ledger record by business key.
3. **Should the current projection revert to `CAPTURED`?** Usually **no**, if the provider confirmed the refund completed and captured is older.

In complex workflows, one state machine may fail to represent full history:

```text
payment.captureStatus = CAPTURED
payment.refundStatus = REFUNDED
payment.currentBalanceMinor = 0
payment.history = [authorized, captured, refunded]
```

Separating facts from projections prevents seemingly contradictory updates that actually describe **different dimensions of a transaction**. Never collapse partial refunds, chargebacks, voids, and settlements into one boolean flag.

### 17.1. Late Events From Cancelled Workflows

For instance, a user cancelled a report job, yet an old worker later emits `report.completed`. The consumer must consider:

- Was cancel "stop if unstarted" or a strict guarantee "never publish results"?
- Was the worker still authorized to write results past cancellation?
- Should results remain internal without notifying users?
- Are compensating/cleanup steps needed for generated files?

There is no universal rule that "completed beats cancelled" or vice versa. Define a **state transition contract** specifying valid transitions and cancel/complete races, using versions or fencing where needed.

## 18. End-to-End Example: Refund Webhook Arrives Before Capture

Consider payment `pay_810`; the provider emits:

```json
[
  {
    "eventId": "evt_102",
    "resourceId": "pay_810",
    "eventType": "payment.captured",
    "eventVersion": 2,
    "data": {"amountMinor": 450000, "currency": "VND"}
  },
  {
    "eventId": "evt_103",
    "resourceId": "pay_810",
    "eventType": "payment.refunded",
    "eventVersion": 3,
    "data": {"amountMinor": 450000, "currency": "VND"}
  }
]
```

In practice the receiver observes:

```text
T0: E103 version 3 arrives first
T1: E103 is verified and written to inbox
T2: Worker notices missing capture context required for refund
T3: Reconciliation queries provider by payment reference
T4: Provider returns current=refunded plus capture/refund transaction IDs
T5: Consumer records capture/refund facts by unique business IDs
T6: Consumer sets projection REFUNDED, sourceVersion=3
T7: E102 version 2 arrives late and is written to inbox
T8: Worker verifies E102 belongs to already-recorded fact, does not downgrade REFUNDED to CAPTURED
T9: E102 is redelivered; inbox detects duplicate and ACKs with no new side effects
```

This is **one strategy** when the provider exposes reliable status lookup APIs and transaction IDs. Without lookup APIs, the receiver can park E103 in `PENDING_DEPENDENCY` until E102 arrives, or escalate to manual reconciliation after a deadline. Never fabricate synthetic capture records merely upon seeing refunded without source confirmation.

### 18.1. Invariants to Verify

| Invariant | Expectation |
|---|---|
| Payment final status | `REFUNDED` |
| Capture fact | Recorded exactly once by capture reference |
| Refund fact | Recorded exactly once by refund reference |
| Events E102/E103 | Each event ID has one dedup record per scope |
| Emails/notifications | No duplicate sends or contradictory user messages outside policy |
| Outbox | Each outbound business event has an idempotency identity |
| Webhook retry | Redelivery leaves final state intact |
| Audit | Can explain why E102 arrived after E103 |

**Important:** If the consumer merely compared versions and discarded all of E102 because `2 < 3`, the payment projection might look right while the **capture fact would be missing**. That is why projections must be separated from ledgers/facts.

## 19. Webhooks and Polling/Status Endpoints Complement Each Other

Webhooks cut notification latency, yet systems still need **query-based reconciliation** when required.

Example export job:

```http
POST /v1/exports HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: "export-request-810"
Content-Type: application/json

{"reportType":"sales","month":"2026-11"}
```

Server returns:

```http
HTTP/1.1 202 Accepted
Location: /v1/exports/jobs/job_810
Content-Type: application/json

{
  "jobId": "job_810",
  "status": "queued"
}
```

When finished, the service can emit `export.completed` to the subscriber's webhook endpoint. If the webhook lags, the client still calls `GET /v1/exports/jobs/job_810` for status. If `export.completed` arrives twice, the client does not add two download entries or send two emails for the same event ID.

A solid design typically combines:

- **Status endpoint** for authoritative current state.
- **Webhooks** for fast updates without continuous polling.
- **Inbox/dedup** to tolerate redeliveries.
- **Reconciliation jobs** to catch missed events or stale states.
- **Lifecycle/retention contracts** for jobs, events, and download links.

Never treat "webhook already reported completed" as an excuse to skip authorization when users download reports. Protect download URLs and permissions independently.

## 20. Webhook Security and Privacy

Webhooks can carry order IDs, payment IDs, emails, customer names, or sensitive business details. Depending on integration goals:

- Send only the **minimum data subset** needed to signal a change; let authorized API GETs fetch details where appropriate.
- Encrypt in transit via verified HTTPS/TLS; never downgrade protocols on retries or redirects.
- Verify signatures before trusting payloads; store webhook secrets in secret managers with rotation.
- Map webhooks to trusted accounts/tenants rather than relying solely on `tenantId` in JSON.
- Never use event IDs as bearer tokens for accessing resources.
- Bound payload sizes, request rates, queue depths, memory, and storage to prevent abuse.
- Log `eventId`/resource ID/correlation ID subject to privacy policies; omit unnecessary raw bodies, signatures, and tokens.
- Block forged callbacks from triggering payouts, privilege grants, or resource cancellations.
- With multi-account receivers, take special care **selecting the right secret before trusting data**: never use an unverified tenant ID in the body to choose authorization routing. Map via verified endpoints/credentials, check signatures against configured secrets, and then verify inner fields match the authenticated account.

## 21. Compatibility of Event Contracts

Webhook events are an **API contract**. When providers add fields or new event types, consumers must not blindly execute them as privileged actions.

Good rules:

| Change | What to Verify |
|---|---|
| Add optional field | Does the consumer ignore unknown fields while still validating required ones? |
| Change field type or semantics | Does it break parsers, fingerprints, or business logic? |
| Add event type | Is there a safe ignore/quarantine policy? |
| Change version semantics | Does ordering logic still hold? |
| Support multiple refunds per payment | Do business unique keys accidentally merge distinct refunds? |
| Change signature header/algorithm | Do receivers support rotation and compatibility testing? |
| Change retry window | Do inbox retention and reconciliation still align? |
| Change callback timeout | Can handlers still commit durable inboxes and ACK in time? |
| Change `occurredAt` semantics | Do lag calculations and late-event handling still work? |

Use `eventType`, `schemaVersion`, or equivalent version disclosures where integrations need them; **schema version** differs from **resource state version**. Never read `schemaVersion=2` as meaning the payment is at event sequence 2.

### 21.1. How Should Unknown Event Types Be Handled?

Depending on provider contract:

- If outside needed scope, optionally **log metadata and ACK** without running business logic.
- If financially relevant yet unrecognized, route to **quarantine/dead-letter**, alert, and reconcile.
- If violating schema or signature, reject per policy without mutating business state.

Never infinitely retry a valid event that **the consumer has no handler for**, as it only creates load without producing correctness. Nor silently drop events that can impact ledgers.

## 22. Observability and Incident Handling

A webhook flow can "look healthy" because most HTTP handlers return `204`, while hundreds of events pile up in queues. Measure **both intake and business completion**.

| Metric | Purpose |
|---|---|
| Webhook requests received by provider/event type | Understand inbound volume |
| Signature verification failure rate | Spot misconfigurations or attacks |
| Duplicate event rate by `eventId` | Measure delivery retries and idempotency |
| Inbox counts in `RECEIVED`/`PROCESSING`/`PENDING_DEPENDENCY` | Spot backlogs |
| Age of oldest unprocessed event | Measure business delay risk |
| Delivery lag and processing lag | Separate send delays from processing delays |
| Out-of-order and gap event rates | Detect missing or reordered events |
| Updates rejected due to stale version | Confirm anti-regression guards |
| Events routed to dead-letter/quarantine | Spot schema or logic failures |
| Reconciliation runs and resolution times | Assess recovery capability |
| Duplicate side effects in DB/downstream | Catch real business failures |
| Event signature/schema version mismatches | Warn on contract drift |

**Never treat high duplicate counts alone as proving your system is broken**: provider retries are normal. What matters is that consumers **create zero duplicate effects** and handle redelivered, out-of-order, and late events cleanly.

### 22.1. Procedure for Handling an Unusual Late Event

When a payment is already refunded yet a captured callback arrives hours later:

1. Verify authenticity, scope, and references.
2. Check if the event was seen before; reconcile facts against ledgers.
3. Read current status from the authoritative source if needed.
4. Determine whether the event is stale notification, a genuinely new event, or a contradiction.
5. Never downgrade the projection to captured solely because of the late callback.
6. If contradictory evidence exists, route to audited manual review.
7. Check retention/retry windows and event gaps before blaming the provider.

## 23. Minimum Test Suite for Duplicates, Out-of-Order, and Lateness

Test suites should use fixtures with **event IDs**, **business IDs**, **versions**, and observable DB state; assert real side effects, not merely HTTP codes.

| Test Case | Setup | Expectation |
|---|---|---|
| Sequential duplicate delivery | Send E102 twice with same event ID | Single effect; second ACKed safely |
| Concurrent duplicate delivery | Two E102 requests hit two instances | Unique inbox/claim stops duplicate execution |
| Lost HTTP ACK | Commit inbox then drop response | Retry E102 creates no new record/side effect |
| Crash before inbox commit | Stop handler right before commit | Provider retries, event accepted next time |
| Crash after inbox commit | Stop before `204` | Event persists durably and still processes |
| Worker crash before business commit | Roll back transaction | Retrying same inbox row avoids partial state |
| Worker crash after business commit | Skip queue ACK | Sees `PROCESSED`, never applies effects twice |
| Two workers claim one row | Read same pending event concurrently | Single owner or CAS guards business update |
| Captured before authorized | Deliver version 2 then 1 | Status never drops from captured to authorized |
| Refunded before captured | Deliver version 3 then 2 | Projection accurate, facts/ledgers complete |
| Redelivered captured after refunded | E102 arrives again | Does not flip refunded back to captured |
| Sequence gap | Receive version 8 while at 5 | Gap detected if contracted; reconciles/buffers |
| Late snapshot | Older version arrives after newer version | Projection does not regress |
| Late delta | Inventory decrement arrives late | Mandatory delta is not dropped |
| Versionless events | Provider sends only `payment.updated` | Queries authoritative state or follows policy |
| Forged webhook | Invalid signature | Rejected, excluded from business inbox |
| Valid signature, wrong account | Reference/merchant mismatch | Never mutates another tenant |
| Stale HTTP replay timestamp | Replay expired signature/timestamp | Rejected per signing protocol |
| Legitimate redelivery of old logical event | Fresh validly signed delivery, old `occurredAt` | Deduplicated and handled by state, not dropped just for age |
| Duplicate event ID, conflicting payload | Same key with differing core data | Quarantined/alerted, never silently overwritten |
| Unsupported event type | Sender adds new event type | Ignored/quarantined per policy, no arbitrary execution |
| Webhook arrives before local DB resource exists | Reference not yet found locally | Pending/reconcile; never fabricates bad business record |
| Reordering across partitions | Two queues/workers have different lag | Version/CAS policy remains correct |
| Outbox resend after lost ACK | Subscriber committed, sender retries | No duplicate emails/ledgers |
| External side effects | Worker sends email then crashes | Downstream message ID/idempotency protects |
| Expired inbox retention | Retry very old event | Business references/ledgers still guard when needed |
| Late event after job cancel | Worker completes after user cancels | Follows state transition contract without breaking policy |
| Poll and webhook race | Poll sees pending, webhook marks completed | Poll does not overwrite completed backward |
| Provider `429`/`503` during reconciliation | Lookup overloaded | Bounded backoff/jitter and retry budget |
| Batch redrive | Admin redrives 100 DLQ events | No duplicate side effects; actor audited |
| Privacy | Different tenant probes event status | No resource or sensitive data leaked |

### 23.1. Never Assert Only a 2xx Response

After tests, verify invariants:

- Actual captured/refunded counts at the source and internal ledger.
- Zero duplicate records sharing a unique business reference.
- Final state projection matches the source of truth.
- Inbox holds accurate evidence of duplicates, stale events, and pending items.
- Failed events have retry/reconcile/manual review paths.
- Outbox/notifications emit no illegal duplicate effects.
- Metrics and audits explain why events were skipped or routed to review.

A consumer can return `204` every time and **still corrupt data**. Always verify terminal state and downstream systems rather than stopping at HTTP responses.

## 24. Common Anti-Patterns

**"The webhook arrived once, so it won't come again."** Timeouts and lost ACKs routinely cause provider redeliveries.

**"Update status to whatever event just arrived."** Late events can regress projections.

**"Just track seen event IDs in an in-memory `Set`."** Multiple instances and restarts lose in-memory state; persist durably.

**"Saving the event ID means all side effects succeeded."** Inbox acceptance and business completion are separate states.

**"Just order by `receivedAt`."** Arrival time reflects networks and workers, not business order.

**"Highest version always wins."** Works only for guaranteed full snapshots; deltas and facts may all need applying.

**"Discard all late events."** Stale-arriving events may hold unrecorded ledger facts or trigger needed reconciliation.

**"Trusting webhooks from provider IPs is enough."** Enforce signatures, account mappings, and validation per contract.

**"Return 2xx as early as possible even before saving."** Crashes permanently drop events.

**"Return 500 on duplicates to tell the sender to stop."** Usually makes senders retry even more.

**"Send emails inside DB transactions for exactly-once."** External HTTP calls do not roll back with DBs; use outboxes and business IDs.

**"Keeping inbox records for 1 day works for every provider."** Align with retry windows, late arrivals, and business retention.

**"Ignore unknown event types without tracking."** Can silently miss critical financial events as contracts evolve.

**"We have webhooks, so we don't need status GET."** Reconciliation remains vital when callbacks go missing, lag, or conflict.

## 25. Practice Exercise

A service receives report-export webhooks. The provider emits:

```json
[
  {
    "eventId": "evt_201",
    "resourceId": "job_81",
    "eventType": "export.started",
    "eventVersion": 1
  },
  {
    "eventId": "evt_202",
    "resourceId": "job_81",
    "eventType": "export.completed",
    "eventVersion": 2
  }
]
```

Arrival order:

```text
T0: Receives evt_202 (completed), commits and ACKs
T1: Receives delayed evt_201 (started)
T2: Provider redelivers evt_202 due to lost HTTP ACK
T3: Client GETs status of job_81
```

**Questions:**

1. At T0, must the consumer wait for `started` before handling `completed`?
2. At T1, should the job revert to `running`?
3. At T2, how should the webhook respond?
4. At T3, what status should the client receive?
5. If the completed event contains an expired download URL, should the API keep returning that stale link just because it was the newest event?

**Guided Answers:**

1. Depends on contract. For snapshot events carrying completed state and reliable version 2, it can mark completed; for sequential deltas, handle missing version 1 or reconcile.
2. No, since version 1 is older and the state machine forbids `completed → running`.
3. After verifying the signature and seeing the same durable event identity, return `2xx` ACK without repeating side effects.
4. GET returns the authoritative current state—`completed`, not `started` from the stale callback.
5. Never blindly return expired URLs; issue a fresh authorized download link per contract or direct clients to the secure status/download endpoint.

This exercise illustrates how **emission order, arrival order, and final state** do not always align.

## 26. Webhook Consumer Design Checklist

- [ ] Understood the provider's delivery guarantees, timeouts, retry policy, and event retention.
- [ ] Separated event ID, delivery ID, resource ID, business reference, and request ID.
- [ ] Dedup key is scoped by trusted provider/account/tenant with durable unique constraints.
- [ ] Intake verifies signatures, raw bodies, TLS, size limits, and schemas before trusting payloads.
- [ ] Returns `2xx` ACK only after processing or durable inbox persistence per contract.
- [ ] Duplicates create no duplicate business records or side effects, and ACKs avoid endless retries.
- [ ] Workers use claims/CAS/transactions; crashes before or after commit recover cleanly.
- [ ] Business unique keys block duplicate effects even when two distinct event IDs arrive.
- [ ] Distinguished snapshot events, delta events, and fact events before discarding older versions.
- [ ] Ordering is scoped by aggregate/partition matching provider guarantees.
- [ ] Never relies solely on `receivedAt`/`occurredAt` for total causal ordering.
- [ ] Supports gap detection, buffering, replay, or reconciliation when contracted or required.
- [ ] State machine blocks backward transitions and handles late events per domain rules.
- [ ] Fact ledgers and current projections are guarded separately; never drop needed facts just for lateness.
- [ ] Outboxes protect event emission alongside business transactions; downstream idempotency guards external effects.
- [ ] Handles unknown event types, conflicting payloads, and new schema versions cleanly.
- [ ] Internal retries use backoff/jitter/attempt budgets, DLQs, and safe redrives.
- [ ] Dedup retention matches retry windows; unresolved records and business ledgers are never prematurely purged.
- [ ] Status GET / reconciliation recovers from missed or conflicting webhooks.
- [ ] Caches, logs, metrics, audits, webhook payloads, and download links respect privacy.
- [ ] Tests cover concurrent duplicates, reordering, late callbacks, crashes, spoofed webhooks, and polling races.
- [ ] API docs explain event contracts, ordering, idempotency, acknowledgments, and completion criteria.

**Conclusion:** Webhooks and asynchronous events are **change-notification mechanisms**, not inherently exactly-once or ordered message streams. Reliable consumers require **event identity, durable persistence, atomic deduplication, business effect guards, semantically accurate version comparisons, state-transition controls, and source-of-truth reconciliation**. When these layers work together, redelivered, reordered, or late callbacks will neither duplicate business effects nor regress data.

### References

- **RFC 9110 — HTTP Semantics**: response semantics, `2xx`, `4xx`, `5xx`, and HTTP method safety. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs**: structured error responses when webhooks or status APIs use Problem Details. https://www.rfc-editor.org/rfc/rfc9457
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication**: foundation of HMAC message authentication. https://www.rfc-editor.org/rfc/rfc2104
- **OWASP REST Security Cheat Sheet**: REST API security controls applied alongside provider-specific webhook verification policies. https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html
- **OWASP API Security Top 10 (2023)**: resource limits, authorization, and integration risks. https://owasp.org/API-Security/editions/2023/en/0x00-header/
- **PostgreSQL — INSERT / ON CONFLICT**: uniqueness and conflict handling when persisting inboxes/outboxes. https://www.postgresql.org/docs/current/sql-insert.html
- **CloudEvents Specification**: structured event metadata separating ID/type/source/time from data. https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md
