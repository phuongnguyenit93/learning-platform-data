# Notification privacy — Protecting privacy in authentication notifications

## 1. What is notification privacy?

**Notification privacy** is the practice of designing, dispatching, storing, and displaying notifications related to logins, MFA, devices, credentials, sessions, and account recovery so recipients receive enough context to recognize important activity without exposing personal data or authentication secrets. Notifications may be delivered via email, SMS, push notifications, in-app alerts, notification centers, or support channels.

For example, a user receives a push alert: "New sign-in to your account." The alert should provide sufficient timing, application or device context, and a way to report unauthorized activity. It should never include passwords, OTPs, recovery codes, access tokens, or sensitive account details. If a phone is on a lock screen or shared with others, overly detailed previews can expose private information.

Within the **Error and privacy** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, notification privacy connects credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners need to model trust boundaries across event producers, notification services, delivery providers, devices, and recipients; apply data minimization; defend against phishing; and avoid turning alerts into channels that leak identities or secrets.

**Security notifications must be helpful without becoming authentication proof.** Receiving an email or push does not prove the recipient owns the account, and clicking a link inside a notification never replaces authentication and authorization. Notifications only convey information or initiate a controlled workflow.

## 2. Why can authentication notifications leak data?

Notifications frequently appear outside authenticated UI surfaces. They can render on lock screens, vehicle displays, smartwatches, shared desktops, forwarded inboxes, or family devices. Content also passes through push providers, SMS gateways, email providers, analytics platforms, and operational logs.

Exposed information can include:

- Real names, email addresses, phone numbers, or usernames.
- Sign-in timestamps, approximate locations, IP addresses, or device details.
- Application names, tenants, organizations, or services used.
- Whether an account exists, is active, is locked, or has MFA enabled.
- Partial transaction details, balances, HR records, or accessed resources.
- Verification codes, recovery links, tokens, or details aiding follow-on attacks.

Even seemingly benign metadata can disclose habits, work schedules, organizational affiliations, or times when a user is away. Evaluate notification content based on context and who might see it, not merely whether the transport channel is encrypted.

## 3. Types of notifications in the authentication lifecycle

Notifications should be categorized by purpose and sensitivity:

| Notification type | Example | Goal |
| --- | --- | --- |
| **Login alert** | Successful sign-in from a new device. | Help detect access not initiated by the account owner. |
| **Failed login alert** | Multiple suspicious failed sign-ins. | Warn of anomalous activity without exposing credential state. |
| **MFA notification** | Push approval request or authenticator change. | Let users recognize and deny uninitiated requests. |
| **Credential change** | Password, passkey, certificate, or API key added/removed. | Alert on changes with long-term impact on access. |
| **Device binding** | New device linked or revoked. | Help users govern their device list. |
| **Password reset/recovery** | Reset requested or recovery completed. | Warn and guide response if uninitiated by the user. |
| **Session/token event** | All sessions logged out or tokens revoked. | Explain changes to active access state. |
| **Federation/account linking** | Account linked to a new IdP or application. | Spot unauthorized identity linking. |
| **Administrative event** | Account suspended or permissions modified. | Notify of organization-driven policy actions. |

Not every failed login warrants an individual email. Sending excessive alerts causes notification fatigue, leading users to ignore critical warnings or enabling attackers to spam victims.

## 4. Trust boundaries in the notification pipeline

A typical pipeline spans event sources, template renderers, queues, delivery providers, and user devices:

~~~mermaid
flowchart LR
    AUTH["Auth / Credential service"]
    EVT["Security event"]
    POLICY["Notification policy<br/>minimize + classify"]
    Q[("Queue / outbox")]
    N["Notification service"]
    P["Email / SMS / Push provider"]
    U["User device / inbox"]
    AUD[("Audit / delivery metadata")]
    AUTH --> EVT
    EVT --> POLICY
    POLICY --> Q
    Q --> N
    N --> P
    P --> U
    POLICY --> AUD
    N --> AUD
~~~

The authentication service emits structured events with internal reason codes. The notification policy determines whether to send, over which channel, and what content is allowed. The notification service renders controlled templates, providers transport messages, and devices or inboxes display them to recipients.

Each boundary introduces distinct risks:

- Event producers might emit inaccurate principals, tenants, or event types.
- Queues might suffer unauthorized access or hold overly detailed payloads.
- Template engines might inject unescaped user strings, enabling HTML injection or spoofed links.
- Providers might retain metadata and message content under their own policies.
- Devices might be shared, lost, or display lock-screen previews.
- Delivery logs might retain unnecessary emails, phone numbers, URLs, or tokens.

Never dump entire authentication requests into notification payloads. Pass only an event reference and allowlisted fields; the notification service fetches minimal data from trusted sources.

## 5. Data minimization principles

Notifications should answer only what users need to know: what happened, roughly when, whether action is needed, and where to report uninitiated activity. Every extra field requires justification.

### Prefer including

- Coarse event category.
- Verified service or application name.
- Timestamp with clear timezone context.
- High-level device or platform description if helpful.
- Approximate location or broad region, only when reliable and needed.
- Guidance to open the official app or website for full details.
- Channel to report unrecognized activity.

### Avoid including

- Passwords, password hashes, OTPs, TOTP secrets, or recovery codes.
- Access tokens, refresh tokens, session cookies, or authorization codes.
- Private keys, client secrets, or certificate private material.
- Recovery links containing bearer tokens exposed to logs, analytics, or uncontrolled forwarding.
- Full IP addresses, precise coordinates, or lengthy user-agent strings unless required.
- Full email addresses or phone numbers in lock-screen previews.
- Transaction details or personal data unrelated to the alert.

Data minimization does not mean stripping out genuinely helpful context. For example, users often need to distinguish a new device from a familiar one; a short user-chosen device label or brief platform description can help. Avoid collecting extra data merely because it is available.

## 6. Lock-screen content and shared devices

Push notifications and email previews can appear while a phone is locked. Users may also mirror notifications to smartwatches, car dashboards, desktops, or shared household devices.

Safe design practices:

- Default to brief previews free of sensitive personal data.
- Let users hide lock-screen previews where platforms support it.
- Never place OTPs, recovery codes, or secret confirmation details in push previews.
- Require opening the official app and re-authenticating for sensitive actions.
- Never execute state changes automatically merely because a notification was opened.
- Never assume a registered device is used exclusively by one person.

For example, a preview stating "Security method change requested. Open the app to review details" is far safer than exposing the full email, new phone number, and authenticator label. Once the user opens the app and authenticates, richer details can be shown.

## 7. Masking emails, phone numbers, and identifiers

Masking reduces exposure, though it does not automatically anonymize data:

| Data | Possible display format | Notes |
| --- | --- | --- |
| Email | `a***@example.com` | The domain can still reveal the organization; avoid full display prior to verification. |
| Phone number | `••• ••• 42` | Trailing digits help users recognize numbers yet remain personal data. |
| Username | Partially masked | Avoid confirming identifier existence via public endpoints. |
| Device name | Short name or platform label | User-supplied names can hold sensitive text; truncate and escape. |
| IP/location | Broad region or network type | IP geolocation is approximate and can mislead users. |

Never rely on masking to excuse sending messages to unverified recipients. Before sending email/SMS, pull addresses from verified profile records rather than arbitrary client-supplied request fields.

## 8. Alerts for new sign-ins and unusual activity

Login alerts help users catch unauthorized sessions, provided they avoid leaking details or triggering false alarms:

- Send on significant policy-defined events, such as new devices or high-risk logins.
- Avoid sending alerts for every routine API call or token refresh.
- Show clear timestamps with explicit timezones or a "local time" label.
- Describe IP-based locations as approximate rather than exact.
- Omit full IP addresses when users do not need them.
- Provide a "This wasn't me" path leading to official workflows that never ask for passwords via email.
- Aggregate repeated failed attempts over a window to curb spam.

Never automatically declare compromise based solely on a new IP or country. VPNs, cellular networks, roaming, and corporate proxies routinely shift apparent locations. Frame warnings neutrally—"We detected potentially unusual activity"—rather than asserting certainty that the account was breached.

## 9. MFA push notifications and notification fatigue

Push MFA carries a distinct threat: attackers flood approval prompts until a fatigued user taps Approve. This is known as **MFA fatigue** or push bombing.

Mitigations:

- Trigger push prompts only for valid login transactions and cap request counts.
- Enforce cooldowns and rate limits per account, device, source, and globally.
- Use number matching or rich contextual prompts where supported.
- Display the requesting service and action clearly rather than vague prompts with only an Approve button.
- Allow denying and reporting uninitiated requests.
- Stop sending repeated pushes once the user denies or a challenge expires.
- Track denial rates, timeouts, and pushes per transaction.

Push notifications should never carry OTPs or copyable secrets. If a user receives an uninitiated push, instruct them to deny and report it inside the official app.

## 10. Notifications containing OTPs and recovery links

SMS and email OTPs can support verification flows, provided teams recognize that codes can be read on lock screens, forwarded, synced, or social-engineered from users.

### OTPs

- Keep codes short-lived with bounded attempts and resends.
- Bind codes strictly to the account, transaction, and purpose.
- Never log OTPs or send them to analytics.
- Avoid sending the same code across multiple channels unless policy demands it.
- Include "Do not share this code with anyone," without treating the warning as a primary security control.
- Never substitute OTPs for passkeys/phishing-resistant methods where policy requires high assurance.

### Recovery links

Recovery links often carry bearer tokens. If forwarded or leaked via browser history, `Referer` headers, proxy logs, or mail systems, others can redeem them.

- Use high-entropy tokens with short TTLs, one-time use, and purpose binding.
- Exclude tokens from analytics, tracking pixels, and third-party link shorteners.
- Use official domains over HTTPS.
- Have `GET` render a confirmation page only; require an explicit `POST` to consume the token and change state.
- Restrict third-party scripts and set strict `Referrer-Policy` headers on token pages.
- Never log full URLs containing tokens in access logs.
- Once complete, notify the user via a previously verified channel.

Notifications must never instruct users to reply with passwords, OTPs, recovery codes, or private keys. Support staff must likewise never ask for these secrets.

## 11. Alerts for credential changes and device binding

Adding or removing credentials can establish persistent access. Notify users whenever:

- Passwords are reset or changed.
- New passkeys/security keys are added or revoked.
- TOTP/push authenticators are enrolled, removed, or replaced.
- Certificates or API keys are issued, rotated, or revoked.
- New device bindings are created or removed.
- Recovery methods, emails, or phone numbers are updated.

Alerts should state the change type, timestamp, and remediation steps if uninitiated—never displaying new secrets or private keys. When a newly added device or channel is untrusted, deliver the alert to previously verified channels rather than only the new one.

For high-risk updates, policy may apply cooldowns or temporarily restrict sensitive actions. Alerts must empower users to contest changes, yet never auto-rollback solely on email open events; require verified review and handling workflows.

## 12. Account recovery notifications

Recovery is a prime target for account takeover. Notification policies must protect both requesters and legitimate account owners:

- Alert previously verified channels upon recovery requests when policy allows.
- Never reveal account existence in public request responses.
- Once recovery completes, report modified/revoked factors at a metadata level.
- Let users report uninitiated recovery attempts.
- Exclude tokens, recovery codes, and QR provisioning secrets from alerts.
- If email or phone number changed, notify the prior address or an independent channel.
- For helpdesk-assisted recovery, log the actor/approver without exposing unneeded personnel details.

Recovery alerts must never become bypasses: clicking "This wasn't me" can open support or place a protective hold, yet credential changes or access grants still require verification.

## 13. Preventing phishing and spoofed notifications

Attackers routinely spoof security emails or SMS messages to lure users onto phishing sites:

- Use official sending domains with properly configured SPF, DKIM, and DMARC.
- Treat display names as untrusted; give users independent ways to open the official app or site.
- Avoid URL shorteners or lookalike domains.
- Avoid demanding login via unexpected email links; advise opening the app or typing the known domain directly.
- Never ask for passwords, OTPs, recovery codes, or private keys.
- Keep wording consistent and recognizable, avoiding panic-inducing urgency designed to rush clicks.
- Provide a public channel to report spoofed emails or SMS messages.

SPF/DKIM/DMARC reduce domain spoofing but never prove message legitimacy in all scenarios—legitimate sender accounts can be compromised or providers misconfigured. Users should still verify critical events directly inside the official app.

## 14. Account enumeration via notifications

Notification endpoints can inadvertently confirm account existence:

- Login returns generic text, yet a "send login alert" request errors if the email is missing.
- Resend OTP returns success only when an account exists.
- Attackers probe multiple emails and check which addresses receive messages.
- SMS gateway timings or responses vary by phone number.
- Push subscription endpoints reveal whether an account has registered devices.

Mitigations:

- Return uniform public responses where appropriate.
- Rate limit by identifier, source, and globally.
- Never return detailed delivery receipts to unauthenticated clients.
- Send only to verified destinations stored on the server.
- Never expose notification history APIs to unauthenticated callers.
- Audit status codes, bodies, timing, and side channels across login, recovery, and resend endpoints.

Once authenticated, users may view their own notification history under authorization controls.

## 15. Delivery channels and channel-specific risks

| Channel | Strengths | Risks and mitigations |
| --- | --- | --- |
| **Email** | Retains history and supports longer guidance. | Shared/forwarded/compromised inboxes; omit secrets, use official domains and safe links. |
| **SMS** | Ubiquitous and accessible. | SIM swap, previews, forwarding, and phishing; never treat as phishing-resistant. |
| **Push** | Fast and tied to registered apps. | Lock-screen exposure, push fatigue, shared devices; rate limit, hide previews, use number matching. |
| **In-app inbox** | Safely displays details post-authentication. | Enforce session, authorization, and retention controls; isolate across users. |
| **Voice calls** | Useful for accessibility and support cases. | Caller ID spoofing, eavesdropping, social engineering; never read secrets or vague approvals. |
| **Helpdesk** | Handles complex edge cases. | Insider abuse and impersonation; enforce independent proofing, dual control, and audits. |

No channel is inherently secure merely because it is widespread or encrypted in transit. Evaluate endpoint devices, provider accounts, and anyone able to view or hear the alert.

## 16. Template content and injection prevention

Notifications frequently interpolate user data, device names, or organization names. Without context-aware escaping, attackers can inject HTML, malicious links, or spoofed text:

- Escape HTML text and attributes according to rendering context.
- Never concatenate untrusted strings directly into URLs or HTML.
- Enforce allowlists for link schemes and domains.
- Strip markup and control characters from user-controlled device names.
- Omit unnecessary remote images or active content.
- Never inject arbitrary log/error strings into emails.
- Test templates across email clients, SMS, and OS notification previews.

Templates need versioning, owners, peer review, and rollback procedures. Never let event producers supply raw HTML or override destination addresses.

## 17. Privacy preferences and mandatory security alerts

Users may opt out of marketing emails or routine updates. However, critical security notifications—such as password resets, MFA changes, or high-risk logins—must still be dispatched per policy and applicable obligations.

Distinguish clearly:

- **Marketing/engagement:** separate preferences/consent and opt-out controls.
- **Product updates:** configurable per service settings.
- **Security notifications:** essential for account defense; should not be fully disableable when policy mandates notification.
- **Operational messages:** incident or service notices governed by policy and requirements.

Let users choose preferred channels, languages, preview detail levels, or digest frequencies where sensible. Never let preferences silently mute critical alerts in ways that blind users to account takeover. If a channel becomes unreachable, provide a verified workflow to update contact details.

## 18. Delivery status, retries, and duplicate notifications

Notification delivery is rarely strictly exactly-once. Queues retry, providers time out after accepting requests, or consumers reprocess messages. Without idempotency, a single event can spam users with duplicate emails or pushes.

Design controls:

- Assign each security event a unique event ID.
- Key notification records with an idempotency key combining event, recipient, channel, and template purpose.
- Ensure consumers process idempotently so retries never spam.
- Distinguish `queued`, `accepted by provider`, `delivered`, `bounced`, `failed`, and `unknown`.
- Never record "delivered to user" merely because a provider accepted the API call.
- Retry with backoff, caps, and dead-letter handling.
- For critical events, fall back across approved channels per policy without downgrading secrets onto weaker channels.

Provider delivery receipts confirm transport status only—never that the rightful owner read the alert. Never treat tracking pixels as proof of user awareness or approval.

## 19. Logging and retention for notifications

Logs must support investigation without storing excessive personal data:

### Safe to log

- Event ID and correlation ID.
- Notification type and template version.
- Pseudonymized principal reference.
- Channel and minimal provider reference.
- Timestamps for enqueue, provider acceptance, and delivery/bounce/failure.
- Policy decision and internal reason code.
- Generating actor or service.

### Avoid logging

- OTPs, TOTP secrets, or recovery codes.
- Passwords, or password hashes unless strictly operationally required.
- Access tokens, refresh tokens, cookies, or authorization codes.
- Private keys, client secrets, or certificate private material.
- Full recovery URLs containing bearer tokens.
- Full email/SMS bodies when template ID and metadata suffice.
- Full emails or phone numbers in broadly accessible logs when unnecessary.

Enforce purpose-bound retention, restrict access, and protect log integrity. If message content must be archived for investigations, document the basis, cap retention, restrict permissions, and apply redaction.

## 20. Privacy in notification history

In-app notification centers often retain event histories. This data is sensitive because it reveals where users logged in, when credentials changed, and which services they use.

- Restrict notification history access strictly to the authorized principal.
- Validate tenant and account ownership server-side on every request.
- Avoid predictable sequential IDs if APIs expose object references.
- Bound retention and support deletion/hiding per policy.
- Never display secrets or tokens even in historical views.
- Distinguish historical alert text from current state; an old alert does not prove a credential remains active.
- If admins access histories for audits, apply least privilege and access logging.

Notification history is not an authoritative audit log. Authoritative audit logs require dedicated integrity and access controls; user preferences may hide notifications while security audits retain critical events per retention rules.

## 21. Pseudocode: building notifications safely

The pseudocode below illustrates a conceptual pipeline; it does not replace production messaging systems or privacy reviews:

~~~text
createSecurityNotification(event):
    require event.signatureOrTrustedProducer
    require event.type in allowlistedSecurityEvents

    policy = evaluateNotificationPolicy(
        eventType = event.type,
        risk = event.risk,
        principal = event.principalReference
    )

    if not policy.shouldNotify:
        recordMinimalDecision(event.id, "suppressed_by_policy")
        return suppressed

    recipient = loadPreviouslyVerifiedDestination(
        event.principalReference,
        policy.channel
    )
    require recipient.isVerified

    safeModel = minimizeAndAllowlistFields(event)
    safeModel = maskPersonalData(safeModel, policy.visibility)
    message = renderReviewedTemplate(policy.templateVersion, safeModel)
    require message.containsNoCredentialSecrets
    require linksUseApprovedDomains(message)

    idempotencyKey = hash(
        event.id + recipient.reference + policy.channel + policy.purpose
    )

    enqueueIdempotently(
        eventId = event.id,
        recipient = recipient,
        message = message,
        idempotencyKey = idempotencyKey
    )
    recordDeliveryMetadataOnly(event.id, recipient.reference)
    return queued
~~~

In production implementations:

- Authenticate event producers; never accept spoofed events from clients.
- Resolve destinations from verified server profiles, never arbitrary request bodies.
- Minimize fields before entering queues or templates.
- Escape templates by rendering context and enforce domain allowlists.
- Scan URLs, query strings, headers, and metadata for secrets.
- Persist idempotency state so retries never trigger uncontrolled duplicates.
- Log only minimal delivery metadata and correlation IDs.

## 22. Real-world scenario: new login alert on a shared phone

An employee uses a personal phone with lock-screen notification previews enabled, occasionally leaving the device at a reception desk. The system detects a login from a new device and sends a push notification.

### Unsafe notification

The alert displays full email, company name, exact location, IP address, internal resource name, and a "Lock account immediately" link. Anyone nearby learns the employee's organization, systems accessed, and login schedule. The link pattern can also be mimicked for phishing.

### Safer notification

> New sign-in detected on your account. Open the official app to view details. If this wasn't you, report the activity under Security.

Once the user opens the app and authenticates, the Security page displays the timestamp, platform, device, approximate location as needed, and a session revocation control. If the user reports compromise, the server verifies the request, revokes sessions/tokens, and guides recovery.

### Additional controls

1. Keep OTPs and recovery tokens out of push alerts.
2. Use reviewed templates and official domains.
3. Never let notification taps directly trigger revokes or resets without verification.
4. Provide an option to hide preview content.
5. Aggregate failed-login alerts per policy to avoid spam.
6. Audit events and delivery metadata without storing superfluous personal data.

## 23. Testing notification privacy

| Scenario | Expected result |
| --- | --- |
| Login alert on lock screen | No full emails, tokens, or sensitive data exposed. |
| Uninitiated push MFA | Includes recognizable context, deny/report actions, and cooldowns. |
| OTP notification | Never logged; short-lived, purpose-bound, and attempt-limited. |
| Recovery link | Official domain, short TTL, one-time use; token absent from analytics/referrers/logs. |
| Email/phone recently changed | Alert sent to previously verified channel per policy. |
| Non-existent account | Endpoints reveal nothing via response or delivery behavior. |
| Device name contains HTML/script | Template escapes safely; no markup executes. |
| Links in templates | Only allowlisted domains and schemes permitted. |
| Duplicate event emitted | Idempotency prevents unwanted duplicate alerts. |
| Provider timeout after accepting message | Retries avoid spam; unknown status handled cleanly. |
| Unverified recipient | Sensitive alerts are never sent to unverified destinations. |
| User opts out of marketing | Security alerts still follow dedicated security policy. |
| Cross-account notification history access | Server denies due to principal/tenant mismatch. |
| Delivery logs | Free of OTPs, recovery codes, cookies, tokens, and secret URLs. |
| Provider delivery receipt | Never interpreted as proof the user read or approved. |
| Shared device/watch preview | Minimal default content with appropriate privacy settings. |
| Notification service outage | Critical events queued/retried per policy; never falsely marked sent. |
| Helpdesk notifications | Never ask users to share authentication secrets. |

### Operational and privacy testing

- Inspect templates across email clients, SMS, push, wearables, and lock screens.
- Audit data flows to providers, analytics, APM, queues, and logs.
- Verify provider retention, access controls, and data residency.
- Confirm masking does not leak account existence via APIs.
- Check localizations to ensure alert meaning and domains remain intact.
- Measure duplicate rates, bounce rates, delivery latency, and notification fatigue.
- Maintain phishing reporting channels and provider/account compromise playbooks.

## 24. Notification privacy design checklist

- [ ] Classify login, MFA, credential change, recovery, device binding, session, and federation alerts.
- [ ] Define purpose, recipient, channel, and sensitivity level for each event.
- [ ] Minimize content; never send passwords, OTPs, recovery codes, tokens, cookies, or private keys.
- [ ] Keep lock-screen previews free of sensitive data by default.
- [ ] Resolve destinations strictly from server-side verified channels.
- [ ] Mask emails/phones/identifiers where helpful; never equate masking with anonymization.
- [ ] Present IP/location at realistic accuracy without overclaiming precision.
- [ ] Enforce cooldowns, rate limits, context display, and deny/report options for push MFA.
- [ ] Ensure recovery links are purpose-bound, short-TTL, one-time, and excluded from logs/referrers/analytics.
- [ ] Keep `GET` read-only; require proper authentication/CSRF for state-changing actions.
- [ ] Defend against phishing using official domains, SPF/DKIM/DMARC, and independent app-opening guidance.
- [ ] Prevent account enumeration across login, resend, recovery, and notification endpoints.
- [ ] Escape templates by context and enforce link domain allowlists.
- [ ] Make events, queues, and consumers idempotent so retries never cause alert spam.
- [ ] Distinguish `accepted`, `delivered`, `bounced`, `failed`, and `unknown` states.
- [ ] Ensure privacy preferences cannot silently disable policy-mandated critical security alerts.
- [ ] Enforce principal/tenant isolation and retention on notification histories.
- [ ] Keep logs minimal and free of secrets or URLs carrying bearer tokens.
- [ ] Test across shared devices, lock screens, wearables, provider failures, and phishing scenarios.

## 25. Self-check questions

**Question 1.** Why should push notifications never contain OTPs or recovery codes?

**Hint:** Content can appear on lock screens, shared devices, or synced platforms where others can read and use the codes.

**Question 2.** Does masking an email render the data anonymous?

**Hint:** No. Visible characters, domains, or context can still identify individuals or organizations.

**Question 3.** Why does receiving a notification email fail to prove the recipient owns the account?

**Hint:** Inboxes can be forwarded, shared, or compromised; a notification channel is not authentication proof.

**Question 4.** How can MFA fatigue be mitigated?

**Hint:** Cap push volume, enforce cooldowns, use number matching, display clear context, and enable deny/report actions.

**Question 5.** Why must recovery links avoid analytics and `Referer` headers?

**Hint:** URLs can carry bearer tokens; third-party systems or logs could capture the token and allow unauthorized reuse.

**Question 6.** If a provider reports `delivered`, does that mean the user read the notification?

**Hint:** No. Delivery receipts reflect provider transport semantics only, not user reading or approval.

**Question 7.** Should users be allowed to disable all security alerts just like marketing emails?

**Hint:** Not by default. Distinguish marketing preferences from critical security notifications mandated by policy and obligations.

## 26. Key takeaways

**Notification privacy ensures authentication alerts help users spot important events without opening new leaks for personal data or secrets.** Systems must classify events, minimize content, resolve destinations from verified channels, protect lock-screen previews, mitigate MFA fatigue and phishing, and keep recovery tokens, OTPs, and private keys out of alerts and logs. Pipelines require clear trust boundaries, escaped templates, domain allowlists for links, idempotent retries, and bounded retention. Delivery never proves user awareness; notifications are not authentication proofs; actions such as revocation, resets, or recovery still require server-side verification and authorization.
