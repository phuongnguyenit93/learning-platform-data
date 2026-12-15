# Recovery email bounce handling

## 1. Why does bounce handling need special care in account recovery?

**Bounce** is information indicating that an email failed to be delivered at some step of the mail transfer process. The error may appear immediately at send time or be reported later after the provider has accepted the email for processing.

For example, Minh forgets his password and requests a recovery link. The Recovery API accepts the request, and the email provider returns a message ID, but the receiving server later rejects the message because the mailbox no longer exists. If the system only stored `sent=true`, Minh will keep waiting, while a resend button may generate more undeliverable messages.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, bounce handling must serve two goals simultaneously: helping users who lost a password, MFA, passkey, or authenticator device find a valid recovery path; and preventing delivery status data from becoming false proof for granting privileges or changing token-receiving channels.

A bounce does not prove the requester is the account owner. Nor does it permit automatically changing the target email, removing MFA, creating a login session, or skipping identity verification. It is a deliverability signal that must be handled within a boundary separate from recovery privileges.

After this lesson, learners need to distinguish temporary failures from terminal delivery failures, design retries aligned with token lifetimes, handle duplicate or out-of-order events, and manage contact channel states without wrongly locking out users.

## 2. Distinguishing milestones in the email delivery process

```text
Recovery request accepted
  -> Send job durably persisted
  -> Provider accepts message
  -> Receiving server accepts or rejects email
  -> Mailbox and filters process further
  -> Recipient may read and use link
```

Each milestone provides a different level of information:

| Signal | What can be concluded | What cannot be concluded yet |
|---|---|---|
| Recovery API returns acceptance | The system accepted input per the API contract | The account exists or the message was delivered |
| Job exists in outbox | Send intent was saved for processing | The provider received the message |
| Provider accepts | The provider accepted the job or message per their contract | The email is in the user's inbox |
| `deferred` or equivalent | Delivery is currently delayed | The message definitely failed or the app must send another copy now |
| `delivered` per provider event | Reached the delivery milestone defined by the provider, usually receiving server acceptance | A real person read the email or controls the account |
| Terminal bounce | The corresponding delivery failed per currently available info | All other sends will fail, the address is definitely wrong, or the user is not the account owner |

Not receiving a bounce does not equal successful delivery. Not receiving a `delivered` event does not automatically prove failure either; callbacks can arrive late or be lost. Keep an **unknown** state instead of guessing the outcome.

Emails routed to spam, quarantined internally, or unseen by the user may not generate bounces. Diagnosis must rely on the right kind of signal.

## 3. Classifying failures by cause and responsible party

### 3.1. Soft bounce and hard bounce

**Soft bounce** usually indicates a temporary failure, such as an unavailable receiving server or temporary mailbox resource limits. **Hard bounce** usually indicates a failure the provider considers terminal and will not automatically retry for that delivery, such as a non-existent recipient.

Names and classifications can differ across providers. The system needs to normalize into an internal model while preserving source codes needed for investigation. Do not infer "address does not exist" solely from a `hard` label without examining the reason.

### 3.2. SMTP codes are not conclusions about identity

`4xx`-class SMTP responses typically indicate temporary failures and `5xx`-class responses indicate permanent failures for the corresponding operation. However, permanent failures can stem from policy, sender configuration, or message content, not just a wrong recipient address.

| Cause group | Example | Handling approach |
|---|---|---|
| Non-existent recipient | Error explicitly stating invalid mailbox | Stop retrying same address for that delivery; consider suppression based on evidence and scope |
| Full mailbox or temporary resource shortage | Receiving server reports quota limit | Apply provider's temporary policy; bounded retry if still within token lifetime |
| Receiving server temporary error or delay | Temporary connection failure, greylisting, throttling | Clarify which side is retrying; do not create multiple duplicate sends |
| Sender or content rejected | Anti-spam policy, reputation, domain authentication misconfiguration | Investigate sending infrastructure; do not blindly mark all recipient addresses broken |
| Provider blocks before sending | Address on suppression list or sending policy violation | Identify block scope and permitted remediation process; do not evade by switching providers |
| Send API call times out | Unknown whether the provider received the message | Keep unknown result and reconcile/idempotency if supported |
| Spam complaint | Recipient reports spam | Handle as a separate policy and abuse signal, not lumped into non-existent mailbox |

Detailed codes and diagnostic text must be interpreted per the sending system and receiving server contracts. Do not use a single keyword match like `blocked` to automatically alter account security state.

## 4. Separating three types of state

A design should separate **recovery privilege**, **delivery attempt**, and **contact channel usability**.

```text
RecoveryChallenge
  challengeId
  accountId
  purpose
  tokenDigest
  contactId
  contactVersion
  expiresAt
  consumedAt
  revokedAt

EmailDeliveryAttempt
  attemptId
  recoveryRequestId
  challengeId
  contactId
  contactVersion
  providerAccountId
  providerMessageId
  submittedAt
  lastEventAt
  deliveryOutcome
  normalizedFailureCategory
  nextRetryAt

ContactDeliveryHealth
  contactId
  contactVersion
  suppressionScope
  state
  evidenceReference
  updatedAt
```

`deliveryOutcome` describes a delivery attempt; it does not grant or revoke password reset privileges. `ContactDeliveryHealth` describes conditions for future sends; it does not replace address verification history. A `verifiedAt` field recorded in the past should not be interpreted as "always deliverable", and a new bounce cannot erase historical events that occurred.

An address may have been verified yet currently be unable to receive mail. Conversely, a successful delivery event does not verify that the person currently requesting recovery controls that address.

Each delivery must bind to the exact channel version. Late events for an old address must not corrupt the state of a new email that the user just changed and verified.

## 5. Receiving webhooks or bounce notifications securely

### 5.1. Authenticate before mutating state

If an attacker can spoof bounce events, they can stop the system from sending emails to real users. Delivery callbacks are therefore a security input, not just statistical data.

The ingestion workflow should:

1. Bound size and validate input structure.
2. Authenticate the source per the provider's mechanism, such as signatures over raw body and relevant headers.
3. Check timestamps, event identifiers, and anti-replay mechanisms per integration contract.
4. Match the provider account, tenant, message ID, and recipient against stored delivery attempts.
5. Persist the event durably and process idempotently before updating derived state.

Do not simply trust `recipient`, `accountId`, or `challengeId` inside the payload. They must match relationships created by the system when sending. Message IDs must also be scoped to the appropriate provider/sending account, never assumed unique across all integrations.

If the authentication mechanism requires keys or certificates, their source must be controlled. Never fetch arbitrary URLs supplied in the payload to "verify" a signature. Key rotation, verification, and time limits must follow the actual integration.

A manually forwarded failure email or one with a mail-system-looking sender does not automatically carry the trust of an authenticated webhook. For SMTP/DSN bounces, separate ingestion, correlation, and source evaluation mechanisms are needed; never treat any incoming mail titled "delivery failed" as authority to block an account channel.

### 5.2. Persist durably before acknowledging

Webhooks may be sent multiple times if the provider does not receive a success response. Enforce a unique constraint by event identifier within the integration scope. If the system already persisted it successfully, duplicate deliveries can be acknowledged without re-applying side effects.

If the event could not be persisted, do not return success and drop data assuming the callback will not need processing later. Error responses and retries must match the provider contract; also monitor unauthenticated, uncorrelated, and unprocessable events.

Pseudocode:

```text
event = verifyAndParse(rawBody, headers, configuredProvider)
attempt = findAttempt(
    configuredProvider.account,
    event.messageId,
    event.recipientReference
)

require attempt exists and matches the expected recipient/version

BEGIN TRANSACTION
  insert event if not already recorded
  if this is a duplicate:
      do not repeat state changes or notifications
  else:
      derive outcome for this attempt from trusted evidence
      update contact delivery health only when policy permits
      schedule permitted work through outbox if needed
COMMIT

acknowledge durable receipt
```

This pseudocode illustrates processing boundaries. Recipient data in events still needs minimization and protection at rest; authenticating a callback does not make that data public information.

## 6. Handling duplicate and out-of-order events

Do not apply a "last event wins" rule in every situation. A late `deferred` must not pull an attempt that already has a terminal outcome back into a pending state. Similarly, a success event for send A must not overwrite a bounce for send B merely because they belong to the same account.

Keep event history per attempt and compute derived state according to defined rules. Distinguish provider event time, system receipt time, and sequence numbers if provided by the provider. Never assume timestamps across sources give a perfect ordering.

Some conditions may require extra evaluation rather than forcing everything into a single state. For example, a provider reports `delivered` and later information indicates nondelivery at a subsequent hop. The system must understand that event's definition and record evidence rather than ignoring the bounce or concluding the user read the email.

| Received event | Current condition | Required decision |
|---|---|---|
| Same event ID delivered again | Event already recorded | Do not increment errors, trigger alerts, or retry a second time |
| `deferred` arrives after terminal outcome | Same attempt | Preserve history; do not reopen retries |
| Bounce of old email | Contact version increased | Update only the old attempt; do not block the new email |
| Callback mismatches message ID | No corresponding attempt | Quarantine for reconciliation; do not modify account by email in payload |
| Two seemingly conflicting outcomes | Same attempt | Apply integration rules and reconcile; do not guess from arrival order |

## 7. Retries aligned with token expiration and job ownership

### 7.1. Clarify which side is retrying

If the provider already accepted the email and is retrying SMTP after a temporary error, the application usually does not need to send another message every time it receives `deferred`. Two independent retry layers can produce multiple token-bearing emails, raise costs, and confuse users about which email still works.

Clearly define:

- How failures before provider job acceptance are handled by the application.
- Once accepted, how retry timing and limits are managed by the provider.
- Which events confirm delivery has concluded so the application can consider next steps.
- How uncertain timeout outcomes are reconciled or deduplicated.

Idempotency keys, when supported, must bind to a single send job. Never assume an "exactly-once delivery" mechanism exists merely because the application attaches a request ID.

### 7.2. Do not send a secret about to expire

Retries must consider both attempt count and remaining challenge time:

```text
nextAttemptAt = serverNow + boundedBackoffWithJitter(attemptCount)
latestUsefulSendAt = challenge.expiresAt - minimumUsefulLifetime

retryAllowed =
    failure is classified as retryable
    and application is responsible for retry
    and attemptCount < configuredLimit
    and nextAttemptAt < latestUsefulSendAt
    and challenge is not consumed or revoked
    and contact version is still eligible
    and contact is not suppressed for this send
```

`minimumUsefulLifetime` is the window the product wants left for the recipient to act after sending, not a guarantee the email arrives within that window. Its value must reflect token lifetime, delivery latency, and desired experience; no single number fits every service.

If insufficient time remains, stop retrying that challenge and let the user initiate a new request per policy. Never extend `expiresAt` merely because an email was delayed, and never let a send worker auto-issue a new token with broader privileges.

Retrying the same job requires a consistent token policy. If reusing the issued token, the secret material needed for sending must be protected, such as an encrypted time-limited payload in the outbox. If issuing a replacement challenge, that is a separate privilege-granting decision with strict limits and clear invalidation rules.

### 7.3. Prevent infinite and thundering-herd retries

Bounded backoff with jitter, per-recipient budgets, and service-wide limits help prevent load spikes when receiving servers or providers experience outages. Exhausting budget must lead to a terminal state or operational handling, not pushing a loop into a dead-letter queue and endlessly re-sending.

Never hop providers continuously to evade suppression or receiving-server policies. Failover should only occur under a defined operational plan with the same authorization, destination, data, and anti-abuse controls.

## 8. Suppression: stopping sends within the right scope without wrongly locking accounts

**Suppression** is proactively refraining from sending to a destination within a defined scope based on delivery evidence or policy. It can be managed by the application, the provider, or both.

Record the reason, scope, and review conditions clearly. Scope may depend on address/channel, channel version, tenant, provider sending account, or message type. Providers may enforce broader scopes than the local model; the application must recognize this rather than assuming clearing a local database flag restores deliverability.

| Evidence | Potentially appropriate response | Response to avoid |
|---|---|---|
| Non-existent recipient confirmed from trusted source | Stop retries and apply suppression per policy | Deleting account or granting permission to enter an unverified new email |
| A few temporary errors | Reduce frequency, bounded retry, monitor | Permanently blocking the address after a single failure |
| Sender configuration error across many destinations | Operational alert and throttle faulty source | Flagging every recipient mailbox as broken |
| Unauthenticated or uncorrelated event | Quarantine for investigation | Changing account deliverability from the payload |
| Contact changed and verified via workflow | Evaluate delivery state of the new version | Blindly copying old suppression or blindly clearing provider suppression |

Lifting suppression requires valid grounds and proper authorization: fixing system causes, re-verifying the channel through an allowed workflow, or controlled support handling. A public "Resend" click must not automatically clear all send blocks.

If an address is no longer usable, the user may need a linked backup channel or an alternative identity verification workflow. Never divert tokens to a new address entered by the requester merely because the old email bounced.

## 9. Impact on tokens, MFA, and sessions

A bounce is the delivery outcome of an attempt. Policy may halt sends, close the job, or revoke the associated challenge when justified, but must not treat every bounce as an order to revoke all account privileges.

A bounced message does not prove no copy of the token was ever delivered. Prior sends, other copies, or out-of-order delivery events may exist. If revocation is needed, perform it via server-side state and check any recovery grants exchanged from the challenge; never rely on assuming the recipient lacks the token.

Boundaries to maintain:

- Do not mark an email verified by the user from a `delivered` event.
- Do not create sessions or elevate privileges upon a successful delivery callback.
- Do not remove MFA or replace passkeys because a delivery channel failed.
- Do not revoke all login sessions solely from a single bounce not assessed as a security incident.
- Do not mark recovery complete simply because a message was accepted or delivered.

If there are signs of email compromise or unauthorized contact modification, that is an additional security risk assessment. Revoking tokens and sessions must be driven by incident policy, not merely by a delivery label.

## 10. User responses and data protection

### 10.1. Do not expose bounces at unverified steps

The initiation endpoint can return a generic message:

> If the details match, you will receive recovery instructions. If you have not seen the email, please check relevant folders or use the provided support options.

Do not return public fields such as `accountExists`, `recipientInvalid`, `suppressed`, or backup addresses from lookup results. If only real accounts receive an "Email undeliverable" notice, the system has created an account enumeration channel.

An appropriately verified session or authorized support staff may view more details for troubleshooting. However, restrict data by role; provider error notices can contain full addresses, original message content, or infrastructure details.

### 10.2. Bounce payloads can also contain secrets

Delivery failure notices may attach headers or portions of the original email body, including token-bearing URLs. Do not log entire raw payloads or push them into support systems by default.

Separate normalized data used for processing from raw payloads. If raw payloads must be retained for investigation, apply encryption, access controls, retention limits, and data masking. Routine auditing only needs attempt ID, event ID, cause category, and handling decision.

Do not put email addresses, tokens, recovery URLs, or full provider diagnostics into metric labels. Use bounded-cardinality labels such as message type, provider, error category, and environment.

## 11. End-to-end example and operational observability

Minh submits a password reset request. Challenge C1 is issued with a chosen lifetime; attempt A1 is sent to email version V3. The provider accepts the email and retries internally because the receiving server is temporarily busy. Later, the provider reports a non-existent recipient error.

An appropriate handling flow:

1. The Recovery API keeps a generic acknowledgment response; it does not wait for callbacks to decide whether to disclose account existence.
2. The application does not create A2 each time `deferred` arrives because the provider is still handling A1.
3. The final failure webhook is authenticated, correlated to A1/V3, and durably persisted once.
4. A1 transitions to failed per integration rules; V3 is evaluated for suppression based on cause and policy.
5. Duplicate callbacks do not generate extra error counts or extra support tickets.
6. If Minh already changed his email to V4 through an authorized workflow, V3's failure must not block V4.
7. If Minh has no usable channel left, the system offers a verified alternative workflow; it does not arbitrarily send C1 to a new email.

Useful metrics include normalized bounce rate per message/delivery, failure rate by cause category, time from acceptance to delivery outcome, jobs stopped because tokens neared expiration, and uncorrelated callbacks. When computing rates, define the denominator and deduplicate events; recovery HTTP request count does not necessarily equal sent email count.

If bounces spike simultaneously across many receiving domains, inspect infrastructure causes or sender configuration before concluding individual addresses are all bad. Alerts should help pinpoint scope and error type without broadcasting user email lists.

## 12. Scenarios to test and exercise

| Scenario | Behavior to guarantee |
|---|---|
| Send API times out after provider may have accepted | Do not assume unsent; avoid uncontrolled duplicate sends |
| Soft bounce while provider is retrying | Do not create a competing application retry layer |
| Next retry falls near or past token expiration | Stop per time budget; do not auto-extend token |
| Hard bounce due to sender policy | Do not automatically mark recipient non-existent |
| Spoofed webhook or invalid signature | Do not alter account/channel state |
| Same webhook arrives multiple times | Side effects and metrics are not multiplied |
| Bounce for old email arrives after contact change | Do not block the new contact version |
| `deferred` arrives after terminal outcome | Do not re-enter the attempt into the send loop |
| Event mismatches provider account or recipient | Do not update based on email in payload |
| Suppression exists at provider | Do not bypass by clearing only a local flag |
| Bounce payload contains original email and token | Do not leak secrets via logs, APM, or tickets |
| Outsider calls resend repeatedly | Do not clear suppression or get to pick a new token destination |

Exercise: A service receives 500 recovery requests, sends 180 messages, and receives 260 callbacks, including duplicate and temporary callbacks. Meanwhile, a user changes a contact email before an old bounce arrives. Design how to calculate bounce rates, detect duplicate events, decide retries, and update contact state.

The solution should clearly specify the meaning of each delivery state, who owns retries, remaining useful token lifetime, and conditions for escalating to verified support. Proper bounce handling lets the system halt unsuitable sends accurately while preserving the authorization boundaries of the account recovery workflow.