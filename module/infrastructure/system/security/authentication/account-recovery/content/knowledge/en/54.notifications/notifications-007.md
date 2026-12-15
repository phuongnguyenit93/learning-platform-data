# Notification delivery status

## 1. What does delivery status tell us?

In account recovery, the system may send verification codes, recovery links, MFA change alerts, new passkey registration notices, or confirmations of lost-device revocation. Each notification type has a different purpose and deadline.

An email-send call returning success indicates only one milestone in the delivery process. It does not prove the message reached the user's inbox, the user read it, or the account owner approved the action.

**Notification delivery status** is the set of states and evidence helping the system answer: was a send intent created, was it submitted to the provider, did the provider accept it, what delivery evidence exists, and what handling remains?

For recovery after losing a password, MFA, passkey, or authentication device, maintain three boundaries:

- Delivery status describes the journey of the notification.
- Verification status describes identity evidence or method control.
- Recovery status describes security-change privileges and progress.

Never use a `DELIVERED` callback to automatically transition recovery to `VERIFIED` or `COMPLETED`. Notification channels can be compromised, and a delivered message may still go unnoticed by the user.

## 2. Levels of evidence in the sending process

A word like “sent” is often overloaded with multiple meanings. Define terms precisely before designing APIs and screens.

| Milestone | What is known | What cannot be concluded |
| --- | --- | --- |
| `CREATED` | Send intent durably persisted | A worker has processed it |
| `QUEUED` | Job waiting for processing | Provider received it |
| `SUBMITTING` | Worker is calling the sending service | Call created an external notification |
| `PROVIDER_ACCEPTED` | Provider confirmed request acceptance | Delivered to destination |
| `DELIVERY_REPORTED` | Delivery evidence exists per channel definition | Rightful account owner read it |
| `DELIVERY_FAILED` | Failure evidence exists for that send attempt | Every other channel failed |
| `UNKNOWN` | Outcome undetermined | Definitely not sent or definitely sent |
| `EXPIRED` | Time window to initiate sending elapsed | An already-submitted copy cannot arrive late |
| `SUPPRESSED` | Sending blocked by policy or provider suppression | Controls can be bypassed to send via an arbitrary channel |

The names above are an illustrative internal model, not a universal state set shared by all providers.

Amazon SES defines the Delivery event at the time the email is handed off to the recipient's mail server. Therefore, a UI based on this evidence should say “recipient mail server accepted it,” rather than claiming the user viewed the message. See [Amazon SES event structure](https://docs.aws.amazon.com/ses/latest/dg/event-publishing-retrieving-sns-contents.html#event-publishing-retrieving-sns-contents-delivery).

Twilio distinguishes submission and delivery milestones; some channels also support read receipts. Initial status may also appear in the API response without generating a separate callback. Adapters must store the initial response and interpret callbacks accurately per channel. See [Outbound Message Status in Status Callbacks](https://www.twilio.com/docs/messaging/guides/outbound-message-status-in-status-callbacks).

## 3. Separating notifications, targets, attempts, and observations

A single `notification.status` column is usually insufficient when one notification goes out over multiple channels or undergoes retries.

Four objects should be distinguished:

1. **Notification:** business notification, e.g., “MFA was changed after recovery R.”
2. **Delivery target:** a policy-permitted destination and channel.
3. **Delivery attempt:** an individual send try with its own identifier.
4. **Delivery observation:** an observed event from an API response, callback, or reconciliation job.

Example:

```text
Notification N1: MFA change alert
  Target T1: registered email
    Attempt A1: provider accepted, later reported delivered
  Target T2: push to another trusted device
    Attempt A2: endpoint no longer valid
```

Notification N1 has a partial outcome. Do not overwrite the whole notification to `FAILED` just because push failed, or to “all received” just because email reported delivery.

Targets must be bound to contact info versions. If a user changes email while an alert sits in the queue, the worker should not blindly fetch the latest email and accidentally send the change alert to the very address added by an attacker.

One approach is storing a reference to the destination snapshot decided when creating the notification. Before sending, still check whether that destination was marked unsafe, revoked, or suppressed. Never automatically restore an old address already determined to be compromised.

## 4. Illustrative data model

```json
{
  "notificationId": "n-701",
  "tenantId": "tenant-demo",
  "accountRef": "account-internal-42",
  "securityEventId": "factor-change-903",
  "purpose": "FACTOR_CHANGED_ALERT",
  "createdAt": "2026-11-24T03:00:00Z",
  "recipientPolicyVersion": "policy-7",
  "targets": [
    {
      "targetId": "target-email-1",
      "channel": "EMAIL",
      "contactVersion": 12,
      "destinationRef": "protected-contact-snapshot-12",
      "sendNotAfter": "2026-11-24T03:10:00Z",
      "attempts": [
        {
          "attemptId": "attempt-1",
          "submissionState": "PROVIDER_ACCEPTED",
          "providerAccountRef": "provider-account-a",
          "providerMessageId": "provider-message-88",
          "submittedAt": "2026-11-24T03:00:02Z",
          "acceptedAt": "2026-11-24T03:00:03Z",
          "lastObservationAt": null
        }
      ],
      "deliveryEvidence": "PENDING",
      "attentionState": "NONE"
    }
  ]
}
```

Identifiers and deadlines in the example illustrate structure only. Actual send windows depend on notification type and risk policy.

Fields with special significance:

| Field | Purpose |
| --- | --- |
| `securityEventId` | Links the notification to the exact recorded security event |
| `contactVersion` | Identifies which version of contact information the target belongs to |
| `attemptId` | Distinguishes retries and separate send attempts |
| `providerAccountRef` | Prevents colliding message IDs across provider accounts or tenants |
| `sendNotAfter` | Blocks initiating a send too late |
| `deliveryEvidence` | Expresses currently held delivery evidence |
| `attentionState` | Indicates whether reconciliation, channel switching, or operational handling is needed |

Do not embed passwords, plaintext OTPs, recovery tokens, TOTP secret keys, or full URLs containing bearer tokens into status tables, logs, or metadata passed to providers. Secret data used to render content must be protected and retained under a separate lifecycle.

## 5. Processing state and delivery evidence are two different axes

A send job may have timed out for internal processing yet still receive a successful delivery callback afterward. If the model allows only a single final label, the system easily loses information.

Separate:

- **Submission state:** how far the job has progressed toward submitting to the provider.
- **Delivery evidence:** what the provider has reported about the outcome.
- **Attention state:** what action the system still needs to take.

Example:

```text
submissionState = PROVIDER_ACCEPTED
deliveryEvidence = UNKNOWN
attentionState = RECONCILE_REQUIRED
```

This means the provider accepted it, but the system lacks sufficient delivery information. It does not equate to a failed send that can be immediately retried.

A simple internal processing flow:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> QUEUED
    QUEUED --> SUBMITTING
    QUEUED --> EXPIRED: Past send deadline
    QUEUED --> CANCELLED: Canceled before send
    SUBMITTING --> PROVIDER_ACCEPTED: Confirmed accepted
    SUBMITTING --> REJECTED: Explicit rejection
    SUBMITTING --> UNKNOWN: Timeout or connection lost
    UNKNOWN --> PROVIDER_ACCEPTED: Reconciliation confirms
    UNKNOWN --> REJECTED: Reconciliation confirms not created
```

This is the state machine of the submission step, not yet including every transport state of individual providers. After `PROVIDER_ACCEPTED`, a separate sequence of delivery events is recorded.

Canceling a job still in the queue can prevent sending. Canceling after provider acceptance does not guarantee an email or SMS can be recalled. Even if a notification arrives late, any token or recovery privilege inside must still be checked by the server against current state.

## 6. Persisting send intent alongside security events

Suppose the system successfully replaced MFA, but the process crashed before enqueueing the alert. Without a durable record, the account owner might never be notified.

One implementation saves the event and send intent in the same transaction:

```text
BEGIN
    apply verified security change
    write security event
    write notification intent with stable identifier
    write outbox job
COMMIT

Worker after commit:
    claim job with appropriate lease
    check purpose, destination, and send deadline
    create or retrieve delivery attempt
    call provider
    persist response and provider message ID
```

The outbox makes the send intent durable, but does not automatically create an exactly-once delivery guarantee to the provider. A worker can crash after the external party accepts the request but before saving the response.

Leases prevent multiple workers from concurrently processing the same job under normal conditions. When a lease expires, the new worker must still account for the possibility that the prior call already created a notification. A new lease is not proof that no email or SMS was sent.

If the provider offers an appropriate idempotency key, use a stable identifier for the same send and check the API's guarantee scope. Do not assume every email or SMS service supports idempotency.

## 7. Timeouts and retries: do not infer “not sent”

A scenario prone to duplicate sends:

```text
1. Worker calls SMS send API.
2. Provider creates message.
3. Response is lost.
4. Worker records timeout.
5. Worker creates another attempt and sends an extra SMS.
```

At step 4, the accurate outcome is `UNKNOWN`. Jumping immediately to “definitely failed” masks the risk of duplicate sending.

Handling depends on integration capabilities:

| Known condition | Handling |
| --- | --- |
| Provider explicitly rejects before creating message | May consider retry depending on error type |
| Message ID exists without final outcome | Query or wait for events for that exact message |
| Timeout, but API supports idempotency | Retry with same identifier per provider contract |
| Timeout, no message ID and no idempotency | Reconcile via supported mechanism; if still ambiguous, keep UNKNOWN and apply bounded policy |
| Evidence of permanent destination failure | Stop resending to same target until a valid change occurs |
| Token or send deadline expired | Stop sending stale challenge; do not extend privileges to match queue delays |

Retries should include backoff, jitter, an attempt cap, and an absolute deadline. For errors with a `Retry-After` directive, interpret per the API contract.

Verification code messages and security alerts behave differently. An expired challenge should not be re-sent as if still valid. An “MFA changed” alert may still need late delivery with the accurate event timestamp, depending on policy. Do not use the same TTL for every content type.

If the user requests resending a code, reusing or replacing the challenge is a recovery protocol decision. Creating an extra send attempt must never implicitly generate a new code, extend validity, or resurrect a consumed code.

## 8. Callbacks are input data that must be authenticated

A public callback endpoint can be invoked by an attacker. Simply parsing JSON and updating `DELIVERED` lets outsiders forge delivery evidence.

The processing sequence should include:

1. Limit request size and format.
2. Verify authenticity using the provider's exact mechanism.
3. Check expected environment, provider account, subscription, or topic.
4. Normalize the event and resolve the attempt via stored message ID.
5. Persist the event durably using deduplication.
6. Update status projections inside a transaction.
7. Return the callback-contract response only after persistence is assured.

For Amazon SNS, documentation requires verifying the signature before processing, checking the certificate source, and rejecting unexpected `TopicArn` values. Never fetch an arbitrary certificate URL from the payload and treat it as trusted. See [Verifying the signatures of Amazon SNS messages](https://docs.aws.amazon.com/sns/latest/dg/sns-verify-signature-of-message.html).

Do not take `tenantId`, `accountId`, or state-modification authority from a field that a client could arbitrarily place in initial send metadata. Map callbacks to server-created attempts within the exact provider account and environment scope.

Callbacks may arrive before the worker finishes saving the API response. In that case, save into a verified-event inbox and reconcile later. Do not drop events merely because the attempt is not yet found; equally, never create a new account or recovery request from a callback.

```text
onCallback(httpRequest):
    verifiedEnvelope = providerAdapter.verify(httpRequest)
    event = providerAdapter.normalize(verifiedEnvelope)

    transaction:
        inserted = insertInboxEventIfAbsent(
            providerScope = event.providerScope,
            eventIdentity = event.stableIdentity,
            payload = event.safeFields
        )

        if not inserted:
            return ALREADY_RECORDED

        attempt = findOwnedAttempt(
            event.providerScope,
            event.providerMessageId,
            event.recipientIdentity
        )

        if attempt is missing:
            markInboxForReconciliation(event)
        else:
            appendObservation(attempt, event)
            recomputeDeliveryEvidence(attempt)
            scheduleRequiredFollowUpOnce(attempt)

    return CALLBACK_ACCEPTED
```

`CALLBACK_ACCEPTED` only confirms the callback was received and stored. It does not mean the notification was delivered.

## 9. Duplicate, out-of-order, and conflicting events

Do not design reducers assuming callbacks arrive exactly once and in order.

### Duplicate events

Prefer stable event IDs within provider-defined scope. Without an ID, build a deduplication key from meaningful fields per provider contract. Timestamps alone are usually insufficient because multiple valid events can share a timestamp.

Beyond inbox deduplication, side effects such as raising operational alerts or scheduling fallbacks also need stable identifiers. Two equivalent callbacks must not spawn two new send chains.

Amazon SES notes that when multiple methods are configured to receive bounces or complaints, the same event can arrive via multiple paths. This is a practical reason to design idempotent ingestion. See [Setting up event notifications for Amazon SES](https://docs.aws.amazon.com/ses/latest/dg/monitor-sending-activity-using-notifications.html).

### Out-of-order events

If delivery evidence already exists, an old callback reporting only `QUEUED` must not regress status to “pending send.”

Store both the time the provider recorded the event and the time the system ingested it. These two timestamps serve different purposes; do not sort solely by callback arrival time at the server.

### Conflicting events

Do not use a global ranking table such as:

```text
QUEUED < SENT < DELIVERED < FAILED
```

`FAILED` is not always “higher priority” than `DELIVERED`. It may belong to a different attempt, a different recipient, or an adapter-specific meaning.

Keep the observation history and apply rules per provider, channel, recipient, and attempt. If two pieces of evidence cannot be reconciled under the integration contract, flag for reconciliation instead of silently picking whichever label arrived later.

Complaints, opens, or clicks should also not be forced into a single delivery outcome. They are distinct observation types that may require separate actions.

## 10. Status aggregation and channel-switching decisions

Notification-level status is the result of an aggregation policy, not simply picking the last attempt's label.

Example:

```text
N1:
    email: DELIVERY_REPORTED
    push: DELIVERY_FAILED

summary:
    coverage = PARTIAL
    requiredTargetCoverage = NOT_MET
    attention = ALTERNATE_CHANNEL_REVIEW
```

Policy may require at least one trusted channel with delivery evidence, or require handling all designated targets. Conditions should be stored or versioned so outcomes remain explainable later.

Channel switching must preserve security limits:

- Use only destinations established and sufficiently trusted for that purpose.
- Do not send recovery codes to a newly entered phone number just because the old email bounced.
- Do not let delivery failures automatically lower identity verification requirements.
- Do not let failing channels trigger each other into a send loop.
- Maintain send budgets and deadlines for the entire notification, not just individual attempts.
- Consider compromised-target status, suppressions, and provider limits before sending.

If no valid channels remain, record an intervention request or route the user into an approved recovery branch. A failing messaging system does not create permission to bypass MFA.

For alerts after a committed security change, delivery failure does not automatically restore old credentials or re-enable revoked devices. Responses must be defined in incident-handling policy rather than turning an email failure into a reverse security change.

## 11. Notification deadlines vs. recovery-privilege deadlines

At least three time dimensions can coexist:

| Time | Controls |
| --- | --- |
| `sendNotAfter` | Whether the system is still permitted to initiate sending this content |
| Challenge or recovery grant expiration | Whether the recipient may still use that code or privilege |
| Delivery-evidence wait deadline | When to reconcile or report undetermined status |

For example, a token expires at 10:10, the provider accepts the message at 10:09, and delivers at 10:12. The system can accurately record delivery evidence at 10:12, yet the token remains expired since 10:10.

Do not extend token expiration because an email arrived late. Do not create a new grant because a callback succeeded. Do not treat `DELIVERY_REPORTED` as proof that recovery is on the right generation.

When a new challenge supersedes an old challenge, callbacks for the old send remain useful for delivery history. They must not alter the validity of the new challenge or reopen the old challenge.

Similarly, when recovery has been canceled, a previously sent email may still arrive. The server must check recovery state when the user actually executes the action.

## 12. Displaying status without leaking accounts

A public API for “forgot password” must avoid disclosing whether an account exists or which channels it uses. Detailed provider status should not be returned directly to someone who knows only an email or username.

Example public message:

> If the information matches an account, the system will process the request and send instructions via a registered method.

For a session already authorized to view progress, the UI may display:

- “Request is queued to send.”
- “Provider accepted the request.”
- “Delivery outcome not yet determined.”
- “Unable to deliver to this method. Please select another registered recovery method.”

Display only masked destinations necessary for the action. Do not let polling endpoints become a tool for bulk-checking others' emails, phone numbers, or MFA status.

Never state “account owner confirmed” based on read receipts, opens, or clicks. Only a designed verification flow may produce corresponding evidence.

Operations screens need tenant-scoped authorization, access auditing, and masking of sensitive information. Raw provider responses or callbacks may contain recipient addresses, device info, or personal data; do not expose them wholesale in user error messages.

## 13. Operational monitoring and data retention

Useful metrics include:

- Age of notifications still in the queue.
- Count of attempts in `UNKNOWN` beyond the reconciliation window.
- Rejection rate at submission time.
- Rate of delivery evidence per channel.
- Bounce, suppression, and invalid-endpoint rates.
- Callback latency and duplicate event counts.
- Count of notifications failing policy channel requirements.

Each rate needs a clear denominator. “Delivery rate of provider-accepted attempts” differs from “rate of business notifications meeting requirements across all mandatory targets.” Combining them easily creates a healthy-looking dashboard while critical alerts are still missed.

Analyze by notification-creation cohort to avoid comparing a batch that had ample time to receive callbacks against one just sent. Do not convert unresolved attempts into definite failures just to simplify reporting.

Logs should favor notification ID, attempt ID, provider scope, normalized error codes, and timestamps. Limit retention periods and read permissions for recipient address data. Never use full emails or recovery tokens as metric labels.

Notifications landing in a dead-letter queue remain unresolved work. A person or proper reconciliation workflow is required; moving queues does not produce a successful delivery outcome.

## 14. End-to-end scenario

A user loses an MFA device and completes a valid recovery workflow. The system replaces the MFA method and creates alert N1 to a registered email and another trusted device.

```text
10:00:00  MFA replaced and notification intent persisted in the same commit.
10:00:02  Email attempt A1 calls provider; response is lost.
10:00:03  A1 recorded as UNKNOWN; no immediate duplicate send.
10:00:04  Push A2 reports invalid endpoint.
10:00:06  Authenticated email callback reports delivery.
10:00:07  Inbox reconciles A1, stores DELIVERY_REPORTED evidence.
10:00:08  Summary records PARTIAL; push requires policy handling.
```

Valid conclusions:

1. The MFA-change event occurred per the initial security transaction.
2. A1 initially had an ambiguous submission outcome, then obtained delivery evidence.
3. A2 failed on a separate target.
4. No additional MFA change is needed when the callback arrives.
5. It cannot be asserted that the account owner read or consented solely from the delivery report.
6. If the user reports an unauthorized change, an incident-handling workflow with separate verification and session controls is required.

Good delivery-status design helps the system know precisely what evidence exists, what remains unknown, and what next step to take. In account recovery, that precision protects both availability and authorization boundaries.
