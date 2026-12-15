# Notifying the old email address during account email recovery

## 1. The old email is an alert channel, not an automatic approver

In the **Email Address Recovery** chapter, an email address change can alter where password reset links, security alerts, and other recovery evidence are delivered. **Old email address notification** is a notice sent to the pre-change email address so the account owner has an opportunity to detect and respond when a change was not initiated by them.

Within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, users may lose their password, MFA, passkey, or authenticator device while simultaneously losing access to their old email. Therefore, three responsibilities must be separated:

- **Account ownership verification:** determines who is authorized to request recovery or an email change.
- **New email verification:** confirms the requester can complete a challenge at the new address.
- **Old email alerting:** notifies the prior channel of a security event according to policy.

These three responsibilities can live within the same workflow, yet they do not carry the same meaning. Controlling the new email does not prove ownership of the old account. Sending an alert to the old email also does not prove the account owner read or approved it.

For example, Hanh lost access to her old mailbox and completed a recovery workflow using evidence accepted by the system. An alert to the old mailbox can still be useful if Hanh regains that mailbox or still has a device reading mail. However, requiring click-approval inside the very mailbox that was lost—without an alternative path—would prevent the recovery workflow from solving the original incident.

Conversely, if the old mailbox is controlled by an attacker, granting anyone who reads mail there automatic authority to restore the old email could prevent the legitimate user from ever recovering their account.

## 2. Which events to notify and when?

### 2.1. Do not send change alerts for every public request

An outsider only needs to know an identifier to submit a recovery request. If every submission triggers a detailed alert message, the system can become a harassment or information-disclosure tool.

Notifications to the old email should tie to a policy-defined milestone, such as an email-change request that has passed initial verification and been recorded as a security transaction. Unverified public requests can be handled with neutral responses and anti-abuse controls, without automatically emitting the same type of alert as an authorized change.

### 2.2. Distinguish pending from completed

| Event | What the content must state accurately | What must not be inferred |
|---|---|---|
| Recovery request accepted per policy | A request is being processed | New email already has recovery authority |
| Change pending effectiveness | Pending status, scheduled time if any, how to report anomalies | Sending the email means the account owner consented |
| Change completed | Recovery email was updated at a specific timestamp | Password, MFA, passkey, and all sessions were all handled simultaneously |
| Request cancelled | That specific transaction was genuinely cancelled | The account definitely has no other incidents |
| Request under review | A verification step or hold is currently in effect | The change has been reversed or old email restored |

Do not reuse an "Email has been changed" template for both pending and completed states. A message with the wrong state can cause the account owner to miss their response window, or believe the new email is inactive while it already holds recovery authority.

### 2.3. Notification and waiting periods are separate mechanisms

A waiting period can help detect suspicious changes, but letting time pass alone does not prove identity. Silence from the recipient is also not proof of consent.

If the product has a scheduled effective time, that time must be stored durably and used consistently across both messages and the final decision. Do not restart or shorten the window simply because a worker retried sending mail.

If policy promises an alert window during which a user can react, define how to handle unsent messages. Provider acceptance does not guarantee the user read the message. Extending the wait, requiring more evidence, or rerouting may be necessary; do not promise a guarantee that delivery infrastructure cannot prove.

## 3. Recipient is the pre-change email, not the current email at send time

### 3.1. Resolve the old address from authoritative state

The old email must be determined from server-side contact-channel records and the change transaction. Do not let the requester supply an arbitrary `oldEmail` field and use it as the destination for alerts containing account details.

Do not assume every email ever listed on a profile is eligible for alerts. Verify whether the address was verified or permitted for this notification type, remains within policy scope, or shows signs of having been reassigned to someone else.

If no eligible old destination exists, the system must record the reason and use remaining authorized independent alert channels if available. Do not automatically send to an unverified historical address merely to mark the alert as sent.

### 3.2. Preserve a recipient snapshot for the exact event

Suppose a change from email A to B has committed, and the alert job runs afterward. If the worker reads `account.currentEmail`, it will send the alert to B instead of A. The alert loses its original purpose because the new channel receives the notice meant for the prior channel.

An event needs to reference or hold a protected snapshot of the old address at transaction time:

```text
email_change_event:
  event_id
  transition_id
  account_id
  event_type
  old_channel_id
  old_channel_version_at_event
  protected_old_recipient_snapshot
  occurred_at
  effective_at (if applicable)
  notification_policy_version
```

The snapshot can be encrypted data or a reference to a protected immutable historical record. Do not dump plaintext addresses into all logs or retain them indefinitely simply because they sit in an outbox.

### 3.3. An address removed from recovery can still receive specific alerts

This differs from a recovery message sent only to the active channel. After changing the email, preventing the old channel from receiving password-reset authority is the desired state. If the worker cancels every alert merely because that channel is no longer the current email, completion notices will always be dropped.

Sending authority here comes from the **alert purpose of an authorized event**, with a specific scope and lifetime. It does not restore the old email's authentication role and does not permit sending arbitrary account details to that address indefinitely.

If evidence shows the address belongs to someone else or an applicable disclosure restriction exists, policy may suppress the alert and record the reason. Separate this from a mechanical check that the address is no longer the current email.

## 4. Content must suffice for reaction without over-disclosing

The old email may be compromised or be a shared mailbox. Notifications should not expose extra data that helps a reader take over the account or track down the person recovering it.

| Component | Appropriate content | Content to avoid |
|---|---|---|
| Subject | Indicates a security request or change | Full new email, tokens, or sensitive identifiers |
| Status | Pending, completed, cancelled, or under review | Ambiguous phrasing blurring states |
| Timestamp | Event time and clear timezone | Timestamps regenerated per send attempt |
| Change details | Type of channel changed | Passwords, backup codes, detailed identity-verification results |
| New email | Show only when needed and allowed by policy, possibly masked | Defaulting to disclosing the full address that may be the victim's new safe channel |
| Response | Open the official app or domain to inspect and report incidents | Asking to reply with passwords, MFA codes, or documents |
| Link if present | Clear scope, trusted domain, and real expiration | A link that reverts the entire account on a single click |

Masking the new email does not render it harmless: the domain or remaining characters can still identify the user. This lesson's templates omit the new address by default.

Do not place tokens, the new email, or sensitive recovery case IDs in the subject line or lock-screen preview. Including the product name in the sender can also reveal service usage; evaluate according to product sensitivity.

Device or location details should appear only when genuinely helpful for recognition and permitted for processing. Do not present an approximate geolocation as the actor's exact location.

## 5. Notification template for pending changes

The template below assumes policy includes a pending state and the new email is not yet activated as a recovery channel. Do not apply verbatim if the actual flow switches channels immediately.

```text
Subject: Request to update account email

Hello,

We received a request to update the email used for your account
at {{product_name}} on {{requested_at_with_timezone}}.

The request is currently pending completion. If security conditions continue
to be met, the change is scheduled to take effect on {{effective_at_with_timezone}}.
The new email is not enabled as a recovery channel during this period.

If this was your request, you do not need to reply to this email to approve it.
Please follow the instructions in the official app or recovery page.

If you did not make this request, open the {{product_name}} app directly
or visit {{official_security_url}} to review and report the incident.

Never send your password, verification codes, or backup codes in a reply.
{{product_name}}
```

Variables are illustrative placeholders. `official_security_url` must come from official domain configuration, such as `https://accounts.example.com/security`, not assembled from `Host`, `returnUrl`, or arbitrary request data.

If no effective time has been decided, omit the sentence about the scheduled time and state accurately that the request is being processed. Do not fabricate an estimated time as though it were a security guarantee.

If policy requires the user to complete another step, the content must describe that step within its exact scope. Do not say "no action needed" for a transaction still waiting on evidence from the requester.

## 6. Completion and other status templates

### 6.1. When recovery email has changed

The template below assumes the transaction completed removing the old email from its recovery role:

```text
Subject: Account recovery email has been updated

Hello,

The email used for account recovery at {{product_name}} was updated
on {{completed_at_with_timezone}}.

The address receiving this notification is no longer used to receive
password reset authority for the associated account following that change.

If you performed this update, you may keep this notice for reference.

If you did not perform it, open the {{product_name}} app directly
or visit {{official_security_url}} to report the incident and view instructions.

This notification does not ask you to send passwords, verification codes, or backup codes.
{{product_name}}
```

Do not claim the old email lost recovery authority if reset endpoints still accept old tokens or addresses. Notification content must reflect actual server-side enforcement.

If the flow also handles passwords or sessions concurrently, state only effects that truly completed and are appropriate to disclose. Do not use a generic template promising all sessions were logged out or all factors are secure.

### 6.2. When request is cancelled or under review

Cancellation notices must bind to the exact transaction and be sent only after the cancelled status is recorded. For example:

> The email update request recorded at {{requested_at}} has been cancelled. This cancellation applies only to that request. If you notice unusual activity, open the official app or site to review.

If a suspicion report was just received and is under review, state "under review" rather than "old email restored." Users need to know the real effect, not just that the system opened a ticket.

## 7. Incident-report link is not an account-takeover link

### 7.1. Limit the authority of the old-email reader

A "Not me" link helps users respond quickly. However, the old mailbox is precisely the asset that may be lost or compromised. Possessing that link must not automatically:

- Restore the old address as a channel for receiving password reset tokens.
- Unconditionally delete new MFA or passkeys.
- Issue a full login session.
- Change the password or recovery authority destination.
- Permanently close off all recovery possibilities for the account owner.

One design option is that the link only permits submitting a report about the specific transaction. Policy may apply a scoped temporary restriction or route to review, while full recovery authority requires appropriate separate evidence.

If a product wants to allow cancelling a change via the old email, that is an additional security capability requiring separate analysis. In particular, an old email already identified as untrusted should not be treated as having absolute veto power.

### 7.2. Bind the token to the exact event

A minimal model may include:

```text
email_change_report_grant:
  grant_id
  token_verifier
  purpose = REPORT_EMAIL_CHANGE
  account_id
  transition_id
  notification_event_id
  expires_at
  consumed_at
```

Tokens must be unpredictable, time-limited, single-use within their defined scope, and server-verified. Do not let the sender swap `transition_id` to report or affect another transaction.

Do not accept this token at password-reset or MFA-recovery endpoints. A request reference code shown for lookup support also never becomes an authorization credential.

### 7.3. Never alter state via a GET request alone

Mail scanners can access links ahead of the user. `GET` should open an explanation page without automatically cancelling the change, reverting the email, or executing a final sensitive action.

If the user actively submits a report, the server re-checks the grant and transaction state while applying session-appropriate and anti-CSRF protections. A button does not prove stronger identity than link controls; it simply separates intentional actions from automated prefetching.

For already-committed transactions, reports must enter corresponding incident handling. Do not automatically run a "revert to old email" command without evaluating current state.

## 8. When the old email is inaccessible or compromised

### 8.1. Inaccessible

This may be the primary reason the user needs recovery. Notifications may still be sent per policy, yet receiving no reply must not be treated as user refusal or consent.

If a workflow requires approval from the old email for a normal change, distinguish it from the lost-email recovery flow. The lost-email flow must enforce commensurate alternative verification conditions, rather than merely dropping approval while preserving the same trust level.

### 8.2. Compromised old email

Notifications may be read by an adversary. Therefore, restrict details about the new email, remaining safe methods, and identity-verification steps.

If, following valid verification, the system marks the old channel as compromised, suspending that channel's recovery authority must be governed by a separate policy. Do not continue treating it as trusted enough to receive password tokens while awaiting an email switch merely because a minimal alert still needs to go there.

Similarly, whoever controls the old email must not be able to repeatedly report "Not me" to sustain an indefinite block. Apply report limits, deduplication, temporary measure expirations, and an independent verification path for the account owner.

### 8.3. Old address now belongs to someone else

Addresses or domains can change hands. A historical alert event does not confer permanent permission to send information to that address forever. Limit event age, snapshot retention, delivery retries, and act on evidence indicating delivery is no longer appropriate.

If policy blocks disclosure in this situation, record a status such as `SUPPRESSED_BY_POLICY` with an internal reason code. Do not pretend the user was successfully alerted.

## 9. Email-change states and effective time

An illustrative model has these states:

```mermaid
stateDiagram-v2
    [*] --> VERIFYING
    VERIFYING --> PENDING: Sufficient evidence and new email verified
    PENDING --> COMMITTED: Effective time reached and still eligible
    PENDING --> REVIEW: Report or risk requires review
    REVIEW --> PENDING: Allowed to proceed per policy
    PENDING --> CANCELLED: Valid cancellation decision
    REVIEW --> CANCELLED: Valid cancellation decision
    COMMITTED --> INCIDENT_REVIEW: Report after completion
```

This is a reference model. Not every flow needs a waiting period, and reports do not always lead to `REVIEW`; policy must define concrete conditions and effects.

### 9.1. Switching email is more than updating a string

At completion, the following may need to occur within one consistency boundary:

1. Re-verify evidence, new email, account state, and pending transaction.
2. Check effective time and active holds.
3. Transfer recovery role from old channel to new channel.
4. Increment channel version or recovery state to invalidate old evidence per policy.
5. Handle sessions, refresh tokens, and sensitive action permissions according to risk level.
6. Record completion event along with the alert job bound to the old destination.

Outbound email delivery runs post-commit via delivery infrastructure. Do not send a notification asserting completion while the transaction can still roll back.

### 9.2. Reports and completion can race concurrently

If a valid report places a pre-commit hold first, the completion flow must observe that state. If the email change commits first, the report routes to post-completion incident handling.

Locking or version checks on security state and the transaction must share a common mechanism. Checking for reports in the UI before calling the API does not prevent races.

### 9.3. Two consecutive email changes

In an A-to-B then B-to-C sequence, the first transaction's alert goes to A, and the second's goes to B. Do not pick C as the recipient for every job just because C is the current email when the worker runs.

Each message must accurately state the timestamp and status of its associated transaction. Never let an incident-report token from the first change arbitrarily impact the second.

## 10. Outbox and workers must preserve alert semantics

### 10.1. Record events alongside state changes

Pseudocode example for the completion step:

```text
commitRecoveredEmail(transitionId):
    transaction:
        transition = lockEmailRecoveryTransition(transitionId)
        account = lockAccountUsingSharedLockOrder(transition.accountId)

        requireCurrentOwnershipProofAndNewEmailVerification(transition)
        requireEligibleStateAndExpectedVersions(account, transition)
        requireNoApplicableHoldAndScheduleSatisfied(transition)

        oldRecipient = resolveAuthorizedHistoricalAlertRecipient(transition)
        activateNewRecoveryChannelAndRevokeOldRecoveryAuthority(account, transition)
        incrementRecoveryStateVersion(account)
        applyRequiredProofAndSessionRevocations(account, transition)
        markTransitionCommitted(transition)

        insertCompletionEventWithProtectedOldRecipient(oldRecipient, transition)
        insertNotificationOutboxOnce(transition.id, EMAIL_CHANGE_COMPLETED)
```

Related flows must use a uniform lock order; function names in the example do not guarantee that on their own. Evidence, state, and versions must be validated against authoritative sources before writing.

If no authorized old recipient exists, represent that outcome clearly per policy. Do not invent an address or redirect to the new destination just to keep notification success counts high.

### 10.2. Workers must not re-route by current email

```text
deliverOldEmailNotification(job):
    event = loadImmutableNotificationEvent(job.eventId)
    transition = loadCurrentTransitionState(event.transitionId)

    requireEventHasAuthorizedNotificationPurpose(event)
    enforceEventAgeAndDeliveryAttemptLimits(event, job)

    if currentDisclosurePolicyForbidsHistoricalRecipient(event):
        recordSuppressedByPolicyWithoutSecrets(job)
        return

    if event is PENDING_NOTICE and transition is no longer pending:
        suppressOrReplaceStaleNoticeUsingDefinedPolicy(event, transition)
        return

    recipient = decryptOrResolveProtectedRecipientSnapshot(event)
    model = buildMinimalModelForActualEventState(event, transition)
    message = renderEscapedTrustedTemplate(model)

    result = sendThroughApprovedProvider(recipient, message, event.eventId)
    recordProviderOutcomeWithoutMessageBody(job, result)
```

Do not add a blanket rule that "recipient must equal current recovery email," as it drops completion alerts to the old email. Conversely, do not bypass all disclosure policies merely because a snapshot exists; purpose, event age, and special conditions must still be checked.

If a pending notice is processed late after the transaction completed, suppress the stale template or replace it with a message describing actual state per policy. Never send a delayed email claiming "you can still block this before the effective time" once that time has passed.

### 10.3. Boundary with mail providers

Database transactions do not cover whether the recipient reads the email. If the provider accepted the message but the response was lost, retries may produce duplicates. Use event IDs, job states, and provider deduplication mechanisms if available, without promising exactly-once delivery where infrastructure cannot guarantee it.

Each retry must preserve the original event timestamp and authorized old destination. Never create a new email change, extend report-link authority indefinitely, or restart the waiting period just because of a retry.

## 11. Delivery failures and observability

### 11.1. Separate outcome levels

| Operational state | What can be concluded | What cannot be concluded |
|---|---|---|
| `QUEUED` | Job has been recorded | Provider received it or user knows |
| `PROVIDER_ACCEPTED` | Provider accepted per integration response | Message reached the right person, was read, or was approved |
| `BOUNCED` | Corresponding delivery-failure report received | Recovery requester is fraudulent |
| `RETRY_EXHAUSTED` | Configured retry attempts exhausted | Remaining safeguards can be skipped |
| `SUPPRESSED_BY_POLICY` | Not sent due to a recorded policy decision | Account owner was alerted via this channel |

Do not use a single `userNotified = true` flag for all the states above. Metric names and audit records must reflect what the system actually observed.

### 11.2. Failed mail does not decide recovery authority

A bounce does not prove account takeover, and a successful send does not prove account-owner consent. Delivery outcomes are operational inputs, not independent identity evidence.

If notification fails, perform bounded retries, use another authorized alert channel, or escalate to manual handling based on risk. Never dynamically change the recipient address using new data supplied by the requester.

Do not turn an inaccessible old mailbox into a mandatory condition to read that message before recovering, unless executing a workflow with separate approval requirements and appropriate alternatives. Where higher assurance is needed, require commensurate evidence rather than treating delivery as verification.

### 11.3. Measure latency against the reaction window

Useful metrics include time from event to first send attempt, provider acceptance rate, bounces, retries, stale notifications, policy-suppression decisions, and incident reports received.

When a waiting window exists, monitor whether alerts are delayed until after the window closes. Do not track only aggregate send-success rates while ignoring messages arriving too late for users to react.

Do not attach email addresses, tokens, or sensitive account IDs to metric labels. Provider callbacks must be verified per integration mechanisms before changing internal state.

## 12. Protecting content, links, and historical data

### 12.1. Build messages from trusted data

Product name, official domain, sender, and templates come from managed configuration. Display values must be contextually escaped; never inject arbitrary HTML from requesters.

Do not concatenate headers with data that might contain newlines. If both HTML and plain-text versions exist, both must match in status, timestamp, and action meaning.

Never include passwords, MFA codes, backup codes, or identity-verification document details in alerts. Alert recipients do not need those secrets to know an email-change request occurred.

### 12.2. Privileged links are sensitive data

If a message carries an incident-report token, strip the token from application logs, proxies, analytics data, and error reports that might record URLs. Landing pages should restrict caching and referrers appropriately, avoiding third-party content that leaks links.

Do not use tracking pixels or a single email open as proof of consent. Mail clients may pre-load content automatically, while a real user may read without loading images.

If only a one-way verifier of a token is stored, the system cannot recover the plaintext token to rebuild the exact same link. Retrying the exact original payload requires a protected content store with tight retention and access control. Otherwise, define a clear policy for issuing a new grant and handling the old one.

### 12.3. Do not turn old email snapshots into a permanent contact store

Snapshots, delivery payloads, and tokens may live in outboxes, queues, caches, or backups. Define retention periods and cleanup mechanisms aligned with the alerting purpose.

Audit logs can retain references or minimized data to explain decisions later without keeping full addresses and message bodies indefinitely. Access to email history must still be controlled because it links across phases of a user's identity.

Security alert configuration must also be separated from marketing messages. Do not let an arbitrary operation on a public path silently disable all account-protection alerts; modifying critical settings requires appropriate conditions.

## 13. End-to-end scenario: compromised old mailbox

Minh lost control of email A and wants to move recovery to email B. Minh still has an authentication method accepted by the system along with additional policy-compliant evidence. An adversary can read email A.

1. The system verifies Minh's authority and checks email B. Simply receiving mail at B is not enough; authority over the account must come from completed verification.
2. A recovery transaction is created, bound to the current security state. If a waiting period is needed, the effective time is explicitly stored. Based on incident evaluation, A's recovery authority can be suspended independently of still sending minimal alerts.
3. Pending notification is sent to A per policy, omitting full details of B or Minh's remaining safe methods. Its content does not require A's approval to complete the verified recovery path.
4. The adversary clicks the incident-report link. The link binds strictly to this transaction, issues no session, and does not revert the account to A. The report is evaluated by evidence level, with bounded temporary effects if policy permits.
5. Once active eligibility conditions are satisfied, the transaction switches the channel to B, revokes recovery authority via A, processes related evidence and sessions per policy, and records the completion event along with historical alert target A.
6. The worker sends the completion notification to A, not mistakenly to B just because B is the current email. The notification does not restore A's right to receive password tokens.
7. If a report arrives after commit, the system opens incident handling against the current state. It does not blindly run a reversal just because the report token has not expired.

In this scenario, alerts assist incident detection without becoming an account-control lever for whoever holds the compromised mailbox. If Minh also lost his password, MFA, or passkey, each missing recovery grant must be handled according to its respective evidence and scope.

## 14. Verification scenarios and decision records

### 14.1. Behavioral criteria

| Scenario | Expected outcome |
|---|---|
| Outsider submits only a public request | Does not create changes or detailed alert emails as if it were an authorized transaction |
| Change is pending | Message does not claim the new email is already active |
| Change has committed | Completion notice is generated only from a successfully persisted state |
| Worker runs after current email changed | Still uses the event's exact old target, not routing by current email |
| Old email no longer holds recovery authority | Does not automatically cancel valid-purpose completion alerts |
| Evidence shows old email belongs to someone else | Applies disclosure-suppression policy and logs reason, does not send unconditionally |
| Pending notice arrives after transaction completed | Does not send stale reaction instructions as if the change had not happened |
| Account owner cannot read old email | Does not treat silence as consent or refusal; uses appropriate verification workflow |
| Old mailbox is compromised | Does not expose full new safe channel or grant unconditional reversal power |
| Scanner visits incident-report link | Does not automatically revert email, issue session, or execute final sensitive actions |
| Report token used for password reset | Rejected due to wrong purpose |
| Report and commit race concurrently | Decision reflects authoritative ordering, not stale UI state |
| Report arrives after commit | Routes to incident handling, does not auto-restore old email |
| Sequence A to B then B to C | Each event preserves its exact recipient and associated transaction |
| Mail provider accepts message | Records only acceptance, not treated as proof the account owner read it |
| Delivery failure or retry | Does not restore old email's authority, swap target arbitrarily, or restart waiting period |
| Old reset token tied to revoked email | No longer accepted solely because it has not timed out |
| Queue or logs inspected outside intended scope | No plaintext tokens, passwords, or sensitive bodies unnecessarily copied |

These are criteria for implementers to validate the design, not test results of a specific system.

### 14.2. Recording decisions at the right level

A record may contain event and transaction IDs, internal subject, notification type, old channel version at event time, policy version, template, timestamp, delivery or suppression outcome, and reason code. Passwords, plaintext tokens, identity verification contents, or full messages need not be logged.

The record should explain why the old address was permitted to receive alerts for this event, which status the alert stated, what authority the link held, and how the system handled delivery failures. A useful alert must reach the right channel within permitted scope, accurately describe the impact, and provide an appropriate response path without returning recovery authority solely because the reader still controls the old email.
