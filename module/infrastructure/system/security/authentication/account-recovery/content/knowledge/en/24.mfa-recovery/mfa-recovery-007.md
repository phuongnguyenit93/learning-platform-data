# Notifications in the MFA Recovery Flow

## 1. Notifications Help Detect and Respond to Unauthorized Changes

In the **MFA Recovery** chapter, **MFA recovery notifications** are notifications informing an account owner or designated recipient that an MFA recovery event has occurred, is pending execution, or has altered authentication methods. Notifications must help recipients accurately understand the state and know how to respond if they did not initiate the action.

Within `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, a user may lose a password, OTP app, passkey, security key, or authentication device. The service must help restore access while reducing account takeover risk. Even a strong verification flow can leave gaps if MFA changes happen silently, alerts are sent to a channel just altered by an adversary, or a "Not me" button becomes an account authorization path.

For example, Mai loses the phone holding her OTP app. After completing the recovery process, Mai enrolls a new method. The notification must accurately describe what changed and the path to report an incident. If an adversary performs the same action with stolen evidence, an alert delivered to a still-safe channel can help Mai detect it and request early containment.

There are three distinct responsibilities:

| Responsibility | Question to Answer |
|---|---|
| Verification and recovery authorization | Does the requester have sufficient evidence to change this account's MFA? |
| Notification | Are relevant subjects informed of the exact event through an appropriate channel? |
| Response and access control | If the event is disputed, which permissions does the system block, based on what authority or evidence? |

Being able to send an email does not replace identity verification. A recipient not responding does not mean consent. A "successful" notification also does not prove every adversary session was revoked.

The flows, event names, and data models in this lesson are reference designs to implement according to service policy.

## 2. Selecting Events to Notify Across the Recovery Lifecycle

### 2.1. Distinguishing Request Receipt from Committed Changes

A recovery transaction can move through the following states:

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Verifying
    Verifying --> Authorized
    Authorized --> PendingChange
    Authorized --> Committed
    PendingChange --> Committed
    Requested --> Cancelled
    Verifying --> Cancelled
    Authorized --> Cancelled
    PendingChange --> Cancelled
    Requested --> Expired
    Verifying --> Expired
    Authorized --> Expired
    PendingChange --> Expired
    Committed --> SecurityReview: Dispute or incident signal
```

Not every product needs a `PendingChange` waiting state. If there is a waiting period, it must be part of the recovery policy, not an arbitrary number added inside an email template.

| Reference Event | Meaning | Possible Notification Content |
|---|---|---|
| `MFA_RECOVERY_REQUESTED` | A request was recorded | Identity not yet verified, MFA not yet changed |
| `MFA_RECOVERY_CHANGE_SCHEDULED` | Authorized and a change is pending | Planned action, effective time, how to report unauthorized activity |
| `MFA_RECOVERY_COMPLETED` | Recovery outcome was committed | Actual changes and next protective steps |
| `MFA_FACTOR_BOUND` | A new method was bound | Method type and binding timestamp |
| `MFA_FACTOR_REVOKED` | A specific method was revoked | Scope no longer accepted |
| `MFA_RECOVERY_CANCELLED` | Transaction cancelled before completion | Which request stopped, what did not change |
| `MFA_RECOVERY_DISPUTED` | A dispute was filed regarding the transaction | Report received and actual handling status |

A single completion may generate both a recovery event and a factor-binding event. The service can send a consolidated notification if it still covers all events and meets applicable policy; sending two nearly identical messages is unnecessary.

Notifying on every wrong OTP entry or every public recovery request needs anti-abuse consideration. Conversely, a committed method change must not be accidentally suppressed because anti-spam throttles grouped earlier requests.

### 2.2. Distinguishing Standard Requirements from Design Choices

NIST SP 800-63B-4 requires notification upon account recovery and specifies rules on recipient addresses, including cases requiring postal mail. Notifications must clearly instruct how to dispute the event, with contact details. Systems claiming compliance must apply all relevant requirements. [NIST — Account notifications](https://pages.nist.gov/800-63-4/sp800-63b.html#account-notifications).

OWASP recommends out-of-band notification when changing MFA factors, alongside controlling change authority rather than trusting an active session alone. [OWASP — Changing MFA factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

The event table above is this lesson's model, not a mandatory list of event names in those documents. Sending frequency for new requests, priority levels, waiting periods, and failure handling mechanisms must be defined separately by the service.

## 3. Selecting Recipients from Trusted Contact State

### 3.1. Do Not Send Solely to the Channel Newly Declared in Recovery

An adversary may change the email or phone number prior to MFA recovery, then ask for all alerts to go to the new contact info. If the system simply reads "current email" when the worker runs, the account owner may never know the change occurred.

The design must distinguish:

| Address Type | What It Can Be Used For | What Must Not Be Assumed |
|---|---|---|
| Validly established notification address | Receive events per policy and current safety state | That the mailbox is definitely still controlled by the account owner |
| Newly entered yet unverified address | Continue a separate verification flow if permitted | Eligible to receive sensitive details or replace all historical channels |
| New address verified within the transaction | Receive information per granted authority and transition policy | Automatically replaces historical evidence or suppresses alerts to still-suitable channels |
| Old address revoked due to loss or compromise | Must be handled per incident record | That simply being an old address makes it always safer |
| Pre-designated recipient | Receive events within the exact configured scope | Authorized to sign in or recover on behalf of the account owner |

Do not automatically resend to every address that ever existed in history. Some addresses were replaced due to lost control, terminated relationships, or reassignment to someone else.

OWASP notes not relying solely on newly changed recovery information and not automatically restoring replaced old addresses when handling suspected compromised accounts. [OWASP — Recovery after suspected compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise).

### 3.2. Preserve Contact Versions While Still Checking Exposure Risk

When recording the event, the system can store references to the selected notification addresses along with the policy version. That way, a later contact change does not silently redirect notifications for an older event to a different recipient.

However, a recipient snapshot is not a blind command to send regardless of new information. If prior to sending there is evidence an address was revoked or compromised, apply the current safety decision, record the reason, choose a permitted alternative channel, or escalate handling. Do not mark "notified" when a mandatory address was not actually handled.

The service must be able to store both the initial recipient-selection decision and the final delivery decision. If compliance requirements govern recipient destinations, do not silently drop those requirements merely because a channel is hard to deliver to.

### 3.3. Multiple Channels Are Not Necessarily Independent

Email, SMS, and push may all only open on the phone that was just lost. Three notifications going to the same point of failure do not ensure the user sees them.

Multiple pre-established addresses and channel types can be supported, alongside notifications in a security area when the user can access it. In-app notifications only work while there is still a path into the app; do not treat them as the sole solution for someone locked out.

If email compromise is suspected, sending verification codes and alerts to that same email does not create two independent pieces of evidence. Notifications must still be evaluated as a detection channel, not turned into an extra MFA factor merely because two messages were sent.

## 4. Content Sufficient to Recognize the Event Without Leaking Secrets

### 4.1. Necessary Information

A notification should help the recipient answer:

1. Which service or organization is notifying?
2. Which account is affected, with appropriate information masking?
3. Was a request made, is a change pending, or is a change completed?
4. When did the event occur, in which timezone?
5. Which methods or privileges actually changed?
6. If not initiated by them, where should the recipient go and what should they do?

Timestamps must distinguish when the event occurred from when the message was sent. Local time with timezone can be displayed, while internal records keep standard UTC time for correlation.

Device, browser, and approximate region can aid recognition, yet are not identity evidence. Do not write "an attacker in city X" solely from an IP address. If data is unreliable or unnecessary, omit it from the template rather than creating false precision.

### 4.2. Data That Should Not Appear

Do not put TOTP seeds, MFA registration QRs, backup codes, OTPs, private keys, passwords, or session cookies into alerts. Guidance text must not ask the recipient to send those secrets to "cancel recovery".

Beyond the body, inspect email subjects, SMS text, and lock-screen previews. These can be read without unlocking the device. A generic push such as "Security activity requires review" typically exposes less than a full notice naming the account and newly changed method.

Do not place action tokens or sensitive identifiers into marketing analytics, URL shorteners, or uncontrolled template variables. User-entered device names and labels must be escaped when rendering HTML, and newlines controlled if used in headers.

### 4.3. Accurately State Granted Authority and Executed State

Phrases like "MFA has been reset", "all sessions have been signed out", or "your account is now safe" may only be used when they reflect verified outcomes.

For example, if the system only recorded a request, say "We received a request". If only refresh tokens were revoked while access tokens can still be accepted for a period under the architecture, do not claim all access stopped immediately.

Notifications must also use understandable terminology. One can say "authenticator code app" instead of writing only "TOTP", without blurring the difference between revoking an old method and enrolling a new method.

## 5. Notification Templates by State

The templates below illustrate content. Times and service names are example data, not mandatory timeout configurations.

### 5.1. Request Received, Method Not Yet Changed

```text
Subject: Authentication recovery request received for your account

Example Learning received an MFA recovery request
for account m***@example.test.

Request time: 2026-11-23 09:10, GMT+07:00.
Support reference: R-482.

This notice does not confirm the requester and does not mean
your authentication methods have been changed.

If you made this request, continue in the open flow
on the official app or website.

If this was not you, open Example Learning directly, go to
Security to report this activity, or use Help on the
official website if you cannot sign in.

We will not ask you to send your password, OTP codes, or
recovery codes via email, messaging, or support calls.
```

The reference code aids lookup; it is not a token authorizing recovery. Report-intake UIs must not grant authority merely because the user knows that code.

### 5.2. Change Pending Effective Time

```text
Subject: Authentication method change pending

A recovery request was approved under Example Learning's
procedures for account m***@example.test.

Planned changes:
- Replace the authenticator code app reported lost.
- Enroll a replacement method in the recovery flow.

Scheduled effective time: 2026-11-23 09:45, GMT+07:00.

If you did not make this request, report immediately via
Security or Help on the official app or website.

Not responding to this notice is not your confirmation.
```

Use this template only if an authorized change is genuinely pending. Do not describe an unverified public request as an action definitely about to happen.

If the waiting period changes, a new notice must show the new timestamp and its relationship to the prior notice. Do not compute effective time as "30 minutes after you read this email", because the server cannot reliably know when the user reads it.

### 5.3. Recovery Completed

```text
Subject: Authentication method change completed

Example Learning completed an MFA change
for account m***@example.test.

Completion time: 2026-11-23 09:45, GMT+07:00.
Support reference: R-482.

Recorded results:
- The previous code-generating method selected in the
  transaction was revoked.
- A new security key was registered.

Open the official app or website to review your
sign-in methods and active sessions.

If this was not you, report the incident immediately via Security
or Help. Reports are handled based on current state;
this notice cannot automatically restore the old method.

Do not send OTPs, recovery codes, or security key PINs
to anyone requesting them via messaging.
```

List only confirmed effects. If the transaction only granted limited recovery authority without enrolling a new method yet, do not use the "change completed" template.

## 6. Dispute Paths Must Not Become MFA Bypass Paths

### 6.1. Separate Event Viewing, Incident Reporting, and Authorization

A secure interface must distinguish:

| Action | Required Authority | Maximum Outcome in Corresponding Flow |
|---|---|---|
| Open public guidance | No specific account knowledge needed | View how to access the service and contact support |
| View security event details | Sufficiently privileged session or context | View events within the exact account |
| Report "I did not do this" | Evidence matching impact level | Record dispute and begin evaluation |
| Cancel a pending recovery transaction | Authority to cancel exact transaction | Stop the exact incomplete transaction |
| Change email, replace MFA, or issue new session | Separate authority for that change | Execute only the authorized action |

Reading a notification from a compromised email must not turn into authority to change email, remove MFA, or sign into the whole account.

For users who lost all methods, there must be an incident-reporting path that does not demand the very factor they lost. However, recording an unverified report differs from accepting the reporter as the account owner. Avoid letting a public claim indefinitely lock out someone else's account.

### 6.2. Prefer Recognizable Service Entry Paths

Notifications can guide users to open the app themselves or type the known official domain. If links are included, use fixed server-managed destinations; do not concatenate hostnames from requests and do not accept arbitrary redirect URLs.

Do not design email templates saying "an agent is standing by, read your OTP code to cancel". Such instructions condition users to hand secrets to others.

Statuses like "report received", "transaction cancelled", and "access restricted" must appear distinctly. Do not return "account has been secured" merely because a report form saved successfully.

### 6.3. Do Not Make Security Changes via GET

Link scanners, previewers, or page reloads can visit URLs without expressing the user's intent to cancel. RFC 9110 classifies GET among safe methods; state-changing actions should not be attached to merely retrieving a resource. [RFC 9110 — Safe methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1).

In the reference design:

```text
GET  /security/recovery-notice
     -> Show appropriate guidance or confirmation page
     -> Do not cancel request, do not consume token

POST /security/recovery-disputes
     -> Check authority, CSRF, and transaction data
     -> Record report or cancel within exact scope
```

Switching GET to POST does not by itself guarantee safety. The server must still verify authority and operational intent; a button does not replace request-source controls.

## 7. Action Tokens If Truly Needed

### 7.1. Grant Narrow Authority, Do Not Reuse Recovery Tokens

The dispute path may not need tokens if the user goes to the official portal and verifies via a separate flow. If the product chooses to send an action token in a notification, it needs an independent purpose.

Example of a restricted cancellation authority:

```text
notification_action:
  action_id
  token_digest
  account_id
  identity_scope_id
  recovery_transaction_id
  expected_recovery_version
  source_event_id
  purpose = CANCEL_PENDING_RECOVERY
  expires_at
  consumed_at
```

Tokens must be generated from a cryptographic random source, carry an expiration, and be verified server-side. Records store a digest to support lookup or matching without storing plaintext bearer secrets in the action table.

Do not use this token to complete recovery, add MFA, issue recovery codes, restore old contacts, or issue sessions. Do not let clients modify `purpose`, target account, or target transaction.

Allowing a token holder to cancel a request is an authority affecting availability. Policy must accept and bound that impact; do not treat any emailed token as strong account-owner proof for all actions.

### 7.2. Cancellation and Completion Must Resolve Races

Suppose a new MFA registration callback and a cancellation command arrive together:

```text
cancelPendingRecovery(actionToken):
    verifyTokenAndIntentWithoutConsumingOnPageView()

    transaction:
        recovery = lockExactRecoveryTransaction()
        action = lockExactNotificationAction()

        requireMatchingAccountPurposeVersionAndExpiry()
        requireActionUnused()

        if recovery.status == COMMITTED:
            return CHANGE_ALREADY_COMPLETED_USE_INCIDENT_PATH

        requireRecoveryStillCancellable()
        cancelRecoveryAndInvalidateItsUnconsumedGrants()
        consumeAction()
        appendCancellationEventAndNotificationIntent()
```

The recovery completion path must also check state within a consistent boundary. If cancellation wins, the completion callback must not override cancellation merely because the challenge is unexpired. If completion wins, the cancellation command must not reply "change prevented" or automatically revert to the old method.

An expired token should not remove the ability to report an incident. Users still need a path to the official support portal; only the action authority embedded in that token expires.

### 7.3. Keep Tokens Out of Auxiliary Data

If a token appears in a URL, control access logs, referrers, caches, tracking tools, and third-party resources on the landing page. Do not send full URLs to analytics or support.

If the same notification must be resent, the design must protect sensitive contents or reissue per defined token lifecycle. Do not write plaintext tokens into the outbox merely for retry convenience, and do not silently extend authority after each delivery failure.

## 8. Decoupling Security Events from Notification Delivery

### 8.1. Record Send Intents Alongside Business Changes

A common bug is changing MFA first and then calling an email API. A process crash between the two steps leaves a change with no alert. Doing the reverse can send an email even when the business transaction rolls back.

The reference model uses a single transaction to write:

```text
transaction:
    requireRecoveryAuthorizedAndCurrent()
    commitAuthorizedMfaChanges()
    consumeRecoveryAuthority()
    appendImmutableSecurityEvent()
    appendNotificationIntents()
```

Workers send after the transaction commits. If the database mutating authenticators and the event-publishing system do not share a transaction, another consistency mechanism is required; do not assume an outbox row in a separate store automatically solves the problem.

Pre-change notices must also only be sent after the corresponding "pending" state has been recorded. Do not send completion assertions merely because a job was created.

### 8.2. Delivery and Response Diagram

```mermaid
sequenceDiagram
    participant R as Recovery Service
    participant D as Business Store and Outbox
    participant W as Notification Worker
    participant P as Delivery Provider
    actor U as Recipient
    participant S as Security Portal

    R->>D: Commit change, event, and send intent
    W->>D: Claim a committed intent
    W->>W: Check destination, template, and send policy
    W->>P: Send notification
    P-->>W: Accepted, rejected, or unknown outcome
    W->>D: Save outcome and retry schedule if needed
    P-->>U: Deliver notification if deliverable
    U->>S: Navigate independently and report not me
    S->>S: Check authority, transaction, and current state
    S->>D: Record handling outcome and subsequent event
```

There is no arrow from "provider accepted send" to "recovery authorized". Those two decisions are independent.

### 8.3. Reference Data

```text
security_event:
  event_id
  account_id
  identity_scope_id
  recovery_transaction_id
  event_type
  aggregate_version
  occurred_at
  committed_at
  safe_details_reference

notification_intent:
  notification_id
  event_id
  recipient_endpoint_id
  recipient_endpoint_version
  channel
  notification_purpose
  template_version
  recipient_policy_version
  protected_payload_reference
  priority
  delivery_deadline
  dispatch_state
  next_attempt_at

notification_attempt:
  attempt_id
  notification_id
  provider_message_id_if_known
  started_at
  outcome
  safe_error_code
  completed_at

notification_receipt:
  receipt_id
  provider_event_id
  notification_id
  provider_event_type
  provider_occurred_at
  received_at
  verification_result
```

Content and address references must be protected according to sensitivity. Do not copy full identity evidence, TOTP seeds, or recovery grants into queues.

Delivery data and security events have different lifecycles. One event may have multiple send intents, each intent multiple attempts, and multiple receipts. Do not compress everything into an `emailSent=true` flag.

## 9. Retries and Deduplication Without Repeating MFA Changes

### 9.1. Deduplicating by Event and Recipient

A reference logical constraint is:

```text
UNIQUE (
  event_id,
  recipient_endpoint_id,
  recipient_endpoint_version,
  channel,
  notification_purpose
)
```

This prevents one event from spawning multiple identical intents when a consumer re-reads a message. A retry attempt still belongs to the same `notification_id`, not a new recovery event.

Do not deduplicate solely by `account_id` over a long window. Doing so can cause a "completed" notification to be dropped because the account recently received a "requested" notification.

Also do not make `template_version` an arbitrary dimension such that deploying a new template automatically replays all old alerts. Template versions must be selected under control, and any content correction must explicitly reference the prior notice.

### 9.2. Unknown Outcome Differs from Failed Delivery

A provider may have accepted the notification while the response back to the worker timed out. The worker does not know the outcome; it must not conclude with certainty that the message was not sent.

A reference processing path:

```text
dispatch(notificationId):
    intent = claimCommittedIntentWithLease(notificationId)
    event = loadOriginalSecurityEvent(intent.eventId)

    requireRecipientAndTemplatePolicySatisfied(intent, event)
    payload = renderSafePayload(event, intent)

    attempt = persistAttemptBeforeExternalSend(intent)

    result = sendThroughProvider(
        payload,
        stableIdempotencyKeyIfProviderSupports(intent)
    )

    if result is ACCEPTED:
        recordProviderReferenceAndAcceptedStatus(attempt, result)
    else if result is RETRYABLE_FAILURE:
        scheduleBoundedRetryWithBackoffAndJitter(intent, attempt)
    else if result is PERMANENT_FAILURE:
        recordFailureAndEscalateOrUseApprovedAlternative(intent)
    else:
        markUnknownAndReconcileBeforeFurtherAttempts(intent, attempt)
```

The pseudocode does not assume every provider supports idempotency or lookup APIs. If reconciliation is impossible, the system may have to retry with a risk of duplicate delivery and document that limitation. Do not promise end-to-end exactly-once delivery solely from a database unique key.

A mandatory design requirement is that notification send retries must never re-invoke MFA change logic, issue extra backup codes, or extend recovery tokens.

### 9.3. Verifying Asynchronous Provider Feedback

If receiving webhooks or asynchronous receipts, verify the source using provider-supported mechanisms, deduplicate events, and map back to an attempt actually created by the system.

Do not use an `accountId` in an external payload to arbitrarily update account state. Delivery outcomes only update delivery records or trigger defined operational reviews; they never grant recovery authority.

Receipts can also arrive late or out of order. Preserve observation history, avoiding overwriting a delivered outcome with a late-arriving "accepted" callback. Likewise, do not treat all receipt types as a simple monotonically increasing state ladder: bounce or complaint feedback can add new information after an earlier event.

## 10. Properly Understanding Delivery States

For example, Amazon SES distinguishes `Send` events from `Delivery`; delivery denotes transfer to the recipient's mail server. This shows "API send succeeded" and "transferred to recipient mail server" are two distinct milestones. [AWS — Monitoring sending activity](https://docs.aws.amazon.com/ses/latest/dg/monitor-sending-activity.html).

In the service's model, one can define:

| State or Observation | What Can Be Concluded | What Must Not Be Concluded |
|---|---|---|
| `QUEUED` | Send intent was durably recorded | Provider received it |
| `SENDING` | An attempt is currently in progress | Notification left the system |
| `PROVIDER_ACCEPTED` | Provider reported accepting the request | User received or consented |
| `PROVIDER_DELIVERED` | Delivery outcome recorded per channel definition | Account owner actually read it |
| `RETRY_WAIT` | Retry scheduled after temporary error | MFA change was cancelled |
| `UNKNOWN` | Insufficient data to conclude attempt outcome | Safe to resend with guaranteed zero duplicates |
| `PERMANENT_FAILURE` | Error that should not be retried verbatim | Permitted to change recipient or lower recovery requirements |
| Open or click observation | Interaction recorded by tooling | Valid approval by account owner |
| Dispute report recorded | A report is being handled | All unauthorized privileges were blocked |

The state names above are conventions of the example, not a shared interface across all providers.

Do not use open tracking or click tracking to finalize recovery. Even if someone genuinely opened the email, that person could be an adversary holding the mailbox. Authorizing a request requires a ceremony or evidence per policy, not a tracking pixel.

If only one of several recipients succeeded, store per-destination outcomes. Do not collapse into "all received" and do not endlessly resend to already-handled destinations merely because another destination failed.

## 11. Late Notifications, Out-of-Order Delivery, and Waiting Periods

### 11.1. Preserve Historical Events, Reflect Current State

Example:

```text
10:00  Transaction R-482 transitions to pending MFA change.
10:05  Transaction R-482 is validly cancelled.
10:06  Cancellation notice reaches recipient.
10:20  Pending email from 10:00 finally arrives.
```

The system cannot recall every sent email. Therefore, each notification needs an event timestamp and appropriate reference code; the security area displays current state from the server.

If an unsent intent becomes obsolete, the worker may apply a policy to suppress the "pending" template or send an update with a clear event source. Record the reason and ensure actual events requiring notification are not lost.

Do not rewrite history to "recovery never happened" when it already completed before the method was later revoked. Those are two separate events, both potentially important for investigation.

### 11.2. Do Not Take Silence as Proof of Consent

A waiting period creates an opportunity to detect incidents, yet does not prove the recipient saw the alert. The channel may be lost, mail filtered, or the user unable to access it.

If policy specifies an action executes after a waiting period, the basis for granting authority remains the accepted evidence set alongside other conditions. It does not become a "nobody objected so it is the owner" method.

If a product requires a delivery condition before proceeding, clearly define which milestone is acceptable and how to handle failure to observe it. Do not call `QUEUED` "successfully notified" just to pass the check.

### 11.3. Deadlines and Operational Branches for Delivery Failures

A reference policy can set processing deadlines by criticality:

- Committed MFA changes take priority over re-notifying an unverified request.
- Temporary errors get bounded retries without blocking the queue forever.
- Template errors, invalid destinations, or prolonged failures escalate with operational alerts.
- Alternative channels are used only when the address and usage scope are permitted.

Do not automatically switch to a new email entered by the requester to improve delivery rates. Also do not turn an alert SMS into MFA reset authority because email is failing.

For an uncommitted high-risk change, the service may hold restricted authority or route for review when mandatory operational conditions are unmet. For a confirmed compromised method, containment must be handled per authority and incident policy, without waiting for the email provider to recover.

## 12. Abuse Prevention for Notification Systems

### 12.1. Do Not Turn Public Entrypoints Into Account Enumeration Tools

An API receiving a recovery email should not return "this account has an OTP app, sent to number ending in 1234" to just anyone.

OWASP recommends consistent response messages and request rate controls to reduce account enumeration and email or SMS flooding in password reset flows. This also applies when designing MFA recovery entrypoints. [OWASP — Forgot password request](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

Detailed delivery information should only appear in an appropriately authorized context. A public lookup code must not allow reading method lists, contact addresses, or dispute history.

### 12.2. Rate-Limit Traffic While Preserving Critical Alerts

Limits can combine internal account, destination address, request source, device, and system-wide scopes. If storing rate-limit keys derived from contact info, protect them so they do not become readable personal data lists in caches or logs.

Adversaries may generate many recovery requests to fatigue users or drown out real MFA change emails. Design must separate:

```text
Repeated public requests:
    Can be coalesced per anti-abuse policy.

Authorized method change events:
    Keep separate notification intent, priority, and full tracking.

Unauthorized-activity reports:
    Spam-protected rate limit while preserving a path for real incidents.
```

Do not put a "disable all security alerts" button inside public request emails to solve over-sending. Marketing preferences, notification settings, and mandatory safety alerts need separate policies; when a channel is suppressed, handle it transparently rather than pretending it was sent.

### 12.3. Restricting Privileges of the Sending System

Notification workers only need permission to read allowed content and update delivery status. They do not need permission to change MFA, view authenticator secrets, or issue account sessions.

If an email provider account is compromised, an adversary could forge alerts or gather metadata. Minimizing payload data, protecting sending keys, and supporting channel failover reduce blast radius; they do not make forged emails trustworthy.

Dispute paths must still verify authority at the core service. Do not trust an email that looks properly branded as sole evidence for account management actions.

## 13. Connecting Notifications to Session Control and Response

### 13.1. Notifications Must Reflect Outcomes of Authority Systems

Completing MFA recovery may accompany revoking old methods, rotating backup codes, restricting sessions, or invalidating pending recovery grants. Those actions must be executed in the responsible systems, not merely written into notification templates.

For example, if policy requires revoking sessions potentially belonging to an adversary, check how session cookies, refresh tokens, and access tokens are accepted in the actual architecture. A `notification_intent` row has no power to revoke them.

If effects are still propagating or tasks remain incomplete, displayed status must reflect that limitation. Do not call `RECOVERY_COMPLETED` proof that all of the user's physical devices are safe.

### 13.2. Post-Completion Disputes Are an Incident Response Path

Once a change is committed, cancelling a pending request is no longer meaningful. The flow must shift to incident assessment:

1. Identify the exact account and disputed transaction.
2. Triage the reporter's evidence and compromise signals.
3. Block unsafe authenticators or sessions using appropriate authority.
4. Review contacts, recovery codes, and related changes.
5. Re-establish accepted access paths in an appropriate environment.
6. Accurately notify actions taken and items still in progress.

Do not automatically restore the old method merely because the recipient clicked "Not me". The old method might itself be the stolen device or exposed secret.

Support paths must also work when the reporter no longer has MFA. Support staff view necessary references and evidence without requesting OTPs, PINs, or backup codes over chat to confirm authority.

## 14. Three Realistic Scenarios

### 14.1. Lost Phone While Safe Email Remains

Mai loses the phone holding her OTP app while still having access to a pre-established email. The service processes recovery evidence per policy, then revokes the method designated for replacement and enrolls a new method.

The completion notification is generated from the commit result and sent to still-suitable addresses. If there was an earlier notice about the request, the two messages still clearly distinguish "not yet changed" from "changed".

Mai receiving the email does not by itself make verification conditions sufficient. If confirming the new method or checking sessions is needed, that is a separate step in the service.

### 14.2. Receiving Channel Was Just Changed During Incident

An adversary changes the email and then begins changing MFA. If the worker simply reads the latest email and sends solely there, alerts could go straight to the adversary.

The system must examine contact versions, change origin, and still-safe pre-established channels. If an old email was previously confirmed lost control, do not automatically resend there merely because it has older history.

When no suitable deliverable channel remains, the system records the failure, applies restriction policy, or escalates handling. Do not use "unable to deliver alert" as a reason to let a new address self-prove authority to change MFA.

### 14.3. Provider Accepts Message While Worker Times Out

The service committed the change and send intent. The provider accepted the message, yet the worker failed to receive the response.

The attempt is held in unknown state for reconciliation or retry per policy. If resent and the user receives two emails, both describe the same event; there is no second MFA enrollment.

If a delivery callback arrives later, it updates that event's notification data. It does not re-invoke recovery logic and does not issue extra tokens to the recipient.

## 15. Operational Data and Verification Criteria

### 15.1. Measure Alerting Capability, Do Not Infer Consent

Useful metrics include latency from commit to first send attempt, deadline-miss rate by event type, delivery rate per channel definition, template errors, destination errors, retry counts, and unknown-outcome volume.

Coverage must be measured per send intent to destinations that had to be handled. A high send-success rate is meaningless if the system skipped creating intents for hard-to-reach destinations.

Time from receiving a dispute to evaluation or blocking related permissions can be tracked. Distinguish "form received" from "report verified" and "privileges handled". Do not optimize click or open rates and treat them as the rate of users confirming transactions.

Logs should include event ID, transaction ID, notification ID, channel type, safe error code, policy version, and timestamps. Restrict access permissions, retention periods, and data linkability; do not log secret contents merely for easy debugging.

### 15.2. Behaviors to Verify During Implementation

| Scenario | Expected Behavior |
|---|---|
| Unverified request received | Do not notify that MFA has been changed |
| MFA change rolled back | Do not send content claiming completion |
| MFA change committed then process crashes | Notification intent remains to be processed |
| Recipient email changed before worker runs | Do not redirect destination away from authorized decision |
| Historical address revoked due to compromise | Do not automatically restore as safe channel |
| Only in-app notification left while user is locked out | Appropriate support path or handling policy exists |
| Token or reference code belongs to another transaction | Cannot affect another account |
| Link scanner invokes GET | Does not cancel, remove MFA, or consume token |
| POST has token with wrong purpose or expired | Does not execute management action |
| Cancellation and completion arrive concurrently | Consistent outcome, do not report cancelled if change won |
| Webhook spoofed or replayed | No arbitrary updates, no MFA changes created |
| Timeout after provider may have accepted | Keep unknown state, do not assert unsent |
| Notification retry | Does not repeat recovery or extend authority |
| One destination fails, one succeeds | Track separately, do not conclude all destinations received |
| Pending notice arrives after cancellation notice | Has timestamps and path to view current state |
| Recipient opens email without responding | Do not treat as consent or sufficient evidence |
| Adversary floods public requests | Control traffic while preserving critical change alerts |
| Dispute after MFA change committed | Route to incident response, do not auto-restore old method |
| Notice states sessions were revoked | Backed by actual result from corresponding session controls |
| Preview appears on lock screen | Does not leak OTP, seed, or unnecessary sensitive details |

The table above represents design criteria for the system to be implemented, not test results already run.

A complete notification record must connect the security event, target account, recipient selection decision, sent content, outcome of each delivery attempt, and processed response. This chain enables alerts to assist in detecting account takeover without inadvertently creating another path to bypass MFA.
