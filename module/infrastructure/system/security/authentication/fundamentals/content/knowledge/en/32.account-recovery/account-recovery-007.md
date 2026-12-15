# Recovery Notifications

> **Chapter:** Account recovery  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Safely notifying users of account recovery events, selecting previously verified contact channels, minimizing information exposure, and providing a response path for unauthorized recovery requests.

## 1. What Is a Recovery Notification?

A **recovery notification** is a security message sent when a significant event occurs during an access recovery workflow—such as initiating a recovery request, completing a credential reset, changing a recovery method, or revoking sessions post-recovery.

The goal of notifications is to keep the account owner aware of account activity, help them detect requests they did not initiate, and tell them how to respond via official channels. Notifications also create an operational trail that helps systems and support teams investigate incidents.

For example, a user loses their phone and starts account recovery using a recovery code. The system sends an alert to their previously verified email address stating that recovery has started and explaining how to report if they did not initiate it. Once recovery succeeds, the system sends a second notification summarizing key security changes and advising them to review active devices and sessions.

A notification is neither proof that the recipient owns the account nor an approval step for recovery unless a protocol is explicitly designed that way. Someone holding access to an inbox or phone number may not be the rightful owner; contact channels can be compromised, forwarded, or shared.

### Learning Outcomes

After this lesson, learners can:

- Identify recovery events that require sending notifications.
- Distinguish notifications for started, pending, completed, failed, and security-change events.
- Select previously verified channels and handle cases where a channel was just changed.
- Design message content that neither over-discloses data nor reveals account existence.
- Provide a reporting path for unauthorized activity without turning emails into credentials.
- Handle delayed, duplicate, failed, or misdelivered notifications.
- Connect notifications to session revocation, credential replacement, and auditing.

## 2. Why Are Notifications Part of Account Recovery?

Account recovery is a high-risk moment. Users may have lost devices, credentials, or access to primary authentication channels. Attackers may also exploit the workflow to take over accounts via social engineering, SIM swapping, email compromise, or support abuse.

Notifications reduce time-to-detection. If a recovery request was not initiated by the account owner, they can react before an attacker swaps credentials, adds recovery methods, or establishes new sessions.

A sound design must answer:

- Which events trigger notifications, and when?
- Which channel receives them, and when was that channel verified?
- How much detail should the notification include so the user recognizes it without helping attackers?
- How can the recipient report unauthorized activity or get help?
- If a notification fails to deliver, should recovery continue?
- How do we prevent sending alerts to an address newly added by an attacker?

### Notifications Do Not Replace Recovery Controls

An alert email does not prove a recovery request is legitimate. Nor does delivering an SMS code prove the recipient is the account owner if the phone number was recently hijacked. The recovery workflow must still enforce evidence checks, policies, and risk evaluation; notifications serve as an awareness and response layer.

## 3. Events That Should Trigger Notifications

Not every visit to a recovery page warrants an alert. Choose security-meaningful events to avoid notification fatigue that causes users to ignore real warnings.

| Event | When to send | Goal |
|---|---|---|
| Recovery request received | After the system records the request | Inform the user a recovery workflow is underway |
| Recovery requires more evidence | When transitioning to pending state | Clarify no credentials have changed yet |
| Recovery approved | When the approval decision is recorded | Provide advance notice or completion notice per policy |
| Credential reset | After the update succeeds | Alert on sign-in method changes |
| Recovery method added/changed | After the change takes effect | Help detect unauthorized email/phone or backup factor edits |
| Recovery failed or rejected | When the outcome matters to the owner | Flag notable activity and offer a support path |
| Sessions/tokens revoked | After revocation or workflow completion | Explain why the user must sign in again |
| Account unlocked | After state transitions | Notify that the account is accessible again |
| Recovery cancelled | When user or system cancels the request | Confirm the workflow has ended |
| Repeated anomalous recovery requests | When an alert threshold is crossed | Warn of potential abuse without exposing detection logic |

### Separating Timeline Milestones

A workflow can span hours or days. Never reuse one generic message across every state. Distinguish:

1. **Received:** the system logged the request.
2. **Pending:** the request is awaiting evidence, review, or a waiting period.
3. **Approved:** the request was approved per policy.
4. **Completed:** credentials or account state actually changed.
5. **Rejected/Expired/Cancelled:** the request did not finish.

A "request received" notification must never read like "account recovered." Likewise, an "approved" notification does not mean new credentials have been successfully enrolled.

## 4. Choosing Notification Channels

Notification channels should be verified prior to the recovery event and reasonably independent of the channel being used to recover. Never default to alerting only the email address or phone number freshly supplied inside the recovery request itself.

### Common Channels

| Channel | Advantages | Risks/limitations |
|---|---|---|
| Previously verified email | Can carry clear instructions and support info | Mailbox may be compromised, forwarded, or shared |
| SMS to previously verified number | Fast and widely reachable | SIM swap, port-out, lost phone, and lower reliability in some threat models |
| Push notification on registered app | Can bind to device/app installation | Push token may be stale, device lost, or app uninstalled |
| In-app notification | Rich context and clear history | Useful only if the user retains an active safe session |
| Verified support channel | Helpful for manual or high-risk flows | Vulnerable to social engineering or overload |

### Prioritize Pre-Recovery Channels

For example, if a user requests changing their recovery email from A to B, security notifications should go to previously verified A—at least during the transition window per policy. Notifying only B lets an attacker change the channel and control alerts about that very change.

If all old channels are unreachable, never trust a new channel solely because the requester typed an address or phone number. Apply alternative verification workflows, waiting periods, and appropriate risk controls.

### Backup Channels and Independence

Two email addresses forwarding into the same inbox are not independent channels. SMS and email on a single compromised phone can also fail together. Assess independence by whether a single failure lets an attacker control multiple channels.

## 5. Safe Notification Content

A recovery notification should be specific enough for the user to recognize the event without leaking secrets, excessive identifying details, or internals that help attackers tune attacks.

Usually helpful information:

- Name of the notifying service or organization.
- Event type: recovery requested, credential changed, or recovery completed.
- Approximate timestamp with an explicit time zone.
- Current status: received, pending, completed, or cancelled.
- Limited non-sensitive context if truly useful, such as general device type or approximate region.
- Instructions to open the official app or website manually for details.
- How to report if the recipient did not initiate the request.
- Official support channels and a non-privileged reference code.

Avoid including in notifications:

- Passwords, recovery codes, OTPs, or tokens.
- Full personal identifiers, government ID numbers, or proofing records.
- Session IDs, access tokens, refresh tokens, or device markers.
- Recovery security answers or details of submitted evidence.
- URLs embedding credentials or tokens capable of completing recovery.
- Information about other accounts or unnecessary internal metadata.

### Reference Codes Are Not Authentication Secrets

A reference code helps support locate an event in audit logs. It must never function as a recovery code, grant access to sensitive data, or replace verifying the person contacting support.

### Targeting the Right Audience

Where emails might be shared or forwarded, avoid showing full account numbers, home addresses, or legal names unnecessarily. Keep wording neutral and direct users to sign in to the official app to view details after authentication.

## 6. Notification Templates

### When a Recovery Request Is Received

~~~text
Subject: Account recovery request received

We received a request to recover access to your account
at 14:32 on 22/11.

Your request is being processed. Your account and current sign-in methods
have not changed as a result of this notice.

If you did not make this request, open the official app or website
by entering the address yourself, then go to Security to report unrecognized
activity. You can also contact support through the official channel
listed inside the app.

We will never ask you to send passwords, OTPs, or recovery codes by email.
~~~

### When Recovery Completes

~~~text
Subject: Your account has been recovered

Your account recovery process completed at 15:05 on 22/11.
A sign-in method was updated as requested.

If you made this change, sign in through the official app and
review your registered devices, active sessions, and recovery
methods.

If you did not initiate this request, report it immediately via our official
support channel so we can protect your account and revoke related sessions.
~~~

These templates are illustrative. Tailor wording to actual state; never state that credentials changed if the operation has not succeeded.

## 7. Do Not Turn Notifications into Phishing Vectors

Recovery emails and SMS alerts are prime phishing targets. Attackers send spoofed alerts, insert links to lookalike sites, or ask users to reply with OTPs.

Organizational notification design should:

- Use a consistent, recognizable sender name and domain.
- Never ask users to reply to emails with passwords, OTPs, or recovery codes.
- Prefer instructing users to open the official app/website directly.
- When links are included, use official domains, HTTPS, and avoid URL shorteners or unvalidated redirects.
- Never embed long-lived recovery tokens in query strings or fragments.
- Avoid fabricated urgency designed to rush users into careless clicks.
- Explicitly remind users the organization never requests secrets over email or SMS.

### Action Links Can Be Dangerous

A "Cancel recovery" or "This wasn't me" link can be useful, yet if the link carries a bearer token authorized to cancel or alter recovery, anyone obtaining the email can trigger it. Consider:

- Routing users to an official page that requires appropriate authentication.
- Binding actions to sessions and CSRF protection.
- Using short-lived, single-use, tightly scoped tokens if an action link is truly needed.
- Never letting notification links automatically complete sign-in or change credentials.
- Offering a support path if the user has lost access to all old channels.

Notifications can guide users to help, but opening an email must never count as authentication.

## 8. Guiding Users When They Do Not Recognize a Request

An alert is only valuable if the recipient knows what to do. Guidance should be concise, consistent, and immediately actionable.

Suggested response steps:

1. Do not click unfamiliar links or reply with OTPs or recovery codes.
2. Open the official app or website yourself using a bookmark or known address.
3. If still signed in, check recovery status and active devices/sessions.
4. Report unrecognized requests via built-in security settings or official support.
5. If account compromise is evidenced, request revocation of related sessions, tokens, and credentials.
6. Check recovery email/phone, passkeys, MFA, and newly added devices.
7. Rotate credentials or re-proof following guidance from verified support channels.

Do not ask users to investigate IP addresses or pinpoint exact locations themselves; those signals can be inaccurate and misleading.

### Report Buttons Are Not Approval Buttons

A "This wasn't me" action can signal the system to review or pause recovery. It should not permanently lock an account from a single unverified click, as attackers could abuse it for denial of service. Verify the reporter and apply proportionate responses.

## 9. Notifications Across Recovery Stages

### Before Credentials Change

When a new request arrives, notifying previously verified channels lets the user know a workflow has started. If a waiting period applies, state the status and expected timeline per policy without disclosing fraud-detection logic.

### During Waiting Periods

If extra evidence is required or a cooldown is active, clarify that the account has not been recovered yet and explain what the user can do next. Never emit duplicate alerts on every backend retry.

### When Recovery Completes

State clearly which change actually took effect—for example, credentials reset or recovery method updated. If some steps remain incomplete, state partial status accurately.

### Post-Recovery

The system may:

- Revoke old sessions per policy.
- Invalidate used recovery codes.
- Mark lost or suspected exposed credentials as revoked.
- Require re-enrolling MFA/passkeys if needed.
- Enforce a waiting period before high-value actions.
- Send separate alerts when new recovery channels or authenticators are added.

Notifications must accurately mirror executed actions. Never claim all sessions were revoked if an offline RP or self-contained token remains valid.

## 10. Handling Contact Channel Changes

Changing an email or phone number is sensitive because those channels govern future notifications and recovery.

A secure workflow can:

1. Authenticate the requester with an appropriate existing factor.
2. Verify the new channel via a dedicated flow.
3. Notify the old channel that was previously verified.
4. Enforce a cooldown or limit sensitive actions if risk is elevated.
5. Let the user report unwanted changes.
6. Switch the primary channel only after all conditions pass.
7. Log timestamp, source, and outcome in audit trails.

If the old channel is unreachable, notifications cannot go there. Fall back to an alternative workflow with commensurate assurance and document the limitation. Neither fail every recovery automatically merely because an old channel is gone, nor accept an unverified new channel as sole proof.

## 11. Abuse Prevention and Privacy Protection

Notifications can be abused for spam, panic induction, or account enumeration. Attackers can fire thousands of recovery requests to flood a victim's email/SMS or distract them.

### Rate Limiting and Aggregation

- Rate-limit recovery requests by account, source, and time window.
- Coalesce similar events within a short window if no critical information is lost.
- Apply cooldowns and backoff on resends.
- Distinguish technical retries from fresh recovery requests.
- Monitor SMS/email costs and abuse patterns.
- Prevent notification endpoints from becoming an arbitrary messaging relay.

### Avoiding Account Enumeration

Public responses from recovery endpoints should maintain consistent wording and timing so attackers cannot easily tell whether an email or phone number has an account. Notifications should only be dispatched after policy checks; never disclose to the initiator whether a destination matches a registered channel.

For instance, the UI can say "If this information matches an account, we will send instructions via a registered channel" rather than confirming a specific address exists.

### Minimal Content

Avoid placing full names, complete email/phone numbers, government IDs, detailed login histories, or sensitive account states inside notifications unnecessarily. Partially masking a destination channel can help users recognize it, though care is needed not to leak too much.

### Access Control and Storage

- Allow only the notification service to read data required for delivery.
- Never log OTPs, recovery codes, or tokens.
- Protect templates and sender configurations from unauthorized edits.
- Limit retention of message payloads and delivery metadata.
- Control access to notification history and audit logs.
- Process data through email/SMS providers in line with policies and applicable obligations.

## 12. Delivery and Receipt Reliability

Submitting a request to a provider does not mean the user received or read the notification. Distinguish states clearly:

| State | Meaning |
|---|---|
| `Queued` | System placed the notification on a queue |
| `Submitted` | Request sent to the provider |
| `Accepted` | Provider accepted the message for processing |
| `Delivered` | Provider reports delivery to destination within channel limits |
| `Opened/read` | Open/read signal received, but does not prove the rightful owner viewed it |
| `Bounced/failed` | Delivery failed or destination rejected it |
| `Suppressed` | Blocked by policy, rate limit, or channel status |

Email open tracking can be inaccurate due to image proxies, privacy protections, or automated scanners. SMS delivery receipts likewise do not prove the rightful owner read the message. Never use `opened` state as authentication evidence or recovery approval.

### Retries and Deduplication

The notification service should use event IDs or idempotency keys so retries do not send duplicate alerts. Distinct meaningful events such as "request started" and "credentials changed," however, require separate notifications.

If a provider times out, the system may not know whether delivery occurred. Use idempotency and delivery state tracking to reduce duplicates and avoid infinite retries.

### When Delivery Fails

The recovery workflow needs a clear policy:

- Bounded retries on the same channel.
- Fallback to another verified backup channel if permitted.
- Record notification failure status for investigation.
- Never leak information via an unverified new channel.
- For high-risk recovery, consider keeping the request pending or requiring another verification step.

Not every notification failure must abort recovery. The decision depends on assurance level, alternative alerting options, and the impact if the user misses the warning.

## 13. Designing Notification Events and Auditing

Separate security events from message rendering. The recovery service emits a structured event; the notification service selects templates and channels per policy.

~~~mermaid
flowchart LR
    R["Recovery service"] --> E["Recovery event"]
    E --> P["Notification policy"]
    P --> C["Verified channel registry"]
    C --> Q["Notification queue"]
    Q --> V["Email / SMS / Push provider"]
    V --> D["Delivery status"]
    D --> A["Audit and monitoring"]
    P --> A
~~~

### Illustrative Event Fields

| Field | Purpose |
|---|---|
| **`event_id`** | Event identifier to prevent duplicate processing |
| **`account_ref`** | Protected internal account reference |
| **`event_type`** | `recovery.started`, `recovery.completed`, `recovery.cancelled`, etc. |
| **`occurred_at`** | Event timestamp |
| **`correlation_id`** | Links steps within the same recovery flow |
| **`channel_ref`** | Reference to the verified delivery channel |
| **`template_version`** | Version of the message template used |
| **`delivery_state`** | Delivery/receipt status from provider |
| **`policy_version`** | Version of notification policy applied |

Never put recovery codes, tokens, passwords, unnecessary raw emails, or proofing evidence payloads into events. Use internal references and enforce access controls.

### Questions Auditing Must Answer

- Which recovery event triggered the notification?
- Which policy chose the channel and template?
- When was that channel verified?
- Did the provider accept the delivery request, and what status did it return?
- Were there any retries, suppressions, or errors?
- Did the user report unauthorized activity?
- Which account-protection actions followed?

Audit trails must support investigations without becoming an authentication secret store. Never record raw tokens or single-use codes.

## 14. Practical Scenario: Unauthorized Recovery Request

**Context:** An employee account has a verified work email and a backup phone number. An attacker learns the email address and initiates recovery after several failed password attempts. The employee still has mailbox access and did not initiate the request.

### Response Design

1. The recovery service logs the request and applies account/source rate limits.
2. The system sends a start notification to the previously verified email, never solely to any new address supplied in the request.
3. The message clarifies the request is pending and credentials have not changed.
4. The employee manually opens the official app and reports "This wasn't me."
5. The system verifies the reporting session and enforces a recovery hold policy.
6. The risk engine inspects related events; support may require additional verification.
7. If compromise is detected, the system revokes suspicious sessions/tokens, secures recovery methods, and requires reauthentication.
8. A completion notification is sent only after account state actually changes.

### What If the Email Was Compromised?

Alerts sent to the old email can be read by an attacker. Thus email notification cannot be the sole control layer. High-risk accounts require multi-signal/independent evidence, suitable independent channels, cooldowns, behavioral checks, and controlled support workflows. Never send full recovery details or new credentials over email.

### Lessons Learned

- Notifying channels verified prior to recovery reduces the risk of attackers redirecting alerts.
- Start notifications and completion notifications are distinct events.
- Report buttons must be protected against abuse and must not unconditionally lock accounts.
- Session/token revocation and credential replacement must be orchestrated by recovery/security policy.

## 15. Testing Recovery Notifications

Test in authorized environments using simulated accounts, channels, and test providers:

| Case | Expected outcome |
|---|---|
| Recovery request received | Start notification sent to appropriate verified channel |
| Recovery only pending | Does not claim the account was recovered |
| Credential successfully updated | Completion notification sent after change takes effect |
| Recovery cancelled or expired | Status notification sent accurately if required by policy |
| New channel entered during recovery | New channel not used as sole destination before verification |
| Old email and new email differ | Old channel receives change alert per policy |
| User does not recognize recovery | Official reporting path and response workflow exist |
| Notification link domain altered | User is not redirected outside allowlisted domains |
| Notification link opened by someone else | Cannot complete recovery or sign in solely by opening link |
| Email contains recovery code/token in logs | Redaction controls prevent secret leakage |
| Attacker sends many recovery requests | Rate-limited, coalesced, or suppressed per policy |
| Non-existent account | Public response discloses no account state |
| Provider timeout | Bounded retries, idempotency, and clear delivery state |
| Provider sends duplicate callbacks | Idempotent delivery status updates |
| Email open tracking reports opened | Not treated as proof the user read it |
| SMS delivery receipt succeeds | Not treated as proof the rightful owner received it |
| Old channel unreachable | Routes to alternative flow; does not trust declared new channel |
| Notification service outage | Recovery follows risk-based fallback; never silently skips mandatory steps |
| User reports fraudulent request | Recorded, verified, and evaluated to hold/revoke recovery |
| Partial recovery completion | Notification accurately reflects what completed |

### Operational Metrics

- Notification queued, accepted, delivered, bounced, and failed rates.
- Latency from recovery event to notification submission/delivery.
- Duplicate delivery and retry rates.
- Rate of users reporting unrecognized recoveries.
- Rate of recoveries cancelled after an alert.
- Rate of unreachable old channels.
- Rate of detected account enumeration or notification abuse.
- Time from unauthorized report to session/credential revocation.

Do not optimize solely for delivery rate. A notification delivered successfully to an attacker's inbox or containing a dangerous link is still a design failure.

## 16. Recovery Notification Design Checklist

- [ ] Define which events trigger notifications and their exact timing.
- [ ] Distinguish received, pending, approved, completed, rejected, expired, and cancelled.
- [ ] Prioritize channels verified before recovery began.
- [ ] Never notify solely the email/phone newly provided in the request.
- [ ] Evaluate delivery channel independence and current status.
- [ ] Keep content recognizable without disclosing sensitive data.
- [ ] Never send passwords, OTPs, recovery codes, session IDs, or tokens in notifications.
- [ ] Never treat notification delivery/open events as authentication or approval.
- [ ] Instruct users to open the official app/website manually and report unfamiliar activity.
- [ ] Action links do not auto-complete recovery; domains and redirects are strictly controlled.
- [ ] Enforce rate limits, idempotency, bounded retries, and anti-spam controls.
- [ ] Public recovery responses prevent account enumeration.
- [ ] Track delivery status and handle provider timeouts/failures.
- [ ] Provide safe fallbacks when old channels or notification services are unavailable.
- [ ] Tie recovery completion notifications to credential/session changes that actually took effect.
- [ ] Maintain reporting, review, session/token revocation, and credential replacement workflows.
- [ ] Audit events, policies, channel references, and delivery states without secrets.
- [ ] Measure delivery, abuse, false alerts, and response time.

## Key Takeaways

Recovery notifications keep users informed of recovery requests and security changes, creating an opportunity to report activity they did not initiate. Send alerts to channels verified prior to recovery, reflect actual state accurately, and provide an official response path.

Notifications do not prove the recipient owns the account, do not replace recovery evidence, and do not constitute approval merely because an email or SMS was delivered or opened. Never put OTPs, recovery codes, or tokens in notifications. Combine notifications with rate limits, cooldowns, auditing, session/token revocation, and safe support workflows to protect accounts throughout the recovery lifecycle.
