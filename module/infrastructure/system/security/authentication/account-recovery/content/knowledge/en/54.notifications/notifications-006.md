# Notification deduplication

An account recovery request can generate an email containing a password reset link, a verification SMS, an MFA change notification, or an alert for a newly registered passkey. On the path from the business transaction to the user's inbox, the same event can be delivered multiple times due to retries, network errors, consumer restarts, or tasks handed to multiple workers.

**Notification deduplication means identifying processing attempts belonging to the same send intent and preventing them from producing unintended extra sending effects.** This mechanism must preserve independent security alerts and legitimate new recovery requests.

This lesson presents an illustrative design for account recovery. The keys, states, and SQL tables below are architectural choices to be adapted to your system's queue contracts, providers, and recovery policies; they are not a universal mandatory standard.

## 1. Where can a message be duplicated?

Consider a `PASSWORD_RESET_COMPLETED` event recorded after a successful password change:

```text
Recovery transaction
    → outbox
    → queue
    → notification consumer
    → email/SMS provider
    → recipient
```

Several situations create duplicate processing:

| Origin point | Situation | What must be identified |
| --- | --- | --- |
| Recovery API | Client retries after receiving no response | Is this the same business command already executed? |
| Outbox relay | Published but failed to record publish success | Is this the same domain event? |
| Queue | Consumer stopped before ACK | Is this the same message redelivered? |
| Notification worker | Lease expired while old worker is still running | Are two processes sending the same notification? |
| Provider API | Provider accepted, but response was lost | Is this a retry of the same logical send? |
| Provider webhook | Status callback delivered multiple times | Is this the same delivery event? |

No single key automatically solves every layer. Business command IDs, events, send intents, send attempts, and callbacks must be distinguished.

For example, two different queue messages carrying `event_id=E1` can still be duplicates of the same event. Using the queue-assigned message ID as the business deduplication key could cause the system to send two emails.

## 2. Precisely defining “the same notification”

A **notification intent** is the intent to send content for a specific purpose, to a specified recipient, over a policy-approved channel.

In the illustrative design, the identity of an intent consists of:

```text
tenant_id
+ event_id
+ notification_kind
+ recipient_snapshot_id
+ channel
```

Meaning of the components:

- `tenant_id`: separates organizational scope.
- `event_id`: stable identifier of the business event that occurred.
- `notification_kind`: distinguishes purposes such as sending a recovery link vs. alerting on credential changes.
- `recipient_snapshot_id`: internal identifier of the finalized destination and recipient role.
- `channel`: email, SMS, or push per policy.

`recipient_snapshot_id` is not an arbitrary UUID regenerated each time a consumer receives a message. The snapshot or mapping to it must be determined once, persisted durably, and reused on duplicate processing.

### Cases that must be separated

| Situation | Appropriate handling |
| --- | --- |
| Queue redelivers same event, purpose, destination, and channel | Reuse the existing intent |
| One event is permitted to alert both email and push | Two separate intents by channel |
| Policy requires alerting both old and new addresses | Two separate intents by recipient/role |
| User creates a new permitted recovery request | New event; not falsely blocked by old key |
| One workflow both changes password and replaces MFA | Separate alert purposes matching actual events |
| Deploying a new template version while old intent is retrying | Do not automatically create an additional intent |

A key consisting only of `account_id + date` is usually too broad: an email earlier in the day could drop an MFA-change alert later that day. A random key per retry is too narrow: every retry is treated as a new notification.

## 3. Distinguishing deduplication, idempotency, and rate limiting

| Mechanism | Question addressed | Example |
| --- | --- | --- |
| Deduplication | Do these receipts share the same logical identity? | Two messages with the same event E1 |
| Idempotent processing | Does reprocessing produce unintended extra business effects? | Only one intent exists for E1 and the same destination |
| Rate limiting | Are additional requests allowed within this window? | Limiting recovery request frequency |
| Coalescing | Should multiple distinct events be intentionally merged? | Summarizing several lower-severity alerts |
| Debouncing | Should sending wait for a burst of changes to settle? | Sending only after an allowed batch of changes finishes |

Deduplication does not stop an attacker from creating hundreds of requests with different event IDs. Abuse prevention must live at request intake, challenge issuance, and send-decision steps.

Conversely, rate limiting does not prove a retry is a duplicate. Two identical-looking requests within one minute may be two distinct business events.

OWASP recommends preventing excessive automated forgot-password requests while keeping responses consistent to avoid account enumeration. Whether a notification is deduplicated, throttled, or queued should not become a public signal of whether an account exists. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

For sensitive alerts such as password changes, MFA removal, or recovery method changes, coalesce events only under an explicit policy. Do not blindly apply broadcast-notification coalescing to security alerts.

## 4. Preserving stable identifiers from the origin

If the same API command is retried and generates a new event ID each time, the notification consumer cannot tell it is a duplicate merely by looking at the event ID.

Process in order:

1. Define the idempotency scope of the recovery command if the endpoint supports it.
2. Persist the business outcome and a stable domain event.
3. Generate notification intents from that event per policy.
4. When resending the same intent, preserve its identity and send data.

Clients may provide an idempotency key on an API designed for it, but the backend must bind the key to caller scope, operation, and command payload. Do not allow an arbitrary client key to collide with alerts of another account.

Do not use the following values as intent identity:

- Current time recalculated inside the consumer.
- Trace ID that changes per request.
- Retry count or worker ID.
- Rendered HTML body.
- Recovery token, OTP, or URL containing a token.
- Raw email address concatenated into a public key.

If a key needs to be encoded into a short string, use a persisted notification ID or a value derived from a canonical structure. HMAC can help mask sensitive components, but requires versioning and key management rules; rotating an HMAC key must not turn all old intents into new notifications.

## 5. Outbox preserves send intent alongside the business transaction

There are two symmetric bugs when updating an account and sending a notification via two independent operations:

```text
Password change committed → process crashes before creating notification
Notification sent         → password change transaction rolls back
```

The transactional outbox solves this dual-write gap by saving the business change and the outbox event in the same database transaction. A relay processes committed events afterward. The relay can still publish duplicates, so consumers must process idempotently. [AWS Prescriptive Guidance: Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)

An illustrative flow:

```mermaid
sequenceDiagram
    participant R as Recovery service
    participant D as Database
    participant Q as Queue
    participant N as Notification consumer
    participant P as Provider

    R->>D: Commit account change and event E1
    D-->>Q: Relay publishes E1
    Q->>N: Deliver E1
    N->>D: Create intent with unique key
    D-->>N: Intent persisted
    N-->>Q: ACK
    Q->>N: May redeliver E1
    N->>D: Attempt to create same intent
    D-->>N: Intent already exists
    N-->>Q: ACK after confirming durable state
    N->>P: Worker sends intent via separate mechanism
```

ACK only after the intent is durably persisted. If the intent-creation transaction fails, do not ACK as if the work completed.

The consumer receiving events and the worker sending to the provider may be two separate components. A redelivered message must not call the provider directly merely because the consumer did not just insert a new row.

Do not mark an event as processed in one transaction and create the intent in another transaction without a mechanism ensuring the second part executes. That pattern can lose notifications after a mid-way crash.

## 6. Unique constraints as the arbiter under concurrency

An in-memory check or `SELECT` before `INSERT` is insufficient when two consumers run concurrently.

```text
Consumer A: does not see intent yet
Consumer B: does not see intent yet
Consumer A: creates intent
Consumer B: also creates intent
```

The PostgreSQL table below illustrates intent storage. Destination info and payloads reference separately protected data stores.

```sql
CREATE TABLE recovery_notification (
    tenant_id             uuid        NOT NULL,
    id                    uuid        NOT NULL,
    event_id              uuid        NOT NULL,
    notification_kind     text        NOT NULL,
    recipient_snapshot_id uuid        NOT NULL,
    channel               text        NOT NULL
                                      CHECK (channel IN ('EMAIL', 'SMS', 'PUSH')),
    payload_ref           uuid        NOT NULL,
    payload_fingerprint   bytea       NOT NULL,
    status                text        NOT NULL DEFAULT 'QUEUED'
                                      CHECK (status IN (
                                          'QUEUED', 'SENDING', 'RETRY_WAIT',
                                          'UNKNOWN', 'ACCEPTED',
                                          'CANCELLED', 'FAILED'
                                      )),
    send_before           timestamptz NOT NULL,
    next_attempt_at       timestamptz NOT NULL,
    lease_owner           uuid,
    lease_until           timestamptz,
    fence                 bigint      NOT NULL DEFAULT 0,
    provider_message_id   text,
    created_at            timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    dedupe_retain_until   timestamptz NOT NULL,

    PRIMARY KEY (tenant_id, id),

    UNIQUE (
        tenant_id,
        event_id,
        notification_kind,
        recipient_snapshot_id,
        channel
    )
);
```

Statement to create an intent:

```sql
INSERT INTO recovery_notification (
    tenant_id, id, event_id, notification_kind,
    recipient_snapshot_id, channel,
    payload_ref, payload_fingerprint,
    send_before, next_attempt_at, dedupe_retain_until
)
VALUES (
    :tenant_id, :notification_id, :event_id, :notification_kind,
    :recipient_snapshot_id, :channel,
    :payload_ref, :payload_fingerprint,
    :send_before, :next_attempt_at, :dedupe_retain_until
)
ON CONFLICT (
    tenant_id, event_id, notification_kind,
    recipient_snapshot_id, channel
)
DO NOTHING
RETURNING id;
```

Parameters prefixed with `:` are bind values. `ON CONFLICT ... DO NOTHING` handles conflicts on the specified constraint; `RETURNING` returns the row that was actually inserted. [PostgreSQL: INSERT](https://www.postgresql.org/docs/16/sql-insert.html)

If no new ID is returned, the consumer reads the existing intent by the same business key and verifies invariant fields. Under `READ COMMITTED` isolation, the read can run in a subsequent statement to obtain a fresh snapshot; if the row is still not found, treat it as concurrency or a data error rather than assuming the notification was sent.

`payload_fingerprint` helps detect cases with the same key but different payloads. It does not replace the business key. The fingerprint must be computed over a canonical representation of immutable data, excluding per-retry random fields. Do not include low-entropy OTPs in a public hash that could be brute-forced.

When the same key has conflicting destinations, content, or event meaning, route the job to an error-handling flow and emit an operational signal. Do not silently overwrite the payload of an already-sent intent, nor change the key just to bypass the conflict.

## 7. Separating intent, attempt, and delivery outcome

One intent can have multiple send attempts:

```text
Notification N1
    attempt A1: timeout, unknown whether provider received it
    attempt A2: query/retry same key per provider contract
    outcome: provider accepted, message ID P1
```

`attempt_id` tracks individual calls. It must not replace the notification ID in the idempotency key sent to the provider.

Statuses in the illustrative table:

| Status | Meaning |
| --- | --- |
| QUEUED | Send intent saved, not yet claimed by a worker |
| SENDING | A worker holds time-bounded processing ownership |
| RETRY_WAIT | Eligible for retry after a classified error |
| UNKNOWN | Unknown whether the previous call produced an effect at the provider |
| ACCEPTED | Provider accepted the request under its API contract |
| CANCELLED | Policy no longer allows sending this intent |
| FAILED | Terminated failure handling per policy |

`ACCEPTED` does not mean the recipient received, read, or proved identity. Delivered, bounced, or complained results should be stored separately under the provider's callback model.

A deduplicated notification also does not mean the business event was canceled. Password resets, session revocations, or passkey registrations must be decided by recovery transactions and appropriate verification evidence.

## 8. The hardest gap: provider received it, but worker does not know

Scenario:

```text
Worker → provider: send email N1
Provider: accepts and creates P1
Network: drops response
Worker: times out
```

If retried with a new key, the user may receive an extra email. If a timeout is treated as success, the system may drop the notification when the provider actually received nothing.

This gap cannot be solved merely with a `sent=true` column:

- Writing `sent=true` before the call risks losing the notification.
- Writing after the call risks calling again if the process crashes before writing.
- Keeping a database transaction open during a network call does not give two systems a shared atomic transaction.

Handling must rely on provider capabilities:

1. Persist the intent's idempotency key before the first call.
2. Keep the provider account scope, key, and payload unchanged on retries.
3. If the provider supports outcome lookup, reconcile under the API's contract.
4. While inconclusive, store `UNKNOWN` status along with attempt traces.
5. Apply retry, reconciliation, or escalation policy according to the notification's criticality.

A “not found” result from a lookup API does not necessarily prove the provider never received it if the API has eventual consistency lag. Understand the exact semantics of that response.

For example, Resend's documentation states that idempotency keys are retained for 24 hours and resending the same request within that window can return the response without sending another email. This is that specific provider's contract as documented, not a guarantee applicable to every email/SMS service. [Resend: Idempotency Keys](https://resend.com/docs/dashboard/emails/idempotency-keys)

Once the provider's window expires, retries are no longer protected by the same guarantee. Do not change keys or switch providers automatically while still claiming only one send occurred.

## 9. How far do leases and fencing protect workers?

Unique constraints prevent creating two intents, yet a single intent can still be sent concurrently by two workers if claiming is flawed.

A claiming flow may look like:

```text
Short transaction:
    select an eligible intent
    acquire row lock
    set status = SENDING
    assign lease_owner and lease_until
    increment fence
    commit

Outside transaction:
    verify processing right is still valid
    check send conditions
    call provider using saved idempotency key

Short transaction:
    update outcome
    only if lease_owner and fence still match
```

Example conditional outcome update:

```sql
UPDATE recovery_notification
SET status = 'ACCEPTED',
    provider_message_id = :provider_message_id,
    lease_owner = NULL,
    lease_until = NULL
WHERE tenant_id = :tenant_id
  AND id = :notification_id
  AND status = 'SENDING'
  AND lease_owner = :worker_id
  AND fence = :claimed_fence;
```

If zero rows are updated, the stale worker lost permission to write status. It must not overwrite the outcome of the worker currently owning the job.

However, database fencing does not strictly prevent a stale worker from calling the provider: the process could pause right after checking the lease and resume sending after the lease expired. Provider idempotency keys and policies for ambiguous outcomes remain necessary.

When a lease expires, examine the previous attempt. Do not assume “expired lease means not sent,” nor treat every stale `SENDING` intent as immediately retryable with a new key.

## 10. Retries must not alter recovery-privilege content

Notifications containing links or OTPs carry sensitive data and have time limits. Retrying transport is not a command to grant additional account recovery privileges.

Before sending an intent containing recovery evidence, check per design:

- The challenge is still permitted for use.
- The challenge's generation is still the current generation.
- The recovery session or workflow has not been canceled or completed in a way that renders the notification inappropriate.
- `send_before` has not passed.
- The recipient and channel remain permitted by policy for that purpose.

Do not extend tokens, generate new OTPs, or create new recovery sessions inside the notification worker just to retry sending. If a new challenge needs to be issued, that is a separate business decision with abuse controls and a new event.

Suppose request R1 created challenge C1, then the user requested again and policy superseded C1 with C2. A delayed message for C1 in the queue must be handled according to C1's state/generation. Deduplication does not automatically know C1 was superseded.

For an alert saying “MFA was just changed,” a new recovery request does not necessarily invalidate the old alert. Rules for canceling token-bearing notifications should not be mechanically applied to alerts about security events that already occurred.

If payloads must hold a token for asynchronous sending, protect payloads with appropriate encryption and access control, limit retention time, and scrub secrets when no longer needed. Storing only a verification hash in the challenge table does not make raw copies of tokens in outbox tables or payloads safe.

## 11. Recipients, templates, and failover need stable rules

### Recipient is a contextual decision

Do not arbitrarily query “the account's current email” on each retry. Meanwhile, the address may have changed, possibly even by an attacker.

The intent should reference the destination selected per event and role. Still, saving a snapshot does not mean always sending regardless of subsequent changes: policy may require cancellation upon detecting that the destination was revoked or is no longer trusted.

If the destination must change, record a new routing decision. Do not reuse the same provider key for two different payloads/recipients.

### Templates must not turn retries into new messages

Lock down the template, locale, and render data needed for the intent per design. Sent data should remain stable when retrying with the same provider key.

Do not inject `template_version` into the intent identity and resend all historical events after every deployment. If a corrective notice is needed, create an explicit notification type or business event.

Avoid inserting the current render timestamp into payloads such that retries under the same key have different contents. Displayed timestamps should generally come from the event or finalized data.

### Failover can break deduplication scope

Provider B usually does not know whether Provider A received N1. Switching providers after a timeout can cause two actual sends.

Channel switching also requires policy: sending email and push as planned are two valid intents; creating an SMS after an email `UNKNOWN` result is an escalation decision with different risks.

Record the routing path, reason for switching, known outcomes, and duplicate potential. Do not treat the same key string across two providers as a shared deduplication guarantee.

## 12. Callbacks also need idempotent handling

Providers may redeliver `delivered` or `bounced` webhooks. If every callback increments counters, sends new alerts, or triggers failover, duplication reappears on the output side.

A callback identity may consist of:

```text
provider_account
+ provider_webhook_event_id
```

If the system has multiple tenants or provider routes, map callbacks to internal scope using verified data, not by trusting a tenant ID self-declared in untrusted content.

Illustrative flow:

1. Verify webhook authenticity and anti-replay conditions per provider contract.
2. Persist the callback identifier with a unique constraint.
3. Update delivery state and side effects within the appropriate internal transaction.
4. When a callback is redelivered, return an equivalent processing result without repeating side effects.

Duplicate callbacks differ from out-of-order callbacks. Do not simply assume “the last received callback is the final true state.” Use state models, event types, and ordering/timing guarantees actually provided by the provider.

Never revert notification status to “not sent” just because a stale callback arrived. And even when a callback reports delivered, that still does not substitute for token verification or user identity proof.

## 13. Retain dedupe markers long enough, purge secrets early

After an intent is sent, its record or tombstone may still be needed to recognize replayed old events.

```text
Dedupe marker retention period
    must cover the window where events remain replayable
    along with associated retry and delayed-processing intervals
```

Specifically determine:

- Queue retention and redelivery durations.
- Outbox relay retry policies.
- Dead-letter queue retention duration.
- Manual replay windows.
- Backup restoration or historical event re-run capabilities.
- Provider idempotency windows for ambiguous calls.

If a dead-letter queue is kept indefinitely and can be replayed anytime, you cannot pick a short TTL and claim old events are always deduplicated. Bound replays, retain minimal markers longer, or use a dedicated replay process that checks processed state.

Payloads containing recovery links do not need to be kept as long as dedupe markers. Secrets can be scrubbed early while keeping the intent identity and minimal state per data policy.

When an old event reappears after its payload expired, do not regenerate tokens or reconstruct a new recovery email. Handle under expiration, reconciliation, or audited discard rules.

## 14. Operational signals and illustrative scenario

Useful metrics include:

| Signal | What to observe |
| --- | --- |
| New intents created vs. business-key conflicts | Rate of duplicate processing at intake |
| Cases with same key but different fingerprint | Producer, snapshot, or payload bugs |
| `UNKNOWN` intents and maximum age | Unreconciled delivery outcomes |
| Expired leases and fence-rejected updates | Overlapping workers or overly slow processing |
| Retries per intent | Resilience and transport cost |
| Notifications canceled due to expired token/generation | Latency impacting recovery notices |
| Deduplicated callbacks | Provider redelivery characteristics |
| Failovers while prior outcome was unknown | Duplicate-send risk at provider boundaries |

Do not log tokens, OTPs, token-bearing URLs, payload contents, or raw recipient addresses in deduplication logs. Internal identifiers used for reconciliation also need appropriate access controls and retention. Do not use notification ID as an unbounded-cardinality metric label.

Consider event E42 notifying an MFA change, permitted to send to trusted email and push:

| Progression | Design outcome |
| --- | --- |
| E42 published twice | Same business identity |
| Two consumers create EMAIL intent concurrently | Unique constraint keeps one EMAIL intent |
| Policy also requires PUSH | One valid PUSH intent added |
| EMAIL accepted by provider but worker times out | Stored as UNKNOWN; reconcile or retry same key within guarantee window |
| New template deployed | No extra intent emitted for E42 |
| Later, event E43 deletes a passkey | Creates separate alert; E42 key does not block E43 |
| Delivered callback for EMAIL sent twice | No duplicate updates or side effects |
| An event containing an old OTP is replayed past expiry | Notification worker does not reissue OTP |

## 15. Design flaws to recognize

| Choice | Consequence |
| --- | --- |
| Key is only account ID or email | Drops independent alerts |
| Key includes current time or attempt ID | Every retry creates a new send |
| Checking only cache before sending | Two workers can still pass the check simultaneously |
| ACK before durably persisting intent | Notification lost on process crash |
| Marking sent before calling provider | Can record success when never sent |
| Treating every timeout as not sent | Duplicate sends after provider already accepted |
| Letting a new worker ignore an UNKNOWN attempt | Repeated side effects when old lease expires |
| Automatic failover assuming shared dedupe key | Fails to recognize sends at another provider |
| Deleting dedupe markers before replay window ends | Old events regenerate notifications |
| Retry generates a new recovery token | Notification worker exceeds business authority |
| Using dedupe to replace rate limiting | Fails to prevent spam via new requests |

A sound design maintains stable send-intent identity, persists durably at each boundary, and acknowledges unknown outcomes when external systems cannot yet be reconciled. The goal is to curb unjustified duplicate sends, preserve all necessary alerts, and protect the lifecycle of account recovery privileges.
