# Enrollment notification — Notifying when authentication methods are enrolled or modified

**Enrollment notification** is a notice sent to a user when an authentication method or security detail is added, activated, replaced, removed, or changed on an account. Examples: enrolling a new passkey, adding a security key, enabling a TOTP app, registering a phone number for codes, changing a recovery email, or disabling MFA.

This notification helps the account owner recognize changes that could affect access. If an attacker has hijacked an active session and added their own authenticator, a notification sent to a previously verified contact channel can help the user detect and respond early. However, **a notification is not authentication proof and does not replace verification during enrollment**. An email or SMS stating "passkey added" does not prove the recipient is the account owner; clicking a button inside a notification likewise does not automatically prove the change is legitimate.

In the SECURITY_AUTHENTICATION_FUNDAMENTALS module, enrollment is part of the credential lifecycle: verifying the user before adding a method, binding the credential to the right account, notifying changes, managing revocation, and supporting recovery. This lesson focuses on designing secure, trustworthy, understandable notifications capable of supporting incident response when unauthorized changes appear.

## 1. Learning objectives

After this lesson, learners can:

1. Explain the purpose of enrollment notifications and distinguish them from OTPs, verification challenges, approval prompts, and transaction confirmations.
2. Identify events requiring notification when adding, replacing, removing, or modifying authenticators and recovery channels.
3. Select notification channels based on independence, reliability, and verified status.
4. Design informative notification content without exposing secrets, tokens, or unnecessary personal data.
5. Bind notifications to the right account, credential, enrollment transaction, and completion time.
6. Build a response workflow when a user does not recognize a change.
7. Defend against notification bombing, phishing, spoofing, suppression, account enumeration, and link abuse in notifications.
8. Design delivery, retries, idempotency, auditing, and monitoring of email/SMS/push providers.
9. Write test suites covering success, failure, pending, duplicate events, and unauthorized-change reports.

## 2. What problem does enrollment notification solve?

When a new authentication method is enrolled, it can subsequently be used to sign in or approve actions. If the actor was not the account owner, the attacker can establish persistent access even if the victim changes their password later.

Example:
1. An attacker obtains an active login session.
2. The attacker adds a passkey or TOTP app they control.
3. The system stores the new credential.
4. The attacker uses that credential on future logins.
5. The account owner is unaware of the new method and fails to revoke it in time.

A notification sent to a previously verified channel can expose unusual changes. The user can recognize they did not initiate the event and report an incident. This is a post-action detection layer; it does not replace re-authentication, step-up authentication, risk checks, or WebAuthn/TOTP verification within the enrollment flow itself.

### 2.1. Notification is not verification

Four types of interactions must be distinguished:

| Type | Purpose | Example | Proves identity on its own? |
| --- | --- | --- | --- |
| **Verification challenge** | Proves the user controls the channel or authenticator being enrolled | Entering an email/phone verification code; completing a passkey challenge | Proves only the specific challenge condition, within its scope and moment in time. |
| **Approval prompt** | Asks the user to confirm a pending transaction or request | Push prompt displaying "Are you adding a security key?" | Valid only when the prompt binds to the transaction, authenticates the right device, and prevents fatigue/phishing. |
| **Enrollment notification** | Informs that an event started or completed | "A new passkey was added to your account" | No. This is an informational and detection signal. |
| **Security incident alert** | Warns of risky activity and guides response | "There is an MFA addition request you may not recognize" | No. The alert helps initiate incident handling. |

Never use an email notification as an MFA factor merely because a user can click a button. Never treat a user's lack of response to a notification as consent. Silence may stem from delayed email, spam filtering, lost connectivity, or loss of access to the channel.

## 3. Which events require notification?

Not every configuration change carries the same risk. Categorize events by their potential to alter login paths, recovery, or account control.

| Event | Typical severity | Content to notify |
| --- | --- | --- |
| Add passkey | High | New passkey added, timestamp, user-assigned device name if available, how to report if unrecognized. |
| Add security key | High | New security key enrolled; suitable identifying description without exposing secrets. |
| Enable TOTP app | High | Authenticator app activated; never send seed/QR or backup codes in the notification. |
| Enable SMS/email OTP | Medium to high per policy | New channel verified and its intended use; partially mask the address/phone number. |
| Change recovery phone/email | High | Old and new channels receive appropriate info; alert if not requested by the user. |
| Remove authenticator | High | Which credential was removed and how remaining methods may be affected. |
| Disable MFA or weaken authentication requirements | Very high | MFA disabled/weakened, timestamp, and emergency instructions if not the user. |
| Create/regenerate recovery codes | High | New code set generated; old set may be invalidated. Never send actual codes. |
| Perform account recovery | High | Recovery started/completed, which credentials or sessions changed. |
| Change password or primary credential | High | Change completed and response steps if unrecognized. |
| Cancel a pending enrollment | Risk-dependent | Notify only if there is risk or an important action was cancelled. |
| Rename display device | Low to medium | Can appear in security activity; immediate alert not necessarily needed for every minor edit. |

Policy must clearly specify which events trigger email, SMS, push, or appear only in the security center. Avoid sending excessive low-value notifications because users will grow accustomed to ignoring critical alerts.

### 3.1. Notifying on start and on completion

For high-risk changes, two events can be emitted:
- **Enrollment started:** a request to add or modify an authenticator is pending. This notification helps detect unusual requests early, but must avoid leaking account enumeration or enabling notification bombing.
- **Enrollment completed:** the credential was verified, bound, and saved successfully. This is when the notification confirms the change actually took effect.

Never send a "passkey added successfully" notification before the server verifies the registration response and commits the credential. If a pending notification is needed, its wording must clearly indicate pending status.

## 4. Choosing reliable notification channels

Notification channels should be chosen based on independence from the event that just occurred. If an attacker is adding their email as a recovery channel, alerting only the new email will not help the account owner detect it.

Prioritize notifying:
1. A channel verified and existing before the change began.
2. A previously logged-in trusted device/session, if a secure notification mechanism exists.
3. A secondary channel pre-configured by the user with independent access control.
4. The security center displaying events after the user securely re-authenticates.

Never rely solely on the newly added or newly modified channel to warn about that exact change.

### 4.1. Comparing channels

| Channel | Advantages | Risks and limitations |
| --- | --- | --- |
| **Previously verified email** | Can contain detailed info, easy to save and look up | Mailbox can be compromised; links can be phished; email delivery can lag. |
| **SMS** | Widely available, useful when users lack an app | SIM swap, SMS forwarding, recycled numbers, and SS7/carrier issues; not a strong independent channel. |
| **Push to registered device** | Fast, can display brief info and open security center | Device can be lost/shared; push fatigue; lock-screen content may be seen by others. |
| **In-app security center** | Centralized event history and state | User must sign in; an attacker with a session might also view or clear it if controls are weak. |
| **Organizational admin notice** | Useful for enterprise/school accounts | Administrators may not be the individual subject; requires authorization and audit. |

A channel has value only if that account/channel is properly verified and protected. Self-declared but unverified emails or phone numbers must not receive sensitive notifications as if they were trusted channels.

### 4.2. Changing contact channels

When an email or phone number changes:
- Verify the new channel before using it for login/recovery.
- Send a notification to the previously verified old channel.
- A confirmation notice may be sent to the new channel, but never treat the new channel as independent proof confirming that change.
- For high-risk accounts, enforce a waiting period, step-up, or additional approval before the change takes effect.
- Do not allow a single email-change request to simultaneously switch the alert destination and delete all old channels in one unprotected operation.

If the user has lost access to the old channel, route through a separate recovery policy. Never skip verification merely because the user cannot receive notifications at the old address.

## 5. Binding notifications to enrollment transactions

Notifications must reflect a genuine event on the right account. The backend must store identifiable transactions and events rather than constructing content solely from client-submitted data.

An enrollment transaction may store:

~~~text
EnrollmentTransaction:
  transaction_id
  account_id
  initiated_by_session_id
  credential_type
  credential_reference
  requested_action
  created_at
  expires_at
  verified_at
  completed_at
  status: pending | verified | completed | rejected | expired
  risk_context
~~~

A notification event may store:

~~~text
EnrollmentNotificationEvent:
  event_id
  transaction_id
  account_id
  event_type
  event_version
  occurred_at
  delivery_targets
  delivery_status
  deduplication_key
~~~

This is a logical model, not a mandatory schema. Sensitive fields must be minimized, encrypted, and access-restricted.

### 5.1. Bindings to verify

- Transaction belongs to the right account ID taken from the server-side session.
- Credential type and action are on the permitted list.
- WebAuthn/TOTP/OTP verification passed requirements before marking `completed`.
- Credential reference points to a successfully saved record in `active` state.
- Transaction is unexpired, uncancelled, and unconsumed.
- Notification event is generated from the commit event, not from a client-submitted notification call.
- Event ID and deduplication key prevent duplicate sends when workers retry.
- Delivery targets come from verified channels at the appropriate point in time, never trusting addresses self-declared in a payload.

### 5.2. Timing of notification emission

A safe ordering is typically:
1. Authenticate the user and apply step-up if policy requires.
2. Create the enrollment transaction and challenge.
3. User completes the authenticator ceremony.
4. Server verifies response, checks account binding, and checks policy.
5. Commit the new credential along with enrollment state.
6. Write the notification event in the same transaction or via a transactional outbox.
7. Worker delivers the notification to verified channels.
8. Update delivery status and audit.

A transactional outbox prevents scenarios where the credential was added yet the notification event is lost due to an application crash between the two operations. Workers may retry delivery, but must use idempotency/deduplication to avoid generating duplicate alerts.

## 6. What should notification content include?

A good notification helps the user quickly answer:
- What just happened?
- When did it happen?
- Which account or service was affected?
- Which device/method was added or changed?
- What should the user do if they do not recognize the event?

Example content:

~~~text
Subject: A new passkey was added to your StudyHub account

A passkey was just added to your account.
Time: 22/11/2026, 14:32 (account time zone)
Method: Passkey
Device name: Personal Laptop
Session/device: Abbreviated identifying info if available

If you performed this action, no further action is needed.
If you do not recognize this change:
- Open StudyHub via the app or a bookmarked address.
- Go to Security settings to review and revoke unrecognized credentials.
- Revoke suspicious sessions and follow account protection guidance.

StudyHub will never ask you to send your password, OTP, recovery code, or private key via email.
~~~

Actual content must use clear timestamps and time zones, consistent service naming, and suitably verified device information. Never assert exact geographic locations based solely on IP or unreliable data.

### 6.1. Never include secrets in notifications

Never send:
- OTPs or verification codes.
- TOTP seeds, QR enrollment secrets, or private keys.
- Recovery codes or refresh/access tokens.
- Session IDs, cookies, or authorization codes.
- Full ID numbers, dates of birth, or unnecessary personal data.
- Links containing long-lived tokens capable of direct login without extra controls.

Partially mask emails/phone numbers, e.g., `m***@example.com` or `••• ••• 4821`. Display user-assigned device names only after length/character filtering to avoid reflecting unsafe content.

### 6.2. Clearly state status and action

Use distinguishing wording:
- "Pending request" when not yet completed.
- "Successfully added" when the credential is verified and saved.
- "Rejected" when the server denies it.
- "Revoked" when server state has changed.

Avoid vague notices like "Your account has new activity" for every event type. At the same time, do not reveal technical details that help attackers probe policies or identify secret credentials.

## 7. Links in notifications and phishing defense

Notifications may include links to the security center or a reporting workflow. Links in emails/SMS are a common phishing surface; attackers can send spoofed notifications mimicking the service to steal passwords, OTPs, or trick users into installing software.

Principles:
- Use a fixed, easily recognizable domain consistent with the product.
- Never build URLs from `Host`, `return_to`, `redirect`, or unverified user input.
- Avoid URL shorteners or unfamiliar third-party domains for sensitive links.
- Never ask users to enter passwords/OTPs directly into a page opened from an unexpected alert.
- Encourage opening the app or typing a known address directly to view the security center.
- If a link carries an action token, the token must be random, narrowly scoped, bound to account/event, short-lived, and single-use.
- Never alter state via plain HTTP GET; confirming/reporting actions must use state-changing requests with CSRF protection and authorization checks.
- Never let a reporting link redirect to a client-supplied URL.

### 7.1. What should a "Not me" link do?

A "Not me" button should open a protected incident-reporting workflow. It may instruct the user to:
1. Confirm they do not recognize the event.
2. Re-authenticate via a still-trusted method or initiate account recovery.
3. Inspect active credentials/sessions.
4. Revoke suspicious credentials or sessions after appropriate verification.
5. Change primary credentials and inspect related changes if there are signs of takeover.

Do not let a single click on an email link immediately delete all authenticators or permanently lock the account. Attackers could abuse spoofed notifications or trigger bursts of requests to cause denial of service against victims.

### 7.2. Never use notifications as implicit approvals

If a product requires push approval, design it as a dedicated authentication/transaction approval flow:
- Clearly display action, device, and context.
- Bind the challenge to the transaction.
- Defend against push fatigue via rate limits and prompt caps.
- Disallow approving via a generic button without transaction binding.
- For sensitive actions, require local verification or step-up per policy.

An email notifying of a change cannot replace a properly designed and verified approval prompt.

## 8. Response workflow when the user does not recognize an enrollment

Notifications are useful only if users know what to do. Provide a clear, easy-to-find response path that never asks them to disclose secrets.

~~~mermaid
flowchart TD
    A["User receives enrollment notification"] --> B{"Recognize the change?"}
    B -->|Yes| C["No action needed; review security activity if desired"]
    B -->|No| D["Open app / known address"]
    D --> E["Re-authenticate via still-trusted method"]
    E --> F["Inspect credentials, sessions, and recent changes"]
    F --> G["Identify suspicious credentials/sessions"]
    G --> H["Revoke credentials and sessions per policy"]
    H --> I["Change primary credential or recovery if needed"]
    I --> J["Check email/phone, IdP links, and privileges"]
    J --> K["Record incident and notify outcome"]
~~~

Actions may include:
- Revoking a newly added passkey/security key/TOTP once the user is verified and the credential is accurately identified.
- Revoking refresh token families and login sessions showing signs of compromise.
- Inspecting email, phone number, recovery codes, and linked IdP accounts.
- Changing passwords or re-running recovery if primary credentials may be exposed.
- Reviewing sensitive actions performed after the enrollment timestamp.
- Escalating to support/security teams if the user has no remaining trusted methods.

Do not revoke every credential on the account by default if only one credential is suspect and remaining methods are still safe. However, for severe takeovers, revoking all sessions/tokens and requiring enhanced recovery may be necessary.

## 9. Notifications by enrollment type

### 9.1. Passkeys and security keys

Notifications should state that a new credential was added, the timestamp, and the user-assigned device name/label if present. Do not send public keys, full credential IDs, or attestation data unless the user needs them. For synced passkeys, do not claim a single specific device exclusively holds the credential if the credential can actually sync.

If the user adds a passkey from a new device, browser/platform can be displayed at an informational level. Device metadata may be inaccurate; phrase it as "recorded device" rather than making absolute assertions.

### 9.2. TOTP authenticators

When a TOTP app is activated:
- Send the notification only after the user proves the first TOTP code is valid and the server securely saves the secret.
- Never send QR codes, seeds, or TOTP codes in emails/pushes.
- Explain how to revoke or add a backup device.
- If the user regenerates the seed, notify that old configurations may stop working.

### 9.3. Email/SMS factors and recovery channels

Notify that the new channel was verified and partially mask the address/number. When changing channels, alert the prior old channel and independently registered channels. Never send OTPs or automatic login links inside confirmation notifications.

### 9.4. Removing MFA or credentials

This is a high-risk event because it can weaken account protection. Notifications should clearly specify which method was removed/disabled, timestamp, remaining MFA status, and how to report. If the action leaves the account without backup factors, policy may require confirmation or enrolling a replacement method before allowing removal.

## 10. Defending against notification abuse

Notifications can be weaponized by attackers:
- Sending hundreds of alerts to fatigue users into ignoring them.
- Continuously creating bogus enrollments or transactions to cause confusion.
- Using spoofed emails imitating real notices to phish credentials.
- Compromising email and then deleting/altering notification channels to hide activity.
- Triggering many "Not me" requests to lock out a victim's account.
- Exploiting notification differences to enumerate account existence.

Controls:
1. Rate-limit by account, transaction, IP/risk signal, and event type.
2. Coalesce repeated events within a reasonable window without obscuring critical security events.
3. Use event IDs and idempotency so worker retries never send indefinitely.
4. Keep public responses uniform when an account does not exist/is ineligible to reduce enumeration.
5. Prevent unauthenticated requests from arbitrarily triggering notifications to any address.
6. Cap resend counts and provide a security center to view history.
7. Monitor bursts, bounces, complaints, delivery failures, and unusual recipient changes.
8. Protect unsubscribe/preferences endpoints; never let an attacker disable critical alerts via a simple GET link.
9. Maintain an independent response channel when primary email is compromised.
10. Maintain playbooks for notification provider outages and queue incidents.

Never turn off all security notifications merely to reduce spam. Users can customize language, secondary channels, or low-severity notices, while critical alerts need dedicated policies and cannot be arbitrarily disabled when the product relies on them for account protection.

## 11. Delivery architecture and reliability

Notifications are part of a distributed system. Credential stores, event queues, workers, and email/SMS/push providers can fail independently.

A conceptual architecture:

~~~mermaid
flowchart LR
    E["Enrollment service"] --> DB[("Credential + transaction DB")]
    E --> O["Transactional outbox"]
    O --> Q["Notification queue"]
    Q --> W["Delivery worker"]
    W --> P["Email / SMS / Push provider"]
    P --> U["User channel"]
    W --> L[("Delivery status + audit")]
    U --> S["Security center"]
    S --> DB
~~~

### 11.1. Operational principles

- Generate notification events after enrollment state has committed.
- Use a transactional outbox or equivalent mechanism ensuring events are not lost between the database and queue.
- Workers retry transient errors with backoff/jitter and attempt caps.
- Use event IDs/deduplication keys to prevent duplicate sends when queues redeliver messages.
- Store delivery status: `queued`, `sent-to-provider`, `delivered` (if provider confirms), `bounced`, `failed`, or `unknown`.
- Distinguish "sent to provider" from "received/read by user".
- Do not block saving a credential merely due to a temporary email provider error, unless policy explicitly mandates notification delivery as a precondition. Otherwise, log a pending alert and retry/display in the security center.
- If notification is a mandatory control for a high-risk action, design explicit pending/hold states with timeouts; never pretend an email was received.
- Protect provider API keys, webhook signing secrets, and queue payloads.
- Minimize sensitive data in queues; use reference IDs instead of document images, secrets, or tokens.

### 11.2. Webhooks and delivery confirmation

If a provider sends status webhooks:
- Verify webhook signatures or provider-supported authentication methods.
- Check timestamps/nonces or anti-replay mechanisms if provided.
- Bind the event to the sent message ID.
- Update only delivery status; never allow webhooks to mutate credential state.
- Handle duplicate webhooks idempotently.
- Never trust unauthenticated webhook payloads.

A delivery receipt does not prove the user read or understood the notification. A read receipt likewise is not proof that the account owner was the reader.

## 12. Privacy and minimal content

Notifications often traverse external providers and can appear on lock screens or shared devices. Content should therefore be minimal yet sufficient for the user to recognize the event.

Avoid including in notifications:
- Full names, ID numbers, dates of birth, or addresses unless required.
- Credential secrets, TOTP seeds, recovery codes, or tokens.
- Full IP details, exact coordinates, or overly deep device data.
- Biometric data, selfies, or document images.
- Unfiltered user-assigned device names; names could contain HTML, URLs, or sensitive data.

Acceptable to display:
- Service name and event type.
- Timestamp in the account's time zone or explicitly labeled UTC.
- Authenticator type and abbreviated device label.
- Partially masked channel.
- Instructions to open the security center from the app/known address.

Support localization, accessibility, and clear notices for users with assistive devices. Avoid alarmist colors or wording; alerts must be specific, actionable, and non-blaming.

## 13. Practice exercise: designing enrollment notifications for StudyHub

**Context:** StudyHub supports login via password, TOTP, and passkeys. Users can add multiple passkeys, change recovery emails, and generate recovery codes. Instructor accounts can edit grades; administrator accounts can assign roles. The application has verified emails, pushes to trusted devices, and a security center.

### 13.1. Building an event matrix

For each event, determine:
- When the event is emitted: started, verified, completed, or revoked.
- Which channels receive the notification and why those channels are independent.
- Which data fields are displayed and which must be masked.
- What the user does if they do not recognize the event.
- Whether waiting periods, step-up, or dual approval are needed.
- How retries, deduplication, and auditing are handled.

Example initial matrix:

| Event | Primary channel | Content | Action if unrecognized |
| --- | --- | --- | --- |
| Add passkey | Previously verified email + security center | Timestamp, device label, method | Inspect credentials and revoke after verification. |
| Enable TOTP | Previously verified email | TOTP activated; no seed/QR | Revoke authenticator, inspect sessions. |
| Change recovery email | Old email and notice to new email after verification | Masked old/new addresses, effective time | Initiate recovery/incident, retain old channel if policy requires. |
| Disable MFA | Email + trusted-device push if available | MFA disabled and remaining protection level | Step-up, revoke suspicious sessions, contact support. |
| Generate new recovery codes | Email + security center | New code set created; old set may be invalidated | Inspect account and regenerate after verification. |

### 13.2. Acceptance test suite

| Scenario | Expected result |
| --- | --- |
| Valid passkey registration committed | Send completed notification to previously verified channel; no private key/secret sent. |
| WebAuthn registration fails | Do not send "added successfully" notification. |
| Enrollment is pending | If policy sends an alert, wording explicitly notes pending status; never describe as completed. |
| Credential revoked | Send revocation notification after server commits state. |
| Unverified new channel | Never use it as the sole trusted channel for channel-change alerts. |
| Recovery email changed | Old channel notified per policy; new channel used only after verification. |
| Notification worker retries same event | Does not produce duplicate messages outside policy; event ID/deduplication works. |
| Provider timeout | Delivery status is pending/unknown; bounded retries without telling the user it was received. |
| Forged or replayed provider webhook | Does not update credential state; webhook rejected or handled idempotently after verification. |
| Attacker creates bulk enrollment requests | Rate limits/abuse controls curb notification bombing without leaking account existence. |
| Link in email has altered domain/redirect | User is not redirected to unauthorized domain; endpoint rejects arbitrary redirects. |
| User clicks "Not me" | Opens authenticated reporting flow; never auto-deletes all credentials via GET. |
| Attacker hijacked primary email | System has independent channels/security center and proper recovery workflow; does not assume email is safe. |
| Device name contains HTML or URL | Content encoded/normalized; no script execution or arbitrary link creation. |
| Notification sent to wrong account/tenant | Test fails; account binding and delivery targets derived server-side. |
| User disables marketing notifications | Critical security alerts still follow dedicated policy. |
| Notification provider outage | Credential state stays consistent; event saved, retried, and visible in security center. |
| Admin account adds authenticator | Enforce step-up/approval per policy and audit actor/approver. |
| User does not recognize device while session remains active | Workflow supports revoking suspicious credentials/sessions and reviewing related changes. |

### 13.3. Self-assessment questions

1. How does enrollment notification differ from OTPs and approval prompts in purpose?
2. Why shouldn't alerts be sent exclusively to the newly added email?
3. Why must "passkey added" notifications be sent only after registration is verified and committed?
4. Do `HttpOnly`, passkeys, or MFA make email notifications authentication proof?
5. Why shouldn't a "Not me" link directly delete all credentials via GET?
6. What do transaction IDs, event IDs, and deduplication keys protect against?
7. How should notifications be handled when a provider times out or a webhook is replayed?
8. Which data fields must never be included in emails/pushes?
9. How can notification bombing be reduced without losing critical alerts?
10. What must a user do upon receiving an enrollment notification they do not recognize?

**Completion criteria:** Learners can design an event/channel matrix, explain why notifications do not replace enrollment verification, bind events to committed credential states, build a safe response path, and write tests for duplicate delivery, phishing, channel takeover, notification bombing, and provider outages.

## 14. Operations, metrics, and continuous improvement

Metrics to track:
- Count of enrollment events by authenticator type and risk level.
- Ratio of notifications queued, sent, delivered, bounced, failed, and unknown.
- Latency from credential commit to event creation and dispatch.
- Duplicate, retry, and queue backlog rates.
- Count of "Not me" user reports by event type.
- Percentage of incidents confirmed as unauthorized enrollments.
- False alarm rate and support/security resolution time.
- Count of enrollment requests rate-limited or flagged for abuse.
- Percentage of users with a verified backup notification channel.
- Rate of alerts marked as spam/complaints or rejected by delivery providers.

Do not rely on link-click counts as the sole safety metric. Users may skip opening emails yet notice events in the security center; or attackers may click links from a compromised mailbox. Evaluate outcomes: incidents detected, unauthorized credentials revoked, sessions protected, and response time.

Each notification event should include correlation ID, internal account ID, transaction ID, event type, timestamp, policy version, and necessary delivery result. Never log secrets, tokens, OTP codes, document images, or full contact addresses unnecessarily. Restrict log access and set appropriate retention.

When changing content, providers, or policies, re-test link domains, templates, encoding, localization, webhook signatures, retries, and fallback channels. For high-privilege accounts, organizational policy may require additional approval or alerting to administrative groups.

## 15. Further reading

- **NIST SP 800-63B — Authentication and Authenticator Management**: authenticator lifecycle, binding, notifications, and related requirements; verify current revisions.
- **NIST SP 800-63A — Identity Proofing and Enrollment**: proofing/enrollment and binding evidence to accounts.
- **W3C WebAuthn**: registration ceremony, credentials, and RP response verification.
- **FIDO Alliance — Passkeys**: passkey model, syncing, devices, and enrollment UX.
- **OWASP Authentication Cheat Sheet**: authentication, credential changes, recovery, and notifications.
- **OWASP Forgot Password Cheat Sheet**: protecting recovery flows and sensitive links.
- **OWASP Logging Cheat Sheet**: auditing events without logging secrets or unnecessary sensitive data.
- **OWASP ASVS**: translating enrollment, session, and notification requirements into test criteria.

In production deployments, determine account types, risk levels, verified channels, provider capabilities, regulatory requirements, and user support workflows. **An enrollment notification is valuable when it accurately reflects a server-verified change, reaches an appropriate channel, exposes no secrets, and enables the account owner to act safely if they did not perform the change.**
