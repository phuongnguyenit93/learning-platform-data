# Recovery failure notification

## 1. What is the purpose of a recovery failure notification?

An account recovery failure notification helps users understand that a recovery step or request did not satisfy completion conditions, know the appropriate next action, and recognize suspicious activity associated with the account.

In password, MFA, passkey, or authentication device recovery flows, “failure” can mean many things:

- A verification code was not accepted.
- A challenge expired or was already used.
- The user has not provided sufficient evidence.
- The request did not meet risk policy.
- A manual verification step was not approved.
- The system is temporarily unable to process.

These situations should not share the same message, urgency level, or delivery method. A temporary network error is not a conclusion that the user lacks recovery eligibility. An arbitrary invalid token is also not sufficient grounds to send an alert to the account owner.

This lesson uses an example: a user loses a phone containing an MFA app, initiates account recovery, and encounters a failure at an additional verification step. The system must guide legitimate users while preventing attackers from enumerating accounts, harvesting rejection reasons, or flooding notifications.

## 2. Distinguishing three layers of information

| Layer | Recipient | Purpose | Level of detail |
| --- | --- | --- | --- |
| Direct response | Client performing the action | Indicate whether the current action can continue | Matches the trust level of the recovery session |
| Out-of-band notification | Subject via a sufficiently trusted contact channel | Guide or alert about related activity | Data-minimized and carries no new recovery privileges |
| Internal event | Operations, support, investigation per authorization | Record causes and progression for handling | Controlled technical details, containing no secrets |

Do not pass raw internal errors directly to emails or UI. Codes like `RISK_DEVICE_REPUTATION_LOW` or descriptions of anti-fraud thresholds can help adversaries tune their next attempt.

Conversely, do not just log a generic string like “An error occurred” for all internal events. The system needs to know whether it was expiration, wrong evidence, policy denial, or a dependency error to handle it properly.

**Internal cause, public message, and alert-sending decision are three different outputs of the same event.**

## 3. Clearly identifying the level at which failure occurred

### 3.1. Failure of a single attempt

A wrong code entry may merely increment the failure counter. The recovery request remains pending and still has a valid path forward.

An appropriate message might be:

> Unable to verify using the code just entered. Please check the code and follow the on-screen instructions.

Do not call the request closed if the user is still allowed to continue. Also do not promise that the user always has remaining attempts when policy may already limit or pause that step.

### 3.2. Failure of a challenge

An expired or already-used link is no longer accepted, though the entire recovery process has not necessarily ended. The user may be able to generate a new challenge under policy.

Do not automatically issue a new challenge just because the system sent a failure notification email. Re-issuance must go through the corresponding endpoint and anti-abuse controls.

### 3.3. Recovery request rejected or closed

This is a request-level conclusion. For example, the verification dossier did not meet policy and no further steps are permitted in that request.

Describe real next actions: restart through the app, wait until an allowed time, or use the published support process. Do not build a “special” support bypass that skips verification conditions.

### 3.4. Unable to process due to technical error

Timeouts, temporary verification system downtime, or data transmission errors do not prove that the request is invalid.

The UI may indicate that processing is disrupted and when to retry if the system has that information. Do not send a “Recovery rejected” message for a decision that was never made.

## 4. Preventing account existence disclosure

Public endpoints can receive emails or phone numbers from anyone. If responses or notifications differ noticeably between existing and nonexistent accounts, adversaries can use the recovery flow to enumerate identities.

At the stage before privileges over the account are proven:

- Use appropriate public messages for cases requiring existence hiding.
- Avoid returning details about MFA, passkeys, contact channels, or dossier status.
- Avoid noticeable differences in HTTP status codes, payload structure, page redirects, or processing times caused by account lookup branches.
- Do not display a partially masked contact address just because a client entered a username.
- Do not provide a public API to look up notification delivery status by email.

Example response when initiating recovery:

> If the information matches an eligible account, instructions will be sent through the configured contact channel.

This sentence does not guarantee an email is definitely sent. Policy may hold or suppress sending due to risk, rate limits, or an unavailable channel.

For a recovery session that has reached a certain level of verification, the UI can provide more specific information within allowed scope. Disclosure level must be based on acquired evidence; merely knowing a recovery ID does not inherently grant permission to read account status.

## 5. When should an out-of-band notification be sent?

There is no need to send an alert for every error. Evaluate whether the event is reliably bound to the account, meaningful to the account owner, and whether sending a notification creates additional risk.

| Situation | Direct response | Out-of-band notification |
| --- | --- | --- |
| Input cannot be bound to an account | Appropriate public message | Do not pick recipients from client data |
| Malformed or unresolvable token | Generic rejection | Usually only recorded for anti-abuse |
| One wrong code entry in a valid session | Guidance at the current step | Usually no separate alert needed yet |
| Multiple verification failures in an account-bound request | Indicate the step is rate-limited per policy | May alert or coalesce if meaningful enough |
| Valid request expired | Instructions on how to restart if allowed | Send only if useful; avoid stale emails |
| Request rejected at dossier level | Status matching verification level | May send result per policy |
| Technical dependency unavailable | Disruption notice | Do not use recovery-denial templates |

This is a design classification, not a rigid emailing rule for every system.

A forged recovery ID or a request lacking proof of contact channel ownership should not become a way to send arbitrary emails to other people.

Alerting the account owner may be necessary even when the initiator is unverified. In that case, the account must be identified from trusted internal data, and the sending path still needs anti-abuse limits.

## 6. Choosing trusted channels and recipients

Recipients must be resolved from current account data and active policy. Do not send sensitive recovery outcomes to an address only entered by the requester within the same unverified flow.

Each channel must be evaluated:

- Verified email: may be suitable, though that email itself might be suspected of compromise.
- Registered phone number: may no longer be available or may be part of the lost-device situation.
- Push on registered devices: consider which device was reported lost or suspected compromised.
- In-app notification inbox: suitable when the user still has a trusted session or has signed back in safely.
- Support channel: used only per process, never automatically becoming a substitute recipient.

“Previously verified” is a useful attribute, not a guarantee that the channel is currently safe.

If a user is recovering because of a lost phone, do not design all subsequent instructions to appear only on that phone. However, convenience does not permit switching to any new address without verification.

When contact info changes while a notification is queued, re-resolve per policy: send to the pre-change channel, a newly eligible channel, or hold. Do not let the notification worker blindly pick the “latest address” without knowing the security meaning of that change.

## 7. Minimal content and next actions

A good notification answers these questions:

1. What event occurred?
2. At what time is this the outcome?
3. What should the recipient do if they initiated it?
4. What should the recipient do if they do not recognize the activity?

It can include the timestamp with time zone or a clear time format, request type, and a non-privileged support reference code.

Do not include in the notification:

- Tokens, OTPs, recovery codes, or URLs containing secrets.
- ID document photos, full identification data, or verification answers.
- Risk scores, decision thresholds, or detailed internal signals.
- IPs and locations phrased as definitive proof of who acted.
- Claims that the account has been compromised solely because a recovery step failed.

If location or device is used as supplemental info, acknowledge signal accuracy limits and avoid misleading wording. Usually time, activity type, and instructions to access the official app are sufficient.

### Template for an account-bound request

> **An account recovery request was not completed**
>
> An MFA recovery request at 09:40 on 2026-11-24, Vietnam time, did not complete at the verification step.
>
> If you made this request, open the app or visit the official site to check status and next steps.
>
> If you do not recognize this activity, open the Security section from the official app to review account activity and follow account-protection instructions.
>
> Support will never ask you to send passwords, OTP codes, or recovery codes via email.
>
> Reference code: RF-7K2M9.

This template is suitable only when the system has identified the account and the referenced screens exist. The product must actually provide the actions the notification directs users to.

Do not add assertions like “all login credentials remain safe” if the system lacks evidence. It may state that the specific request did not complete, without generalizing to conclusions about all other activity.

## 8. Notifications are not a verification factor

Receiving a recovery-failure email does not prove the recipient has permission to change MFA or regain a session. Clicking a reference code must also not automatically transition status from failed to approved.

If an action button is needed:

- Point to a clearly recognized official domain or app.
- Start from a screen requiring the appropriate verification level.
- Do not embed recovery admin privileges into a notification-only URL.
- Do not use GET requests to perform sensitive changes.
- Do not allow support to bypass verification merely because the requester can read the email content.

A “Not me” button is also an action that requires explicit design. Do not let email provider link scanners automatically trigger an account lock or cancel a legitimate request merely by visiting the URL. State changes need confirmation steps and appropriate safeguards.

Notifications and verification evidence should remain two separate concepts even when both use email as a transport channel.

## 9. Separating recovery outcome from notification delivery outcome

The following two states are not equivalent:

```text
recovery_outcome = FAILED
notification_delivery = RETRY_PENDING
```

Failure to send an email must not cause the recovery request to become successful, nor reverse a committed rejection decision.

Conceptual data model:

```text
RecoveryOutcomeEvent
  event_id
  tenant_id
  subject_id
  recovery_id
  outcome_kind
  occurred_at
  state_version
  internal_reason_code
  public_message_category

NotificationIntent
  intent_id
  event_id
  recipient_policy
  channel_policy
  template_id
  template_version
  locale
  not_after
  delivery_state
  attempt_count
```

Transport data should contain only the necessary fields. Email-sending workers do not need permission to read verification evidence dossiers or all risk details.

Do not use the recipient address as the job's public identifier. If contact details must be kept in the queue to preserve meaning at issuance time, restrict read access, protect the data, and enforce a clear lifecycle.

## 10. Recording events and sending via outbox

A common failure scenario:

```text
Recovery transaction committed the failed outcome
→ process stops before calling the email service
→ user never receives the expected notification
```

A transactional outbox can persist notification processing intent in the same transaction as the state change. A worker then resolves policy and hands the notification to the sending system.

```mermaid
flowchart TD
    A[Decide recovery outcome] --> B[Persist state and outbox event]
    B --> C[Worker claims event]
    C --> D[Evaluate disclosure level and recipient]
    D --> E[Check rate limit, duplicates, and send deadline]
    E --> F[Send via eligible channel]
    F --> G[Record transport outcome]
```

Illustrative pseudocode:

```text
recordRecoveryFailure(recovery, failure):
    transaction:
        persistAppropriateOutcome(recovery, failure)
        appendOutboxOnce(
            eventId = newStableEventId(),
            scope = recovery.trustedScope,
            outcome = failure.category,
            stateVersion = recovery.version
        )

handleFailureEvent(event):
    require trustedEventSource(event)

    decision = notificationPolicy.evaluate(event)
    if decision == SUPPRESS:
        recordSuppression(event, decision.reason)
        return

    recipient = resolveEligibleRecipient(event.scope, decision)
    if recipient is unavailable:
        recordUndeliverableIntent(event)
        return

    intent = getOrCreateIntent(
        eventId = event.id,
        channel = decision.channel,
        recipientBinding = recipient.binding
    )

    if intent already reached terminal handling:
        return

    if event is obsolete or now exceeds intent.notAfter:
        markSuppressed(intent, OBSOLETE)
        return

    scheduleOrSendAccordingToQuota(intent)
```

Each event must have a stable ID across retries. Do not generate a new ID each time the same outbox event is re-read.

An outbox protects persistence of intent; it does not guarantee the user received or read the notification. Successful submission to a provider also proves only the acceptance level that the provider actually reports.

## 11. Preventing duplicates, flooding, and stale alerts

### 11.1. Idempotency does not replace rate limiting

Idempotency prevents duplicate processing of one event. However, an attacker can create many distinct events for the same account.

Two independent layers are needed:

- Deduplication keys by event, channel, and recipient binding.
- Rate-limiting policies by account, tenant, origin source, and alert type.

For multiple minor errors close together, coalesce into one windowed alert rather than sending each time. Higher-security-value alerts need separate priority policies; do not let low-value emails exhaust the quota.

Failure notifications must also not become a way to lock users out of receiving legitimate instructions by intentionally exhausting quotas.

### 11.2. Bounded retries

Distinguish transient errors, permanent errors, and unknown outcomes. Retry transient errors with backoff, jitter, and a hard deadline. For undeliverable addresses, do not loop indefinitely or automatically switch to an unverified address.

If the provider received the message but the response was lost, resending may cause duplicates. Provider idempotency keys, if available, help reduce risk; an unknown-outcome model and content tolerant of duplicate receipt are still required.

Do not claim “exactly once to the inbox” based solely on a unique constraint in an internal database.

### 11.3. Notifications must remain timely

A request may have succeeded or been superseded before a failure message is retried. Rules are needed to drop, coalesce, or rephrase stale notifications.

Checking state right before sending reduces out-of-context messages but does not eliminate every race with just-occurred changes. Content should describe the event at its specific timestamp and direct the user to the current state in the app.

Do not send a message hours later saying “Your account is currently locked” if the system only knows it was rate-limited when the event was created.

## 12. Guidance when users do not recognize activity

Alerts should be helpful without causing panic. A failed recovery attempt can stem from a typo, an old device, or an account enumeration attempt.

Guidance should match realistic capabilities:

- If still signed in on a trusted device, check activity and sessions in the Security section.
- If email compromise is suspected, secure the email channel via the provider's process before relying on it for recovery.
- If all authentication factors are lost, use the official recovery or support process.
- Do not reply to emails with passwords, OTPs, passkeys, or recovery codes.
- Do not call unfamiliar phone numbers or transfer money based on a message claiming to be support.

Changing a password may be an appropriate step in some cases, but it does not resolve all MFA, passkey, and session risks. Notifications should not promise that merely changing a password invalidates all prior access.

Locking an account or revoking sessions must be decided by security policy. Do not automatically execute those changes simply because a failure email was generated.

## 13. Operational observability without leaking data

Useful metrics include:

| Metric | Question answered |
| --- | --- |
| Count of failed events by cause category | Is there an unusual spike at a specific recovery step? |
| Count of notifications coalesced or suppressed by policy | Is there an alert-flooding campaign? |
| Latency from event to first send | Are alerts still timely? |
| Send failure count by channel type | Which channel is experiencing an outage? |
| Retry count and expired intents | Is the queue backing up? |
| Notifications dropped as obsolete | Is content keeping up with state changes? |

Do not put emails, phone numbers, or recovery IDs in high-cardinality metric labels. Use access-controlled internal correlation IDs when investigating a specific case.

Logs must not contain tokens, verification codes, document contents, or full sensitive payloads. Provider webhooks must be authenticated, processed idempotently, and update only transport state; they have no authority to change recovery outcomes.

Support should be able to look up events from reference codes under granted permissions. That code is not identity proof and must not allow dossier lookup on public endpoints.

## 14. End-to-end example

A user loses a phone containing MFA, initiates recovery, and enters an incorrect additional verification code.

1. The first wrong entry receives feedback in the UI. The system records the attempt count without immediately sending a separate alert email.
2. Subsequent attempts cause the verification step to be temporarily rate-limited per policy. The request is bound to the account from trusted data.
3. The system writes the corresponding event and evaluates that a coalesced alert should be sent.
4. The receiving channel is chosen per current trust status, not using a new address entered by the requester.
5. The content states that a verification step did not complete, with the timestamp and instructions to open the official app.
6. The email provider suffers a temporary error. Recovery retains its outcome; the notification intent undergoes bounded retry.
7. Before the retry, the user completes a valid replacement request. The system applies rules to drop or adjust the old notification.
8. The recipient checks the current status in the app. The email content does not permit bypassing verification or creating a new session.

The example shows that recovery decision, alert decision, and delivery outcome are three related processes with separate states.

## 15. Common mistakes

**Sending emails for every bad token.** Tokens that cannot be bound to an account provide no basis for choosing a recipient; attempts can be used to cause alert flooding.

**Showing detailed risk reasons.** Users need appropriate next actions, while anti-fraud rules should remain in access-controlled systems.

**Sending to a new unverified email.** This can expose account status or evidence to the very actor trying to take over the account.

**Using email delivery status as recovery status.** A failed email does not prove recovery failed verification; a delivered email does not prove the recipient is entitled to recover.

**Treating link clicks as confirmation of sensitive actions.** Link scanners can visit URLs before users; actions need appropriate steps and permissions.

**Retrying without considering event age.** An alert that was once accurate can become misleading when delivered late.

**Promising the account is definitely safe.** The outcome of a single recovery request is insufficient to conclude anything about all sessions, credentials, and contact channels.

Recovery failure notifications must deliver the right amount of information to the right recipients, guide real next steps, and preserve the verification boundaries of the recovery flow.
