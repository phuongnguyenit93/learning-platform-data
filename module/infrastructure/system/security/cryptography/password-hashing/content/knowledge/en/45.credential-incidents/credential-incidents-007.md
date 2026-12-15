# Notifying users during a credential incident

When credentials are at risk of exposure, users must be notified promptly enough to protect their accounts and spot anomalous activity. A good notification helps recipients understand what happened, which accounts or data may be affected, what actions they need to take, and where official support channels are located. Unsubstantiated notifications can cause unnecessary panic; overly delayed notifications allow attackers to keep using stolen passwords, sessions, or tokens.

In password hashing systems, explain the affected data type accurately. A password hash is the result of a salted, computationally expensive password hashing function; it is not a password that can be directly decrypted like encrypted data. However, if hashes are stolen, attackers can try guessing passwords offline. Therefore, never claim passwords are guaranteed safe merely because the system stores hashes. Risk depends on the algorithm, parameters, salts, peppers if used, password strength, and investigative evidence.

## 1. Identifying who needs to be notified and why

Before drafting messages, the incident response team must agree on what is verified, what remains unclear, and which user groups may be affected. Never send identical content to everyone if scope and required actions differ.

| Audience | When to notify | Key focus |
|---|---|---|
| Users with affected accounts | Credible evidence or risk that their account, password, hash, session, or token is involved in the incident | Type of data affected, required actions, timing, and support |
| Users who may be indirectly affected | Incident involves a cohort, shared system, or reusable information | Confirmed scope, signs to inspect, and how to protect accounts |
| Organization administrators and owners | Member accounts or administrative systems belonging to an affected organization | Organizational scope, admin actions, coordination point, and next updates |
| General support team | Before or simultaneously with external user notifications | Response scripts, FAQs, verification procedures, and escalation paths |
| General users | Widespread incident or need to warn about ongoing impersonation | General information, official channels, and how to recognize genuine notices |

Distinguish three states during an investigation:

- **Confirmed:** sufficiently reliable evidence regarding the affected data types, systems, or accounts.
- **Investigating:** credible signals exist, though full scope or root cause is not yet determined.
- **No evidence found:** no signs of impact found within the inspected scope so far. This status does not prove an incident could not have occurred.

Messages must use the matching status accurately. If you do not yet know which data was accessed, explicitly state that scope is under investigation and commit to when the next update will arrive once determined. Never guess affected user counts or claim data was not stolen without supporting evidence.

## 2. Classifying the incident to select appropriate actions

Notifications must correspond to the credentials actually at risk. Passwords, password hashes, session cookies, access tokens, and refresh tokens do not share the same remediation.

| Incident type | What to explain | Actions users may need to take |
|---|---|---|
| Plaintext passwords or password entry source exposed | Passwords may be known by others and used directly | Change password immediately via official site or app; change on other services if the same password was reused |
| Password hash database accessed | Hashes may be used for offline password guessing; risk depends on KDF config and passwords | Change password if risk assessment requires; pick a new, unique password; monitor for anomalous logins |
| Session cookies or access tokens exposed | Others may use an already signed-in session without knowing the password | Sign out other devices/sessions or wait for system-wide revocation; re-authenticate via official channel |
| Refresh tokens exposed | Tokens may be used to mint new access tokens | Revoke token families; users sign in again and inspect active devices |
| Signs of account takeover | Attackers may have altered settings, recovery info, or authentication factors | Audit account details, MFA, recovery email/phone, devices, and recent activity |
| API keys or integration tokens exposed | Applications or third parties may access resources under granted scopes | Integration owners generate new keys per instructions, update apps, and revoke old keys |

Do not ask all users to change passwords in every scenario. For instance, if only session tokens were exposed and the system revoked them, the key action may be signing in again and checking activity. Conversely, if password hashes were exposed, revoking sessions alone does not address offline password guessing risk.

When password changes are required, explain why in terms users can understand. If hashes were exposed, you can explain that attackers might try guessing passwords from stolen hash data. There is no need to expose internal parameters, database structures, table names, or details that could help attackers target the system.

## 3. Preparing verified facts before sending

Before publishing, the incident owner should have an event summary confirmed by technical and communications owners. At minimum, answer:

1. When was the incident detected and how long could the potential exposure window be?
2. Which systems, credential types, and account cohorts are involved?
3. Which data is confirmed accessed versus merely at risk?
4. Which technical actions are complete, such as revoking sessions, locking tokens, isolating systems, or forcing password resets?
5. What must users do right now, and what has the system already handled automatically?
6. Where can users reach support and when will they receive the next update?

Specify timestamps and timezones. If the start time has not been established, do not fabricate a precise time range; describe the limitations of the investigative data. Avoid absolute phrases like "all data," "every password," or "zero risk" unless evidence supports them.

Content should be reviewed by incident response, security, privacy/legal, and communications owners per organizational policy. Notification obligations, deadlines, and regulators to contact depend on applicable laws, data types, user locations, and organizational roles. Never use a generic notification template to draw conclusions on legal obligations; route to accountable reviewers for specific requirements.

## 4. Structure of a clear notification

A user notification should typically include the following sections, in priority order:

- **Direct subject line:** state that this is a security notice or account incident, avoiding vague subjects users might ignore.
- **What happened:** briefly describe the event in plain language and state when it was detected.
- **Information potentially affected:** state the exact data types and separate confirmed facts from ongoing investigation.
- **Potential impact:** explain realistic scenarios such as password guessing, session misuse, or account access.
- **Actions already taken:** state whether the organization revoked sessions, disabled tokens, blocked access, or deployed other controls.
- **What users need to do:** provide specific, prioritized actions and official URLs.
- **Support and updates:** provide contact channels, an incident reference ID if applicable, and expected update timing.

Place urgent actions near the top of the notice. Readers may only view the first few lines on mobile screens, so do not bury password-change or account-review instructions at the bottom of a long paragraph.

## 5. Notification timing and channels

Sending timing depends on risk level, information confidence, and applicable obligations. When users can prevent harm via immediate action, prioritize notifying once minimum verified details exist to give accurate instructions. If investigation continues, an initial notice can state what is known and promise follow-up details later.

| Channel | When appropriate | Operational notes |
|---|---|---|
| Verified email | Detailed per-account notices and instructions needed | Never put secrets or tokens in emails; link only to official domains |
| In-app notification | Users can view upon login or opening the app | Display even to signed-out users if recovery instructions are needed; ensure it does not rely on revoked sessions |
| Official status page | Incident affects many users or disrupts service | Update progress and remediation status; never publish personal data |
| SMS or phone call | Urgent alert needed and users opted into this channel | Keep short; never ask users to read back OTPs or provide passwords |
| Organization admin portal | Organization has admins managing member accounts | Provide organizational scope and available admin actions |

Select channels using reliable contact details established prior to the incident. If an account's primary email may be compromised, do not use that email alone for recovery instructions; use alternative verification methods per secure procedures.

Multi-channel notices must remain consistent regarding facts, scope, actions, and timing. Emails may contain full explanations, while SMS should simply direct users to open the official app or website for details. Never send shortened links or lookalike domains.

## 6. Protecting users from spoofed notifications

Credential incidents often trigger follow-on phishing risks. Attackers may impersonate security teams by sending emails asking users to "re-verify passwords," supply OTPs, or open attachments. Official notices should clearly explain how to verify sender authenticity.

Principles to enforce:

- Never ask users to reply to emails with passwords, OTPs, recovery codes, or bearer tokens.
- Never ask users to send password hashes, cookies, screenshots containing secrets, or authentication config files.
- Use published official domains and apps; instruct users to type the site address manually if they doubt whether a link is trustworthy.
- Never attach executables, macros, or "device scanner" tools to incident notices.
- State explicitly that support staff will never ask for passwords or one-time authentication codes.
- Provide a way to report suspected phishing emails/messages through verified support channels.

If sending a password reset link, the link must use HTTPS on the official domain, have a short lifetime, be single-use, and be protected against leaks via logs or referrers. Never place new passwords in URLs. Systems should display an official confirmation page before users submit new credentials.

## 7. Guiding users to take action

Instructions should use concrete action verbs in an easy-to-follow order. Depending on the incident, request:

1. Open the official app or manually type the official website address.
2. Change your password if requested; choose a long, unpredictable password unique to this account. A password manager can help generate and store unique passwords.
3. If you reused the same password on other services, change it on those services via each service's official site.
4. Enable MFA if not already enabled; prefer phishing-resistant methods where supported.
5. Inspect connected devices, sessions, and recent login activity; report unrecognized activity.
6. Confirm recovery email/phone remain under your control; review MFA and recovery codes.
7. If notified of session revocation, sign in again via the official app and do not use old cookies or links.

Never ask users to change passwords by sending a new password to support. Support personnel should not set or know user passwords either. For locked accounts or lost access, use approved identity verification and account recovery procedures.

## 8. Notification templates by scenario

The templates below are structural outlines. Replace bracketed placeholders with verified facts and remove inapplicable sentences. Never send templates with unfilled placeholders.

### Template A: Password hashes may have been accessed

```text
Subject: Security notice regarding your account

We detected a security incident involving an account storage system
at [detection time, timezone]. Based on our current investigation,
password hash data for a group of accounts may have been accessed.
We have no evidence that plaintext passwords were taken, though
hash data could be used for offline password guessing attempts.

Your account is within the potentially affected group. We have
[confirmed actions taken]. To protect your account, please change
your password via [official domain/app] and enable MFA if not enabled.

If you have used this password on other services, change it on those
services using each service's official site. Never share your password
or authentication codes with anyone, including someone claiming to be
support staff.

Updates: [official status page or channel].
Support: [verified contact channel].
We will provide our next update by [expected time or update trigger].
```

Only include "Your account is within the potentially affected group" if the system genuinely confirmed that account is in scope. If risk is only system-level without per-account confirmation, clearly state it is a precautionary notice and explain the recipient selection criteria.

### Template B: Sessions or refresh tokens may have been exposed

```text
Subject: We signed out active sessions on your account

We detected indicators that certain login session details may have
been accessed without authorization. To prevent continued use of this
information, we have revoked [confirmed session/token scope].

You will need to sign in again on your devices. After signing in,
please check recent activity, connected devices, and recovery details.
If you spot unrecognized activity, contact us via
[official support channel].

We will never ask you to send passwords, OTPs, or recovery codes over
email or messages.
```

### Template C: Under investigation, scope not yet determined

```text
Subject: Update on security incident investigation

We are investigating anomalous activity involving [verified system
or feature]. Currently, we have not yet fully determined the exact
data types or number of accounts that may be affected.

We have [actions already taken] and are continuing our review.
Meanwhile, access your account only via the official app or domain.
Do not share passwords, OTPs, or recovery codes with anyone.

We will provide verified updates at [official channel]. If you notice
suspicious activity, contact [support channel].
```

Template C must not be used to delay obvious protective actions. If evidence already shows tokens are being abused, execute revocations and instruct users accordingly even while root cause investigation continues.

## 9. Preparing customer support and FAQs

Support teams must receive briefings before or alongside user notifications to prevent contradictory answers. Support kits should cover the incident summary, affected user groups, approved responses, identity verification procedures, escalation paths, and items that must never be requested.

| User question | Recommended response approach |
|---|---|
| Was my password exposed? | State exact status: plaintext password, password hash, or undetermined; explain hashes can be guessed offline if applicable |
| Why do I have to change my password? | Explain the action based on data type and risk level; do not claim passwords were decrypted without evidence |
| Why was I logged out? | Explain sessions or tokens were revoked to prevent ongoing access; guide official re-login |
| Do I need to change passwords elsewhere? | Advise changing on other services only if the same password was reused; never ask for service lists or passwords |
| Can I send my OTP code to support? | Reiterate that staff do not need and must never request OTPs, passwords, or recovery codes |
| When will more information be available? | Give an expected update time or the trigger for releasing the next update |

If a user reports losing control of their recovery email or phone number, route to an account recovery workflow with additional verification. Never confirm sensitive account details to an unauthenticated caller. Never promise compensation, legal conclusions, or damage scope if the responder lacks authority and confirmed data.

## 10. Monitoring after sending notifications

Sending notifications does not finish the job. Teams need to know whether users received the notice and could complete protective actions.

Track aggregate metrics such as:

- Email delivery, bounce, and undeliverable rates.
- Rate of users opening instructions or completing password changes when required.
- Count of post-revocation session/token attempts and latency from revoke request until all verifiers reject old tokens.
- Support ticket volume, recurring question themes, and resolution times.
- Reports of phishing spoofing the incident notice.
- Accounts showing anomalous activity after users restore access.

These figures must be aggregated with restricted access, without creating metric labels containing emails, account IDs, or tokens. Use them to refine copy, channels, and instructions. If many users misunderstand what to do, revise the notice and FAQ rather than simply re-sending identical text.

If new facts alter the initial assessment, issue an update clearly stating what changed, why earlier information needed supplementation, and what actions users must take. Retain version history of notices and release timestamps for investigation, auditing, and inquiries.

## 11. Pre-release checklist

Before sending, owners must confirm:

- Recipients were selected based on scope and data confidence levels.
- Every statement about the incident, affected data, and technical actions has an accountable verifier.
- The notice clearly distinguishes confirmed facts, ongoing investigation, and unsubstantiated items.
- Required user actions fit the credential type: hash, plaintext password, session, access token, or refresh token.
- Completed controls are described accurately; do not claim full revocation if only partial handling occurred.
- Links, domains, phone numbers, and support channels are official, functional, and do not lead to lookalike pages.
- No requests to send passwords, OTPs, recovery codes, cookies, tokens, or secrets via email/messaging.
- Support has FAQs, verification scripts, and escalation paths ready.
- Plans exist for follow-up updates, delivery tracking, and feedback handling.
- Legal, privacy, and contractual requirements were assessed by accountable reviewers for applicable jurisdictions.

User notification is part of credential incident containment. When facts are verified, actions are phrased clearly, and contact channels are trustworthy, users can protect their accounts promptly while engineering teams continue investigating and remediating the root cause.
