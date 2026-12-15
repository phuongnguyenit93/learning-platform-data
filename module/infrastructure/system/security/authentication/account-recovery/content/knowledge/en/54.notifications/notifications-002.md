# Recovery completion notification

## 1. What role does a completion notification play?

An account recovery completion notification informs the account owner that a sensitive change has occurred. A legitimate actor can confirm the outcome; someone who did not perform it has an opportunity to spot signs of takeover and request support.

In a system supporting recovery for passwords, MFA, passkeys, or authentication devices, the notification must clearly state what was recovered. “Password reset” differs from “MFA device replaced,” and neither implicitly means all old access sessions were revoked.

Three messages must be distinguished:

| Message | Confirmed event |
| --- | --- |
| Recovery request received | The system received a request, without asserting the sender is the account owner |
| Waiting for verification or waiting out delay period | The workflow still has conditions to complete |
| Recovery completed | The mandatory changes of that exact operation have been recorded as effective under the business contract |

A successfully sent recovery link is not proof that the recovery process has completed. Opening an email, entering a correct OTP, or passing a verification step is also insufficient if mandatory steps remain.

The [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#user-resets-password) recommends sending an email after a password is reset and never sending the password in the email. This article extends notification design to other recovery forms in the same module; the state models and examples below are design proposals, not mandatory schemas of OWASP or NIST.

## 2. Choosing the right time to emit the completion event

The invariant to protect is:

> A completion notification must be based on a committed business outcome, not on an intent to act or a transient response.

For example, an MFA replacement operation after losing a phone may require: verifying sufficient evidence, binding the new method, disabling the lost method, consuming the single-use recovery grant, and applying session policy. Emit the completion event only when the conditions defined for that operation have been met.

Every product does not need the exact same list of conditions. What is mandatory from a design standpoint is that the final state, notification, and actual behavior must be consistent.

If credentials and sessions reside in two different systems, define a clear boundary:

- If session revocation is a completion condition, the workflow remains pending while the session system has not confirmed that condition.
- If the product allows credential replacement to complete first and tracks revocation separately, the notification must accurately describe what finished and what is still processing.
- Do not write “all devices have been signed out” merely because a revocation command was enqueued.
- Do not call MFA or a passkey “recovered” if only identity verification completed without binding a usable method.

A rolled-back operation must never leave behind a completion notification. A committed operation where the client lost connection may still have completed; retrying the request should reconcile against the stored outcome instead of emitting another success event for the same change.

## 3. Which channels should receive it so the account owner can notice?

If an attacker changes the email and the system only notifies the newly changed email, the notification may reach only the attacker. Recipient selection is therefore a security decision.

Notification channels should be resolved from authoritative account data under a defined policy. Do not take the recipient address directly from parameters of the completion request.

A policy may consider:

| Channel or address | What must be decided |
| --- | --- |
| Notification email confirmed before the event | Is it still suitable for alerts and has it been marked compromised? |
| Registered independent secondary channel | Can it increase the chance the account owner notices the event when the primary channel is lost? |
| New email or phone number in the workflow | Has it been verified, what notification types is it allowed to receive, and is a separate contact-change alert needed? |
| Push to a previously trusted device | The device itself might be the lost one; what content is permitted on the lock screen? |
| In-app notification | Useful after sign-in, but insufficient to reach someone who lost all ability to sign in |

Do not automatically restore an old address or re-grant access to an old method just to send an alert. A historical address may have been abandoned due to loss of control; its presence in history does not mean it is currently safe.

[NIST SP 800-63B-4, Section 4.6](https://pages.nist.gov/800-63-4/sp800-63b/events/#notification) describes independent notification for events such as account recovery. Within that standard's scope, the system must support at least two notification addresses and send to stored addresses, with specific provisions for postal addresses. Notifications must clearly instruct recipients how to contact support when repudiating the event. Products applying NIST must read all of these conditions in full; compliance cannot be inferred merely from sending one email.

For the illustrative design in this article, the recipient list is determined together with the completion event and stored as a protected, versioned reference. If at send time the channel is found to be marked unsafe, handle it according to policy rather than silently switching to a newly added address.

## 4. Content sufficient for recognition, minimal sensitive data

Recipients need to understand the event and know the next step. They do not need the entire recovery dossier.

A notification typically needs the following information:

| Element | Example and limits |
| --- | --- |
| Service name | Helps the recipient identify the relevant account |
| Masked account | Use an alias or masked identifier; consider privacy per channel |
| Completed change | “Password has been reset” or “MFA method has been replaced” |
| Event timestamp | State date, time, and time zone clearly; distinguish from email arrival time |
| Impact on access | Mention only revocations or restrictions that have actually taken effect |
| Action if not performed by recipient | Instructions to access the official app or support channel |
| Support reference code | Carries no login privilege and grants no data-viewing privilege |

Do not include in a completion notification:

- New passwords, OTPs, backup recovery codes, or MFA app seeds.
- Password reset tokens, recovery session tokens, or auto-login links.
- Passkey private keys or secret data of authentication devices.
- ID document images, verification answers, or detailed descriptions of identity evidence.
- Cookies, authorization headers, or request payloads used for recovery.

Approximate location or device description should appear only when backed by sufficiently reliable and useful data. IP addresses do not prove who performed an action; IP geolocation can be inaccurate due to VPNs or mobile networks. Do not turn location guesses into definitive claims.

SMS and push have limited space and easily appear on lock screens. Short messages can be used, directing recipients to open the official app to view details after appropriate authentication.

## 5. Completion notification template

The example below is for a completed password reset; timestamps and reference codes are illustrative only.

```text
Subject: Your account password has been reset

The password for the account identified as p*** was reset
at 14:20 on 2026-11-24, UTC+07:00.

If you performed this action:
Sign in through the official app or website using your new password.
You can review your authentication methods in the Security section.

If you did not perform this action:
Open the app or navigate directly to the official website,
select Help > Account Security, and report the event.
If you cannot sign in, use the public support channel
published on the official website.

Support reference: REC-EXAMPLE-2048

We will never ask you to reply to this message with your password,
OTP, or recovery codes.
```

The template does not say “ignore if this wasn't you.” Someone who did not perform the action is precisely the person who needs the clearest response instructions.

For MFA or passkey replacement, replace the event description with the exact method that was changed. Add “old sessions have been revoked” only if the system has confirmed evidence of that within the stated scope.

Notifications should not automatically log the recipient in. OWASP also recommends having users sign in via the normal mechanism after resetting a password, rather than automatically creating a session from the recovery step. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#user-resets-password)

## 6. Reporting links must not become a second recovery path

A “I did not do this” button can help users react quickly, but what it is allowed to do must be defined.

Receiving a notification does not by itself prove the reader is the account owner. Emails can be forwarded, phone numbers can belong to someone else, and link-scanning software can visit URLs before the recipient does.

A cautious design can use a link that only opens an instruction page or report-intake page. The server must still check appropriate permissions before sensitive actions.

Important boundaries:

1. Do not use GET requests to directly change credentials, restore old methods, or disable the entire account.
2. Do not allow a public reference code to substitute for identity verification.
3. Do not undo new credentials by restoring credentials that may already be compromised.
4. Do not turn a forwardable notification link into a full-privilege session.
5. Protect write operations against CSRF, rate-limit abuse, and require confirmation commensurate with impact.

Reports may need to be accepted even when the account owner cannot sign in. That intake flow only records the suspicion and triggers risk-based handling; it does not grant account control.

If policy allows temporary restrictions upon receiving a report, evaluate the risk of others using this feature to cause denial of service. Restriction levels, verification conditions, durations, and support procedures must be defined in advance.

Links in notifications must be built from trusted domain configuration, not from arbitrary URLs supplied by callers. Do not place secrets in parameters just to make the link “more convenient.”

## 7. Binding notifications to outcomes with an outbox

Do not send a success email before the account-modifying transaction commits. If the transaction rolls back, a sent email cannot be rolled back like a SQL row.

Conversely, simply calling the email service after commit without persisting the send intent can lose the notification if the process crashes between the two steps.

[AWS Transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) bridges the gap between writing data and emitting events by storing the event in the same transaction as the business change, then relaying it after commit. The relay mechanism can repeat deliveries, so handlers must manage duplicates.

Applied to this article:

```text
In the completion write unit:
  confirm recovery conditions are met
  persist security changes within the same transaction scope
  transition request to the appropriate terminal state
  write RecoveryCompleted event and notification intent
COMMIT

After commit:
  relay reads committed event
  sender resolves destination list per policy
  generate minimal message and send
  track results separately per destination and per channel
```

Illustrative event:

```yaml
eventId: evt_example_7d2
eventType: RecoveryCompleted
accountRef: acct_example_41
recoveryRequestRef: rr_example_89
completedAt: "2026-11-24T07:20:00Z"
changeKind: MFA_REPLACED
securityRevision: 12
recipientPlanRef: rp_example_22_v1
templateVersion: recovery-completed-en-3
```

Identifiers are examples only. The payload carries no tokens, OTPs, passwords, or identity evidence. Recipient references require access control; if addresses are stored directly, protect that data and apply an appropriate retention period.

No field in the event proves by itself that session revocation has taken effect in another system. If the notification needs to state that outcome, it must come from the corresponding authoritative data.

## 8. Tracking sends, retries, and duplicates

Recovery outcome and notification delivery outcome are two separate state dimensions.

| Illustrative notification status | Meaning |
| --- | --- |
| PENDING | Send intent recorded but not yet processed |
| PROVIDER_ACCEPTED | Provider accepted the request; does not prove user received it |
| DELIVERED | A delivery signal exists as defined by the channel |
| RETRY_SCHEDULED | Transient error undergoing bounded retry |
| FAILED_PERMANENT | Error that cannot continue automatic processing under policy |
| UNKNOWN | Outcome of the previous send attempt not yet determined |

Even `DELIVERED` does not prove the account owner read or consented. Tracking pixels, email opens, and link visits are not authentication evidence.

Deduplication keys may include `eventId + recipientRef + channel + templatePurpose`. Keying only by account could accidentally swallow notifications for a new completion event.

If the sending service accepted the request but the sender lost the response, resending can create a duplicate. Use the provider's idempotency key when supported and manage internal state; do not assume or claim emails are delivered exactly once.

Retries must distinguish transient errors, address errors, and policy errors. Apply backoff with jitter, retry caps, and alerts when backlog exceeds operational budgets. Thresholds are product configurations, not universal constants.

When one destination fails, do not mark the whole group as sent. Allowed alternate channels or operational escalation can be used; do not send to an arbitrary caller-supplied address to “rescue” the notification.

If a notification arrives late, preserve the original event timestamp and allow checking the latest state via official channels. Do not replace the completion time with the retry time or imply the current account state is still identical to the event time.

## 9. Abuse prevention and operational audit protection

An actor may generate many recovery requests to cause alert fatigue. Initiation notifications and completion notifications should have separate event types and processing budgets so unverified request traffic does not drown out alerts about actual changes that occurred.

Measures that can be combined include:

- Emit completion events only from valid server-side state transitions.
- Deduplicate repeated processing of the same event while still distinguishing different completions.
- Rate-limit resend requests from the UI; do not allow an arbitrary request to email multiple people.
- Monitor latency from `completedAt` to first send, backlog age, and failure rates per channel.
- Alert operations internally when a notification channel suffers prolonged failures.
- Verify the source and integrity of provider callbacks, handle duplicate callbacks, and restrict update permissions.
- Restrict read access to notification content and contact data; never log recovery secrets.

If delivery callbacks are used, update according to the channel's status definitions and verifiable event ordering. A stale callback arriving late should not arbitrarily overwrite a newer outcome.

Notification send failure is not a reason to automatically make a consumed token valid again or restore a lost authentication method. Committed business recovery must remain consistent; delivery issues are retried, reconciled, and handled under policy.

## 10. Applied scenarios

### Lost phone, MFA replaced successfully

Lan loses her MFA device and completes the verification flow under policy. The system binds the new method, handles the lost method, consumes the recovery grant, and satisfies completion conditions.

An event is recorded alongside the outcome. Notifications are created for allowed channels per account policy. The content states the MFA replacement, timestamp, and contact path if Lan repudiates it. It contains no MFA secret or new backup codes.

### The actor also changed the email

Do not assume sending only to the new email. Policy must determine independent alert destinations, considering the trustworthiness and status of each address. Verifying the new email and notifying recovery completion are two separate purposes.

### Email provider experiences an outage

The recovery outcome and notification intent are already persisted. The sender records a transient error, schedules retries, and tracks secondary channels if policy allows. The UI can confirm that recovery completed without claiming the email has reached the user.

### Recipient repudiates the event

The recipient opens the official app or support page directly and provides the reference code. The system accepts the report, applies risk-based account protection workflows, and requires appropriate evidence before re-granting access. Repudiation does not automatically roll back all changes.

A useful completion notification connects three things: accurately reflecting the change that occurred, reaching the account owner through appropriate channels, and providing a safe response path if they did not perform the event.
