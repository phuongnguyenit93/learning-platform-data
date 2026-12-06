# Replay Mechanisms, Reconciliation Queries, and Recovering Missed Notifications

Webhooks notify systems when orders are paid, tasks finish, or partner data changes. Yet HTTP does not guarantee callbacks arrive **exactly once, in order, or on time**. Destinations undergo maintenance, DNS breaks, gateways return `503`, connections drop after the receiver commits, or event emitters crash right after a transaction succeeds.

If a receiving system relies solely on webhooks, **one missed notification can leave persistent data drift**: an ERP still shows an order unpaid, a UI never learns a report finished, or a stale event rolls an order back to an earlier state. Simply increasing retry counts cannot recover events that were dropped, expired from retention, or partially applied.

The lesson **"Replay Mechanisms, Reconciliation Queries, and Recovering Missed Notifications"** belongs to the chapter **Long-Running Tasks, Asynchronous Processing, and Webhooks** of module `INTEGRATION_API_FUNDAMENTALS`. It embeds recovery into the **communication contract between systems**: API resources, HTTP request–response and error codes, data versioning, security, compatibility, reliability, and performance must be designed cohesively.

Core principle:

> **Webhooks signal changes. Replay resends stored signals. Reconciliation queries the authoritative data source to detect and repair actual drift.** These three capabilities complement rather than replace one another.

Running example: `Orders Service` emits `order.paid` and `order.cancelled` to `Partner ERP`. Each partner uses its own subscription and tenant scope. URIs, expirations, and statuses below are **design examples**, not mandatory standards for every system.

After this lesson, you will be able to:

1. Distinguish business events, notifications, delivery attempts, replays, and reconciliation queries.
2. Design webhooks with at-least-once delivery and duplicate-processing protection.
3. Specify event IDs, subscriptions, resource versions, sequences, cursors, and checkpoints.
4. Recover via event replay, change feeds, snapshots, and source-status APIs.
5. Design retries, dead letters, signature safety, and event retention periods.
6. Detect out-of-order events, data gaps, or late updates during resyncs.
7. Test notification loss before emission, after sending, and after successful receipt.

## 1. What Problems Do Webhooks Solve and Not Solve?

A webhook is an HTTP request sent by a **provider** to a **consumer's** callback when an event occurs. Example:

~~~http
POST /integrations/orders/webhook HTTP/1.1
Host: partner.example
Content-Type: application/json
X-Webhook-Timestamp: 2026-11-27T09:00:00Z
X-Webhook-Signature: <signature>

{
  "eventId": "evt_00121",
  "eventType": "order.paid",
  "tenantId": "org_a",
  "resource": {"type": "order", "id": "ord_517"},
  "resourceVersion": 12,
  "occurredAt": "2026-11-27T08:59:58Z"
}
~~~

Webhooks reduce continuous polling, yet sending HTTP requests does not automatically provide:

- End-to-end exactly-once delivery.
- Strict total ordering across events and network regions.
- Proof that the receiver committed business state upon returning `2xx`.
- Infinite retention of all events.
- Automatic detection of state drift when a notification goes missing.
- Permission to read another tenant's historical events.
- Universal replay/reconciliation APIs across all providers.

**Guarantees must be defined in the contract**, with measurable scopes and limits.

## 2. Distinguishing Event, Notification, Delivery Attempt, and Outcome

| Component | Meaning | Typically Needed Identifier |
| --- | --- | --- |
| **Domain event** | Business fact that actually occurred | `eventId` |
| **Notification envelope** | Outbound representation | Schema version, subject, resource |
| **Delivery attempt** | One HTTP POST to an endpoint | `deliveryId` / attempt number |
| **Redelivery / replay** | Resending an already-existing event | Original event ID, new attempt |
| **Reconciliation** | Comparing local data with authoritative source | Resource ID, version, checkpoint |
| **Business effect** | Final change applied at receiver | Dedicated transaction/resource ID |

Example:

~~~text
eventId = evt_00121
  attempt #1: deliveryId=del_071 → network timeout
  attempt #2: deliveryId=del_072 → HTTP 503
  attempt #3: deliveryId=del_073 → HTTP 204
~~~

**All three HTTP requests above may represent a single business event.** Consumers must not use `deliveryId` as a dedup key because it can change per attempt. Original event identity or a stable business key must be specified in the contract.

If a provider replays notifications under a new ID, supply correlation to the original event or transaction version so repeated handling stays safe.

## 3. Recovery Architecture Has Three Paths

~~~mermaid
flowchart LR
    O["Orders DB"] --> X["Outbox"]
    X --> E["Durable Event Store"]
    E --> W["Webhook Dispatcher"]
    W --> I["Partner Inbox"]
    I --> P["Partner ERP"]
    E --> R["Replay API"]
    R --> W
    O --> Q["Authoritative State API"]
    Q --> C["Reconciliation Worker"]
    C --> P
~~~

The paths:

1. **Normal delivery:** event durably persisted and sent initially.
2. **Redelivery / replay:** resends stored events when receivers fail or request recovery.
3. **State reconciliation:** queries authoritative state/change feeds to detect and repair divergence.

Replay works only for events **actually recorded and still inside the retention window**. Reconciliation queries must recover even when events expired or state drifted across multiple steps.

### Never Confuse Three Kinds of Success

- **Event emitted:** provider persisted an event ready for delivery.
- **Notification ACKed:** receiver returned HTTP confirmation per published semantics.
- **Business converged:** receiver's data/side effects truly match the source.

These three states can diverge and need independent observability.

## 4. HTTP Acknowledgment Is Not Necessarily Business Commit

Receiver gets:

~~~http
POST /webhooks/orders HTTP/1.1
Content-Type: application/json

{"eventId":"evt_00121","eventType":"order.paid"}
~~~

Returns:

~~~http
HTTP/1.1 204 No Content
~~~

`204` does not prove the ERP updated the order status. An effective model:

~~~text
Verify signature + scope
→ Validate envelope
→ INSERT into durable inbox by event identity
→ COMMIT
→ Return 2xx
→ Background worker applies business logic idempotently
~~~

In this model, **`2xx` confirms durable acceptance**, not completion of all business side effects. Sender and receiver must agree on that definition.

### Why Commit the Inbox Before ACKing?

If the receiver returns `204` and then writes to a queue/inbox, the process can crash in between. The provider sees `2xx` and stops retrying while the event remains unstored: **genuine event loss**.

If the inbox commits yet `204` drops on the network, the provider resends. Deduplication sees the existing `eventId` and returns success without double-processing.

## 5. Map of Failure Windows

~~~mermaid
sequenceDiagram
    participant B as Orders Backend
    participant D as Orders DB
    participant E as Event Publisher
    participant S as Webhook Sender
    participant R as Receiver
    B->>D: COMMIT order paid
    Note over B,E: May crash before publish
    B->>E: Publish event
    E->>S: Schedule delivery
    S->>R: HTTP POST
    R->>R: Commit inbox
    Note over S,R: 2xx response may drop
    R-->>S: HTTP 204
~~~

| Failure Window | Possible Consequence | Mitigation |
| --- | --- | --- |
| After DB commit, before publish | Business state changed, no event emitted | Transactional outbox / CDC |
| After publish, before HTTP POST | No delivery sent yet | Durable queue and retries |
| During HTTP send | Unsure if receiver got it | Retry with stable event ID |
| Receiver committed, response lost | Provider sends duplicate | Inbox idempotency |
| Receiver ACKed, worker failed | Sender thinks delivered, ERP unchanged | Local retries / DLQ / reconciliation |
| Event purged past retention | Cannot replay old event | Snapshot / change-feed reconciliation |

Never inspect only webhook response codes. Inspect **the paths before and after HTTP**.

## 6. Transactional Outbox Prevents Post-Commit Event Loss

Fragile pattern:

~~~python
# Pseudocode: lacks atomicity between DB and publish.
update_order_status(order_id, "paid")
message_broker.publish("order.paid", order_id)
~~~

Crashing after the first line leaves the order paid with no notification. An outbox pattern:

~~~sql
BEGIN;

UPDATE orders
SET status = 'paid',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status = 'pending';

-- Record event only if UPDATE actually performed the transition.
INSERT INTO outbox_events (
    event_id, tenant_id, aggregate_id,
    aggregate_version, event_type, payload, created_at
)
VALUES (
    :event_id, :tenant_id, :order_id,
    :new_version, 'order.paid', :payload, :now
);

COMMIT;
~~~

**Production code must check affected rows** from `UPDATE` and insert the event only when the transition genuinely applied. The outbox commits in the same transaction; publishers read it asynchronously.

If a publisher sends successfully and crashes before marking the outbox emitted, it republishes. Thus outboxes prevent lost events while still requiring **idempotent consumers**.

## 7. Durable Inbox and Duplicate-Processing Prevention

Receivers persist verified events:

~~~sql
CREATE TABLE inbox_events (
    tenant_id VARCHAR(80) NOT NULL,
    provider_id VARCHAR(80) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    payload_json TEXT NOT NULL,
    received_at TIMESTAMP NOT NULL,
    processing_state VARCHAR(32) NOT NULL,
    PRIMARY KEY (tenant_id, provider_id, event_id)
);
~~~

An idempotent insert:

~~~sql
INSERT INTO inbox_events (
    tenant_id, provider_id, event_id, payload_json,
    received_at, processing_state
)
VALUES (
    :tenant_id, :provider_id, :event_id, :payload_json,
    :now, 'pending'
)
ON CONFLICT (tenant_id, provider_id, event_id)
DO NOTHING;
~~~

`ON CONFLICT` is illustrative syntax for supporting DBs. Unique constraints/transactions are the essence; unlocked `SELECT` then `INSERT` races.

Inbox-processing workers also need idempotency. Moving from `pending` to `processing` to `applied` needs claim/lease rules so two workers never apply the same side effect.

### Dedup Records Also Have Retention

Deleting dedup records too early while providers can still replay old events causes receivers to reprocess. Align **inbox/dedup retention** with replay horizons and side-effect histories, or keep more durable unique business references.

## 8. At-Least-Once Within a Published Window

Many webhook providers offer **at-least-once within a retry window**:

- Events can arrive multiple times.
- Events can arrive out of order.
- Once attempts/window expire, deliveries may become failed/dead-lettered.
- `2xx` follows the acknowledgment contract without guaranteeing business effects.
- An event lost **before durable persistence** cannot be recovered via HTTP retries.

### Understanding "Exactly Once" Accurately

Across HTTP, queues, two databases, and external services, **single delivery across the entire chain** cannot be inferred from one flag. Instead combine:

1. Stable event identities.
2. Durable outboxes and inboxes.
3. Tolerance for repeated deliveries.
4. Idempotent consumer processing.
5. Unique business keys on side effects.
6. Periodic state reconciliation.

You achieve **one valid business effect** within defined policy bounds despite receiving multiple notifications.

## 9. Webhook Retries: A Complete Policy

| Factor | Must Specify |
| --- | --- |
| Connect/response timeout | Cap per attempt |
| Retryable errors | Which statuses / network errors trigger retries |
| Max attempts | Total tries before stopping |
| Retry deadline | Overall elapsed time cap |
| Backoff | Exponential/capped, with jitter |
| `Retry-After` | Whether honored and how calculated |
| Subscription isolation | Whether one broken endpoint stalls other partners |
| Dead-letter | Stores failure context and intervention path |
| Payload/identity | Does `eventId` stay constant across attempts? |
| Rate/concurrency | Prevents retry storms when endpoints recover |

An **illustrative** schedule:

~~~text
Attempt 1: immediate
Attempt 2: after 10 s + jitter
Attempt 3: after 30 s + jitter
Attempt 4: after 2 min + jitter
After max attempts/deadline: failed_delivery, DLQ/replay handling
~~~

Never treat these numbers as universal defaults. Errors like `400`, `401`, `403`, or callback `404` may need config fixes before retrying. `429` and `503` may be transient yet still require retry caps. Network timeouts **never tell** whether the receiver committed.

## 10. Webhook Idempotency Differs From Order-Creation `Idempotency-Key`

Two layers exist:

- Client `POST /orders` uses `Idempotency-Key` to prevent creating duplicate intents.
- Webhook consumers use durable `eventId` or `paymentId` to prevent reapplying the same notification.

Wrong example:

~~~text
Whenever receiving order.paid:
    received_total += paid_amount
~~~

If the webhook replays, the total is credited multiple times.

Better: record a transaction receipt keyed by **unique business reference**:

~~~sql
INSERT INTO payment_receipts (
    tenant_id, provider, source_payment_id,
    amount_minor, currency
)
VALUES (
    :tenant_id, :provider, :source_payment_id,
    :amount_minor, :currency
)
ON CONFLICT (tenant_id, provider, source_payment_id)
DO NOTHING;
~~~

If updating balances and writing receipts form one atomic business action, place them in a shared transaction or reliable workflow. A single unique insert **does not protect** external non-DB steps automatically.

## 11. Out-of-Order Events: Prefer Versions Over Receipt Time

At the source, an order transitions:

~~~text
v11: order.created
v12: order.paid
v13: order.cancelled
~~~

Yet networks/queues may deliver:

~~~text
1. order.cancelled (v13)
2. order.created (v11)
3. order.paid (v12)
~~~

If consumers set state from the **most recently received notification**, the final order can falsely revert from `cancelled` to `paid`.

A suitable guard:

~~~sql
UPDATE partner_orders
SET status = :status,
    source_version = :incoming_version
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND source_version < :incoming_version;
~~~

This SQL is illustrative: handle missing initial rows, business invariants, and transactions rather than a bare UPDATE. When receiving a version older than applied, record it skipped and return a success acknowledgment.

### Ordering Is Scoped

Providers may guarantee ordering **per aggregate**, **partition**, or **subscription**, not system-wide. Define:

- Are versions contiguous or merely increasing?
- Can two events share a version?
- Per which tenant/partition are sequences assigned?
- Does relative order across distinct resources matter?
- Are there correction or retraction events?

`occurredAt` is not a global order: clock skew, concurrent writes, and coarse precision make timestamps unsafe alone.

## 12. Gap Detection When Sources Guarantee Contiguous Sequences

Suppose a provider publishes contiguous sequences **within subscription `sub_17`**. The receiver processed up to 412 and receives 415 next:

~~~text
lastApplied = 412
incomingSequence = 415
expectedNext = 413
gap suspected: 413, 414
~~~

Options:

1. Hold 415 in a bounded pending queue.
2. Call change feed/replay starting at checkpoint 412.
3. Wait briefly for missing events per policy.
4. Query resource state directly if fast convergence is needed.
5. If outside the replay window, run a snapshot/full resync.
6. After resolving, advance the checkpoint with proof.

**Never detect gaps by naively subtracting arbitrary IDs.** ULIDs, UUIDs, Snowflakes, filtered global sequences, and opaque cursors naturally have gaps that do not mean lost events.

### Sequences Do Not Reveal Missing Payloads

Seeing 413/414 missing **does not tell** what happened. Only an authoritative event/snapshot source restores accurate content. If payments carry financial effects, also cross-check payment IDs and ledgers—never synthesize fake events to plug gaps.

## 13. Checkpoint, Cursor, and Watermark Mean Different Things

| Concept | Purpose | Typically Managed By? |
| --- | --- | --- |
| **Cursor** | Page/feed continuation token | Issued by provider, held by client |
| **Checkpoint** | Local position durably applied | Persisted by consumer |
| **Watermark** | Position source declares complete per semantics | Published by provider |
| **Resource version** | Update order on a single resource | Resource owner |
| **Delivery attempt offset** | Position/attempt in outbound queue | Delivery subsystem |

Example feed page:

~~~json
{
  "scope": "subscription:sub_17",
  "events": [
    {"eventId":"evt_00121","sequence":1201},
    {"eventId":"evt_00122","sequence":1202}
  ],
  "nextCursor": "opaque_cur_1202",
  "watermark": {
    "sequence": 1202,
    "scope": "subscription:sub_17"
  }
}
~~~

Fields are **illustrative** conventions. A watermark detects gaps only when the provider gives **corresponding completeness/contiguity guarantees**. On filtered feeds, never assume every sequence number appears.

### Never Advance Checkpoints Before Business Commit

A consumer reading a page of 100 events, saving the new checkpoint first, and crashing at event 90 **drops 11 events** upon resuming. Rule:

- Process and commit effects/inboxes durably.
- Only then advance the checkpoint for the completed range.
- If checkpoints and effects live in separate stores, support redelivery/dedup to avoid gaps.
- Never jump checkpoints past unprocessed events merely because they were read off the network.

## 14. Reconciliation Queries Against Current Resource State

When a webhook signals "order status changed," receivers can read the **source of truth**:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <partner-access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord_517-v13"

{
  "id": "ord_517",
  "status": "cancelled",
  "version": 13,
  "updatedAt": "2026-11-27T09:02:00Z"
}
~~~

If the ERP holds `paid v12`, it has grounds to update to `cancelled v13` per business rules. Because responses need not replay all history, this suits **current-state synchronization**.

Yet state snapshots cannot replace events in every use case:

- Financial charges/refunds need transaction IDs and exactly-once effect rules.
- Historical transitions may matter for audits even when ending state matches.
- Deleted resources require tombstones or deletion-detection rules.
- An aggregate might still exclude data owned by other services.

Distinguish **state convergence** from **replaying every business action**.

## 15. Change Feeds: Fetching All Changes Since a Processed Position

Illustrative endpoint:

~~~http
GET /v1/order-changes?cursor=opaque_cur_1202&limit=100 HTTP/1.1
Authorization: Bearer <partner-access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "scope": "subscription:sub_17",
  "events": [
    {
      "eventId": "evt_00123",
      "eventType": "order.cancelled",
      "resourceId": "ord_517",
      "resourceVersion": 13
    }
  ],
  "nextCursor": "opaque_cur_1203",
  "hasMore": false
}
~~~

Contracts must state:

1. Which tenant, subscription, filter, and schema version the cursor binds to.
2. Whether order across pages and within pages is stable.
3. Whether events can repeat during pagination/catch-up.
4. Retention and how expired cursors are reported.
5. Whether the feed includes deletions/tombstones and data corrections.
6. How authn/authz apply on every GET.
7. Whether `hasMore=false` means caught up for now or closed permanently.
8. Whether servers return watermarks confirming caught-up status.
9. If an event is huge, whether reference-only mode is available.

### Offset Pagination Is Poorly Suited for Change Streams

`?offset=100` over a mutating list causes skipped or duplicated items. Opaque cursors tied to change order are usually better, while still needing **consistent semantics and expiration bounds**.

## 16. Full Snapshot Reconciliation After a Prolonged Outage

If disconnected longer than event-feed retention, resync from current state:

~~~mermaid
flowchart TD
    A["Start resync"] --> B["Obtain snapshot marker S + delta cursor C"]
    B --> D["Fetch snapshot at S"]
    D --> E["Diff against local state in staging"]
    E --> F["Apply change feed after C"]
    F --> G["Catch up to watermark"]
    G --> H["Verify consistency"]
    H --> I["Switch to live updates"]
~~~

Steps:

1. Verify scope/tenant permissions.
2. Obtain a provider-supported consistent **snapshot marker/cursor**.
3. Paginate resources under that marker; avoid unstable offsets without guarantees.
4. Stage locally, diffing additions, updates, and deletions.
5. Resume the change feed from the cursor aligned with the snapshot marker.
6. Upon reaching the target watermark, verify consistency.
7. Commit durable checkpoint and enable live processing.
8. Capture new events arriving mid-resync without creating gaps.

**Never fetch a cursor arbitrarily after finishing a snapshot scan**, as mutations occurring between the two steps fall into neither. If the source API lacks consistent snapshots, use overlap windows/double-scans with deduplication and disclose remaining caveats.

## 17. Replay Is Entirely Different From Re-Creating Business Transactions

Three commonly confused operations:

| Operation | What Does It Do? | Risk |
|---|---|---|
| **Redelivery** | Resends an old event to the webhook receiver | Duplicate notifications |
| **Reprocessing** | Re-runs handler over an old inbox record | Duplicate business side effects |
| **Reconciliation** | Reads source state and aligns local state | Overwriting newer state if snapshot is stale |

An original event:

~~~json
{
  "eventId": "evt_00121",
  "eventType": "order.paid",
  "resourceId": "ord_517",
  "resourceVersion": 12,
  "occurredAt": "2026-11-27T08:59:58Z"
}
~~~

During replay, the provider **does not charge the payment again** or "create another `order.paid`." It creates only a new delivery attempt for the old event. Original event ID/version remain intact per provider contract; delivery ID, sent-at, and signatures may refresh.

Receivers must avoid re-crediting payment amounts just because the callback appeared again. Never name an endpoint `/retry-payment` when it actually performs `redeliver-event`.

## 18. API for Requesting Replay by Subscription and Range

A partner-admin replay API:

~~~http
POST /v1/webhook-subscriptions/sub_17/replay-requests HTTP/1.1
Authorization: Bearer <partner-admin-token>
Content-Type: application/json
Idempotency-Key: replay-20261127-1

{
  "fromCursor": "opaque_cur_1202",
  "toCursor": "opaque_cur_1300",
  "reasonCode": "RECEIVER_OUTAGE_RECOVERY"
}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/webhook-subscriptions/sub_17/replay-requests/rpl_201
Content-Type: application/json

{
  "id": "rpl_201",
  "status": "queued",
  "acceptedAt": "2026-11-27T10:00:00Z"
}
~~~

`202` only confirms **the replay job was accepted**, not that all events finished delivering.

Polling replay progress:

~~~http
GET /v1/webhook-subscriptions/sub_17/replay-requests/rpl_201 HTTP/1.1
Authorization: Bearer <partner-admin-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "rpl_201",
  "status": "completed",
  "eventsSelected": 99,
  "deliveriesAcknowledged": 97,
  "deliveriesFailed": 2
}
~~~

In **this example**, `completed` means *the replay workflow ended*, not that every delivery succeeded. Publish counters; another API might define `completed` only when all 99 ACK. **Never hide two failures under an ambiguous label.**

Replay requires permission checks, range limits, event counts, concurrency caps, auditing, idempotency, and retry limits. If the receiver hasn't recovered yet, blasting replays worsens the outage.

## 19. Retention: Expired Events Cannot Be Recovered by Replay Alone

Suppose the provider retains events **7 days** for replay. A consumer goes offline 10 days; the first three days already expired. The replay API can:

- Return a clear error that the range/cursor expired.
- Provide guidance for snapshot + incremental change feed if supported.
- Provide per-resource or per-period reconciliation endpoints.
- State historical recovery limits rather than claiming full replay with missing events.

### Choosing Semantically Accurate HTTP Statuses

- `410 Gone` fits an expired cursor/resource that existed earlier, **if the server wishes to disclose that to authorized callers**.
- `400` or `422` fits invalid/unsupported ranges per validation contract.
- `403` or masking `404` if the caller lacks subscription permissions.
- `429` if requesting replays too often.
- `503` if the replay service is temporarily unavailable.

No single status code is mandated for all replay windows. What matters is a **stable, documented error type/code and recovery instructions**.

## 20. Tombstones: Knowing When a Resource Was Deleted

Listing currently active items does not always detect deletions.

~~~text
ERP holds ord_100
Source deletes ord_100
GET /orders returns remaining active orders
ERP cannot tell whether ord_100 was deleted or fell outside page/filter
~~~

You need one of these mechanisms:

- Change feeds emitting `order.deleted` or tombstones.
- Scoped full snapshots with consistent markers.
- Individual resource lookup APIs with documented `404`/`410` semantics and permissions.
- Minimal tombstone retention policies supporting reconciliation.

Example:

~~~json
{
  "eventId": "evt_00130",
  "eventType": "order.deleted",
  "resource": {"type": "order", "id": "ord_100"},
  "resourceVersion": 17,
  "deletedAt": "2026-11-27T09:10:00Z"
}
~~~

Tombstones can still constitute personal-related data because they retain identifiers, so enforce **retention/privacy policies** rather than keeping them forever.

## 21. Reconciling While Data Continues Mutating

Suppose a consumer begins resyncing at 09:00 while Orders keeps accepting new orders. A race:

~~~text
09:00:00  Snapshot page 1 read
09:00:02  ord_517 changes from paid to cancelled
09:00:04  Snapshot page 2 read
09:00:06  Client fetches current delta cursor
~~~

Without a consistent snapshot viewpoint, the 09:00:02 update might **appear in neither the snapshot nor the delta after the newly fetched cursor**.

A reliable design requires:

1. Obtaining a **provider-defined linked snapshot marker and continuation cursor**.
2. Reading snapshot pages at that marker.
3. Writing idempotently into staging/local stores.
4. Reading deltas from the cursor matching the snapshot marker, not grabbed arbitrarily afterward.
5. Applying resource versions so stale copies never overwrite newer states.
6. Catching up to the provider's published watermark.
7. Running consistency checks before letting local state serve traffic.

If the source API lacks consistent snapshots, use overlap windows, multi-pass reads, and dedup while **disclosing residual risks**. Never promise "zero missed updates" without source guarantees.

### When the Source Has Lagging Read Replicas

Webhook v13 might arrive before `GET /orders/ord_517` via a replica returns v13. The consumer reads snapshot v12 despite already receiving event v13. Compare versions, perform bounded GET retries, or use stronger read consistency if supported—never overwrite v13 with v12 just because GET returned `200`.

## 22. Legitimate Signatures and Replays Differ From Replay Attacks

An attacker can record a valid HTTP webhook and replay it repeatedly. Receivers need **sender authentication** and **business idempotency**.

Recommended controls:

- HTTPS, bounded bodies, headers, and timeouts.
- HMAC/asymmetric signatures or credentials per provider contract.
- Key ID validation, secret rotation, and subscription binding.
- Signature verification over **raw request bytes** when required by algorithm.
- Delivery-attempt timestamp validation within configured tolerances.
- Rejecting events outside tenant/subscription or granted schemas.
- `eventId` dedup and unique business references.
- Never logging raw signatures, secrets, tokens, or full personal payloads.

### Old Events Replayed With Fresh Attempts

A provider may keep:

~~~text
eventId: evt_00121
originalOccurredAt: 2026-11-20T08:00:00Z
~~~

while each redelivery generates:

~~~text
deliveryId: del_07003
sentAt: 2026-11-27T10:00:00Z
signature: newly-generated-for-delivery
~~~

If a receiver rejects any event whose `occurredAt` is over 5 minutes old, it blocks all legitimate multi-day replays. Contracts should separate **when the business event occurred** from **when the current HTTP request was signed/sent**.

At the same time, never widen signature freshness infinitely. Historical replays must still arrive inside a **validly authenticated new HTTP attempt**; signature timestamp and event business time have distinct semantics.

## 23. Subscription Permissions and Historical Data

`Replay` or `GET /order-changes` can expose historical events holding personal data; access must never be inferred from knowing a subscription ID.

Strict checks:

1. Valid credentials for the right issuer/audience.
2. Caller holds `webhook:replay` or `events:read` permissions.
3. Subscription belongs to the granted tenant.
4. Cursors/ranges are bound to approved scopes and filters.
5. Event payloads are restricted to permitted fields/data categories.
6. Counts, pagination, and errors never leak another tenant's data.
7. Quotas and retention apply before running large replays.
8. Audit who requested, why, event counts, and outcomes.
9. If permissions are revoked, never replay historical data exceeding current permissions.

### Never Use Unguessable IDs Instead of Object Authorization

~~~http
POST /v1/webhook-subscriptions/sub_secret/replay-requests HTTP/1.1
Authorization: Bearer <token-of-org_a>
~~~

Even if `sub_secret` is random, verify it belongs to `org_a`. Errors can mask subscription existence with `404` per policy without disclosing other partners' names or tenants.

### Sensitive Data in DLQs and Replay Logs

Dead-letter payloads may hold orders, addresses, or phone numbers. Enforce dedicated access controls, masking, and retention. Support dashboards should not expose raw payloads across all tenants by default.

## 24. Dead-Letter Queues Are Not Forgettable Trash Bins

When retries exhaust or payloads fail processing, providers/receivers move events to a **dead-letter queue (DLQ)**.

Minimal DLQ record:

~~~json
{
  "eventId": "evt_00121",
  "subscriptionId": "sub_17",
  "failureStage": "webhook-delivery",
  "lastAttemptAt": "2026-11-27T10:00:00Z",
  "attemptCount": 8,
  "reasonCode": "ENDPOINT_UNAVAILABLE",
  "nextAction": "INVESTIGATE_AND_REDRIVE"
}
~~~

Do not store raw payloads in public records; link to a protected event store.

### Redrive Requires a Procedure

1. Diagnose root cause: wrong URL, missing permissions, schema mismatch, outage, poison message.
2. Fix the issue and verify endpoint health.
3. Scope eligible events for redrive.
4. Canary a small subset rather than dumping the entire DLQ at once.
5. Keep original event identities; mint new delivery attempts.
6. Inspect counters and acknowledgments post-redrive.
7. Reconcile business state after redrive—do not just count HTTP `2xx`.
8. Log audits and close the incident only with convergence evidence.

If payloads are permanently invalid, endless retries only waste capacity. Apply mapping/schema migrations or repair jobs with explicit approvals.

## 25. Recovery Runbook When a Webhook Receiver Experiences an Outage

Suppose partner `org_a` goes offline for six hours. Upon recovery, never simply turn the endpoint back on and hope everything catches up.

A runbook:

~~~mermaid
flowchart TD
    A["Detect outage"] --> B["Stop retry storms, verify receiver"]
    B --> C["Restore ingress, secrets, and inbox"]
    C --> D["Read delivery failures and checkpoint"]
    D --> E{"Events still within replay window?"}
    E -->|"Yes"| F["Replay/backfill from checkpoint"]
    E -->|"No"| G["Full snapshot + delta resync"]
    F --> H["Check gaps/versions/tombstones"]
    G --> H
    H --> I["Reconcile state and business effects"]
    I --> J["Catch up to watermark"]
    J --> K["Resume live delivery + monitor"]
~~~

### Step 1 — Restore Receiving Readiness

- TLS, DNS, and webhook URLs work.
- Signing secrets and rotation state are intact.
- Inbox commits durably.
- Consumer workers drain inbox safely with concurrency caps.
- Downstream systems have sufficient capacity.

Opening the endpoint while workers/downstreams are still choked lets massive replays prolong the outage.

### Step 2 — Identify the Range to Reconcile

Never trust "last hour the dashboard looked green" as a reliable checkpoint. Use the **committed checkpoint** and provider delivery/retention records. Accept overlap backed by dedup so boundary events are not missed.

### Step 3 — Handle Backfill Alongside Live Traffic

Define how old and new events interact simultaneously. Either buffer live events while backfilling and release afterward, or process concurrently with version guards. Never let redelivered old events regress state.

### Step 4 — Verify Convergence

Compare resource versions, scoped counts, payment references, and tombstones. Close the incident only with evidence, never just because the queue hit zero.

## 26. Races Between Backfill and Live Delivery

While replaying from an old checkpoint, live webhooks still arrive:

~~~text
Backfill: order.paid v12
Live:     order.cancelled v13
Backfill completes late: order.paid v12 arrives after v13
~~~

If the consumer writes state by HTTP arrival order, the order wrongly reverts to `paid`.

Mitigation patterns:

- **Version-aware apply:** only advance source versions, never downgrade.
- **Per-aggregate queues:** serialize processing per order ID where needed.
- **Staging:** backfill into staging and merge by version.
- **Snapshot + catch-up markers:** prevent gaps at the switch to live traffic.
- **Inbox dedup:** overlapping backfill and live events produce one business effect.
- **Atomic checkpoints:** advance watermarks only after prior work is durably applied.

### Watch Out for Global Ordering Assumptions

Applying per-order versions does not imply a valid global order across all orders. Multi-aggregate workflows (such as payments plus orders) need explicit transaction/causality contracts or workflow-level reconciliation.

## 27. HTTP Errors Must Accurately Express Failure Source

| Scenario | Status / Outcome to Consider | Appropriate Action |
| --- | --- | --- |
| Valid webhook written to inbox | `200` or `204` | Sender stops retrying event per contract |
| Bad webhook signature | `401`/`403` per scheme | Do not process body; check config/attack |
| Unparseable / invalid contract body | `400` or `422` | Fix payload/schema, do not retry forever |
| Rate limited | `429 Too Many Requests` | Wait `Retry-After` if present, throttle |
| Receiver overloaded | `503 Service Unavailable` | Bounded retries |
| Gateway timed out waiting on receiver | `504 Gateway Timeout` | Unsure whether receiver persisted inbox |
| Replay job created | `202 Accepted` | Track job status |
| Read replay job succeeded yet job failed | `200 OK` + body `status=failed` | Handle workflow outcome |
| Subscription missing / hidden | `404 Not Found` | Stop or check permissions |
| Cursor expired | `410` or matching contract error | Switch to snapshot / full resync |
| Replay range conflict | `409 Conflict` / `422` per contract | Fix range |
| Provider temporarily unavailable for query | `503` | Backoff, preserve deadline |
| Client received no HTTP response | **No HTTP status** | Classify transport timeout separately |

### Problem Details

~~~http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/replay-cursor-expired",
  "title": "Replay position is no longer available",
  "status": 410,
  "code": "REPLAY_CURSOR_EXPIRED",
  "recovery": "FULL_RESYNC_REQUIRED"
}
~~~

`code` and `recovery` are **application extensions** in Problem Details; HTTP specs do not automatically interpret them. Never return `410` to unauthorized callers if that leaks cross-tenant information.

### Clients Must Enforce Retry Budgets

Never retry `503` or `429` infinitely. Set total deadlines, per-attempt timeouts, backoff+jitter, and max retries; upon exhausting the budget, persist pending status and escalate to operations/reconciliation per design.

## 28. Delivery Status and Replay Status Are Two Different Levels

A provider may track:

~~~text
Event evt_00121: business event created
Subscription sub_17:
  Delivery del_07001: timed_out
  Delivery del_07002: acknowledged
Replay job rpl_201:
  selectedEvents: 99
  deliveriesSucceeded: 97
  deliveriesFailed: 2
~~~

Never collapse all of these into one `delivered` boolean. One event can succeed for one subscription while failing for another.

An internal status API might return:

~~~json
{
  "eventId": "evt_00121",
  "subscriptionId": "sub_17",
  "delivery": {
    "status": "acknowledged",
    "attempts": 2,
    "lastAcknowledgedAt": "2026-11-27T10:05:00Z"
  },
  "processing": {
    "status": "not-observed-by-provider"
  }
}
~~~

Providers **cannot usually know** whether consumers completed side effects unless an explicit status/callback protocol exists. The `processing` field highlights this distinction: never say "processed" merely because HTTP ACKed.

## 29. Recovering When Receiver ACKed Yet Internal Workflow Failed

A receiver writes its inbox and returns `204`, and then its processing worker hits a schema error or DB lock. The provider **will not auto-retry** because it already got an ACK.

The consumer must:

1. Track inbox states `pending`, `retrying`, `applied`, `dead_letter`.
2. Retry internal processing with backoff, transactions, and idempotency.
3. Bound attempts/job deadlines rather than leaving items pending forever unnoticed.
4. Isolate poison messages so they do not block entire partitions.
5. Maintain runbooks to fix data/schemas and reprocess the inbox.
6. Verify source state after reprocessing.
7. Report unapplicable events to ops/partners.

This shows why **at-least-once HTTP delivery does not guarantee at-least-once business processing**.

### Crash Between Business Effect and Marking Applied

~~~text
Worker updates ERP successfully
→ crashes before marking inbox applied
→ worker retries same event
~~~

If side effects are non-idempotent, data duplicates. Put effect and inbox status in one DB transaction where possible, or use unique business idempotency keys/receipts and reconciliation across systems.

## 30. Preserving Auditability Without Storing Payloads Forever

A recoverable system needs evidence:

| Event | Useful Minimum Data |
| --- | --- |
| Event persisted | Event ID, scope, `schemaVersion`, timestamp |
| Delivery attempted | Event ID, subscription, attempt ID, outcome code |
| Delivery acknowledged | HTTP status, request correlation, timestamp |
| Replay requested | Actor, range, reason, job ID |
| Checkpoint advanced | Consumer, old/new cursor, transaction ref |
| Gap detected | Scope, expected/observed versions |
| Reconciliation applied | Resource ref, old/new versions, result |
| DLQ redriven | Actor, event count, failures |
| Incident closed | Watermark and comparison outcome |

Avoid storing raw tokens, signatures, secret-bearing URLs, or unneeded personal info. Audits and DLQs need dedicated retention and access policies. Even tombstones or hashes can correlate to individuals; **never assume metadata is automatically non-personal**.

### Audits Are Not Proof of "Zero Drift"

100 ACKed events do not prove 100 accurate business effects. Proving convergence requires **reconciliation/consistency checks** across the published scope and bounds.

## 31. Receiver Pseudocode: Verification, Inbox, and Version Guards

A receiver model separating **HTTP acceptance** from **business processing**:

~~~python
def webhook_handler(request, verifier, inbox):
    """Educational pseudocode; do not use directly in production."""
    raw_body = request.raw_body
    identity = verifier.verify(
        raw_body=raw_body,
        signature=request.headers.get("X-Webhook-Signature"),
        timestamp=request.headers.get("X-Webhook-Timestamp"),
    )
    if identity is None:
        return http_response(401, {"code": "INVALID_SIGNATURE"})

    event = parse_and_validate_envelope(raw_body)
    if event is None:
        return http_response(400, {"code": "INVALID_EVENT"})
    if event["tenantId"] != identity.allowed_tenant:
        return http_response(403, {"code": "TENANT_NOT_ALLOWED"})

    # Idempotent insert and COMMIT before returning HTTP 2xx.
    inbox.insert_if_absent(
        tenant_id=event["tenantId"],
        provider_id=identity.provider_id,
        event_id=event["eventId"],
        payload=event,
    )
    return http_response(204, None)


def apply_order_event(event, repository):
    """Effects and inbox state need real transaction/concurrency control."""
    with repository.transaction() as tx:
        order = tx.load_order(event["tenantId"], event["resourceId"])
        incoming = event["resourceVersion"]
        if order is None:
            tx.schedule_authoritative_fetch(event)
        elif order.source_version >= incoming:
            tx.record_duplicate_or_stale(event)
        else:
            tx.apply_business_transition(order, event)
        tx.mark_inbox_applied(event["eventId"])
~~~

This is **pseudocode**: `http_response`, `parse_and_validate_envelope`, repositories, and verifiers are omitted; production needs key rotation, raw-body signing, parser limits, leases, error handling, DLQs, and concurrency tests.

### Crash After Effect Yet Before Inbox Ack

If a worker updates the ERP and crashes before marking the inbox `applied`, re-running can duplicate effects. When effects and inbox share a DB, use an atomic transaction. Across separate systems, use unique business references, downstream idempotency, and reconciliation—never just a boolean.

## 32. Sender Pseudocode: Bounded Retries Without Re-Running Source Business Logic

~~~text
for delivery in durable_pending_deliveries:
    if delivery.deadline_expired:
        dead_letter(delivery)
        continue

    if subscription.disabled_or_unauthorized:
        stop_and_alert(delivery)
        continue

    attempt = sign_new_http_attempt(
        original_event_id=delivery.event_id,
        payload=delivery.payload,
        sent_at=now
    )

    response = post_with_timeout(
        subscription.url,
        attempt,
        min(per_attempt_cap, delivery.remaining_budget)
    )

    if response.acknowledged_by_contract:
        mark_delivery_acknowledged(delivery)
    elif response.retryable and delivery.has_attempt_budget:
        schedule_backoff_jitter(delivery, response.retry_after)
    else:
        dead_letter_and_alert(delivery)
~~~

This is **pseudocode**, not a runnable program. Notice replay only sends **old events** under new HTTP delivery attempts; it never re-invokes payment or order-cancellation APIs at the source.

### Live Delivery and Replay Should Have Separate Budgets

Manual backfills of tens of thousands of events can overwhelm receivers. Cap replay concurrency/rates, isolate fairness across tenants, and prevent backfills from starving real-time notification queues.

## 33. Case Study: Partner ERP Misses Webhooks for Six Hours

**Context:** Subscription `sub_17` belongs to tenant `org_a`. From 09:00 to 15:00, the endpoint returns `503`; `order.created`, `order.paid`, and `order.cancelled` events continue occurring.

### Wrong Recovery Approach

~~~text
15:00 Re-open endpoint
15:01 Provider auto-retries a subset of events
15:05 Dashboard shows rising HTTP 2xx rate
15:10 Ops concludes all orders are synced
15:30 ERP still shows paid on an order that was cancelled
~~~

`2xx` rates prove **deliveries were ACKed**, not that business state converged.

### Right Recovery Approach

1. Verify TLS/DNS, webhook signatures, durable inbox, and worker/downstream health.
2. Fetch the last **committed checkpoint**; do not rely on dashboard timestamps as proof of completeness.
3. Inspect delivery failures/DLQ and check replay windows.
4. If the cursor is still valid, replay or read the change feed from checkpoint with overlap/dedup.
5. If the cursor expired, run snapshot + delta catch-up using provider-supported consistent markers.
6. During backfill, protect live traffic with version guards so stale events never overwrite newer ones.
7. Reconcile order states and payment transactions against authoritative APIs.
8. Verify gaps, tombstones, and watermarks, then commit the new checkpoint durably.
9. Verify DLQ items are handled/documented and monitor retry storms.
10. Close the incident only with **evidence of convergence across the published scope**.

~~~mermaid
sequenceDiagram
    participant E as Partner ERP
    participant P as Provider API
    participant W as Webhook Sender
    participant D as Source of Truth
    E->>P: GET delivery state + checkpoint
    P-->>E: Replay window / failed deliveries
    E->>P: POST replay request
    P-->>E: 202 Accepted + replay job ID
    W->>E: Redeliver original events
    E->>E: Verify + dedup + version guard
    E->>P: GET change feed from cursor
    P-->>E: Changes + nextCursor
    E->>D: GET order state if gap/mismatch
    D-->>E: Authoritative resource version
    E->>E: Reconcile effects + commit checkpoint
~~~

### A Concrete Failure Ordering

~~~text
Before outage: ord_517 v11 = created
09:12          order.paid v12
11:05          order.cancelled v13
During backfill: order.cancelled v13 arrives before order.paid v12
~~~

With proper version guards, final state stays `cancelled v13`. For payment receipts, ensure each `paymentId` posts once even if `order.paid` delivers multiple times.

**Incident closure criteria:** zero unresolved gaps within guaranteed scope; source/local states match; business effects reconciled; DLQs triaged; watermarks and audits verifiable. Never declare "fully recovered" simply because outbound webhook queues emptied.

## 34. OpenAPI Excerpt for Change Feeds and Replay Requests

OpenAPI can describe change-reading resources and replay requests. OpenAPI 3.0.3 excerpt:

~~~yaml
openapi: 3.0.3
info:
  title: Orders Events Integration API
  version: 1.0.0

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer

  schemas:
    ChangeEvent:
      type: object
      required: [eventId, eventType, resourceId, resourceVersion]
      properties:
        eventId:
          type: string
        eventType:
          type: string
        resourceId:
          type: string
        resourceVersion:
          type: integer
        occurredAt:
          type: string
          format: date-time
    ChangePage:
      type: object
      required: [events, nextCursor]
      properties:
        events:
          type: array
          items:
            $ref: '#/components/schemas/ChangeEvent'
        nextCursor:
          type: string
        hasMore:
          type: boolean

paths:
  /v1/order-changes:
    get:
      summary: Read changes within granted scope
      description: >
        Cursors bind to tenant/scope and have retention limits.
        Checkpoints should advance only after consumers durably
        process the corresponding data.
      security:
        - bearerAuth: []
      parameters:
        - name: cursor
          in: query
          schema:
            type: string
        - name: limit
          in: query
          schema:
            type: integer
            minimum: 1
            maximum: 500
      responses:
        '200':
          description: A page of permission-filtered changes
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ChangePage'
        '401':
          description: Not validly authenticated
        '403':
          description: Not permitted to read stream
        '410':
          description: Cursor expired per contract
        '429':
          description: Rate limit exceeded
        '503':
          description: Temporarily unavailable

  /v1/webhook-subscriptions/{subscriptionId}/replay-requests:
    post:
      summary: Request resending retained events
      security:
        - bearerAuth: []
      parameters:
        - name: subscriptionId
          in: path
          required: true
          schema:
            type: string
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [fromCursor]
              properties:
                fromCursor:
                  type: string
                toCursor:
                  type: string
                reasonCode:
                  type: string
      responses:
        '202':
          description: Replay job accepted
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
        '401':
          description: Not validly authenticated
        '403':
          description: Lacks permission on subscription
        '409':
          description: Range or replay job conflict
        '410':
          description: Replay position no longer available
        '429':
          description: Replay quota exceeded
        '503':
          description: Replay service temporarily unavailable
~~~

This is an **educational excerpt**, omitting full replay job/status schemas, Problem Details, webhook signatures, snapshot markers, watermarks, quotas, cancellations, and detailed security scopes. Real APIs must also specify behaviors beyond schema:

- Is `eventId` immutable across redeliveries?
- Within what scope is `sequence` contiguous; can events arrive out of order?
- What do retries and acknowledgments mean?
- How long is retention; how do clients resync when cursors expire?
- How are new event schemas and unknown event types handled?
- Do snapshots + deltas guarantee zero missed updates?
- Does replay `completed` mean **sent**, **ACKed**, or **reconciled**?
- After mid-flow disconnects, from which checkpoint can clients resume?

**OpenAPI describes interfaces; it does not automatically prove business correctness or recovery from missed events.**

## 35. Metrics for Delivery, Replay, and Reconciliation

Monitor both notification transport and data convergence:

| Metric | Question Answered |
| --- | --- |
| `outbox_unpublished_age` | Are source events stuck before publishing? |
| `event_retention_margin` | Is any checkpoint nearing replay expiration? |
| `webhook_delivery_attempts` | How many attempts does an event typically take? |
| `webhook_ack_latency` | Do receivers respond within timeouts? |
| `webhook_delivery_failures` | Which subscriptions fail consistently? |
| `dead_letter_queue_size` | How many events need attention outside auto-retries? |
| `inbox_pending_age` | How long do ACKed events sit unapplied? |
| `inbox_duplicate_detected` | Are replays or network retries causing duplicates? |
| `sequence_gap_detected` | Are gaps appearing inside guaranteed scopes? |
| `change_feed_checkpoint_lag` | How far behind source watermarks is the consumer? |
| `replay_jobs_active/failed` | Are backfills overloading or failing? |
| `reconciliation_mismatches` | How many resources still diverge? |
| `snapshot_resync_duration` | How long do full resyncs take? |
| `side_effect_duplicate_prevented` | How many duplicate effects did unique keys block? |
| `signature_validation_failures` | Credential/secret bugs or active attacks? |

### Alert Before Replay Windows Expire

If event retention is 7 days and a checkpoint lags near 6 days, alert early to run catch-up before the cursor expires. These are **illustrative figures**, not standard policies.

### Never Merge Three States Into One Green Dashboard

- Good delivery ACK rates do not mean inboxes finished processing.
- Inbox applied does not mean state converged if earlier events dropped.
- Reconciliation success rates must rest on **defined scopes, versions, and authoritative sources**.

Logs and metrics must omit bearer tokens, webhook secrets, signed URLs, and unnecessary PII-heavy payloads. Bound label cardinality and enforce proper audit access controls.

## 36. Comprehensive Recovery Test Matrix

| Scenario | Where Fault Is Injected | Assertion |
| --- | --- | --- |
| DB commit before publish | Crash backend | Outbox still retains event emitted later |
| Publisher crash post-publish | Delayed outbox marking | Possible duplicate publish handled safely by consumer |
| Sender crash pre-HTTP | Pending queue remains | Delivered after restart |
| Receiver ACKs before persisting | Crash before inbox commit | Design prohibited |
| Inbox commits yet 2xx drops | Network cuts response | Redelivery creates zero duplicate effects |
| Worker crashes post-effect | Before marking inbox applied | Transaction/idempotency avoids double application |
| HTTP 429 | Receiver rate limits | Sender slows down and checks `Retry-After` |
| HTTP 503/504 | Receiver/route unresponsive | Bounded retries; outcome handled as uncertain |
| HTTP 400 bad schema | Poison payload | No infinite retries; routed to DLQ/repair |
| Invalid signature | Spoofed request | Excluded from inbox and never applied |
| Old event timestamp yet freshly signed delivery | Valid redelivery | Attempt authenticates per contract |
| Event delivered twice | Same event ID | Consumer applies business effect once |
| `v13` order event arrives before `v12` | Out-of-order | Never downgrades version from 13 to 12 |
| Gap in contiguous sequence | Receives 415 after 412 | Detected and replayed/caught up |
| Separate sequence scopes | Two tenants/partitions | Never miscomputes cross-scope gaps |
| Change feed pages repeat events | Overlap/pagination | Safely deduplicated, accurate checkpoint |
| Checkpoint saved before effect | Crash post-checkpoint | Test catches lost events; design fixes it |
| Cursor expired | Consumer offline past retention | Contract error triggers full resync |
| Snapshot read during writes | Concurrent updates | Marker + delta misses zero changes |
| Lagging replica | Webhook v13, GET v12 | Never overwrites newer version |
| Deleted resource | Snapshot omits record | Tombstone / authoritative deletion handling |
| Historical event replay | Original event ID retained | Never re-executes source transaction |
| Huge replay | 100,000 events | Rate/quota/fairness and job progress |
| Replay job with partial failures | 2/99 deliveries fail | Counters report reality |
| Two replay requests with same key | Concurrent POSTs | Never spawns duplicate jobs outside contract |
| DLQ poison event | Invalid payload | Does not block whole stream; redrivable |
| Receiver offline 6 hours | All callbacks 503 | Checkpoint + replay + reconciliation |
| Live event during backfill | v13 arrives before v12 | Version guard and convergence |
| Tenant A reads Tenant B | Event feed/subscription | `403`/`404`, no metadata leaked |
| Tenant B cursor passed to A | Swapped continuation token | Rejected by scope binding |
| Token revoked pre-replay | Permissions changed | Stops emitting history past current rights |
| Webhook signature rotation | Old/new secret overlap | Accepted per rollover policy |
| Status/polling quota | Excessive client polling | `429` and backoff |
| Status API returns HTML error | Gateway/WAF error page | Client falls back safely |
| Retention purges tombstones early | Old deleted resource | Gap detection and resync strategy |
| New event schema version | Old consumer | Backward-compatible handling or DLQ |
| Incident closed | Queue drained | Closed only after reconciliation evidence |

### The Deepest Test: "Delivery Succeeded Yet Data Still Wrong"

A test asserting only webhook `204` is not enough. Inject a failure **after ACK** yet **before consumer business application**, then recover the inbox and check resource versions, unique transaction references, and checkpoints. The system must converge even if the sender never resends.

### Replay Tests Must Never Re-Trigger Source Business Logic

Replaying `order.paid` must not create a new payment at the source. If the callback causes an ERP ledger posting, business references must block duplicate postings.

## 37. Common Misconceptions

| Misconception | Why It Fails | Fix |
| --- | --- | --- |
| "Webhooks arrive strictly once" | Networks and timeouts cause duplicates | At-least-once + dedup |
| "HTTP 204 means ERP updated" | May only have committed inbox | Separate acceptance from effect |
| "Retries recover every missed event" | Events might be unpersisted or expired | Outbox + replay + reconciliation |
| "Event ID and delivery ID are identical" | Each attempt can mint a new ID | Keep event identity stable |
| "Store event IDs in memory only" | Restarts lose dedup state | Durable inbox + right TTL |
| "Outbox gives exactly-once" | Publishers can publish duplicates | Consumer idempotency |
| "Just crank up retry counts" | Can overload receivers | Backoff, caps, DLQ |
| "Retry every 4xx" | Some config errors are permanent | Classify errors per contract |
| "Arriving later means newer" | HTTP deliveries can reorder | Version guards |
| "Timestamps are global sequences" | Clock skew and concurrency | Clear sequence/version scopes |
| "Missing sequence number always means lost event" | Streams may be sparse or filtered | Rely on source guarantees |
| "Cursors are numeric offsets" | Mutating datasets shift offsets | Opaque cursors + consistency |
| "Scan snapshot then grab cursor is safe" | Mid-scan updates slip between | Consistent marker + matching delta |
| "Replay means re-charging payments" | Causes duplicate side effects | Redeliver events only |
| "Expired cursors can still replay" | Events already purged | Full resync / other change feeds |
| "Current listing snapshots show deletions" | Deleted records simply vanish | Tombstones or scope-complete snapshots |
| "Old webhook signatures stay valid forever" | Replays need fresh attempts | Re-sign while keeping event identity |
| "Knowing subscription ID suffices to replay" | BOLA and data leaks | Object-level authorization |
| "DLQ means handled" | Events still await remediation | Runbooks and redrive |
| "Replay completed means all receivers processed" | Only delivery ACKs may be known | Outcome counters and reconciliation |
| "Empty queue means data matches" | Historical events may be missing | State reconciliation |
| "Maxing replay speed recovers faster" | Triggers retry storms | Quotas, concurrency caps, fairness |
| "Historical data skips authorization" | Can hold PII or other tenants' data | Retention and field-level authz |

## 38. Checklist for Designing a Recoverable API

- [ ] Source state transitions emit events durably (outbox/CDC or equivalent guarantee).
- [ ] Event IDs are stable; delivery attempt IDs stay separate from event identity.
- [ ] Events include schema versions, resource refs, versions, and scopes.
- [ ] Providers publish delivery semantics, retry windows, statuses, and acknowledgment rules.
- [ ] HTTP callbacks bound timeouts, bodies, retries, backoff, and jitter.
- [ ] Receivers verify signatures over raw bytes using subscription-bound secrets.
- [ ] Replay attempts re-sign with fresh timestamps while preserving original event IDs.
- [ ] Receivers commit durable inboxes before `2xx` when promising durable intake.
- [ ] Unique dedup keys protect against concurrent redeliveries.
- [ ] Business effects enforce idempotency/transactions, surviving post-commit crashes.
- [ ] Consumers maintain internal retries, DLQs, redrives, and error tracking.
- [ ] Checkpoints advance only after corresponding data is durably processed.
- [ ] Sequences, cursors, and watermarks have explicit scopes and guarantees.
- [ ] Consumers tolerate out-of-order events, duplicates, and older versions.
- [ ] Authoritative resource-status lookup APIs exist per resource/tenant.
- [ ] Change feeds/cursors or resync paths exist when webhooks drop.
- [ ] Snapshots and deltas provide consistent markers or disclose residual drift risks.
- [ ] Tombstones or deletion handling covers deleted resources.
- [ ] Replay APIs support ranges, idempotency, job statuses, quotas, and audits.
- [ ] Expired cursors return clear errors guiding full resyncs.
- [ ] Live deliveries and replay/backfills never regress state.
- [ ] Subscriptions, cursors, events, statuses, and results enforce tenant authorization.
- [ ] Logs, DLQs, and replay histories protect personal data and enforce retention.
- [ ] HTTP `2xx` is never equated with business effects if contracted only as acceptance.
- [ ] Observability separates outbox lag, delivery ACKs, inbox lag, and reconciliation mismatches.
- [ ] Alerts fire before checkpoints exceed retention windows.
- [ ] Contract tests cover lost responses, crashes, gaps, out-of-order arrivals, and recovery.
- [ ] Runbooks cover prolonged outages, retry storms, and DLQ poison messages.
- [ ] Completion claims rely on scoped reconciliation evidence, never merely empty queues.

## 39. Scenario Self-Practice

**Scenario A — Post-commit crash.** Orders updated `status=paid` yet the process crashed before sending the webhook. Is enabling HTTP retries sufficient?

**Hint:** No. No delivery existed to retry. You need a transactional outbox, reliable CDC, or state-change discovery.

**Scenario B — Callback returns `204` then dies.** Receiver ACKed success without writing the event to the DB. Provider stopped retrying. Where is the bug?

**Hint:** ACKing before durable inbox persistence. When promising durable intake, inbox commit must precede `2xx`.

**Scenario C — `204` response lost.** Receiver committed inbox; sender timed out and resent the event. How do you avoid double-processing?

**Hint:** Unique event identity in the inbox and idempotent business handlers.

**Scenario D — Delivery ID changes.** The same `evt_00121` arrives under `del_01` and `del_02`. Is deduplicating by delivery ID valid?

**Hint:** No when delivery ID changes per attempt; deduplicate by event identity or original business key.

**Scenario E — Out-of-order.** Receiver gets `order.cancelled v13` before `order.paid v12`. Which final state should apply?

**Hint:** Enforce resource versions and state machines so `v12` never overwrites `v13`.

**Scenario F — Gap from 412 to 415.** Can you assert 413/414 were definitely dropped?

**Hint:** Only if the provider guarantees contiguous sequences within that exact scope; sparse or filtered IDs are inconclusive.

**Scenario G — Early checkpoint.** Consumer saved the next page cursor and crashed at event 90 of 100. Risk?

**Hint:** Drops 11 events. Commit effects/inbox before advancing checkpoints, or allow safe deduplicated replay.

**Scenario H — Expired cursor.** Partner offline 10 days while replay retention is 7 days. Can replay alone fetch everything?

**Hint:** No. Run snapshot/full resync plus delta catch-up within disclosed historical bounds.

**Scenario I — Deleted resource.** Source deleted `ord_100`, so current snapshots omit it. How does the ERP know to remove the record?

**Hint:** Tombstones/change feeds or scope-complete snapshots under trusted markers—never guess from one empty page.

**Scenario J — Snapshot race.** Client paginates a snapshot and grabs the current cursor afterward. Why can updates drop?

**Hint:** Changes occurring between reading snapshot pages and fetching the cursor may fall outside both; use linked markers + deltas.

**Scenario K — Signature of an old event.** Event occurred last week, yet replay re-signed it today. Should the receiver reject because `occurredAt` is old?

**Hint:** No if valid replay per contract; verify delivery signature freshness separately from business event time.

**Scenario L — HTTP `204` yet ERP still wrong.** Sender sees every callback ACKed. Can the incident close?

**Hint:** Not yet. Clear pending/DLQ inbox items and reconcile business state.

**Scenario M — Replaying hundreds of thousands of events.** Enabling unlimited replay causes the sender to overload the receiver again. Fix?

**Hint:** Rate/concurrency caps, backoff, separate live vs. backfill priorities, and monitor lag and retries.

**Scenario N — Two tenants.** Caller `org_a` guesses IDs to request replay for `org_b`'s subscription. What must the endpoint do?

**Hint:** Enforce tenant/subscription object-level authorization; never leak `org_b`'s payloads or metadata.

**Scenario O — Poison message.** One event fails parsing due to a new schema version, retrying forever and blocking subsequent events. Fix?

**Hint:** Error classification, DLQ, schema migration/repair, and audited skip/quarantine with checkpoint policies.

**Scenario P — Replay `completed`.** API reports replay job `completed` while only 97/99 webhooks ACKed. Is that contradictory?

**Hint:** Depends on how `completed` is defined. If it means the send workflow finished, clearly report the 2 failures without implying all 99 succeeded.

**Scenario Q — Lagging snapshot replica.** Webhook announced order v13 while replica GET returns v12. Should ERP write v12?

**Hint:** Never downgrade versions; retry within budget or query a consistent read source if supported.

**Scenario R — Double-booked payment.** `order.paid` webhook retries and consumer adds the amount to the ledger every time. Fix?

**Hint:** Unique payment/source transaction IDs, transactions/idempotency, and reconciliation. HTTP attempt dedup alone fails if side effects can retry post-crash.

## Key Takeaways

**Replay is not duplicating business transactions.** Events have distinct identities from delivery attempts; replay resends stored notifications, while **reconciliation** queries authoritative state and change histories to detect drift.

Recovering from missed webhooks requires coordinating **transactional outboxes, durable inboxes, idempotent business effects, bounded retries/backoff, dead-letter handling, resource versions, and safe checkpoints**. When events arrive out of order or past retention, rely on **change feeds, tombstones, snapshot markers, delta catch-up**, and scoped/tenant-authorized reconciliation instead of guessing missing events.

HTTP `2xx` means contracted acknowledgment; `202` accepts a replay job; `504` or lost responses never prove the receiver failed to commit. Never declare recovery complete just because queues are empty: verify **business state converged**, respect retention boundaries, and maintain authorized operational evidence. A well-designed integration API not only delivers notifications quickly, but gives partners **reliable recovery when notifications go missing**.
