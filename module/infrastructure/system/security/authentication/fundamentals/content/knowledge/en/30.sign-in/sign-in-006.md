# Login notification — Safe and useful sign-in alerts

A user is working when they receive a notification: their account was just signed into from a new device. If it was them, the alert confirms a new session was created. If they did not initiate the login, the notification can serve as an early warning that a password, passkey, token, or device has been compromised. However, a mistimed alert, one leaking too much data, or one linking to a spoofed page can introduce new risks. Therefore, login notifications must be designed as part of account security: events must be accurate, content must be safe, delivery channels must be trustworthy, and response actions must be protected.

A **login notification** is an alert sent to an account owner or operations team when a noteworthy sign-in event occurs, such as a successful login from a new device, an anomalous context shift, threshold-breaching failed logins, or authentication state changes. Notifications help users recognize and respond to account activity; they are not authentication factors, do not prove the recipient is the person who logged in, and do not govern access permissions.

This lesson belongs to the **Sign-in** chapter of **SECURITY_AUTHENTICATION_FUNDAMENTALS**. It connects login notifications to credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners will learn how to model trust boundaries, defend against spoofed notifications, replay, and notification abuse, while designing risk-appropriate alerting and response workflows.

## 1. Learning outcomes

After this lesson, learners can:

- Explain the purpose of login notifications and distinguish them from OTPs, MFA challenges, login confirmations, and audit logs.
- Identify which events should trigger notifications: new logins, risky logins, threshold failed logins, credential changes, or session revocations.
- Design an event schema with identifiers, timestamps, status, authentication methods, and minimal context.
- Select appropriate delivery channels such as in-app inbox, email, push, or SMS based on sensitivity and reliability.
- Draft notification content that is useful without exposing passwords, OTPs, tokens, session IDs, or overly granular location data.
- Prevent phishing, spoofing, notification fatigue, SMS bombing, and abuse of “not me” actions.
- Design safe response paths allowing users to view sessions, revoke access, rotate credentials, or recover accounts.
- Handle asynchronous delivery, retries, deduplication, idempotency, rate limits, and provider failures.
- Protect privacy, accessibility, localization, and notification preferences.
- Write acceptance criteria for forged events, duplicate events, delayed notifications, compromised channels, and post-takeover responses.

## 2. What problem do login notifications solve?

After a login occurs, users normally have no visibility into where a new session was created, by which method, or whether they actually initiated it. Timely notifications help:

- **Activity awareness:** users know their account was just accessed or had authentication changes.
- **Early detection:** users spot unfamiliar logins before attackers proceed further.
- **Response enablement:** notifications direct users to session management, account security, or official support workflows.
- **Auditability:** events can be correlated with audit records and incident investigations.
- **Transparency:** users understand which sessions or credentials are currently active on their account.

Notifications have value only when generated from trustworthy events and when users can distinguish genuine alerts. If the notification service infers logins from unverified requests, or if emails carry unsafe links, the alerting layer can become a new attack vector.

### 2.1. Notifications are not authentication

An email stating “You just signed in” does not prove the recipient signed in; emails can be forwarded, misaddressed, or compromised. Clicking “That was me” in an email must likewise never serve as sufficient proof of identity or bypass MFA.

Login notifications are informational channels or controlled interactive entry points. Authentication still relies on passwords, passkeys, MFA, certificates, tokens, or designated methods. Access remains governed by authorization policy.

### 2.2. Distinguishing message types

| Type | Purpose | Example |
| --- | --- | --- |
| Login notification | Reports a login event that occurred | “Your account was signed into on a new browser” |
| MFA challenge | Prompts the user to provide proof to complete authentication | Passkey, security key, or OTP prompt |
| Login approval | Requests approval for a pending sign-in | “Are you trying to sign in?” |
| Security alert | Reports security events or credential changes | “Recovery method was recently changed” |
| Audit log | Records events for administration/investigation | Event ID, actor, timestamp, policy decision |
| Marketing notification | Product news or promotions | Must never mix with essential security alerts |

Never turn a post-login notification into an implicit approval challenge. If the system requires approval prior to issuing a session, that is a separate authentication flow with transaction binding, timeouts, replay protection, and explicit denial handling.

## 3. Which events should trigger notifications?

Not every request to the login page warrants an email. Distinguish attempts, authentication success, session creation, and security changes.

| Event | Trigger timing | Typically appropriate notification |
| --- | --- | --- |
| Successful login on a new device | After authentication succeeds and session is created | Yes, usually high priority |
| Successful login from high-risk context | After allow/step-up decision and session creation | Yes, per policy |
| Routine successful login | Based on preferences and risk; can batch or show in-app only | Product-dependent |
| Repeated failed logins | When threshold exceeded or suspicious pattern detected | Can send rate-limited alert |
| Account locked due to failed logins | After lock state is committed | Yes |
| MFA/passkey added or removed | After credential change is confirmed | Yes, high priority |
| Password or recovery method changed | After change completes | Yes, high priority |
| Session/device revoked | After server records revocation | Can send confirmation |
| Refresh token reuse or session hijacking signal | When policy confirms the event | Alert and trigger incident response |
| Denied login request | When alerting adds value without flooding | Can send by threshold |

### 3.1. Report success only after true completion

A “login succeeded” event should emit only after mandatory steps finish: credentials verified, policy allows, session/token created, and state persisted consistently. Do not send a success alert merely because a user entered the right password while MFA is pending or policy holds the request.

If the system uses an approval step prior to session issuance, send an alert phrased “A sign-in request is pending” rather than “Login succeeded”. Status must accurately reflect what happened.

### 3.2. Distinguish login attempts from login successes

Attackers can try thousands of wrong passwords. Emailing on every attempt lets attackers spam users or desensitize them to real alerts. Aggregate by account, source, time window, and risk level; continue writing complete audit events for investigation.

Do not send notifications disclosing whether an account exists, such as differing behavior for registered vs. unregistered emails in public flows. Balance useful alerts with anti-account-enumeration.

## 4. Login event model

Notifications should originate from structured events emitted by trusted authentication/session services. The notification service must not infer authentication status from browser data or unverified logs.

Conceptual event:

~~~json
{
  "event_id": "evt_01J...",
  "event_type": "LOGIN_SUCCEEDED",
  "occurred_at": "2026-11-22T06:00:00Z",
  "principal_id": "usr_...",
  "session_ref": "sess_ref_...",
  "client_type": "WEB",
  "auth_methods": ["PASSKEY"],
  "device_label": "Chrome on Windows",
  "network_context": {
    "country": "VN",
    "network_type": "CORPORATE",
    "location_precision": "COUNTRY"
  },
  "risk_band": "LOW",
  "policy_version": "login-policy-v4"
}
~~~

This is an illustrative schema. Never include raw access tokens, refresh tokens, OTPs, passwords, cookies, private keys, or directly usable session IDs in events. `session_ref` should be an internal non-bearer reference usable only for lookups in controlled systems.

### 4.1. Recommended fields

- **Event ID:** unique identifier for deduplication and tracing.
- **Event type:** login success, login failure threshold, credential changed, session revoked, etc.
- **Occurred at:** timestamp when the event actually occurred, in UTC.
- **Principal reference:** resolved internal account; never take client-asserted user IDs.
- **Session reference:** session handle if the event creates or modifies a session.
- **Authentication context:** methods used, assurance/freshness level per policy.
- **Device/network context:** coarse description containing only necessary details.
- **Risk decision:** risk band or reason code; avoid sending granular internal scores to users.
- **Policy/version:** aids investigating why an event triggered an alert.

### 4.2. Event sources must be trusted

The notification service should accept events only from producers authenticated via service identity, message broker ACLs, mTLS, or appropriate signing/verification. Events must correspond to committed transactions/sessions. For external webhooks, verify signatures, timestamps, event IDs, audience, and replay protection.

Never trust a frontend request like `POST /notify-login` claiming “user just signed in” to trigger emails. Clients lack authority to declare authentication success.

## 5. Notification delivery architecture

A typical architecture decouples authentication from delivery:

~~~mermaid
flowchart LR
    A[Authentication service] -->|Login/session event| O[(Transactional outbox)]
    O --> Q[Event broker]
    Q --> N[Notification policy service]
    N --> P[Preference and contact resolver]
    N --> T[Template and localization]
    P --> D[Delivery dispatcher]
    T --> D
    D --> E[Email provider]
    D --> U[Push provider]
    D --> I[In-app inbox]
    D --> S[SMS provider]
    E --> R[Delivery result]
    U --> R
    I --> R
    S --> R
    R --> L[(Delivery/audit status)]
~~~

### 5.1. Transactional outbox

If the authentication service commits a session successfully but fails to emit an event, the user misses the alert. Conversely, if a notification sends before the session-creation transaction commits, the user receives a success alert even if the login rolled back.

A transactional outbox minimizes inconsistency:

1. In the same database transaction, create the session and write a `LOGIN_SUCCEEDED` outbox event.
2. After commit, a worker reads the outbox and publishes the event.
3. The notification service evaluates policy and creates delivery jobs.
4. Workers dispatch via providers and store status (`queued`/`sent`/`delivered`/`failed`) if supported.
5. Retry transient errors with backoff; use event IDs and idempotency keys to avoid unintended duplicates.

Outbox does not guarantee email/push delivery to the device; it prevents losing events between business commit and publish. Delivery status must also distinguish “provider accepted” from “user read”.

### 5.2. Asynchronous delivery

Do not block the login path waiting on email/SMS providers unnecessarily. Notification delivery typically runs asynchronously to avoid slowing down authentication and reduce provider coupling. If a provider fails, login still follows the authentication decision; the system logs the error and retries per policy.

For mandatory pre-session approvals (login approval), that is a separate authentication workflow: the request stays pending with a challenge/transaction ID, timeout, and explicit deny/approve rules. Do not use ordinary delivery emails as default approval steps.

## 6. Choosing channels and managing contacts

| Channel | Advantages | Risks/limitations | Usage |
| --- | --- | --- | --- |
| In-app security inbox | Tied to the signed-in account; can show full history | Attackers hijacking a session can also read it; unhelpful if user doesn't open app | History and event details inside authenticated sessions |
| Email | Ubiquitous, reaches users offline | Email compromise, spoofing, forwarding, and phishing | Out-of-band alerts; minimal content, safe links |
| Push notification | Fast, convenient on devices | Lock screens can leak info; device tokens have separate lifecycles | Short alerts; open official app for details |
| SMS | Reaches phones without an app | SIM swap, SS7/interception, recycled numbers, SMS bombing | Policy-governed fallback, not default strong channel |
| Voice call | Accessible for certain user groups | Caller ID spoofing, voicemail, cost, and nuisance potential | Use only with clear rationale/accessibility and controls |

### 6.1. Send only to verified contacts

Security notifications must go to addresses/channels verified and associated with the account prior to the event. If a user just changed their recovery email, do not immediately treat the new address as the sole trusted channel to report the change. Notify the old channel during an appropriate window per policy and privacy rules.

When contacts bounce, phone numbers change owners, or push tokens expire, update contact status. Never assume a user received an alert solely because the provider returned accepted.

### 6.2. Essential security alerts vs. optional notifications

Users can customize routine alerts, yet they should not be able to disable critical alerts such as password changes, passkey additions/removals, recovery method changes, or confirmed compromises when policy requires delivery. Categorize notifications:

- **Security-critical:** credential changes, revocations, recovery, confirmed incidents.
- **Risk alert:** new/anomalous logins, threshold-breaching failures.
- **Informational:** routine sessions, already-confirmed new devices.
- **Marketing/product:** product news, never mixed into security channels.

User preferences must respect notification categories and legal requirements, and must never suppress audit events.

## 7. Safe notification content

Notifications should answer basic questions:

- What happened?
- When did it happen?
- Which account or session is involved?
- Which device/channel was observed at a useful granularity?
- What should the user do if they do not recognize the event?

Example content:

~~~text
Subject: New sign-in to your account

Your account was just signed into successfully.
Time: 22:00, Nov 22, 2026 (UTC+7)
Device: Chrome on Windows
Estimated network region: Vietnam
Method: Passkey

If this was you, no further action is needed.
If you do not recognize this activity, open the official app,
review your active sessions, and revoke unfamiliar sessions. If you suspect
credential exposure, follow the account protection guide.

We will never ask you to send passwords, OTPs, or recovery codes
via email, SMS, or phone.
~~~

This is an illustrative example. Timezones must be stated clearly; network location should reflect source accuracy. If IP geolocation provides only a country, never fabricate a city or precise coordinates.

### 7.1. Never include secrets in notifications

Never place the following into email, SMS, push, or notification titles/bodies:

- Current/new passwords, OTPs, recovery codes, or security answers.
- Access tokens, refresh tokens, authorization codes, cookies, or usable session IDs.
- Private keys, secrets, seeds, or QR enrollment secrets.
- Full ID numbers, financial data, or unnecessary sensitive records.
- Exact GPS coordinates or long-term location history.

Use minimized device labels and approximate regions. For lock-screen push notifications, display only brief text such as “New security activity; open the app to view”, since others may see the lock screen.

### 7.2. Avoid false urgency

Avoid wording like “Account will be deleted in 5 minutes, click now” or threatening users into providing OTPs to keep their account. Alerts should be clear, calm, and direct users to the official app/site. Avoid high-pressure buttons/links, URL shorteners, or opaque domains.

## 8. Preventing phishing and notification spoofing

Attackers can mimic login notifications to trick users into entering passwords, OTPs, or recovery codes. Even genuine alerts can facilitate phishing if they embed unsafe links.

### Design principles

- Use consistent sender domains and identities; configure SPF, DKIM, and DMARC for email per infrastructure.
- Never ask users to reply to emails/SMS with passwords, OTPs, or recovery codes.
- Minimize links inside alerts; instruct users to open the app or type the official domain directly.
- If links are included, use HTTPS on official domains only, clean URLs, no open redirects, and no sensitive parameters.
- Avoid third-party link tracking that can expose tokens/sessions or personal data.
- Never attach executables or ask users to install apps to “protect their account”.
- Maintain an official guide on recognizing genuine notifications.
- In-app alerts should use authenticated sessions and display event sources.

SPF/DKIM/DMARC mitigate some domain spoofing, yet do not guarantee users always spot legitimate emails. Compromised mailboxes or lookalike domains can still enable phishing. Combine safe content with user awareness.

### 8.1. Avoid unbound one-tap login links

Never place a URL containing a bearer token in an email that immediately logs in or revokes all sessions upon opening. Emails can be forwarded, scanned by security gateways, or opened on other devices. If action links are needed, tokens must be narrow-scoped, short-lived, single-use, bound to the exact transaction, and still require appropriate authentication before sensitive actions.

### 8.2. “Not me” must lead to a trusted workflow

A “Not me” button should direct users to the official app or a dedicated incident response workflow. Never reset passwords, disable MFA, or wipe all sessions merely because someone opened a link in an email. For account-impacting operations, require re-authentication with trusted credentials or suitably assured recovery.

## 9. Notification fatigue and abuse

If the system notifies on every mistyped password or request, attackers can exploit it for spam, harassment, or alert desensitization.

### Abuse patterns

- **Notification flooding:** triggering many login failures to generate hundreds of emails/pushes.
- **SMS bombing:** repeating OTP or SMS alert requests to drive up cost and annoyance.
- **Alert fatigue:** sending too many low-value alerts so users ignore real incidents.
- **Targeted harassment:** continuously triggering login/recovery requests to harass a person.
- **Enumeration:** observing notification differences or send timing to infer account existence.
- **Channel exhaustion:** filling inboxes, provider quotas, or delivery queues.
- **Fake approval fatigue:** repeatedly sending login approval prompts hoping the user accidentally approves.

### 9.1. Rate limiting and aggregation

- Aggregate similar failures within a time window.
- Limit frequency by account, contact, device, IP/ASN, and event type.
- Apply cooldowns to lower-severity alerts; never delay confirmed compromise alerts beyond SLA.
- Deduplicate by event/incident and avoid infinite retries on provider failures.
- Enforce provider quotas and circuit breakers.
- Keep separate audit events even when notifications are aggregated or suppressed.
- Detect push approval fatigue; never treat “approve” taps as valid proof without transaction binding.

### 9.2. Do not let rate limits drop critical alerts

Rate limits must distinguish event types. A password-guessing burst can collapse into one summary alert; a newly added passkey or confirmed refresh token reuse requires priority delivery. If one channel is flooded, route to the in-app inbox or another channel while preserving the user's ability to spot incidents.

## 10. Handling unrecognized sign-ins

Notifications are useful when they guide safe, properly ordered actions:

1. User opens the official app or website from a bookmark/installed app rather than an unfamiliar URL in the alert.
2. Reviews event details and active sessions/devices.
3. If the unfamiliar session is active, revokes it; if broader compromise is indicated, revokes all sessions per choice/policy.
4. Changes password if password exposure is possible; do not stop at password change if attackers hold other passkeys/tokens.
5. Inspects and revokes unfamiliar passkeys, security keys, certificates, API keys, or recovery methods.
6. Revokes refresh tokens/token families and handles issued access tokens per revocation/TTL mechanisms.
7. Reviews account changes, recovery emails/phones, MFA, trusted devices, and recent business activity.
8. Contacts support via official channels if control is lost or recovery cannot complete.

### 10.1. Do not rely solely on changing passwords

If an attacker added a passkey or stole a refresh token, changing the password may not terminate access. Response workflows must examine every associated authenticator, session, token, and recovery channel. Sensitive actions may need temporary pauses during investigation.

### 10.2. Do not authenticate with the potentially compromised channel

If the alert went to an email suspected of compromise, never use that same email as the sole proof to reset passwords or confirm “not me”. Require an independent registered method, trusted passkey/security key, or appropriately proofed recovery flow.

## 11. Linking with sessions, tokens, and authentication context

Login notifications must correlate with session events without exposing credentials.

### Sessions

- Alerts should reflect created sessions or committed states.
- Device labels and timestamps help users recognize sessions.
- Session references inside events must be internal IDs unusable for access.
- Revocation actions must execute server-side with authorization and auditing.
- If a session expired or was revoked before the user opens the view, the UI must show current state.

### Access tokens and refresh tokens

- Never put tokens into notifications or links.
- Refresh token reuse can signal compromise requiring alerts and token-family revocation per policy.
- Self-verifying JWT access tokens may remain valid until `exp` if APIs do not check revocation state; notifications do not replace revocation mechanisms.
- For sender-constrained tokens (DPoP/mTLS), keys must still be protected and proof/certificates verified.

### Authentication context

Alerts can summarize methods such as “Passkey” or “Password + MFA” when authentication data is trustworthy. Never infer AAL/ACR levels from IP addresses or familiar devices. If risk signals exist, display them broadly without exposing full detection logic to attackers.

## 12. Privacy and accessibility

Login notifications can reveal habits, devices, locations, or account activity to anyone viewing an email, lock screen, or shared device. Apply data minimization:

- Display only the data needed for users to recognize the event.
- Prefer country/approximate region over full IP addresses or GPS.
- Use coarse device labels; avoid serial numbers or sensitive device identifiers.
- Never put medical, financial, or business content onto push lock screens.
- Limit retention of notification history and delivery metadata.
- Control access to the in-app security inbox and audit views/exports.
- Separate security alerts from marketing and never use security events for advertising.

### Accessibility and localization

- Keep text brief, clear, and not solely dependent on color or icons.
- Support screen readers, text scaling, and appropriate languages.
- Display timestamps with timezones or allow local timezone conversion.
- Provide alternative channels if users cannot receive push/SMS.
- Avoid blaming or panic-inducing phrasing before compromise is confirmed.

## 13. Notification lifecycle and delivery states

An event can pass through these states:

~~~text
CREATED -> POLICY_EVALUATED -> QUEUED -> SENT -> PROVIDER_ACCEPTED
                                      \-> FAILED_RETRYABLE
                                      \-> FAILED_PERMANENT

PROVIDER_ACCEPTED != DELIVERED != READ != ACKNOWLEDGED
~~~

Meanings:

- **CREATED:** authentication service emitted a valid event.
- **POLICY_EVALUATED:** determined whether to send, which channels, and whether to aggregate or delay.
- **QUEUED:** delivery job created.
- **SENT:** worker sent the request to the provider.
- **PROVIDER_ACCEPTED:** provider accepted the request; device receipt is not yet guaranteed.
- **DELIVERED:** provider reported delivery if the channel supports receipts.
- **READ:** signal indicating user opened/viewed, not proof of comprehension.
- **ACKNOWLEDGED:** user took confirmation action through an authenticated flow.
- **FAILED_RETRYABLE/PERMANENT:** transient or unrecoverable error.

Never use `READ` state as proof that the user confirmed the login. Button clicks in emails/pushes require separate transactions and proper user/device verification.

### Retries and idempotency

- Unique Event ID per business event.
- Notification jobs carry an idempotency key per event, recipient, channel, and template/version.
- Retry transient failures with exponential backoff and jitter.
- Never retry permanent failures such as invalid contact or permanent provider rejection.
- Cap retries and route failures to a dead-letter queue for investigation.
- Provider callbacks must verify signatures and prevent replay.
- When users change contacts, never resend old events to the new address if doing so leaks data.

## 14. Pseudocode: emitting notifications after session creation

Conceptual example using transactional outbox and notification policy:

~~~ts
async function completeLogin(transaction, verifiedPrincipal) {
  const result = await database.transaction(async (tx) => {
    const session = await tx.createSession({
      principalId: verifiedPrincipal.id,
      authContext: transaction.authContext
    });

    await tx.insertOutboxEvent({
      eventId: secureEventId(),
      type: "LOGIN_SUCCEEDED",
      principalId: verifiedPrincipal.id,
      sessionRef: session.safeReference,
      occurredAt: now(),
      authMethods: transaction.authContext.methods,
      deviceSummary: transaction.safeDeviceSummary
    });

    return session;
  });

  return result;
}

async function processLoginNotification(event) {
  if (!await verifyTrustedEventProducer(event)) return rejectEvent();
  if (await processedEventStore.exists(event.eventId)) return acknowledgeDuplicate();

  const policy = await notificationPolicy.evaluate(event);
  if (!policy.send) {
    await processedEventStore.markHandled(event.eventId, policy.reason);
    return;
  }

  const contacts = await verifiedContactStore.getAllowedChannels(event.principalId);
  const safePayload = buildMinimalSecurityMessage(event, {
    includeApproximateLocation: policy.includeLocation,
    includeDeviceLabel: policy.includeDevice
  });

  await deliveryQueue.enqueueIdempotently({
    eventId: event.eventId,
    recipientRef: event.principalId,
    channels: selectChannels(contacts, policy),
    payload: safePayload
  });
  await processedEventStore.markHandled(event.eventId, "QUEUED");
}
~~~

This is pseudocode, not a library API. In actual implementations:

- Create `LOGIN_SUCCEEDED` only after the session transaction commits.
- Producer/event channels must be authenticated; never accept client-asserted success events from the browser.
- `safeReference` is not a session cookie or bearer token.
- `buildMinimalSecurityMessage` must strip secrets, unnecessary PII, and overly precise location data.
- `enqueueIdempotently` must ensure retries do not create unintended duplicate alerts.
- If the notification service fails, never retroactively alter the committed authentication decision; log errors and handle per SLA.

## 15. Real-world scenario: user receives unfamiliar sign-in alert

A user has an account storing personal data. They sign in with a passkey on their familiar laptop. An hour later, they receive an email reporting a successful sign-in from a new Android device. The user does not recognize that device.

### Response flow

1. User directly opens the official app from a bookmark or installed app.
2. The in-app security inbox displays the event with timestamp, coarse device info, approximate network region, and authentication method.
3. User opens the active sessions list; backend checks current state and allows revoking the unfamiliar session.
4. If the unfamiliar session used password/MFA or tokens suspected of exposure, the system prompts re-authentication via the trusted passkey.
5. User reviews passkeys, MFA, recovery emails/phones, and recent changes.
6. On signs of compromise, revoke the refresh token family and related sessions; handle access tokens per revocation/TTL policy.
7. System logs incident/audit events, sends confirmation via verified channels, and provides recovery if control was lost.

### What the system must not do

- Never ask the user to reply to the email with an OTP.
- Never send a shortened link asking for immediate password entry.
- Never automatically disable all credentials solely because of an IP in a new country.
- Never allow a “not me” link to lock or revoke an account solely by opening an email.
- Never claim all sessions are revoked if JWT/APIs lack status verification.

## 16. Acceptance and testing criteria

| Scenario | Expected outcome |
| --- | --- |
| Login succeeds and session commits | Emits exactly one success event per event ID |
| Password correct but MFA incomplete | Does not send “login succeeded” notification |
| Repeated failed logins | Aggregated/rate-limited per policy; audit events preserved |
| Frontend-submitted event | Notification service rejects untrusted producer |
| Replayed event | Deduplication/idempotency prevents unintended duplicate alerts |
| Event arrives before session commit | Does not send success; outbox publishes only after commit |
| Temporary email provider failure | Retries with backoff; does not fail the login |
| Unverified or revoked contact | Does not send security data to that contact |
| Lock-screen push | Displays no tokens, OTPs, session IDs, or sensitive data |
| Spoofed email requesting OTP | Product never generates such requests; guides users to official app only |
| Notification link pointing externally | Stripped or rejected; no open redirect |
| User clicks “not me” from email | Directs to official flow requiring proper verification before sensitive actions |
| Attacker triggers notification flood | Rate limiting/aggregation/cooldown; critical compromise alerts remain prioritized |
| Confirmed refresh token reuse | Triggers incident policy, revokes token family/sessions, alerts trusted channels |
| User changes recovery email | Alerts old verified channel per policy; does not immediately trust new address |
| Forged provider callback | Invalid signature/audience/timestamp/event ID rejected |
| Provider accepted while device offline | Does not claim “user read”; delivery state reflects reality |
| User disables routine alerts | Audits remain intact; security-critical alerts follow essential policy |
| User changes timezone | Event timestamp remains UTC and renders in chosen timezone |
| Session revoked before opening alert | UI displays current revoked status, not active |

### Operational metrics

Monitor event publish rates, delivery success/failure per channel, latency from login commit to provider acceptance, duplicate rates, notification floods, user recognition rates for unfamiliar activity, false alert rates, time from alert to revocation, and events dropped due to untrusted producers. Never rely solely on open/read rates as proof of security effectiveness.

## 17. Self-check exercise

An account management service has a web app, mobile app, and API. Users sign in with password + MFA or passkeys. They can view active sessions, add/remove passkeys, and change recovery emails. The product team wants to send emails/pushes on new sign-ins.

Tasks:

1. Identify events needing notification and the exact moment to emit them.
2. Design a minimal event schema for generating notifications without token/session secrets.
3. Choose channels for new logins, credential changes, failure bursts, and confirmed compromises.
4. Write useful email/push content without leaking sensitive data or creating phishing affordances.
5. Design “not me” so a recipient cannot revoke an account merely by opening an email link.
6. Describe handling notification flooding, provider outages, duplicate events, and changed contacts.
7. Explain how notifications link to session/token revocation and why delivery does not prove the user read it.
8. Write test cases for forged events, forged callbacks, incomplete MFA logins, and refresh token reuse.

**Evaluation guide:** strong solutions emit events post-commit, authenticate producers, use outbox/idempotency, target verified contacts, redact secrets, prevent phishing, and provide server-side responses. Distinguish notification delivery from authentication/approval, and never claim sessions are revoked if APIs still accept old tokens.

---

**Key takeaway:** login notifications help account owners recognize activity and respond early, yet they are not authentication factors. Generate alerts from **verified and committed login events**, deliver via verified channels, expose minimal data, defend against spoofing/flooding, and direct users to official security workflows. When users do not recognize a login, act server-side by inspecting sessions, revoking related tokens/credentials, and enforcing assured recovery; never rely on a single email click to prove identity.
