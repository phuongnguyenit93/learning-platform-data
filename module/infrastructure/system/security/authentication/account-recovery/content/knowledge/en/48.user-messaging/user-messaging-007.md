# Compromise notification — Notifying when an account shows signs of compromise

## 1. Role in the account recovery flow

A compromise notification is a notification that helps the account owner recognize an event potentially linked to unauthorized access and know how to respond safely. In account recovery, that event could be an unfamiliar MFA change request, adding a passkey after recovery, changing a recovery address, or confirming an access session controlled by an attacker.

A useful notification must answer four questions:

1. What happened, and at what time?
2. What does the system know for certain, and what remains suspected?
3. What protective measures have taken effect?
4. What should the recipient do if they do not perform the action?

Notifications are a detection and response-coordination layer. They do not themselves prove the reader is the account owner, do not replace identity verification, and do not themselves revoke sessions or authentication methods.

**Example:** Someone loses their phone and requests MFA recovery. If a new passkey is added after recovery completes, the account owner needs an opportunity to detect that addition via an appropriate notification channel. Displaying only “recovery succeeded” in the browser executing recovery will miss the account owner if that very browser is controlled by an attacker.

NIST SP 800-63B-4 describes independent notifications for events such as authenticator binding and account recovery; notifications need instructions along with contact information for the recipient to repudiate the event. When applying this standard, read the full requirements on notification addresses and delivery methods in [Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-notifications).

The event models, sample phrasing, and queue organization below are illustrative design options for an account recovery service, not mandatory schemas of the standard.

## 2. Distinguishing an event from a compromise conclusion

The same operation can appear in legitimate recovery or in an attack. Notifications should separate **observed event**, **risk assessment**, and **handling outcome**.

| Situation | What is known | Appropriate phrasing |
| --- | --- | --- |
| Password recovery request exists | Someone submitted a request; sender unidentified | “A password recovery request was made.” |
| Recovery shows unusual signals | System detected indicators requiring review | “We detected recovery activity that needs your review.” |
| MFA method was replaced | Change was recorded successfully | “Your two-step verification method was changed.” |
| Account owner reports not making the action | Repudiation feedback received; handle per feedback trustworthiness | “We received your report of activity you did not authorize.” |
| Evidence establishes unauthorized access | Event confirmed within scope of evidence | “We confirmed unauthorized access occurred on your account.” |

Do not jump from an unfamiliar IP address, new browser, or unusual location to a definite conclusion that “your account was hacked”. VPNs, mobile networks, and new devices can produce similar signals.

Conversely, if unauthorized access is already confirmed, saying “there was minor activity” downplays severity and keeps users from understanding why action is needed.

Each notification should stick to one primary event. If multiple related steps occurred, present a timeline in the security center instead of merging them into a vague sentence like “account had changes”.

## 3. Separating public notifications from alerts sent to the account owner

The recovery email entry screen typically has not authenticated the user. Responses here must not become a tool to check whether an email has an account.

Example public response:

> If the information you entered matches a recoverable account, we will send instructions through your registered channel.

Detailed alert content goes only through selected notification channels or interfaces with appropriate access permissions. Do not display on a public screen that “this account is under investigation”, “the user has three passkeys”, or “the backup email is…”.

OWASP recommends consistent responses for forgot-password requests and controlling bulk sending to prevent account enumeration and inbox flooding. See [Forgot Password Request](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

Sending an alert also does not mean the system accepted the recovery request. Content must clearly distinguish:

- **Request received:** password or authentication methods have not yet changed.
- **Pending processing:** verification steps or policy waiting periods remain.
- **Change completed:** new state has taken effect.
- **Protection applied:** describe only actions the system actually completed.

## 4. Choosing channels when contact info might also be compromised

An attacker might change the email or phone number before performing recovery. If alerts go only to the newly changed address, the very person needing protection will not receive them.

When designing channel selection, record the provenance and change history of notification addresses: when the address was verified, which transaction changed it, and whether the user reported losing control of it. Merely “being on file” does not itself prove a channel is still safe.

| Channel | Practical value | Limitations to account for |
| --- | --- | --- |
| Registered notification email | Reaches user outside the active recovery session | Mailbox may be compromised or have forwarding rules |
| Push to registered device | Can reach a different device from the one performing recovery | Device may be lost; content may show on lock screen |
| SMS to registered number | Useful when user lacks an app session | Vulnerable to SIM swap, forwarding, or number recycling |
| In-app security center | Displays history and latest status | Users who lost all access may be unable to open it |

Multiple channels provide independent benefit only if they do not all depend on a single lost point of control. Email and an email app on the same stolen phone do not automatically form two independent communication paths.

In an implementation example, the system snapshots eligible notification channels before a sensitive change while applying current policy on destination addresses. Indicators of an unsafe channel must be re-checked before every resend. Snapshots preserve evidence of the initial choice, yet do not justify ignoring new information.

Do not arbitrarily send to every historical address: an old email may have been deactivated or belong to someone else. Retaining an old address to alert about a change and restoring that address as a recovery method are two decisions with different risks.

If no channel remains safe to use, record this status and transition to an appropriate support flow. Do not automatically lower verification standards just because an alert could not be delivered.

## 5. Minimum content and disclosure level

A practical notification structure has five parts:

1. **Event-describing subject:** clear enough to recognize, avoiding panic.
2. **Event and time:** which operation, already happened or pending, with timezone.
3. **Sufficient recognition context:** device type, browser, or approximate region if helpful.
4. **Protection status:** what is finished, what is pending, and remaining limits.
5. **Response instructions:** path into the official app and how to report unrecognized activity.

The time should reflect when the event occurred, not be replaced by when the email was sent. A delayed email needs to let recipients distinguish the two timestamps.

Device and location details only aid recognition. User-set device names may be untrustworthy; IP-derived location data may be inaccurate. Normalize, bound length, and escape content put into HTML so input data cannot turn into spoofed instructions inside the notification.

Do not put passwords, OTPs, recovery codes, TOTP secrets, session tokens, identity documents, or recovery-granting links into incident alerts. If the flow has a separate email issuing recovery codes, clearly distinguish that email's purpose from an alert.

Detail levels can vary by surface:

| Display surface | Illustrative content |
| --- | --- |
| Lock screen | “Security activity needs review. Open the app to view.” |
| Alert email | Change type, timestamp, protection status, and guidance to enter security center |
| Access-controlled security center | Timeline, affected methods, authorized handling options |

Partially masking an email reduces disclosure yet does not guarantee anonymity. Event IDs should also be non-privileged lookup references, not sequential IDs usable to inspect another person's case.

## 6. Two guidance branches for the recipient

### When the recipient performed the action

Guidance should be brief and state specific conditions:

> If you changed your authentication method at the time above, open the app to verify the new method. You do not need to reply to this email.

If mandatory steps remain, state them clearly. For example, do not write “no action needed” when the user still must set up MFA again or finish verification.

### When the recipient did not perform it or is unsure

Provide one primary, easy-to-find action:

> Open the app from your familiar icon, go to Security → Recent Activity, and select “I did not do this”.

If the user cannot sign in, there must be a support path from the official site. Do not force them to use the very MFA method they just lost in order to report that their account may be compromised.

Receiving a report and granting account change privileges can have different verification levels. Suspicion reports can be accepted first, while changing emails, removing authentication methods, or transferring account authority must meet corresponding policies. Someone holding a copy of an alert email is not automatically allowed to do those things.

Avoid threats like “click within 30 seconds or your account will be deleted”. If a real deadline exists, present the absolute deadline, timezone, and consequences accurate to system state.

## 7. The “I did not do this” button must not become a new vulnerability

Links in emails can be accessed automatically by mail scanners, previewers, or browsers. Therefore, a GET request opening an alert page should not itself alter account state.

An illustrative flow:

~~~mermaid
flowchart TD
    A[Recipient opens alert] --> B[Info page on official domain]
    B --> C[Select report unrecognized activity]
    C --> D[Receive report and assess trustworthiness]
    D --> E{Action type}
    E --> F[Risk-scoped protective measure]
    E --> G[Additional verification for sensitive changes]
    F --> H[Record event and respond with status]
    G --> H
~~~

If the product has a dedicated token for reporting incidents, that token must be separate from recovery tokens, scoped by purpose, expiration, and usage count. Opening the page does not consume the token or make changes; the confirmation action happens via a separate request protected appropriately for the endpoint's authentication mechanism.

An incident report token may allow sending a signal or requesting scoped protection. It should not allow choosing a new password, adding a passkey, or changing code-receiving addresses. Nor may that token be exchanged for a full sign-in session.

Even a low-impact temporary suspension still needs evaluation for denial-of-service abuse risk. An outsider submitting reports must not arbitrarily lock someone else's account permanently. Automated protection levels must be grounded in evidence, impact, and recoverability.

After intake, the UI must distinguish “report received” from “access revoked”. Do not display the latter when only a background job has been queued.

## 8. Notification templates by state

Product names, timestamps, and event IDs below are illustrative only. Protective statuses in templates may be used only when matching actual results.

### Template A — MFA change completed, no compromise conclusion yet

~~~text
Subject: Two-step verification method changed

At 14:10 on 23/11/2026 (UTC+07:00), the two-step verification
method for account p***@example.com was changed.

If you performed this action, open the app to review
your new method.

If you did not perform it or are unsure, open the app
from your familiar icon, go to Security → Recent Activity,
and select “I did not do this”.

If you cannot sign in, visit Help on the service's official
site to report the incident. Support staff will never ask you
for OTPs, passwords, or recovery codes via email or phone.

Event ID: SEC-R8M4
Use this ID only for reference when contacting support.
~~~

OWASP considers changing MFA a high-risk operation and recommends re-authentication and out-of-band notification. The alert in the template does not replace those controls. See [Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

### Template B — Incident confirmed, partial handling still running

~~~text
Subject: Security check needed after unauthorized access

We confirmed unauthorized access to your account at
14:18 on 23/11/2026 (UTC+07:00).

The passkey added during this event has been disabled.
Ending old access sessions is currently processing.
You can view the latest status in Security Center.

Open the official app and follow the account recovery
instructions. If you cannot access it, use Help on the
official site and provide event ID SEC-K2V7.

Never send passwords, OTPs, or recovery codes to anyone
contacting you claiming to be support staff.
~~~

Template B does not promise “your account is completely safe”. Disabling one passkey does not itself prove that other sessions, refresh tokens, recovery methods, and access privileges have all been handled.

Each service has different session and token scopes. Notifications may say “ended all sessions” only when the actual revocation mechanism fulfills that assertion, including distributed limits or still-valid tokens.

## 9. Pairing protection state with notification delivery

In an event-driven design, minimal data can be split into three layers:

| Layer | Data examples | Purpose |
| --- | --- | --- |
| Security event | eventId, internal accountId, occurredAt, event type, confirmation level | Record what happened |
| Protective action | action type, status, completedAt, scope | Determine what is permitted to be asserted |
| Notification delivery | channel, internal recipient, templateVersion, attempt, providerStatus | Track transmission |

One event can have multiple protective actions and multiple deliveries. Do not use a single shared “success” variable for account changes, session revocation, and sending emails.

The pseudocode example below illustrates a transactional outbox when state changes and outbox records reside in the same database:

~~~text
transaction:
    event = recordSecurityEvent(observedFacts)

    completedAction = applyLocalProtection()
    protectionState = persistProtectionResult(completedAction)

    recipients = selectRecipientsUsingNotificationPolicy(event)
    insertOutbox(event.id, recipients, protectionState.version)
commit

dispatcher:
    claimPendingOutboxItem()
    loadCurrentEventAndProtectionState()
    recheckRecipientSafetyAndAuthorization()
    renderApprovedTemplate()
    sendNotification()
    recordProviderOutcome()
~~~

An outbox prevents the case where changes committed yet the process died before recording what needs sending. It does not guarantee emails appear exactly once and does not bring external service operations into the same database transaction.

If revoking sessions in another service, the initial outcome may be “processing”. Only after completion evidence exists is the corresponding status update generated. Do not delay critical alerts just to wait for every measure to finish; current outcomes can be notified immediately and updated later.

An illustrative deduplication key is:

~~~text
(eventId, recipientInternalId, channel, notificationPurpose, protectionVersion)
~~~

This key distinguishes resending the same notification from a meaningful update. It should not use raw contact addresses as publicly observable data. If the provider does not support deduplication and a timeout occurs after accepting the message, duplicates can still occur; content must be designed so that case is not mistaken for a new incident.

Delayed notifications should display the event timestamp and direct users to view the latest status. Do not resend a “processing” template as if it were the current state when the system already has a new outcome.

## 10. Delivery failures, flood prevention, and operational observability

Do not conflate transmission states:

- **Queued:** there is a job to send.
- **Provider accepted:** the provider received the request.
- **Delivery signal received:** callback or corresponding result received.
- **User responded:** action recorded through the product flow.

Even a delivery signal does not prove the account owner read it. Loading tracking pixels or clicking links can be triggered by proxies and automated scanners; do not use them as identity verification evidence.

For temporary errors, retry with backoff, jitter, and bounds. For invalid addresses or channels reported compromised, transition to an appropriate handling state instead of looping indefinitely. Provider callbacks must be authenticated; callback data has no authority to alter account protection state.

Flood prevention needs to separate two groups:

| Group | Illustrative control |
| --- | --- |
| Unauthenticated, repeated recovery requests | Limit by account, source, and behavior pattern; coalesce notifications appropriately |
| Confirmed events or new sensitive changes | Dedicated priority; avoid being masked by the repeated-request quota |

Attackers can send floods of low-stakes requests to make users ignore real alerts. Therefore, a blanket quota like “one email per account per day” can cause critical events not to be notified.

Useful operational metrics include latency from event to queuing, send latency, failure rate by channel, overdue send jobs, and unhandled repudiation reports. Time targets must be defined per service risk level; do not treat an illustrative milestone as a universal requirement for every product.

Logs should record event IDs, template versions, and handling status. Restrict logging full message bodies, full addresses, or investigation details; never log authentication secrets. Log access permissions and retention periods must match the data collected.

## 11. End-to-end example: recovery abused to add a passkey

Suppose Mai loses her phone. While Mai is trying to recover her account, someone else gains access to her mailbox and runs recovery to add a new passkey.

**Step 1 — Request received:** The public screen returns a consistent response. Internally, the request and risk signals are recorded, without yet asserting takeover and without treating that request as sufficient reason to change MFA.

**Step 2 — Sensitive change occurs:** Once the flow allows adding a passkey, the system generates an authenticator-binding event. Alerting is handled separately from the passkey-addition transaction; notifying only inside that same session will not help Mai detect it.

**Step 3 — Contact via appropriate channel:** If another device still has a secure push channel, Mai can receive the alert there. The compromised email is not treated as independent evidence simply because the email delivered successfully.

**Step 4 — Mai reports she did not do it:** The report is accepted with an event ID. The system evaluates evidence to apply protective measures; returning ownership and replacing recovery methods still go through appropriate verification workflows.

**Step 5 — Progress notification:** If the passkey is disabled yet old sessions have not finished revoking, content must reflect the two distinct states. When finished, the security center updates the outcome and guides reviewing related changes.

This example shows that a clear notification works only when there is a usable response path and trustworthy server-side state. An account owner who lost sign-in access still needs a way to report incidents; someone holding a session is also not automatically treated as the legitimate account owner.

## 12. Decisions that must be documented in the design

So that writers and implementers share the same contract, the design document should specify:

- Which events trigger alerts, and which confirmation levels allow each wording.
- Policy for selecting recipients and handling recently changed addresses, old addresses, and suspected compromised channels.
- Which protective states are permitted to be asserted as completed.
- The path to report unrecognized activity for signed-in users and users who lost access.
- Exact permissions of incident-reporting links, along with ways to prevent unintended actions by mail scanners.
- How to handle delayed sends, duplicates, delivery failures, and state updates after the initial alert.
- What level of data is permitted on each channel and in operational logs.

These decisions connect notification content to the actual behavior of the recovery service. Users need to know what happened, what has been protected, and what next step they can take safely.
