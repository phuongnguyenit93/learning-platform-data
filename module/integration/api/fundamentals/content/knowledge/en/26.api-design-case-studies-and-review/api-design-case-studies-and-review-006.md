# Designing Webhooks with Source Verification and Missed-Notification Recovery

An Orders API provider emits an `order.confirmed` event to a partner's ERP system. During testing, the partner receives the HTTP `POST`, returns `200 OK`, and updates the order successfully. The implementation team assumes the webhook is done. In real operations, however, callbacks can be redelivered, lose connectivity, arrive out of order, stall for hours, or originate from an attacker who discovered the URL. If a receiver alters state merely because "an HTTP request arrived", ERP data can become corrupted, transactions duplicated, or one tenant exposed to another tenant's data.

A reliable webhook solves **two independent yet tightly linked problems**:

1. **Source verification and integrity:** does the receiver have sufficient proof that the request came from the holder of a valid signing key, was not tampered with, and is not an unauthorized replay?
2. **Missed-notification recovery:** if the receiver missed, failed to persist, failed to process, or dropped events, how can it detect the gap and **resynchronize against an authoritative data source**?

The lesson **"Designing Webhooks with Source Verification and Missed-Notification Recovery"** belongs to the **Comprehensive Case Studies and API Contract Review** chapter in the `INTEGRATION_API_FUNDAMENTALS` module. The module establishes API design as a communication contract across systems — spanning HTTP, request–response, data, and errors through versioning, security, reliability, performance, and integration needs. Accordingly, this is a **complete contract design and review case study**, not just a guide to writing a callback handler.

We construct a hypothetical scenario: **Orders Provider** hosts multiple tenants; **Partner ERP** subscribes to webhooks for one tenant, receives `order.created`, `order.confirmed`, and `order.cancelled`, persists them to a durable inbox, and updates ERP state. The provider offers an event log, delivery workers, retry policies, readback APIs, and recovery workflows. URLs, header names, durations, and identifiers are **illustrative design examples**, not mandatory standards or live endpoints.

After this lesson, you can:

- Design an explicit delivery contract distinguishing event, attempt, acknowledgment, and business effect.
- Verify HMAC over **raw request bytes** with timestamps, key IDs, and constant-time comparison; understand signature limits.
- Plan secret scoping, rotation, replay windows, tenant isolation, and safe callback URLs.
- Apply outboxes, bounded retries, durable inboxes, idempotency, version guards, and dead-letter handling.
- Design event history, replay/catch-up, and **snapshot + delta reconciliation** for extended outages.
- Separate HTTP `2xx` from business processing outcomes and verify eventual convergence.
- Review errors, security, compatibility, testing, and operations through one unified checklist.

## 1. Webhooks Are Notifications, Not Cross-System Transactions

A webhook is typically an HTTP request **proactively pushed by the provider** when an event occurs. The receiver supplies a callback URL:

~~~text
Provider event occurs
  → Record event/outbox
  → Delivery worker sends POST to callback
  → Receiver verifies and writes to inbox
  → Receiver returns HTTP acknowledgment
  → Receiver's worker applies business update
~~~

Never assume these steps sit inside one transaction. Orders DB may commit before the callback ever fires. The receiver may commit its inbox yet lose the `204` response. The ERP worker may crash after the provider already logged acknowledgment.

**An HTTP request succeeding does not mean both systems' business states match.** That is the foundation of webhook design.

## 2. Reference Architecture with Explicit Boundaries

~~~mermaid
flowchart LR
    C["Orders Command API"] --> D[("Orders DB")]
    C --> O[("Transactional Outbox")]
    O --> P["Delivery Publisher"]
    P --> L[("Event / Delivery Store")]
    L --> W["Webhook Delivery Worker"]
    W --> R["Partner HTTPS Receiver"]
    R --> V["Signature + Schema Gate"]
    V --> I[("Durable Inbox")]
    I --> B["ERP Worker"]
    B --> E[("ERP State")]
    E --> A["Reconciliation Job"]
    S["Orders State / History API"] --> A
    A --> E
~~~

Three boundaries require independent verification:

| Boundary | Unit of commitment | How to prove |
| --- | --- | --- |
| Orders → outbox | Event tied to source state change | Transaction/invariant tests |
| Delivery → receiver | Delivered and **durably received** | Signed HTTP, inbox commit, attempt logs |
| Receiver inbox → ERP | Event applied to business state | Worker outcome, versions, reconciliation |

If a provider relies solely on webhook retries without a history/state API, a multi-day outage leaves ERP blind to how many events were missed. If a receiver parses bodies without verifying signatures, the callback URL becomes an open spoofing channel.

## 3. Defining Business Goals Before Picking Mechanics

A requirement like "ERP always stays synced with order status" is too vague. Ask:

1. Does ERP need **every state transition** or only the latest current state?
2. Does the partner need an audit trail proving every event?
3. What lag is acceptable between Orders and ERP?
4. Are sensitive actions involved, such as refunds, invoicing, or inventory release?
5. When an event arrives twice, which side effects **must never repeat**?
6. After a 7-day outage, does the source still retain event history?
7. Can ERP read an **authoritative snapshot** instead of replaying every event?
8. Are events ordered per tenant, per order, or only per partition?
9. Can two tenants share one callback host, and how are permissions isolated?
10. When a webhook breaks, who gets alerted and what recovery path exists?

If ERP needs only final `order.status`, an order lookup API plus change feed may matter more than replaying individual notifications. Conversely, if ERP must generate **one accounting document per payment capture**, event identity and idempotency must hold per business event; final snapshots lose intermediate captures.

## 4. Distinguishing Business Event, Delivery Attempt, and Replay Request

One event can be delivered multiple times:

~~~text
Business event:
  eventId = evt_717
  orderId = ord_517
  resourceVersion = 12
  eventType = order.confirmed

Delivery attempt #1:
  deliveryId = dlv_501
  result = network_timeout

Delivery attempt #2:
  deliveryId = dlv_502
  result = 204 No Content

Manual replay attempt:
  deliveryId = dlv_611
  eventId = evt_717
  result = 204 No Content
~~~

| Identifier | Meaning | Changes on retry/replay? |
| --- | --- | --- |
| `eventId` | Identity of one **business event** | Usually **unchanged** |
| `deliveryId` | Identity of one HTTP send attempt | **New** per attempt |
| `subscriptionId` | Partner's receiving channel/config | Fixed per subscription |
| `resourceId` | Referenced resource | Unchanged across redeliveries |
| `resourceVersion` | Source state version referenced by the event | Fixed per event |
| `occurredAt` | When the business event happened | Fixed per event |
| `sentAt` / signature timestamp | When an attempt was dispatched | May change per attempt |

**Deduplicating business effects must rely on the event or operation identity**, never on the delivery attempt ID. Deduplicating by `deliveryId` lets retries generate fresh IDs and execute business logic twice.

## 5. Designing an Event Envelope Rich Enough for Recovery

Payload example:

~~~json
{
  "eventId": "evt_717",
  "eventType": "order.confirmed",
  "eventVersion": "1",
  "subscriptionId": "sub_org_a_orders",
  "tenantId": "org_a",
  "resource": {
    "type": "order",
    "id": "ord_517",
    "version": 12
  },
  "occurredAt": "2026-11-27T09:01:59Z",
  "data": {
    "status": "confirmed"
  }
}
~~~

Key components:

- `eventId` for deduplication, replay, and delivery tracking.
- `eventType` for dispatching and subscription filtering.
- `eventVersion` for decoding payloads across contract evolution.
- `tenantId` / `subscriptionId` for scope binding **after verification**, never self-proving authority.
- `resource.id` and `resource.version` for reconciliation and out-of-order protection.
- `occurredAt` is event time, **not** the HTTP delivery timestamp.
- `data` holds minimal required details: full snapshot, delta, or reference.

No single universal envelope fits every webhook. The contract must explain **which fields are stable**, which are optional, event ID uniqueness scope, and supported versions.

## 6. Choosing Reference, Delta, or Snapshot Events

Three common patterns:

| Style | Example | Strengths | Risks |
| --- | --- | --- | --- |
| **Reference-only** | `{eventId, orderId, version}` | Minimal PII, small payload; receiver GETs source | Needs readback API; source may mutate before GET |
| **Delta** | `{changedFields:{status:"confirmed"}}` | Saves bandwidth; shows transitions | Requires ordering/gap handling; cannot bootstrap without prior state |
| **Snapshot** | `{order:{id,status,...},version}` | Self-contained data at event version | Large payloads, PII exposure, potential staleness |
| **Hybrid** | Reference + a few key fields | Balances speed and reconciliation | Needs version/source binding |

Not every webhook should carry the full object. In payments, stuffing bank accounts, addresses, or tokens into events merely for "receiver convenience" violates data minimization.

### Receivers must not guess from events they cannot interpret

An `order.updated` event stating only "updated" never implies `status=confirmed`. When data is missing, query the authoritative API or hold/reconcile rather than guessing state.

## 7. Threat Model: Spoofed Senders, Tampered Bodies, and Replays

Core threats:

- An attacker who knows the callback URL sends a forged `POST` claiming `order.paid`.
- A genuine request's body is altered in transit or by an untrusted proxy.
- A previously valid payload is replayed to trigger duplicate effects.
- Signing keys leak from logs, source control, or config.
- Partner A uses B's credentials/subscription, exposing cross-tenant events.
- A callback URL points to a private network, causing SSRF from the sender.
- Huge webhook bodies exhaust receiver RAM or CPU.
- Handler returns `2xx` before persisting to inbox, then crashes, losing the event.
- Unknown schema versions get misread as permission to pay or refund.

**TLS secures the transport channel**, yet an HTTPS URL alone never proves a request came from the real provider. Anyone knowing the URL can call HTTPS. Authenticate the message or channel under an explicit contract.

## 8. Signature Verification: Exactly Which Bytes Should Be Signed?

Example HMAC-SHA256 policy:

~~~text
signed_input =
  ASCII(timestamp) + "." +
  ASCII(deliveryId) + "." +
  raw_request_body_bytes

signature = HMAC_SHA256(subscription_secret, signed_input)
header = X-Webhook-Signature: v1=<hex_digest>
~~~

Illustrative request:

~~~http
POST /callbacks/orders HTTP/1.1
Host: partner-test.example.com
Content-Type: application/json
X-Webhook-Key-Id: key_2026_q4
X-Webhook-Timestamp: 1795780000
X-Webhook-Delivery-Id: dlv_501
X-Webhook-Signature: v1=<hex_hmac_sha256>

{"eventId":"evt_717","eventType":"order.confirmed","tenantId":"org_a"}
~~~

**All header names and signing formats here are illustrative contracts**, not a universal webhook standard. Including `deliveryId` in the signed input protects header-borne attempt identity; altering the timestamp invalidates the signature. `X-Webhook-Key-Id` selects a key provisioned for **the known subscription** — never blindly look up arbitrary key IDs system-wide from caller headers.

### Why sign raw bytes instead of parsed-and-reserialized JSON?

Two semantically identical JSON payloads have different bytes:

~~~json
{"a":1,"b":2}
~~~

~~~json
{ "b": 2, "a": 1 }
~~~

Whitespace, key ordering, escaped Unicode, newlines, and numeric formatting like `1` vs. `1.0` can shift. If the provider signs original bytes while the receiver parses and re-serializes before verifying, signatures fail on "identical-looking" data. **Verify before transforming the body**, over the exact raw bytes specified by the contract.

## 9. Receiver Verification Flow Before Business Processing

~~~mermaid
flowchart TD
    A["Receive HTTP POST"] --> B{"HTTPS, path, and size limits valid?"}
    B -->|"No"| X["Reject early"]
    B -->|"Yes"| C["Read raw body + signed headers"]
    C --> D{"Subscription and key ID configured?"}
    D -->|"No"| X
    D -->|"Yes"| E{"Timestamp within replay window?"}
    E -->|"No"| X
    E -->|"Yes"| F["Compute HMAC over raw bytes"]
    F --> G{"Constant-time compare matches?"}
    G -->|"No"| X
    G -->|"Yes"| H["Parse JSON + schema/version"]
    H --> I{"Tenant and event type permitted?"}
    I -->|"No"| X
    I -->|"Yes"| J["Atomic insert into durable inbox"]
    J --> K{"Committed?"}
    K -->|"No"| Y["Return transient error, do not ack"]
    K -->|"Yes"| L["2xx ack + async processing"]
~~~

This order represents **one illustrative safe pattern**. Enforce size/input bounds before costly cryptographic work. Even after cryptographic verification, check **authorization, tenant, and schema**; a valid signature proves key possession, not permission for arbitrary resources.

### Valid signature with invalid business event must still be rejected/quarantined

For example, an authentic sender emits an `eventType` outside the subscription, an unsupported version, or another tenant's resource. Define explicit policies rather than silently applying corrupt updates.

## 10. Replay Windows and Clock Skew Do Not Replace Idempotency

Signed timestamps block attackers from replaying payloads days later. Receivers can apply an illustrative tolerance of **5 minutes**:

~~~text
abs(receiver_now - signed_timestamp) <= allowed_skew
~~~

However, replaying a payload **within 5 minutes** still passes the timestamp check. You also need:

- Replay/attempt ID tracking if blocking repeated HTTP deliveries inside the window.
- **Event-level deduplication** so the same business event never applies twice.
- **Resource version guards** so stale events never roll state backward.
- Unique constraints/transactions so business side effects never duplicate.
- Alerts on abnormal request replays.

### Event time differs from send time

An event with `occurredAt` from last week can still be **validly replayed today**. When the provider generates a **fresh** delivery timestamp and signature per replay attempt, receivers must not reject solely on old `occurredAt`. Validate `X-Webhook-Timestamp` against the replay window and evaluate `occurredAt` per business/retention semantics.

### Never stretch timestamps indefinitely to accommodate replays

The right solution is **re-signing attempts on replay**, not stretching replay windows to 30 days. Long windows widen the window for leaked payloads/credentials to be abused.

## 11. Example HMAC-SHA256 Verification Over Raw Bytes

Python illustrating a **pure** verifier receiving raw bytes, safely framework-normalized headers, and a secret **already scoped to the verified subscription/key ID**:

~~~python
import hashlib
import hmac
import re
from typing import Mapping

def verify_delivery(
    raw_body: bytes,
    headers: Mapping[str, str],
    subscription_secret: bytes,
    now_unix_seconds: int,
    allowed_skew_seconds: int = 300,
) -> bool:
    timestamp = headers.get("X-Webhook-Timestamp", "")
    delivery_id = headers.get("X-Webhook-Delivery-Id", "")
    signature = headers.get("X-Webhook-Signature", "")

    if not re.fullmatch(r"[0-9]{10,12}", timestamp):
        return False
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", delivery_id):
        return False
    if not re.fullmatch(r"v1=[0-9a-f]{64}", signature):
        return False

    sent_at = int(timestamp)
    if abs(now_unix_seconds - sent_at) > allowed_skew_seconds:
        return False

    signed_input = (
        timestamp.encode("ascii")
        + b"."
        + delivery_id.encode("ascii")
        + b"."
        + raw_body
    )
    expected_digest = hmac.new(
        subscription_secret, signed_input, hashlib.sha256
    ).hexdigest()
    supplied_digest = signature.removeprefix("v1=")
    return hmac.compare_digest(expected_digest, supplied_digest)
~~~

This is an **educational skeleton**, not a full production SDK. It intentionally keeps secret lookup outside the function so it cannot blindly accept an arbitrary `keyId` pointing to another partner's key. Production implementations must also add:

- Reading raw bytes **before** JSON parsing, decompression/body transforms, or charset conversions outside the signing contract.
- Handling duplicate headers and proxy/framework canonicalization safely without merging conflicting values.
- Scoping keys by trusted `subscriptionId`/`keyId`, rotation windows, and access controls.
- Capping body size, header counts, callback rate, and error amplification.
- Ensuring `now_unix_seconds` comes from an accurate clock with bounded skew.
- Verifying event schema, tenant, event type, and resource scope **after** signature validation.
- Durable replay/dedup storage beyond timestamp checks.
- Shared test vectors across **both sides** to prevent body/format mismatches.
- On older Python versions lacking `str.removeprefix`, adapt accordingly.

Never compare hash strings with `==` when constant-time comparison is available. HMAC-SHA256 is symmetric authentication; security still depends on **secret entropy, isolation, rotation, and provisioning**.

## 12. HMAC, Asymmetric Signatures, and mTLS: Choosing by Context

| Mechanism | How verification works | Strengths | Things to watch |
| --- | --- | --- | --- |
| HMAC-SHA256 | Receiver and provider share a secret | Easy to implement, low latency | Both sides hold signing secrets; rotation and subscription isolation |
| Ed25519 / RSA-PSS or similar asymmetric scheme | Provider holds private key; receiver holds public key | Receivers hold no forging secret | Public key distribution, key IDs, algorithm agility |
| mTLS | TLS client certificate verified in handshake | Channel-level auth; common in enterprise/partner setups | Proxy/load balancer termination, certificate rotation |
| Private network / VPN + TLS | Shrinks network exposure | Protects transport | Does not replace message-level auth or authorization |
| IP allowlist | Restricts source IP ranges | Defense-in-depth layer | IPs shift or share proxies; insufficient proof alone |

**Do not treat mechanisms as mutually exclusive.** For instance, mTLS authenticates the channel while raw-body HMAC proves application-layer integrity across proxies/queues. Conversely, valid signatures do not encrypt payloads on the wire; HTTPS remains necessary.

### Preventing algorithm confusion

If headers declare `v1=...` or `alg=...`, never let callers downgrade to weaker algorithms or `none`. Maintain an **explicit allowlist of configured scheme versions**; document, test, and deprecate each version clearly.

## 13. Per-Subscription Secrets, Rotation, and Revocation

Multi-partner systems must never share **one HMAC secret across all customers**. If one partner leaks a secret, a shared secret compromises every other partner.

### Lifecycle rules

1. Generate secrets with sufficient entropy from a cryptographically secure RNG.
2. Scope secrets strictly to subscription and environment (sandbox/prod).
3. Reveal secrets through a secure provisioning channel; avoid repeatedly returning plaintext.
4. Store in a secret manager/vault with restricted read access.
5. Never expose keys in logs, crash dumps, analytics, or URLs.
6. Attach `keyId` or version identifiers for clean rollover.
7. During rotation, accept **multiple valid key versions** within a bounded overlap window.
8. After cutoff, revoke old keys and verify receivers reject them.
9. Maintain a compromise playbook: emergency revocation, notification replays if needed, and audits.
10. Keep sandbox test secrets strictly separate from production keys.

### Rotation example

~~~mermaid
sequenceDiagram
    participant P as Provider
    participant R as Partner
    P->>R: Provision v2 key via secure admin channel
    R->>R: Configure v1 + v2 during overlap window
    P->>R: Sign deliveries with v2
    R-->>P: Ack after verifying v2
    Note over P,R: Measure and confirm cutover
    P->>R: Retire v1 after cutoff
    R->>R: Revoke v1
~~~

**Overlap does not mean "accept all keys forever to avoid downtime."** Keep overlap windows finite and measured; support emergency revocation on compromise.

### Replays need fresh signatures

The provider may keep the original event payload while re-signing each delivery attempt with a currently active key. Events created prior to rotation can still be replayed post-rotation if allowed by contract; receivers verify using **the current delivery's key**, not expired historical secrets.

## 14. Protecting the Webhook Receiver Against Untrusted Input

Even a validly signed webhook can carry malformed or oversized data; a leaked secret worsens the blast radius. Receivers need:

- HTTPS with valid TLS; clear redirect and host rules.
- Body and header size limits prior to heavy work.
- Short request timeouts; avoid chaining synchronous downstream API calls inside callbacks.
- JSON validation per event type/version with depth limits.
- Zero unsafe dynamic deserialization or command execution from payloads.
- SSRF defenses if workers fetch URLs found in payloads.
- Bounded logging and audits; never echo PII payloads in error responses.
- Durable deduplication; avoid in-memory sets lost on restart.
- Clear separation between permanent unprocessable errors and transient failures.
- Separation of endpoint authentication from business authorization: always verify tenant/event scope.

### Provider-side callback URLs are also an SSRF surface

Letting partners register `callbackUrl` can be abused to probe private networks or metadata endpoints:

~~~json
{
  "callbackUrl": "https://partner.example.com/hooks/orders"
}
~~~

Validate HTTPS, domain/ownership, DNS/IP ranges, redirects, and egress policies with proper SSRF guards — checking **resolved IP addresses at connection time**. Never rely solely on regex checks for `https` or single-time registration lookups.

### Ownership challenge

Verify partner control over a callback URL via a challenge/verification handshake before activating subscriptions. However, **verifying URL ownership never replaces per-event signatures**.

## 15. HTTP Acknowledgment: When to Return `2xx`?

A safe option for "at-least-once delivery with durable receiver acceptance":

~~~text
POST arrives
  → verify signature + authorization + schema
  → INSERT inbox UNIQUE(subscriptionId, eventId)
  → COMMIT
  → HTTP 204 No Content
  → background worker applies business update
~~~

Under this contract, `204` means **the receiver durably persisted the notification** or confirmed it was already recorded. It **does not mean ERP finished updating**.

### Why never ack before commit?

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    participant D as Inbox DB
    S->>R: POST signed event
    R-->>S: 204 premature ACK
    R->>D: INSERT event
    Note over R,D: Receiver crashes before commit
    Note over S: Sender assumes delivery succeeded
~~~

Because the sender stops retrying after `204`, crashing before commit loses the event silently. Ack only after durable receipt per contract semantics.

### Why not wait for the entire ERP workflow?

Waiting on databases, external ERPs, and emails takes seconds and triggers sender timeouts even after side effects ran — multiplying duplicate deliveries. Durable inbox + async workers establish a clean boundary and low callback latency.

## 16. Designing an Idempotent Inbox with Durable Constraints

Illustrative schema (adapt per database):

~~~sql
CREATE TABLE webhook_inbox (
    subscription_id VARCHAR(128) NOT NULL,
    event_id        VARCHAR(128) NOT NULL,
    tenant_id       VARCHAR(128) NOT NULL,
    event_type      VARCHAR(128) NOT NULL,
    resource_id     VARCHAR(128) NOT NULL,
    resource_version BIGINT,
    received_at     TIMESTAMP NOT NULL,
    status          VARCHAR(32) NOT NULL,
    raw_payload_ref VARCHAR(255),
    PRIMARY KEY (subscription_id, event_id)
);
~~~

`PRIMARY KEY (subscription_id, event_id)` reflects **the provider's published uniqueness scope**. If event IDs are unique only per tenant+provider, adjust the key accordingly. Never force one primary key across all systems blindly.

### Handling duplicate inserts

~~~text
BEGIN
  INSERT inbox event if not present
  Or confirm existing event with matching payload digest
COMMIT
→ 204 if durable and valid
~~~

If an existing `eventId` arrives with a conflicting payload, never silently overwrite it. Raise a security/contract alert and apply error policy. If storing only IDs without payload digests, retain enough trace data to investigate anomalies.

### Idempotency must cover business effects too

Unique inbox constraints block duplicate queuing, yet if a worker crashes after updating ERP and before marking the inbox row processed, retrying will fire again. Business handlers also require **idempotent updates, processed-event markers, and transactions/outboxes** at their boundaries.

### Pseudocode after verification

~~~python
def receive_verified_event(db, event, raw_hash):
    with db.transaction():
        existing = db.find_inbox(
            subscription_id=event["subscriptionId"],
            event_id=event["eventId"],
        )
        if existing:
            if existing.payload_hash != raw_hash:
                raise SecurityConflict("same event ID, different payload")
            return "already_recorded"

        db.insert_inbox(
            subscription_id=event["subscriptionId"],
            event_id=event["eventId"],
            tenant_id=event["tenantId"],
            resource_id=event["resource"]["id"],
            resource_version=event["resource"]["version"],
            payload_hash=raw_hash,
            status="pending",
        )
    return "accepted"
~~~

This pseudocode leaves out concurrent races if relying on SELECT-then-INSERT alone. The database must enforce a **unique constraint** and handle constraint violations explicitly. When redeliveries vary attempt-specific HTTP headers, hash the **stable committed logical event payload**, not transient delivery headers.

## 17. Provider Outbox: Preventing Lost Events Before Dispatch

If Orders executes:

~~~text
UPDATE orders SET status='confirmed'
COMMIT
→ publish event to queue
~~~

and crashes **after COMMIT before publish**, the order is confirmed yet no webhook ever fires. A common fix is a **transactional outbox**:

~~~sql
BEGIN;

UPDATE orders
SET status = 'confirmed',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status = 'pending';

-- Record event only if the state transition actually succeeded.
INSERT INTO outbox_events (
    event_id, tenant_id, aggregate_id, event_type, payload
)
VALUES (
    :event_id, :tenant_id, :order_id, 'order.confirmed', :payload
);

COMMIT;
~~~

This is SQL pseudocode: real code must verify **updated row count**, version/unique constraints, and keep the outbox INSERT inside **the exact same transaction**. If the UPDATE changes zero rows, emit no false event. Outbox publishers may redeliver after crashes, so downstream deduplication remains mandatory.

### Never claim "exactly-once transport"

Even with a transactional outbox, a delivery worker can deliver an event successfully and lose the network ACK. Retrying is proper behavior. **At-least-once delivery + idempotent processing** is far more realistic than promising "every event is HTTP-delivered exactly once."

## 18. Retry Policies by Outcome Class

Providers must define which outcomes trigger retries:

| Delivery outcome | Likely cause | Suggested policy |
| --- | --- | --- |
| `2xx` after inbox commit | Receiver accepted | Mark delivered; stop retrying this delivery |
| Transport timeout / no response | Unknown outcome | Bounded retry with same event ID, new delivery ID |
| `500/502/503/504` | Receiver or gateway failing | Retry with backoff and jitter |
| `429 Too Many Requests` | Receiver throttled | Honor valid `Retry-After` within budget |
| `408 Request Timeout` | Request wait error | Bounded retry per contract |
| `400/422` on provider-valid payload | Schema/config mismatch | Alert/quarantine; infinite retry won't help |
| `401/403` | Signature/tenant/credential/config mismatch | Pause/escalate per policy; avoid retry storms |
| `404/410` on callback URL | Endpoint gone or removed | Mark subscription unhealthy; intervene |
| TLS/cert validation failure | Misconfig or security issue | Never bypass TLS; alert/repair |
| DNS / connect error | Network or endpoint down | Bounded retry per policy |

**This is an illustrative design policy**, not an HTTP mandate to retry all these codes. Providers must publish attempt/window caps, max delays, jitter, retryable codes, behavior when `Retry-After` exceeds deadlines, and stop conditions.

### Backoff example

~~~text
attempt 1: immediate
attempt 2: 5s + jitter
attempt 3: 30s + jitter
attempt 4: 2min + jitter
attempt 5: 10min + jitter
...
stop after delivery window / attempt cap
~~~

Avoid calculating backoff purely from event occurrence time while ignoring queue wait; track total attempt budgets explicitly. Scope retries by per-subscription concurrency/rate quotas so one broken partner cannot starve others.

## 19. Dead-Letter Queues and Observable Delivery States

When retry windows exhaust, events must not vanish silently. Providers can track:

~~~text
QUEUED → DELIVERING → DELIVERED
                     ↘ RETRY_SCHEDULED
                      ↘ EXHAUSTED / DLQ
                      ↘ DISABLED_BY_POLICY
~~~

A delivery record might look like:

~~~json
{
  "eventId": "evt_717",
  "subscriptionId": "sub_org_a_orders",
  "lastDeliveryId": "dlv_508",
  "status": "exhausted",
  "attempts": 8,
  "lastAttemptAt": "2026-11-27T10:45:00Z",
  "lastOutcome": {
    "kind": "http_error",
    "status": 503
  },
  "nextRetryAt": null
}
~~~

Meaning:

- `exhausted` means **automated delivery stopped**, not that the receiver never got the event (an inbox commit may have happened before a dropped response).
- DLQ/replay access must be **scoped by subscription/tenant**, retained properly, and audited.
- Support/operators need lookups by event ID, delivery ID, callback, status, and attempt timestamps.
- Avoid storing full response bodies containing secrets/PII; redacted status codes and error classes usually suffice.

### Never confuse "replaying an event" with "re-creating a business event"

Replaying must **redeliver an existing notification with its original identity**, never generate a fresh `order.confirmed` or rerun order confirmation at the provider.

## 20. Ordering: Delivery Order Is Not Business Order

A resource progresses through versions:

~~~text
Order ord_517:
  v11 pending
  v12 confirmed
  v13 cancelled
~~~

Due to retries, queues, or parallel workers, receivers can receive `cancelled v13` before `confirmed v12`.

Naive code:

~~~text
on webhook:
    erp.order.status = payload.data.status
~~~

lets late `confirmed v12` overwrite `cancelled v13`. You need:

- Monotonic per-resource versions or valid state-transition checks.
- Ignore or reject state regression when an incoming version is **less than or equal to** the applied version.
- When detecting version gaps, **hold or reconcile** instead of guessing skipped transitions.
- If non-subscribed event types also increment resource version, never infer from `v13 - v11 = 2` that two webhooks were definitely lost.
- Across multiple partitions, never assume global ordering across distinct orders.
- For non-commutative events like captures/refunds, **never use timestamp last-write-wins**; use idempotent business ledgers and transitions.

### Never equate signing timestamp with source order

`X-Webhook-Timestamp` reflects send time; an old event replayed today has a newer send timestamp than a fresh event received yesterday. Ordering by delivery timestamp corrupts state. Use published **source versions/sequences and business semantics**.

## 21. "No Webhook Arrived" Does Not Prove It Was Lost

Multiple distinct states exist:

1. Event never happened at the source.
2. Event committed, yet outbox has not dispatched.
3. Event sits in queue or awaits retry.
4. Sender dispatched; network dropped before receiver.
5. Receiver **committed inbox**, yet acknowledgment dropped.
6. Inbox holds event; ERP worker hasn't processed it yet.
7. Worker processed it, yet downstream state hasn't converged.
8. Event sits in DLQ after exhausting retries.
9. Event aged past retention and left delivery history.

Each state requires different diagnostics and recovery. If a `204` drops post-inbox commit, the sender logs `timeout` even though the receiver has the event. Idempotent retries handle that cleanly, yet retries cannot heal multi-day gaps.

### Four sets to distinguish

~~~text
E = business events committed at source
D = events sender attempted/delivered
R = events receiver durably persisted
A = events receiver successfully applied to business state
~~~

Within a window, `A` is typically a subset of `R`. Delivery retries repeat attempts, and provider `delivered` status never proves membership in `A`. Recovery requires **comparing authoritative source state/history against actual receiver state**, not merely reading delivery logs.

## 22. Detecting Gaps via Sequences, Checkpoints, and Operational Signals

A tenant/partition-ordered event log can expose sequences:

~~~json
{
  "eventId": "evt_718",
  "streamId": "orders-org_a-partition_2",
  "sequence": 1058,
  "eventType": "order.confirmed",
  "resource": {"id": "ord_517", "version": 12}
}
~~~

If the receiver applied sequence 1056 and next sees 1058, it has reason to check `1057` **only if** the provider guarantees contiguous sequences across all events in that stream. If sequences are sparse, filtered by subscription, or split across partitions, numeric gaps alone do not prove dropped events.

### Additional gap signals

- Provider logs delivery failures or exhausted retries for the subscription.
- Receiver sees zero new events past a threshold while source `updatedAt` advances.
- Expected heartbeat/synthetic events stop arriving on schedule.
- Source watermark exceeds the receiver's durable applied checkpoint.
- Periodic count/version audits between source and ERP detect drift.
- System receives an event missing a mandatory predecessor in a business state machine.

**Lack of visible sequence gaps does not guarantee zero missed notifications.** Run periodic reconciliation even when deliveries look healthy.

## 23. Designing an Event History / Catch-Up API

Webhooks are **push**; reliable recovery adds an authorized **pull** API:

~~~http
GET /v1/order-events?cursor=opaque_1056&limit=100 HTTP/1.1
Host: api.example.com
Authorization: Bearer <read-events-token>
Accept: application/json
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "data": [
    {
      "eventId": "evt_717",
      "sequence": 1057,
      "eventType": "order.confirmed",
      "resource": {"id": "ord_517", "version": 12},
      "occurredAt": "2026-11-27T09:01:59Z"
    },
    {
      "eventId": "evt_718",
      "sequence": 1058,
      "eventType": "order.cancelled",
      "resource": {"id": "ord_518", "version": 7},
      "occurredAt": "2026-11-27T09:02:00Z"
    }
  ],
  "nextCursor": "opaque_1058",
  "hasMore": true,
  "streamWatermark": 1058
}
~~~

`sequence`, `streamWatermark`, and contiguity must be **genuinely guaranteed by the provider**. When an API exposes only opaque `cursor`s without sequences, consumers must never parse cursor internals to infer numbers.

### What the contract must clarify

- Stream scope: tenant, subscription, event type, or partition.
- Ordering and cursor semantics; is order deterministic?
- Can new events appear between pages?
- Is the cursor bound to filters, permissions, and contract version?
- Retention window and how `cursor expired` is signaled.
- Does history include events filtered out of the webhook subscription?
- Can callers read DLQ'd or previously acked events?
- Can callers resume from checkpoints with arbitrary limits and retries?
- Does an authoritative snapshot source exist when history expires?

Never expose sensitive event history on a list endpoint lacking strict tenant/object-level authorization.

## 24. Saving Checkpoints Safely: Received Is Not Applied

A consumer fetches 100 events from history, immediately saves `nextCursor`, and crashes before updating ERP. On restart, it resumes from the new cursor and **silently skips 100 unprocessed events**.

### Common mistake

~~~text
fetch page 1057..1156
save checkpoint = 1156     ← too early
apply to ERP one by one
crash at 1088
restart from 1157          ← 1089..1156 missed
~~~

### Safer design

- Persist events into a **durable inbox** before advancing the ingest checkpoint.
- Or commit business effects and checkpoints **atomically** in the same datastore transaction where architecture allows.
- Across separate datastores, use idempotency/transactional outboxes with recovery/reconciliation.
- Advance the applied checkpoint only once effects are durably committed.
- When workers fail, keep events in retryable/DLQ states instead of dropping silently.
- Restarts may re-fetch overlapping events; processed-event IDs/sequences prevent duplicate effects.

### Multi-stage pipeline

~~~mermaid
flowchart TD
    A["GET events from old cursor"] --> B["Validate scope/schema"]
    B --> C["Upsert events into durable inbox"]
    C --> D["Commit ingest checkpoint"]
    D --> E["Worker applies with version/idempotency"]
    E --> F["Commit business effect + applied marker"]
    F --> G["Track applied watermark"]
~~~

**Ingest checkpoints and applied checkpoints are not necessarily identical.** Async inbox architectures should track both "ingested up to X" and "ERP applied up to Y" to measure convergence.

## 25. Snapshot + Delta: Recovering When Event History Expires

If a receiver is down for two hours within retention, event history suffices. If down longer than retention, replay alone fails. For **current-state** sync, use **snapshot + delta**.

### When the source supports watermark-consistent snapshots

~~~mermaid
sequenceDiagram
    participant R as ERP Reconciler
    participant S as Orders Source
    R->>S: GET consistent snapshot
    S-->>R: Snapshot at watermark 2000
    R->>R: Upsert state, save checkpoint 2000
    R->>S: GET change feed after 2000
    S-->>R: Deltas 2001..2050
    R->>R: Apply idempotently / version guard
    R->>S: GET further deltas
~~~

Crucial condition: the snapshot must reflect state **exactly at or bound cleanly to** watermark 2000, and the event log must retain events from 2000 onward until catch-up finishes. Taking a 20-second unisolated snapshot and returning "current sequence" afterward leaves a **gap between snapshot and deltas**.

### Conditions for correctness

1. Source documents watermark and snapshot scope (tenant/partition).
2. Snapshot and change feed share the same version/ordering model.
3. Consumer applies snapshots idempotently without wiping local-only fields.
4. Event log retains post-watermark deltas throughout recovery.
5. Checkpoints advance only after durable state persistence.
6. Non-atomic snapshots require verified overlapping scans + dedup + iterative convergence.
7. Historical business effects unreconstructible from current state require a **separate ledger/history**.

**Current-state snapshots cannot recover every historical event.** If ERP must invoice each payment capture, the source needs a capture ledger/events or dedicated financial reconciliation API.

## 26. When History Expires: Never Silently Reset to "Now"

Suppose an old checkpoint aged out of event-history retention. A clear contract returns:

~~~http
HTTP/1.1 410 Gone
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/event-cursor-expired",
  "title": "Checkpoint is no longer available",
  "status": 410,
  "code": "EVENT_CURSOR_EXPIRED",
  "recovery": "full-resync-required"
}
~~~

`code` and `recovery` are illustrative extensions. Providers may pick different error codes, provided they are documented clearly.

### What the receiver should do

- Never drop `cursor`, query "from now", and report "in sync."
- Pause high-impact business actions needing exact state if gaps pose risk.
- Execute the full snapshot + delta protocol if supported.
- Without snapshot/watermark consistency, run an overlapping reconciliation and cross-check.
- Distinguish **missing notifications** from **missing business event history**; never fabricate fake events.
- Audit the gap, outage duration, reconciled resource count, and unrecovered items.
- Escalate to support if the source no longer retains enough data for exact recovery.

Without adequate retention, an authoritative state API, and reconciliation procedures, **never promise recovery of all missed notifications**.

## 27. Replay API: Requesting Redelivery Without Minting New Events

Providers can let operators or partners trigger redelivery of retained events:

~~~http
POST /v1/webhook-replay-jobs HTTP/1.1
Authorization: Bearer <webhook-replay-admin-token>
Content-Type: application/json
Idempotency-Key: replay-intent-42

{
  "subscriptionId": "sub_org_a_orders",
  "fromCursor": "opaque_checkpoint_1056",
  "toCursor": "opaque_checkpoint_1100"
}
~~~

Illustrative response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/webhook-replay-jobs/job_42
Content-Type: application/json

{
  "jobId": "job_42",
  "status": "queued",
  "requestedEventRange": "bounded",
  "reason": "manual-recovery"
}
~~~

### Replay contract requirements

- **Who may call?** Scoped/role-checked per subscription + tenant, audited, and rate-limited.
- **Bounds:** Event IDs, time windows, cursors, event types, and max batch caps.
- **Retention:** Only retained events within authorized scope can replay.
- **Event identity:** `eventId` stays unchanged; `deliveryId`, signed timestamp, and signature are regenerated.
- **Outcome:** `202` means job accepted, not that all deliveries succeeded.
- **Tracking:** Status endpoint showing selected, attempted, acked, and failed event counts.
- **Retries:** Replay requests need idempotency to avoid spawning duplicate jobs.
- **Throttling:** Avoid flooding a recovering receiver with millions of simultaneous deliveries.
- **Privacy:** Event history must never expose another tenant's or subscription's data.
- **Semantics:** Replaying a notification never re-executes order confirmation or payment capture at the source.

### Replay is not a universal fix

When missed events have **expired**, the replay API must error and point to resync rather than faking success. When a receiver crashes due to a schema mismatch, replaying thousands of events just repeats the crash; fix the consumer first and test safely.

## 28. Choosing Between Delivery Retry, Replay, and Reconciliation

Different mechanisms serve different purposes:

| Mechanism | Initiator | When appropriate | What it does NOT fully solve |
| --- | --- | --- | --- |
| **Delivery retry** | Sender automatically | Transient network/receiver errors within window | Outages past retention or misapplied state |
| **Replay** | Authorized operator/consumer | Redeliver retained historical events | Expired history or missing business history |
| **Catch-up pull** | Consumer | Receiver fetches events since last checkpoint | Expired checkpoints without snapshots |
| **Snapshot reconciliation** | Consumer or shared workflow | ERP state drifted; history too old | Per-event business history missing from snapshots |
| **Manual repair** | Controlled support/operator | Conflicting source/target state unresolvable automatically | Cannot replace systematic controls long-term |

### Decision diagram

~~~mermaid
flowchart TD
    A["Receiver detects gap or state drift"] --> B{"Checkpoint still valid?"}
    B -->|"Yes"| C["Pull events / bounded replay"]
    B -->|"No"| D{"Reliable snapshot + delta available?"}
    D -->|"Yes"| E["Resync + catch up + version guard"]
    D -->|"No"| F["Escalate; do not report sync succeeded"]
    C --> G["Apply idempotently"]
    E --> G
    G --> H{"Final state matches authoritative source?"}
    H -->|"Yes"| I["Persist checkpoint and finish"]
    H -->|"No"| J["Investigate business mismatch"]
~~~

**Never blindly replay all events across all subscriptions over one timeout.** Check inbox/delivery state, gap scope, and quotas first.

## 29. Retention, RPO, and RTO Are Part of the Contract

An illustrative specification might publish:

~~~text
Automatic delivery window: 24 hours
Event history retention: 7 days
Replay API: max 10,000 events per job
Catch-up page size: 1..500
Receiver status check: monitored every 5 minutes
Full state snapshot: dedicated API available
Recovery workflow: checklist/manual escalation provided
~~~

These numbers are **not universal standards**. Calibrate them to partner needs, storage cost, volume, data policies, and SLAs.

### Mandatory questions

- If a receiver is offline for 36 hours, are automatic retries still active?
- With 7-day retention and a 10-day outage, how does the partner reach current state?
- Are there event types needing per-transaction handling unrecoverable from snapshots?
- When a subscription is disabled after prolonged errors, how are notices and re-enablement handled?
- Is there a target **max gap-detection latency**?
- Is there a recovery time target once credentials/callbacks are fixed?
- Do per-tenant replay quotas bottleneck catch-up?
- Does retention comply with data-erasure, minimization, and legal rules?
- On expired checkpoints, does the API error explicitly instead of silently skipping?

**A "reliable webhook" claim without retention windows and recovery procedures is an incomplete contract.**

## 30. Security During Event Readback and Recovery

Event history and replay APIs are often more sensitive than callbacks because they expose **bulk historical data**.

### Binding to subscription and tenant

~~~http
GET /v1/order-events?cursor=opaque_checkpoint_1056 HTTP/1.1
Authorization: Bearer <events-read-access-token>
~~~

Tokens need explicit event-read scopes; queries must restrict to the authorized tenant/subscription. Never let callers pass `tenantId=org_b` to read another tenant's stream.

### Cursors are not credentials

Opaque cursors leak into logs, URLs, and support tickets. Even when unguessable, **never replace authorization checks with "possessing the cursor grants access."** Authenticate and authorize every request, binding cursors to scope, filters, and version.

### Replay is an impactful operational action

- Audit all replay requests: actor, subscription, event range, reason, job outcome.
- Rate- and concurrency-limit per tenant to avoid overwhelming recovering receivers.
- Disallow cross-subscription replays or unauthorized callback URL overrides.
- Sign replayed callbacks with currently active keys.
- Never echo full event bodies or secrets in unprotected error/status reports.
- Apply access, retention, and deletion rules to event history APIs and storage if PII is present.
- When receiver permissions change after an event occurred, enforce **clear historical disclosure rules** on replay instead of blindly leaking newly restricted data.

Security and recovery are inseparable: **recovery paths need protection at least as strict as initial webhook delivery**.

## 31. Publishing the Webhook Contract: Push, Pull, and Replay Aligned

A complete contract covers all interfaces:

| Interface | Responsibility | Example |
| --- | --- | --- |
| **Push delivery** | Provider POSTs signed event | `POST https://partner.example.com/hooks/orders` |
| **History / catch-up** | Consumer GETs events from checkpoint | `GET /v1/order-events?cursor=...` |
| **Replay control** | Consumer requests redelivery of a valid range | `POST /v1/webhook-replay-jobs` |
| **Authoritative state** | Consumer reads current resource state | `GET /v1/orders/{id}` |
| **Delivery status** | Inspect attempts and subscription health | `GET /v1/webhook-deliveries/{id}` |

### OpenAPI 3.1 excerpt for the recovery interface

~~~yaml
openapi: 3.1.0
info:
  title: Orders Webhook Recovery API
  version: 1.0.0
servers:
  - url: https://api.example.com
security:
  - bearerAuth: []
paths:
  /v1/order-events:
    get:
      operationId: listOrderEvents
      summary: Read retained events starting from a checkpoint
      parameters:
        - name: cursor
          in: query
          required: false
          schema:
            type: string
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 500
      responses:
        '200':
          description: Authorized page of events within token scope
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/EventPage'
        '401':
          description: Invalid credentials
        '403':
          description: Insufficient permissions to read stream
        '410':
          description: Cursor expired, resync required
        '429':
          description: History read quota exceeded
  /v1/webhook-replay-jobs:
    post:
      operationId: startWebhookReplay
      summary: Create a redelivery job for retained events
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [subscriptionId, fromCursor]
              properties:
                subscriptionId:
                  type: string
                fromCursor:
                  type: string
                toCursor:
                  type: string
      responses:
        '202':
          description: Replay job accepted
          headers:
            Location:
              schema:
                type: string
              description: URI of the replay job
        '403':
          description: Not authorized to replay this subscription
        '410':
          description: Requested range outside retention window
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    EventPage:
      type: object
      required: [data, hasMore]
      properties:
        data:
          type: array
          items:
            type: object
            required: [eventId, eventType]
            properties:
              eventId:
                type: string
              eventType:
                type: string
        nextCursor:
          type: [string, "null"]
        hasMore:
          type: boolean
~~~

This is a **minimal illustrative spec**, omitting granular scopes, Problem Details schemas, job resources, retention, snapshot APIs, and pagination details needed for production. Adapt endpoints and error codes to the real contract.

### Push signatures must not be conflated with pull `bearerAuth`

`securitySchemes.bearerAuth` above secures **consumer → provider calls**. When the provider POSTs to a receiver, authentication uses **callback signatures or mTLS** — a separate channel with its own credentials, threat surface, and rotation rules.

## 32. Event Specifications and Human-Readable Guides

Event/message schemas fit AsyncAPI or similar contract formats, while HTTP read/replay endpoints use OpenAPI. Still, schemas alone do not explain:

- How far duplicates or out-of-order deliveries can occur.
- Whether `204` means durable receipt or completed processing.
- Whether event IDs remain immutable across replays.
- Exact signed bytes, timestamp tolerances, and key rotation.
- How receivers should handle unknown event types or versions.
- Retention policies and post-`410` resync procedures.
- Authorization rules when old events replay after permission changes.
- Which missed events require manual business reconciliation.

### Recommended guide structure

1. **Getting started:** register subscription, verify callback, store secret.
2. **Signature verification:** byte layout, algorithm, valid/invalid examples, test vectors.
3. **Receiver design:** durable inbox, ack rules, request caps, idempotency.
4. **Delivery guarantees:** at-least-once, ordering, retries, status/retention, DLQ.
5. **Recovery:** checkpoints/history, replay jobs, snapshot + delta, cursor expiry.
6. **Versioning:** event types/schema versions, deprecation, unknown-field handling.
7. **Observability:** request IDs, delivery IDs, event IDs, metrics, support.
8. **Security operations:** key rotation, incident response, callback URL updates.

**Specs and guides describe one shared contract**: a schema-valid receiver can still break if docs omit timestamps, retries, and recovery semantics.

## 33. Observability to Track Where Events Actually Are

Providers track **delivery**; receivers track **ingest and application**. Measuring HTTP `2xx` rates alone never proves ERP data converged.

### Provider-side metrics

| Signal | Meaning |
| --- | --- |
| `outbox_pending_age` | Age of committed events awaiting dispatch |
| `event_delivery_attempts_total` | HTTP delivery attempts by outcome |
| `webhook_delivery_success_ratio` | Ratio of attempts receiving `2xx` |
| `delivery_retry_queue_depth` | Attempts queued for retry |
| `delivery_exhausted_total` | Events/subscriptions out of retry budget |
| `callback_latency_p95/p99` | Receiver response latency |
| `subscription_unhealthy_count` | Subscriptions failing persistently |
| `replay_jobs_started/failed` | Recovery job counts |
| `replay_throttle_rejections` | Replays capped by quota |

### Receiver-side metrics

| Signal | Meaning |
| --- | --- |
| `signature_validation_failures` | Signature, timestamp, or key mismatches |
| `inbox_insert_failures` | Failures to persist durably |
| `inbox_lag_seconds` | Age of unprocessed inbox events |
| `duplicate_event_count` | Repeatedly received event IDs |
| `unknown_event_version_count` | Unsupported event types/versions |
| `applied_watermark_lag` | Processing lag along the stream |
| `reconciliation_mismatches` | State divergence between source and ERP |
| `cursor_expired_count` | History checkpoints allowed to expire |
| `worker_dead_letter_count` | Events failing business application |

### Correlation without logging full payloads

Trace incidents from `eventId` → `deliveryId` → `subscriptionId` → `inboxId` → `ERP resource version`. Never log HMAC secrets, raw bearer tokens, card numbers, or full PII; enforce retention, redaction, and access controls.

### Alert on stalled progress, not only errors

If the sender keeps receiving `204` while the receiver's applied checkpoint stalls for 20 minutes, workers may be stuck. If the receiver gets no events while the source watermark climbs, deliveries may be missing. Both alerts catch silent failures missed by HTTP status metrics.

## 34. Contract and Security Testing for Webhooks

Test layers must guard invariants beyond happy paths:

| Area | Scenario | Key assertion |
| --- | --- | --- |
| Signature | Valid raw body, timestamp in window | Accepted |
| Signature | One-byte body alteration | Rejected |
| Signature | Altered delivery ID or timestamp post-signing | Rejected |
| Signature | Unknown key ID or key from another subscription | Rejected |
| Signature | Timestamp too old or too far in the future | Rejected |
| Signature | Duplicate signed headers with conflicting values | Rejected or normalized per policy |
| Rotation | Delivery signed with v2 during overlap | Accepted |
| Rotation | Key v1 after cutoff | Rejected |
| Authorization | Event tenant mismatches subscription | Side effect blocked |
| Receiver | Inbox DB fails before commit | Never returns `2xx` |
| Receiver | Same event ID, same payload twice | Single inbox/business effect |
| Receiver | Same event ID, different payload | Security/contract alert |
| Retry | Receiver commits, response drops | Sender retries; receiver deduplicates |
| Ordering | Event v13 arrives before v12 | State never regresses |
| History | Multi-page cursor read | Zero skips or double-applies |
| History | Cursor from another tenant | Access denied |
| History | Cursor past retention | Explicit error + recovery path |
| Replay | Replay old event | Event ID preserved; new delivery ID/signature |
| Recovery | Snapshot at watermark W + deltas W+1.. | Final state converges |
| Privacy | Replay contains field lacking current permission | Zero leaked data |
| Callback security | Private-IP URL or dangerous redirect | Sender rejects |
| Resilience | Oversized or deeply nested body | Bounded resource usage |

### Signature test vectors

Providers should publish a fixture with a **test secret**, raw body bytes, signed timestamp, delivery ID, and expected signature so consumers can validate implementations. Production-secret-free vectors catch UTF-8, newline, separator, and hex-casing mismatches early.

### Assert final business state

Confirming a webhook returned `204` is insufficient if the goal is updating ERP. E2E tests should wait (bounded) for workers and compare resource version/state with the source, classifying worker errors as **ingest succeeded, apply failed** rather than HTTP delivery failure.

## 35. Fault Injection: Testing the Hardest Failure Modes

Controlled resilience tests inject faults at key boundaries:

~~~mermaid
sequenceDiagram
    participant O as Orders Source
    participant Q as Outbox / Sender
    participant R as Receiver
    participant I as Inbox DB
    participant E as ERP Worker
    O->>Q: Commit event
    Q->>R: Send signed webhook
    R->>I: Insert + COMMIT
    I-->>R: OK
    Note over R,Q: Drop HTTP ACK after COMMIT
    Q->>R: Retry same event ID, new delivery ID
    R->>I: Detect duplicate
    R-->>Q: 204
    E->>I: Claim event
    E->>E: Apply idempotently
~~~

Concrete fault matrix:

1. **Crash before outbox commit:** business transaction never half-commits.
2. **Crash after outbox commit before publish:** publisher recovers and dispatches.
3. **Sender timeout before receiver:** bounded retries proceed.
4. **Receiver commits inbox, loses HTTP ACK:** redelivery causes no duplicate effects.
5. **Receiver returns 204 pre-commit (broken design):** test proves event loss occurs.
6. **Worker updates ERP then crashes pre-mark:** replay creates no duplicate invoice/refund.
7. **Out-of-order delivery:** version guard or ledger handles properly.
8. **Multi-day outage:** retries, history/catch-up, and alerts operate properly.
9. **Cursor expired:** full resync or escalation runs; never skips silently.
10. **Key rotation with pending events:** retries re-sign with currently valid keys.

**Never attack shared sandboxes or overload unauthorized infrastructure.** Run fault injection in controlled environments with isolated credentials and test data.

## 36. Case Study A: ERP Offline Longer Than the Retry Window

**Context:** Orders Provider pushes `order.confirmed` and `order.cancelled` to ERP. Sample contract:

- Automatic retry window: 24 hours.
- Event history retention: 7 days.
- ERP tracks `eventId` and applied resource version.
- ERP can query history and authoritative `GET /orders/{id}`.
- Provider supports snapshots aligned with change-stream watermarks.

ERP suffers a 10-day outage. Upon recovery, hundreds of orders changed state; some events hit `EXHAUSTED`, and older ones aged out of retention.

### Wrong handling

~~~text
1. Receiver comes back online
2. Queries history with old cursor → 410 Gone
3. Discards cursor and starts reading from now
4. Marks "sync succeeded"
~~~

This causes **silent data loss**. ERP may keep an order `pending` even though Orders marked it `cancelled` during the outage, corrupting fulfillment and reconciliation decisions.

### Proper recovery workflow given available capabilities

~~~mermaid
flowchart TD
    A["Alert: 10-day ERP downtime"] --> B["Restore webhook receiver durable ingestion"]
    B --> C["Read last applied checkpoint"]
    C --> D["GET history → 410 Gone"]
    D --> E["Pause actions requiring exact state"]
    E --> F["Fetch consistent snapshot + watermark W"]
    F --> G["Upsert ERP state idempotently"]
    G --> H["GET deltas after W"]
    H --> I["Apply + commit checkpoint"]
    I --> J["Compare source vs ERP on sample / full required scope"]
    J --> K{"Mismatches found?"}
    K -->|"Yes"| L["Investigate / reconcile / escalate"]
    K -->|"No"| M["Re-enable workflows and monitor lag"]
~~~

### Key precautions

1. **Rebuilding current state does not prove all intermediate historical events ran.** History-dependent obligations need a separate audit/ledger.
2. When a snapshot cuts at watermark W, the stream must supply every delta past W with **zero gap between phases**.
3. Live webhooks arriving during resync go into the inbox and respect version guards so stale events never overwrite the newer snapshot.
4. Never fabricate fake `order.confirmed` events on the provider to "backfill history."
5. Reconcile critical states like cancelled/refunded/paid against the authoritative API.
6. Record evidence: old checkpoint, expired cursor, snapshot W, record counts, deltas, and mismatches.
7. Post-recovery, review outage root causes and whether alerts and retry/recovery windows match reality.

### Case Study A conclusion

**Recovery is not "resend everything."** Once history expires, use state reconciliation or an appropriate ledger. If neither exists, acknowledge that **not all lost data can be reliably recovered** and escalate per business procedure.

## 37. Case Study B: Callback URL Exposed and Spoofed Requests Sent

**Context:** Partner receives webhooks at `https://partner.example.com/hooks/orders`. An attacker discovers the URL and posts:

~~~http
POST /hooks/orders HTTP/1.1
Host: partner.example.com
Content-Type: application/json

{
  "eventId": "evt_fake_1",
  "eventType": "order.confirmed",
  "tenantId": "org_a",
  "resource": {"type": "order", "id": "ord_517", "version": 99},
  "data": {"status": "confirmed"}
}
~~~

If the receiver checks only JSON schema and the URL path, it accepts the forged event — altering order state, triggering invoices, or corrupting ERP.

### Safe review remediation

- Missing valid signature/timestamp/key ID → **fails authentication**.
- Never parse payloads deeply or trigger side effects before verifying raw-body signatures.
- Never pick secrets from unverified `tenantId` fields.
- After signature verification, verify subscription owner, tenant, and event type.
- Apply event ID + resource version guards against replays and stale events.
- For high-stakes actions, verify against the authoritative API before acting.
- Avoid logging raw forged payloads with sensitive-looking attacker data.
- Cap callback sizes/rates and alert on spikes in signature failures.

### Second scenario: replaying a genuinely signed request

An attacker lacking the secret captures a real raw HTTP request. Replaying it inside the timestamp window still passes HMAC. Unique event/delivery tracking prevents re-applying financial side effects.

### Third scenario: secret compromised

Once an attacker obtains the secret, valid signatures cease to prove authenticity. Revoke/rotate keys, audit events accepted during the compromise window against the authoritative source, and reconcile — never assume merely changing the callback URL fixes the breach.

### Case Study B conclusion

**A webhook URL is a delivery address, not an authentication credential.** Signatures, freshness, subscription/tenant authorization, idempotency, and reconciliation form layered defenses.

## 38. Common Misconceptions in Webhook Design

| Misconception | Why dangerous | Remedy |
| --- | --- | --- |
| "Knowing the callback URL proves it's the real provider" | URLs leak or get guessed | Verify signatures or trusted channel |
| "HTTPS alone proves the sender" | Any client can initiate HTTPS | Message authentication and authorization |
| "With HMAC, TLS is unnecessary" | Payloads remain readable in transit | TLS + signatures as needed |
| "HMAC signs the JSON object, not raw body" | Reserialization alters bytes | Verify raw bytes per contract |
| "Comparing hashes with `==` is fine" | Exposes timing side channels | Use constant-time comparison |
| "Valid timestamp proves request wasn't seen before" | Replays within window pass | Event/delivery deduplication |
| "Replaying an old event must reuse its old timestamp" | Signature fails expiry check | Re-sign attempt with current timestamp |
| "`occurredAt` must sit inside the replay window" | Valid old events can replay | Separate event time from send time |
| "Accept any Key ID in the header" | Confused subscription/key lookup | Bind key to verified subscription |
| "One shared secret for all tenants saves effort" | Single leak compromises everyone | Per-subscription key isolation + rotation |
| "IP allowlists replace signatures" | Proxies/IPs shift or share | Defense-in-depth; don't rely solely on IPs |
| "A verified callback URL can follow any redirect" | SSRF / DNS rebinding | Validate resolved destination at connect; restrict redirects |
| "Receiving `204` means ERP finished processing" | May only mark inbox commit | Track applied business state |
| "Return `204` first, save later for speed" | Crashes drop events | Commit durably before ack |
| "Provider sending once is enough" | Dropped responses force retries | At-least-once + idempotency |
| "Deduplicate by delivery ID" | Retries/replays mint new attempt IDs | Use event ID and business effect keys |
| "Higher event version arriving later always wins" | Delivery order is unguaranteed | Resource version guards + invariants |
| "Sequence gap always proves lost events" | Streams can be sparse/filtered/partitioned | Check sequence guarantees |
| "No visible gap means nothing was lost" | Unsequenced/filtered gaps hide | Periodic reconciliation / heartbeats |
| "Keep retrying `503` forever" | Causes storms and hits retention limits | Bounded backoff + DLQ |
| "Retry `401` rapidly" | Likely key rotation or config bug | Alert, fix auth, then replay |
| "Exhausted retries mean receiver never got it" | ACK may have dropped post-commit | Check receiver state / dedup |
| "Replay means creating a new business event" | Multiplies business actions | Preserve event ID; mint new delivery ID |
| "Opaque cursors double as auth tokens" | Cursor leaks expose data | Reauthorize every request |
| "Save `nextCursor` first, process items after" | Crashes skip events | Durable ingest/applied checkpoints |
| "History expired, so resume from now" | Silently drops intermediate state | Full resync / ledger / escalation |
| "Current snapshot suffices for all workflows" | Misses intermediate transactions | Separate ledgers/events per business need |
| "Snapshot + delta automatically guarantees zero gaps" | Unisolated cutoffs drop changes | Atomic watermark / proven overlap |
| "Forget pending retries after key rotation" | In-flight retries fail verification | Overlap windows + re-signed attempts |
| "Monitor only `2xx` delivery rates" | Receiver workers may be stalled | Track applied lag and reconciliation |
| "Passing sandbox guarantees production safety" | Load, secrets, and outages differ | Controlled E2E/fault tests + runbooks |

## 39. Checklist for Reviewing Webhook Contracts and Implementations

### Event and subscription design

- [ ] Event types, versions, ID scopes, and resource IDs defined clearly.
- [ ] `eventId` stays unchanged across retries/replays; `deliveryId` distinguishes attempts.
- [ ] Payloads minimize data, omitting unnecessary PII/secrets.
- [ ] Contract states realistic at-least-once, ordering, and delivery guarantees.
- [ ] Authoritative API or ledger exists for state reconciliation.
- [ ] Subscriptions scope tenants/event types and verify callback ownership.
- [ ] Callback URL validation, HTTPS, redirect, and SSRF protections tested.
- [ ] Event schemas, sample payloads, and headers are version-controlled.

### Source verification and key management

- [ ] Raw-body signature layout specified precisely with test vectors.
- [ ] Timestamp, delivery ID, and payload signed/verified per contract.
- [ ] Duplicate/malformed headers and unsupported algorithms rejected safely.
- [ ] Constant-time comparison and max body/header limits enforced.
- [ ] Secrets/public keys scoped strictly to subscription and environment.
- [ ] Key rotation overlap, cutoff, revocation, and incident response defined.
- [ ] Finite replay window, clock-skew policy, and event-level dedup implemented.
- [ ] TLS/mTLS/IP controls layered appropriately without over-relying on one layer.
- [ ] Post-verification, tenant/event type/resource pass authorization and schema checks.

### Sender and receiver reliability

- [ ] Business transactions and outbox events commit atomically (or equivalent durability).
- [ ] Sender enforces clear retry policies, attempt caps, backoff/jitter, and deadlines.
- [ ] Delivery states and DLQs searchable by event and subscription.
- [ ] Receiver commits durable inbox **before** returning `2xx`.
- [ ] Inbox enforces unique constraint on event ID scope and handles duplicates safely.
- [ ] Business workers apply idempotency at side-effect boundaries.
- [ ] Source resource versions/sequences guard against out-of-order arrivals.
- [ ] HTTP acks are never assumed to prove ERP updates finished.
- [ ] Request sizes, callback latency, bulkheads, and quotas are bounded.

### Missed-notification recovery

- [ ] Event history/catch-up or equivalent recovery mechanism exists.
- [ ] Cursors specify scope/filter/order/expiry and reauthorize every read.
- [ ] Ingest vs. applied checkpoints are separated and durably stored.
- [ ] Replays keep event IDs while generating fresh delivery IDs and signatures.
- [ ] Replay jobs enforce RBAC, auditing, rate limits, and outcome tracking.
- [ ] Expired cursors yield explicit errors rather than silent data skips.
- [ ] Snapshot + delta **with consistent watermark binding** or verified resync exists.
- [ ] Dedicated ledger/history exists for effects unreconstructible from snapshots.
- [ ] Retention, recovery windows, SLAs, and escalation paths published.
- [ ] Periodic reconciliation runs even when deliveries look healthy.

### Testing and operations

- [ ] Tests cover valid/invalid signatures, body tampering, expired timestamps, and key rotation.
- [ ] Tests cover cross-tenant probes, callback SSRF, oversized payloads, and PII protection.
- [ ] Tests cover outbox crash-before-publish and inbox crash-before-ack.
- [ ] Tests cover lost ACKs after commit and duplicate/out-of-order deliveries.
- [ ] Tests cover cursor pagination, checkpoint crashes, and expired history.
- [ ] Tests cover replay and full resync while live events keep arriving.
- [ ] Tests verify ledger/state convergence post-fault, not just HTTP status codes.
- [ ] Metrics/alerts track outbox lag, delivery failures, inbox/apply lag, and cursor expiry.
- [ ] Runbooks clarify provider/receiver/support ownership; logs are redacted.
- [ ] Migrations and event-schema evolution tested against legacy consumers.

## 40. Practice Through 20 Scenarios

**A — Secret callback URL.** A provider pushes webhooks to an unguessable URL. Can signatures be skipped because the URL is secret?

**Hint:** No. URLs leak; authenticate senders/messages and enforce authorization.

**B — JSON whitespace changes.** Provider signs raw bytes, receiver's proxy pretty-prints JSON, and HMAC verification fails. Why?

**Hint:** Signatures cover exact original bytes; parsing/reserializing alters byte layout.

**C — Replayed within 2 minutes.** An attacker replays a valid HMAC-signed request inside the 5-minute window. What else does the receiver need?

**Hint:** Durable event/delivery deduplication and idempotent business effects.

**D — Replaying a 10-day-old event.** Provider re-signs today's attempt while keeping `occurredAt` 10 days ago. Should the receiver reject based on `occurredAt`?

**Hint:** Not if replays are permitted; verify the signed delivery timestamp and authorization while keeping event time accurate.

**E — Two tenants on one provider.** `org_a`'s secret leaks. Should `org_b` share the same secret?

**Hint:** No. Isolate keys per subscription/tenant and environment.

**F — Inbox DB error.** Handler verifies signature yet fails to commit to inbox. Is returning `204` so the sender stops retrying safe?

**Hint:** No. Return a failure status per contract so the sender retries; never ack before durable receipt.

**G — Lost ACK.** Receiver commits the event and sends `204`, which drops on the network. Sender retries. How are two invoices avoided?

**Hint:** Deduplicate by event ID and enforce idempotency in the business/ledger handler, not only delivery ID.

**H — Reordered event versions.** `order.cancelled v13` arrives before `order.confirmed v12`. Should v12 overwrite v13?

**Hint:** No; apply version guards/state rules and reconciliation.

**I — Sequence jump.** Receiver sees 1056 then 1058. Is 1057 definitely missing?

**Hint:** Only if the provider guarantees contiguous sequences across that exact stream and filter; otherwise assess context.

**J — `410 Gone` from history.** An SDK discards its cursor and restarts from current time. What is the flaw?

**Hint:** Silent event loss; run full resync, consult ledgers, or escalate.

**K — Unaligned snapshot and log.** Provider takes a 20-second snapshot and returns the post-scan sequence; receiver tails from there. Can updates be lost?

**Hint:** Yes. Snapshots and deltas require a consistent boundary or proven overlap algorithm.

**L — Per-transaction invoicing.** ERP needs invoices for two payment captures, yet has only a current order snapshot saying `"paid"`. Is that enough?

**Hint:** No. Historical payment ledgers/events are required; current snapshots cannot represent individual captures.

**M — Key rotation.** Receiver switched to v2, yet sender replays an old event with an expired v1 signature. What is the right design?

**Hint:** Re-sign replay attempts with active keys; define clear rotation overlap and cutoffs.

**N — Provider returns `202` on replay job.** Can you assume all events delivered successfully?

**Hint:** No. `202` accepts the job only; monitor job/attempt outcomes and receiver convergence.

**O — Same event ID, different body.** Receiver already stored `evt_717`, then receives `evt_717` with a different status. Silently ignore or alert?

**Hint:** Contract/security anomaly; compare logical payload identity/hash and investigate.

**P — Another tenant's cursor.** Token for `org_a` submits a cursor issued to `org_b`. Even if opaque, may the API return `org_b`'s data?

**Hint:** No. Enforce per-request authorization and scope-bound cursors.

**Q — Replaying millions of events.** A recovering partner launches unlimited replay jobs, starving other partners. What control is missing?

**Hint:** Per-tenant quotas, bounded batches, concurrency limits, backpressure, and recovery scheduling.

**R — High `2xx` delivery rate with ERP lag.** Sender dashboards show 99.99% delivery success. Is ERP guaranteed in sync?

**Hint:** No. Monitor inbox-to-applied lag, source watermarks, and reconciliation mismatches.

**S — Internal callback URL.** Partner registers a private IP or redirects to metadata services. Which risk class is this?

**Hint:** Sender-side SSRF; enforce DNS/IP/redirect/egress protections and ownership checks.

**T — After 10 days offline.** Retry window is 24h, history is 7 days, and ERP needs both current status and capture history. Which sources are needed?

**Hint:** State snapshot + delta for current state; payment ledger/history for individual captures; escalate if sources are missing rather than assuming replay suffices.

## Key Takeaways

**Secure webhooks neither begin nor end with one HTTP callback.** Separate **business events, delivery attempts, durable receipt, and business application**. Verify HMAC or equivalent signatures over contract-defined raw bytes inside a bounded replay window with subscription-bound, rotatable keys. HTTPS, authorization, input caps, and secret hygiene are complementary defenses, not interchangeable shortcuts.

**Reliable webhooks do not mean HTTP delivers once.** Provider outboxes prevent lost commits before dispatch; retries and DLQs absorb delivery faults; durable inboxes and idempotent handlers tolerate duplicates; version/sequence guards handle reordering. `2xx` is a contract receipt acknowledgment, **never proof that ERP finished updating**.

Finally, **missed-notification recovery must be designed into the API contract**: event history, checkpoints/cursors, retention, authorized bounded replays, watermark-consistent snapshot + delta, authoritative readback, and explicit handling when history expires. Good designs never mask data loss by discarding stale cursors; they detect gaps, state real guarantees honestly, and recover **the right data under the right permissions without duplicating business effects**.
