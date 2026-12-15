# Recovery Notification Entity: Account Recovery Notification Entity Model

When an account is recovered, the system may need to send instructions, a one-time code, or an alert that an authentication method has changed. If it only stores `emailSent = true`, the application does not know which message was sent, which address version it was sent to, whether the provider accepted or delivered it, and whether a retry will create duplicates.

A **recovery notification entity** is an entity that manages a notification with a defined purpose, bound to a recovery event and a policy-permitted destination. It tracks notification intent, dispatch method, and delivery outcome; it does not by itself prove the user controls the account.

In SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY, the model must support password, MFA, passkey, and device recovery, while avoiding leaking secrets or turning notification channels into an account takeover path.

## 1. Defining What a Notification Record Represents

A clear definition is:

> A notification represents a message for one event, with one purpose, one channel, and one specific recipient destination version.

For example, the same recovery completion event may generate:

- An email alert to a registered notification address.
- A push alert to an eligible receiving device.
- Another notification to an address required by policy.

Those are separate notifications that can succeed or fail independently.

Conversely, three attempts to send the same email due to transient errors are three delivery attempts of the same notification. Do not create three "recovery completed" events just to justify three retries.

These entities must be distinguished:

| Entity | Responsibility |
| --- | --- |
| Recovery event | Records a business event that occurred |
| Recovery notification | Intent to send a specific message to a destination |
| Notification attempt | A single interaction with the delivery system |
| Provider receipt | Response or callback from the provider |
| Recovery challenge | Required evidence and verification rules |
| Recovery transaction | State of the entire recovery attempt |

If an email contains a code, the code belongs to the challenge mechanism. The notification is only the transport vehicle for content permitted to be sent.

## 2. Distinguishing Recovery Instructions from Security Alerts

Both message types often share infrastructure but serve different purposes.

| Purpose | Example | What to Avoid |
| --- | --- | --- |
| `RECOVERY_CHALLENGE` | Sending a code or link used for a verification step | Resending expired content or sending to an unpermitted destination |
| `RECOVERY_STARTED_NOTICE` | Alerting about a recovery attempt when required by policy | Generating mass mail from uncontrolled public requests |
| `RECOVERY_COMPLETED_NOTICE` | Notifying that the account was just recovered | Phrasing as if the recipient approved the event |
| `FACTOR_CHANGED_NOTICE` | Alerting that a recovery method or MFA changed | Notifying only a new destination just supplied by the changer |
| `RECOVERY_REVIEW_NOTICE` | Information about a manual handling step | Exposing dossiers or unnecessary identifying data |

The list is a product example, not a mandatory set of notification types for every system.

[NIST SP 800-63B-4 on Account Events](https://pages.nist.gov/800-63-4/sp800-63b/events/) describes the role of independent notifications during account recovery and related events to help the account owner detect fraud. The application model must preserve the link between real events and corresponding notifications.

A security alert should not contain a new password or backup codes. If providing a way to report an unrecognized event, that action must have its own permission and scope design; do not treat opening an email as sufficient to reverse all account changes.

## 3. Destinations Must Have Provenance and Versioning

### 3.1. Do Not Take Arbitrary Addresses from Requests

A public recovery endpoint must not accept a `notificationEmail` field and use that address to send sensitive account information.

The destination must be determined from a policy-permitted source, such as a registered notification address, a verified recovery binding, or an appropriately bound device.

For email or MFA changes, alert channels must be determined based on event state and policy, rather than looking solely at the new destination after the change.

A factor suspected of compromise may require special handling. Do not assume all old channels are safe, but also do not let the requester opt out of alerts to established channels.

### 3.2. Destination Snapshot

Suppose a notification is created while the account uses address A. Before the worker sends it, the account changes to B. If the worker always reads "current email," the message may go to a different destination than originally decided.

The model should store:

```text
recipientBindingId
recipientBindingVersion
recipientSnapshotRef
recipientPolicyVersion
```

`recipientSnapshotRef` references protected destination data, stable for that notification. It does not necessarily store the plaintext address in the shared table.

A snapshot does not mean sending blindly regardless of new events. Before dispatching, policy may require cancelling a challenge if the related transaction or binding has been revoked. When a different notification is needed, create a new substantiated intent; do not silently change the recipient on the old record.

Do not use masked addresses such as `m***@example.com` as delivery targets or lookup keys. Strings like `m***@example.com` are solely for presentation.

## 4. Notification Attribute Groups

| Group | Illustrative Attributes | Meaning |
| --- | --- | --- |
| Identity | `tenantId`, `notificationId`, `accountId` | Bind notification to exact scope |
| Business origin | `eventId`, `recoveryTransactionId`, `purpose` | Explain why the notification exists |
| Recipient | `recipientBindingId`, `recipientBindingVersion`, `recipientSnapshotRef` | Preserve the recipient decision |
| Content | `templateKey`, `templateVersion`, `locale`, `contentContextRef` | Render message consistently |
| Schedule | `createdAt`, `nextAttemptAt`, `sendNotAfter` | Control dispatch attempt timing |
| Orchestration | `dispatchState`, `leaseOwner`, `leaseUntil`, `leaseGeneration` | Coordinate workers |
| Transport outcome | `deliveryState`, `providerMessageRef` | Track what the provider confirmed |
| Concurrency | `rowVersion` | Detect updates against stale data |

`contentContextRef` should not be an open JSON blob containing raw tokens, phone numbers, and full device info. If sensitive content must be held for sending or retrying, a protected store with minimal read scope and appropriate retention is required.

Template and locale should be locked per notification. Delivery retries do not automatically switch message types or recalculate a different expiration.

If storing a challenge expiration time for display, that data comes from the challenge mechanism. A notification must not automatically extend a challenge because an email was delayed.

## 5. Separate Dispatch State from Delivery State

A single `status = SENT` column is too ambiguous. Two status dimensions can be separated.

### 5.1. Dispatch State

| State | Meaning |
| --- | --- |
| `READY` | Available for a worker to claim and process |
| `LEASED` | A worker holds a time-bounded processing lease |
| `RETRY_WAIT` | Known transient error; waiting for next attempt |
| `UNKNOWN_OUTCOME` | Unknown whether the delivery system accepted it or not |
| `ACCEPTED` | Provider confirmed acceptance of the request |
| `FAILED` | No longer retrying under current policy |
| `CANCELLED` | Dispatch intent was cancelled before dispatch completed |

### 5.2. Delivery State

A simple model can have:

```text
UNKNOWN
DELIVERED
UNDELIVERABLE
```

This is the state according to transport evidence the system has received. Each channel has different confirmation fidelity; not every provider offers reliable delivery receipts.

Important distinctions:

- Provider accepted does not mean it reached the inbox.
- Delivered does not mean the user read it.
- Read does not mean the rightful account owner read it.
- Link opened does not mean the recovery transaction completed.
- A delivery callback is not MFA verification evidence.

With email tracking pixels or links accessed by security scanners, "open" and "click" data may also reflect automated activity. Do not use them to set `identityVerified = true`.

A notification that was accepted and later bounced can keep `dispatchState = ACCEPTED` and transition `deliveryState = UNDELIVERABLE`. Do not rewrite history to say "never accepted."

## 6. Relational Table Example

The PostgreSQL-syntax SQL below illustrates the shared data portion. It does not yet include all reference tables, content stores, and state transition rules of a production implementation.

```sql
CREATE TABLE recovery_notification (
    tenant_id UUID NOT NULL,
    notification_id UUID NOT NULL,
    account_id UUID NOT NULL,
    event_id UUID NOT NULL,
    recovery_transaction_id UUID,

    purpose VARCHAR(40) NOT NULL,
    channel VARCHAR(16) NOT NULL,

    recipient_binding_id UUID NOT NULL,
    recipient_binding_version INTEGER NOT NULL,
    recipient_snapshot_ref UUID NOT NULL,

    template_key VARCHAR(100) NOT NULL,
    template_version VARCHAR(40) NOT NULL,
    locale VARCHAR(40) NOT NULL,
    content_context_ref UUID,

    dispatch_state VARCHAR(24) NOT NULL,
    delivery_state VARCHAR(24) NOT NULL DEFAULT 'UNKNOWN',

    created_at TIMESTAMPTZ NOT NULL,
    next_attempt_at TIMESTAMPTZ,
    send_not_after TIMESTAMPTZ,

    lease_owner VARCHAR(100),
    lease_until TIMESTAMPTZ,
    lease_generation BIGINT NOT NULL DEFAULT 0,

    provider_message_ref VARCHAR(200),
    row_version BIGINT NOT NULL DEFAULT 0,

    PRIMARY KEY (tenant_id, notification_id),

    UNIQUE (
        tenant_id,
        event_id,
        purpose,
        channel,
        recipient_binding_id,
        recipient_binding_version
    ),

    CHECK (recipient_binding_version > 0),
    CHECK (lease_generation >= 0),
    CHECK (row_version >= 0),

    CHECK (channel IN ('EMAIL', 'SMS', 'PUSH')),

    CHECK (dispatch_state IN (
        'READY',
        'LEASED',
        'RETRY_WAIT',
        'UNKNOWN_OUTCOME',
        'ACCEPTED',
        'FAILED',
        'CANCELLED'
    )),

    CHECK (delivery_state IN (
        'UNKNOWN',
        'DELIVERED',
        'UNDELIVERABLE'
    )),

    CHECK (
        (dispatch_state = 'LEASED'
            AND lease_owner IS NOT NULL
            AND lease_until IS NOT NULL)
        OR
        (dispatch_state <> 'LEASED'
            AND lease_owner IS NULL
            AND lease_until IS NULL)
    ),

    CHECK (
        send_not_after IS NULL
        OR send_not_after > created_at
    )
);
```

The example restricts to three channels for clarity; the real list must follow product policy. `purpose` must also be controlled via an enum, lookup table, or corresponding constraint.

In the full schema, foreign keys and scope checks must ensure the account, event, transaction, and recipient snapshot belong to the exact tenant and account. Merely storing UUIDs side by side does not create that guarantee.

The unique key illustrates the rule "one notification per event, purpose, channel, and recipient version." If the product has different requirements, define the corresponding business key. Do not randomize `eventId` on every retry to bypass deduplication.

`sendNotAfter` is the policy deadline to initiate a send, not proof that a token remains valid when the recipient opens the message. This limit must also be checked at dispatch time.

## 7. Each Send Attempt Is a Separate Record

One notification can have multiple attempts:

```text
NotificationAttempt
  tenantId
  notificationId
  attemptId
  attemptNumber
  leaseGeneration
  startedAt
  finishedAt
  outcome
  providerMessageRef
  sanitizedErrorCode
```

A unique constraint can be placed on `tenantId + notificationId + attemptNumber` along with a foreign key to the notification.

`outcome` should distinguish at least:

- Accepted.
- Temporarily rejected and known for sure not accepted.
- Permanently rejected.
- Unknown outcome due to timeout or connection loss.

Do not store raw provider errors without filtering. An error message may contain the recipient address, URL, or sent payload.

Attempt count is operational delivery metadata, not the code entry error count. Email retries must not reset challenge attempt limits.

## 8. Binding Notifications to Business Changes with an Outbox

A common mistake:

```text
Save account change
Call provider to send notification
```

If the process stops after the first step, the change occurred but the notification is lost. Reversing the order does not solve it either: a message could be sent even though the final change rolled back.

One design approach is writing within the same database transaction:

```text
BEGIN
  Apply permitted business change
  Record account event
  Create required recovery notifications
  Create outbox record referencing notification
COMMIT
```

After commit, the dispatcher reads the outbox and hands work to delivery workers. The outbox does not need to hold raw tokens; it can hold just the notification identifier and minimal orchestration info.

[AWS Prescriptive Guidance on Transactional Outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) explains solving dual-write failures between the database and messaging system, while noting that consumers must handle duplicate messages.

A usable design:

```text
NotificationOutbox
  tenantId
  outboxId
  notificationId
  createdAt
  publishedAt
```

Distinguish the outbox's `publishedAt` from the notification's `ACCEPTED`. Pushing a job onto a queue does not mean the email provider received the send request.

An outbox guarantees the intent is saved together with the change within the database transaction scope. It does not create an atomic transaction spanning external providers.

If policy requires a notification condition before allowing the next step, that condition must be explicitly modeled. Do not mark the condition satisfied merely because an outbox record exists.

## 9. Workers, Leases, and Unknown Outcomes

### 9.1. Time-Bounded Processing Leases

A worker must claim a notification via an atomic operation matching eligible state and timing, and write:

```text
dispatchState = LEASED
leaseOwner = current worker
leaseUntil = processing lease deadline
leaseGeneration = newly incremented value
```

Then commit the claim before making network calls, rather than holding database locks while waiting on the provider.

When writing the outcome, the worker must match the exact lease generation. A stale worker must not overwrite the outcome of a newer processing turn.

However, the generation number only protects internal updates. It does not prevent the provider from receiving two requests if an old worker is still making a network call after its lease expired.

### 9.2. Timeout Is Not Rejection

If a worker hits a timeout after sending a request, the provider may have already accepted the message. Immediately flipping back to `READY` and sending again can cause duplicates.

Handling depends on the provider contract:

- Use the same stable idempotency key if the service supports it under suitable conditions.
- Query by a reference ID supported by the provider.
- Wait for reconcilable callbacks.
- Move to `UNKNOWN_OUTCOME` and apply reconciliation policy if the outcome remains unknown.

Do not claim "exactly once" simply because a table has a unique key. Internal constraints do not control all side effects in external systems.

Expired leases must also be handled alongside attempt states. Unless it can be proven the previous attempt never sent, handle the possibility of an unknown outcome rather than always resending.

### 9.3. Retries Preserve Notification Semantics

A transport retry must preserve:

- Notification identity and appropriate deduplication key.
- Recipient destination per the locked decision.
- Purpose and content version.
- Corresponding challenge or token if still permitted for use.

Delivery workers must not generate new codes, extend tokens, or switch to a different address to "rescue" a failed notification.

Before sending a challenge, check send deadlines and validity per policy. An alert about an event that already occurred may still need to be sent after the related token expires; therefore, do not apply a single expiration rule to every purpose.

Cancelling an unsent notification does not revoke an email already accepted by the provider. Token revocation is a separate responsibility of the recovery mechanism.

## 10. Callbacks, Receipts, and Event Ordering

Providers may send duplicate, delayed, or out-of-order callbacks.

A receipt table can record:

```text
ProviderReceipt
  providerAccountId
  providerEventId
  providerMessageRef
  receivedAt
  occurredAt
  mappedDeliveryState
```

Callback authenticity must be verified per provider mechanism, duplicate processing prevented using appropriate event identifiers, and correlated against send records known to the system.

Do not directly trust `accountId` or `tenantId` inside an unverified payload. Account linkage must go through stored correlation data and configured provider scope.

Nor should all updates be ordered solely by callback arrival time. An older event should not unconditionally downgrade a newer state. Merge rules must be based on event type and the real semantics of each channel.

Delivery receipts must not directly invoke recovery completion operations. Upon receiving "delivered," the system only updates the transport evidence it actually has.

## 11. Protecting Secrets, Preventing Enumeration, and Abuse Control

Notifications often combine account info, recipient addresses, and highly sensitive content. Separation is needed:

| Data | Handling |
| --- | --- |
| Token or one-time code | Limit where it appears, protect when stored for transport, never log |
| Full recipient address | Protect via access control and retention periods |
| Public template content | Version-controlled, not treated as secret |
| Message rendering context | Contain only necessary data or protected references |
| Operational error codes | Normalized and stripped of sensitive data |
| UI response DTO | Expose only information matching verification level |

Do not return storage entities directly as JSON. Snapshot fields, provider references, or content with tokens must not appear simply because the frontend asks for delivery status.

[OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) recommends consistent responses for existing and non-existing accounts. Public APIs must not break that principle with a side endpoint revealing whether a message was created or delivered for a given account.

Sending limits must apply to new requests and retries within appropriate scopes. Do not allow clients to request unlimited alert messages to a victim, nor allow internal retries to exceed overall transport budgets.

For critical security alerts, anti-abuse policies must avoid losing track of independent events. Coalescing alerts, switching channels, or operational handling must follow clear rules without deleting source events merely to reduce email volume.

## 12. Observability and Retention

Metrics can track the age of pending notifications, count of unknown outcomes, provider rejection rates, and latency from event to acceptance.

Metrics must be named accurately. "Provider acceptance rate" should not be reported as "rate of users alerted."

Logs should use notification, event, and attempt identifiers. Do not log full email bodies or full addresses on every log line for search convenience.

Sensitive data used to render challenges may need to be purged earlier than operational metadata. When purging, account for retry limits and reconciliation; do not keep tokens indefinitely merely because a notification lacks a final callback.

If a notification fails after an account change has committed, handle it per incident policy or allowed alternate channels. Do not automatically revert a password or MFA change solely from an email delivery failure.

## 13. Progression Example

An account completes a valid MFA recovery workflow. In the same transaction, the system records the change event, creates notifications to policy-required destinations, and writes to the outbox.

A worker picks up an email notification, but the provider call times out. The attempt is recorded as unknown outcome; the notification is not recreated with another random identifier.

Later, a valid callback reports the provider accepted and delivered the email. The system correlates the exact notification, updates the delivery result, and retains the prior attempt history. It does not treat the callback as an additional MFA verification step.

Another notification over the push channel fails permanently. That state is tracked separately and handled per policy. It does not make the delivered email a failure, nor does it automatically reverse the recovery transaction.

The model now answers which notifications were requested, which destination was chosen, how delivery was attempted, and how much is known for certain about the outcome. Those answers enable operating recovery mechanisms safely without conflating notifications with account access permissions.
