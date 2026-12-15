# Account Takeover Case Study

**Account takeover (ATO)** occurs when an unauthorized party gains control over someone else's account and uses it as the legitimate owner. An ATO can start from a reused password, phishing, MFA fatigue, a lost device, stolen sessions/tokens, abused recovery processes, or an unauthorized identity provider link. Consequently, investigating an ATO cannot stop at asking "was the password right?"; investigators must reconstruct the entire lifecycle of authentication, sessions, credentials, recovery, and post-login actions.

This case study simulates an incident at StudyHub, an online learning platform featuring a web app, mobile app, passkeys, passwords, MFA, OAuth/OIDC, refresh token rotation, and account recovery. An instructor reports that someone changed their contact information, downloaded class materials, and added an unrecognized login method. The security team must determine how the account was compromised, contain the impact, restore control, and eliminate the root causes.

This is a fictional learning scenario. Timestamps, figures, service names, and account references are illustrative data and do not describe a real incident. The lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, helping learners understand credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery; as well as modeling trust boundaries, defending against phishing/replay, and designing secure authentication flows. Within the **Case study** chapter, this article follows an account takeover from initial signals through investigation, containment, recovery, and recurrence prevention.

## 1. Learning Objectives

After analyzing the case, learners will be able to:

1. Build a timeline from authentication events, session events, token events, recovery events, and audit records.
2. Distinguish indicators, confirmed evidence, and unverified hypotheses.
3. Identify breached trust boundaries and potentially exposed credentials/sessions.
4. Analyze how passwords, MFA, passkeys, OAuth/OIDC, refresh tokens, and recovery interact in an ATO.
5. Determine attacker actions after session compromise and data/permission impact.
6. Select scoped containment: sessions, token families, credentials, identity links, accounts, and devices.
7. Recover accounts at appropriate assurance without relying on potentially compromised contact channels.
8. Design secure notifications, support workflows, and communications for account owners.
9. Propose measurable technical, operational, and UX remediations.
10. Build a test suite proving the attack path is blocked and old credentials can no longer be used.

## 2. StudyHub System Context

StudyHub delivers courses, online classes, assignments, and document repositories for learners and instructors. An account can log in from web and mobile, link to an external identity provider, and enroll multiple authenticators.

### 2.1. Involved Components

| Component | Role | Critical Data or Decisions |
| --- | --- | --- |
| Web App | Login and account management UI | Session cookies, CSRF transactions, redirect states. |
| Mobile App | Mobile login and content access | Access tokens, refresh tokens, OS secure storage. |
| Identity Service | Orchestrates authentication | Password verification, MFA policy, account state. |
| Credential Store | Stores verifiers and credential metadata | Password hashes, passkey public keys, factor references. |
| MFA Service | TOTP and push challenges | Challenge state, factor status, attempt limits. |
| Authorization Server | OAuth/OIDC and token lifecycle | Authorization codes, access/refresh tokens, grants. |
| Session Store | Manages web sessions and revocation | Session references, expiry, revoked state. |
| Recovery Service | Account recovery | Recovery transactions, proofs, cooldowns. |
| Identity Link Service | External identity linking | Issuer, subject reference, linking state. |
| Risk Engine | Evaluates anomalous signals | Risk decisions, step-up/deny signals. |
| Audit Pipeline | Collects authentication/security events | Actor, subject, outcome, correlation, and timestamp. |
| Course API | Authorizes access to materials/classes | Authorization by role, tenant, and resource. |
| Notification Service | Sends security alerts | Verified email/push, delivery status. |

### 2.2. Normal Authentication Flows

Users can:
- Log in with a password and complete MFA if required by policy.
- Log in using an enrolled passkey.
- Use OIDC SSO via a configured issuer.
- Receive web session cookies or mobile access/refresh tokens.
- Add or remove authenticators after re-authentication/step-up.
- Recover accounts via enrolled recovery factors and controlled workflows.

The web app uses session cookies with `Secure`, `HttpOnly`, and `SameSite` per flow. The mobile app stores refresh tokens in OS secure storage. Refresh token rotation is enabled; reuse detection can revoke token families. Passkeys store only credential IDs, public keys, and metadata server-side. Passwords are stored as password verifiers using purpose-built password hashing.

### 2.3. Assets to Protect

- Account access and personal content.
- Instructor privileges for managing classes, grades, and materials.
- Contact details and recovery factors.
- Password verifiers, TOTP seeds, passkey public keys, and credential metadata.
- Session cookies, access tokens, refresh tokens, and token families.
- Identity links to external IdPs.
- Audit events and investigative evidence.
- Tenant administration rights and authentication policy modifications.

## 3. Reported Incident

At 09:12 local time, an instructor contacts support: they cannot log in with their familiar password, received an email reporting a recovery email change, and noticed an unfamiliar device in their account list. They state they did not make those changes. Roughly an hour earlier, they received multiple push notifications requesting login approval and rejected them.

Support verifies the reporter via existing procedures, opens a high-severity incident, and escalates to Security Operations. The account is confirmed to have access to multiple classes and internal materials. The response team must answer:

- Was the account genuinely compromised, or was it confusion from switching devices?
- Did the attacker bypass password, MFA, recovery, or session boundaries?
- Were new authenticators or external identities linked?
- Which sessions/tokens remain active?
- Which data was viewed, downloaded, or modified?
- Are other accounts affected by the same campaign?

### 3.1. Initial Details

| Attribute | Fictional Value |
| --- | --- |
| Account reference | `acct_73A19` |
| Role | Instructor |
| Tenant | `studyhub-partner-04` |
| Report time | 09:12 ICT |
| First suspicious signal | 08:03 ICT |
| Known devices | Personal laptop and enrolled phone |
| Known authenticators | Password, TOTP, one passkey |
| New factor reported | Unrecognized push-capable mobile installation |
| Sensitive changes | Recovery email changed; new external identity link |
| Business impact | Potential access to class materials and data |

The values above are only to help learners follow the case. Never use them as production ID formats.

## 4. Investigation Evidence and Timeline

Investigators collect authentication events, token/session records, account audits, notification deliveries, and Course API audits. Sources are preserved read-only in an incident evidence store; raw passwords, OTPs, cookies, and tokens are never copied into tickets.

### 4.1. Normalized Timeline

| Time ICT | Event | Recorded Outcome | Confidence Level |
| --- | --- | --- | --- |
| 07:48 | Login failures across multiple accounts | A group of sources tries many account/password pairs; some accounts targeted repeatedly | Confirmed |
| 07:56 | Login failure on `acct_73A19` | Password verification failed multiple times | Confirmed |
| 08:01 | Password login on `acct_73A19` | Password verification succeeded from a previously unseen browser context | Confirmed |
| 08:02 | Push MFA challenges issued | Multiple challenges in a short period | Confirmed |
| 08:03 | Push challenges denied/timed out | Multiple denies/timeouts, no success | Confirmed |
| 08:05 | MFA challenge succeeded | One challenge accepted; new client source | Confirmed |
| 08:06 | Session created | New web session established | Confirmed |
| 08:09 | Recovery email changed | Recovery address updated via account settings | Confirmed |
| 08:11 | External identity linked | A new issuer/subject reference linked | Confirmed |
| 08:14 | Passkey enrollment started | Enrollment transaction created | Confirmed |
| 08:15 | Passkey enrollment completed | New credential active | Confirmed |
| 08:19 | Refresh token rotated | Mobile client received new token within a token family | Confirmed |
| 08:26 | Course API access | Materials from three classes read/downloaded | Confirmed |
| 08:41 | Notifications delivered | Alerts for recovery email and new authenticator sent | Confirmed |
| 09:12 | User report | Account owner reports unauthorized changes | Confirmed |
| 09:18 | Incident declared | Security Operations begins containment | Confirmed |

### 4.2. Evidence Not to Over-Interpret

- A new IP or geolocation does not prove an attacker; users may use VPNs, mobile networks, or travel.
- A different browser fingerprint is not proof of identity.
- Push challenge success proves a challenge was accepted per protocol, not that the legitimate owner accepted it.
- Password verification success does not prove the overall authentication flow was valid if MFA or risk policies have flaws.
- Successful passkey enrollment proves the server received valid proof for that transaction; it does not prove the initiator was the legitimate owner if the preceding session was compromised.
- Email notification sent does not prove the user read it or controls the receiving mailbox.
- API read events show data was accessed; they do not automatically prove data was exfiltrated externally.

## 5. Reconstructing the Attack Path

From available evidence, investigators build the primary hypothesis: the attacker obtained the victim's password, then applied pressure via multiple push challenges. One challenge was accepted, potentially due to user confusion or abused notification device/session state. Once holding a session, the attacker changed the recovery email, linked an external identity, and enrolled their own passkey to maintain persistence. Afterward, the attacker used valid sessions/tokens to access materials.

This hypothesis fits the timeline but still requires verifying the password exposure source, which device accepted the push, MFA transaction context, and the identity link origin.

~~~mermaid
flowchart TD
    A[Leaked or reused password] --> B[Password login succeeds]
    B --> C[Multiple push challenges]
    C --> D[One challenge accepted]
    D --> E[Valid session created]
    E --> F[Recovery email changed]
    F --> G[External identity linked]
    G --> H[New passkey enrolled]
    H --> I[Refresh token/session stays active]
    I --> J[Course API accesses materials]
    J --> K[Account owner detects and reports]
~~~

### 5.1. Stage 1 — Credential Exposure

Earlier login failures may relate to credential stuffing or a password-guessing campaign. A successful password verification following a burst of failures is an investigative signal, especially from a new client context.

Possibilities to check:
- Password reused from another breached service.
- User entered password into a phishing site.
- Malware or malicious browser extension harvested credentials.
- Password shared or stored on an insecure device.
- Attacker guessed a weak password.

Do not conclude the leak source solely from login events. Review campaign telemetry, appropriate threat intelligence, user reports, and endpoint/mailbox indicators if available.

### 5.2. Stage 2 — MFA Approval

Push MFA saw consecutive challenges. The user may have grown fatigued and approved a prompt to make notifications stop—classic MFA fatigue. Also investigate whether notifications were relayed, the push-receiving device was compromised, or challenge binding was weak.

A secure push approval must:
- Bind to the exact login transaction and challenge.
- Enforce expiry, nonce, and replay protection.
- Display enough context for users to recognize anomalous requests.
- Use number matching or transaction details where appropriate.
- Enforce rate limits/cooldowns and challenge caps.
- Record `deny`, `timeout`, and `approve` as distinct events.

Never assume "MFA was used, so ATO is impossible." MFA is one control layer; enrollment, recovery, push UX, and session lifecycle must also be secure.

### 5.3. Stage 3 — Session Takeover and Persistence

Once MFA completed, a new session was issued. The attacker used session privileges to change the recovery email, link an external identity, and enroll a passkey. These modifications turned a single unauthorized login into durable access.

Critical questions:
- Did these actions require fresh step-up close to execution?
- Did step-up require an independent factor enrolled prior to the incident?
- Was the proof transaction-bound or reusable?
- Were alerts sent to previously verified contact channels?
- Was there a cooldown for new recovery contacts or factors?
- Were sessions rotated after credential changes?
- Were old token families revoked when recovery email, factors, or identity links changed?

### 5.4. Stage 4 — Tokens and Data

Refresh token rotation recorded a rotation following the account changes. Investigation must determine:
- Which client the token family belonged to.
- Whether the refresh request occurred before or after factor changes.
- Whether token reuse or anomalous session concurrency occurred.
- Whether the mobile app stored refresh tokens in secure OS storage.
- Whether API access authorized against current roles/resources or relied solely on session presence.
- Which read/download actions occurred and whether any data was modified.

Never log raw tokens during investigations. Use token family references, grant references, session references, and event correlation.

## 6. Breached Trust Boundaries

The incident may span several consecutive trust boundaries:

| Trust Boundary | Expectation | Signal in Case | Investigative Question |
| --- | --- | --- | --- |
| User ↔ Login UI | User submits credentials to trusted origin | Password login from new context | Was there phishing or a spoofed endpoint? |
| Client ↔ Identity Service | TLS and transaction state protect requests | Login/MFA processed | Were client context and challenges bound? |
| MFA device ↔ MFA Service | Only factor owner approves exact challenge | Multiple denies then one approve | Were number matching/context sufficient? |
| Session ↔ Account settings | Sensitive changes require re-auth/step-up | Recovery email and identity link changed | How were step-up freshness and transaction binding enforced? |
| Identity Link ↔ External IdP | Issuer/subject verified and deliberately linked | New identity linked | Was confirmation obtained via active logged-in identity? |
| Authenticator ↔ Credential Store | Only verified credentials become active | New passkey enrolled | Were challenge/origin/account binding and step-up valid? |
| Token ↔ Resource API | Valid tokens and resource-level authorization | Materials read/downloaded | Were tokens/sessions revoked and policy enforced? |
| Audit ↔ Incident response | Reliable, traceable events | Timeline reconstructed | Any event loss, clock skew, or missing actor/subject? |

Key takeaway: a valid credential at one step does not automatically authorize altering all recovery methods and authenticators on an account. Every durable change requires separate authorization and matching authentication proof.

## 7. Separating Evidence, Hypotheses, and Gaps

During an incident, the team must not turn hypotheses into conclusions. Maintain an evidence ledger:

| Statement | Type | Required Evidence | Status |
| --- | --- | --- | --- |
| Account password was used successfully | Fact | Password verification event | Confirmed |
| Attacker obtained password from credential stuffing | Hypothesis | Campaign correlation, breach source, user/device evidence | Inconclusive |
| User tapped approve on push prompt | Hypothesis | MFA device audit, interaction evidence if any, user interview | Inconclusive |
| New session was created | Fact | Session created event and session reference | Confirmed |
| Recovery email changed | Fact | Account audit record | Confirmed |
| External identity linked | Fact | Identity link event, issuer/subject reference | Confirmed |
| New passkey became active | Fact | Credential store/audit state | Confirmed |
| Three classes' materials were accessed | Fact | Course API audit | Confirmed |
| Data was exfiltrated externally | Hypothesis | Egress/download evidence and recipient context | Inconclusive |
| Multiple accounts affected | Hypothesis | Campaign correlation and account event search | Investigating |

If data proving an action is absent, mark it "unknown." Never extrapolate from a single signal. Preserve source logs, hash evidence exports, and log accessors to protect chain of custody.

## 8. Containment — Limiting the Impact

When ATO probability is high and unauthorized credential changes occurred, containment must be fast yet accurately scoped. First preserve required evidence, then cut off ongoing access.

### 8.1. Containment Steps

1. Verify the reporter via an independent support workflow—never via the newly altered recovery email.
2. Mark the account in an incident/restricted state to block further security changes during handling.
3. Revoke the new session and any suspiciously linked sessions.
4. Revoke relevant refresh token families/grants; verify propagation across all regions.
5. Disable the newly enrolled passkey and new external identity link once confirmed invalid.
6. Flag the new recovery email as untrusted; restore contact via an independent verification process.
7. Revoke suspicious push factors/device installations if identified.
8. Require a password reset after verifying the account owner and evaluating potentially compromised devices.
9. Block or step up sensitive actions during recovery.
10. Preserve events, API audits, notification deliveries, and identity-link evidence.

Do not blindly wipe all legitimate credentials. If the victim still controls a trusted passkey or hardware security key, it can be retained for recovery after verification. If unsure which factors are safe, revoke more broadly and route through controlled proofing/recovery.

### 8.2. Revocation Scope

| Target | Action | Post-Revocation Check |
| --- | --- | --- |
| Web session | Revoke session reference and invalidate server-side | Old cookie replays rejected in all regions. |
| Refresh token | Revoke token family/grant | Old refresh tokens and descendant tokens rejected. |
| Access token | Wait out short expiry or revoke/introspect per design | Sensitive APIs reject revoked tokens within SLA. |
| New passkey | Mark revoked/disabled | New assertions from credential rejected. |
| External identity link | Disable link and require re-verification | Logins via that link no longer enter the account. |
| Push factor/device key | Revoke factor binding | Challenges sent to that device cannot complete. |
| Recovery contact | Freeze modifications and re-verify | New channel cannot reset account before verification. |
| Password | Reset after identity verification | Old password no longer authenticates. |

### 8.3. Why Changing the Password Alone Fails

Changing the password does not automatically revoke:
- Existing web sessions.
- Already-issued refresh tokens.
- Attacker-enrolled passkeys.
- Unauthorized external identity links.
- New push factors or recovery contacts.
- Token caches or session replicas in other regions.

A recovery workflow must inspect every login and persistence path, not just the initial credential.

## 9. Account Recovery and Ownership Verification

Recovery is high risk. Attackers may have altered email/phone or added their own authenticators; therefore, never use newly modified channels as sole proof.

### 9.1. Proposed Recovery Flow

1. Place the account in recovery/restricted state.
2. Identify factors that existed prior to the suspected compromise timestamp.
3. Verify the user via a remaining trusted independent factor or an appropriate identity proofing workflow.
4. If using support-assisted recovery, enforce separation of duties, callback to previously verified contacts, and full auditing.
5. Revoke unauthorized sessions, token families, factors, and identity links.
6. Restore recovery contacts from verified records, with notifications and policy cooldowns.
7. Require a new password if the password may have been exposed.
8. Require re-enrolling MFA/passkeys on user-controlled devices.
9. Issue new recovery codes and invalidate old ones.
10. Restrict sensitive actions during a cooling-off period if required by risk policy.
11. Notify of changes via independently verified channels.
12. Close recovery only after verifying account state, credential inventory, and session inventory.

### 9.2. Assurance and Recovery

Recovery must not default to lower assurance than normal login. If no trusted factor remains, identity proofing, organizational verification, or controlled manual procedures may be required. Support agents must not possess authority to arbitrarily bypass all steps.

### 9.3. Avoiding Lockouts and Recovery Loops

- Explain next steps and expected timelines.
- Never trap users infinitely retrying a failed proof.
- Allow submitting supplementary evidence through an approved channel.
- Never disclose account existence through overly detailed responses.
- Provide escalation when users lose all factors.
- Explicitly list which factors were revoked and which remain active.
- Post-recovery, confirm the user can log in with the new method and knows how to protect recovery codes.

## 10. Impact and Scope Investigation

After containment, the team evaluates what the attacker did.

### 10.1. Account Activity

Inspect:
- Profile and recovery contact changes.
- Passkey/MFA enrollments/removals.
- Identity links/unlinks.
- Password resets and session creations.
- Course enrollments, grades, payments, or role changes.
- File views/downloads/exports.
- Admin actions and API token creations.
- Notification deliveries and mailbox changes.

### 10.2. Data Impact

Classify:
- Data viewed only.
- Data downloaded or exported.
- Data modified/deleted.
- Data shared with others.
- Data belonging to other tenants/classes.
- Personal data or content carrying breach notification obligations.

Do not declare data exfiltrated solely because of a download event. Correlate API logs, storage access logs, network egress, and downstream evidence. Where telemetry is insufficient, clearly note the limits of conclusions.

### 10.3. Scope Expansion

Search for:
- Login failure/success patterns from the same campaign across multiple accounts.
- Unusual bursts of push challenges or factor enrollments.
- Unusual appearances of the same external issuer/subject or client ID.
- Recovery email changes from the same flow/client.
- Refresh token reuse and anomalous session contexts.
- Credential stuffing signals in other tenants.
- Related support tickets or notification reports.

Expand containment only when justified by evidence/risk. Avoid mass-locking accounts merely because they share an IP or user-agent.

## 11. Root Cause and Contributing Factors

Initial root cause hypotheses span three layers:

**Credential compromise:** the password may have been reused or captured via phishing. Subsequent login failures and success fit credential stuffing, though the exact source remains unconfirmed.

**MFA approval weakness:** push UX allowed multiple challenges without displaying sufficient transaction context or number matching. The user may have suffered fatigue and mistakenly approved.

**Post-authentication persistence:** recovery email changes, identity linking, and passkey enrollment could be performed from a new session without sufficiently fresh step-up or effective notifications/cooldowns.

### 11.1. Control Gaps to Verify

| Control | Expectation | Hypothesized Gap to Investigate |
| --- | --- | --- |
| Password defense | Password hashing, breached-password screening, rate limits | Insufficient password-reuse and campaign detection. |
| MFA push | Transaction context, number matching, challenge rate limits | Multiple challenges lacked sufficient friction/alerting. |
| Step-up | Independent factor, freshness, transaction binding | New session could alter recovery settings too easily. |
| Identity linking | Re-authentication, issuer validation, explicit confirmation | New external identity link lacked independent confirmation. |
| Passkey enrollment | Challenge/origin/account binding and recent step-up | Enrollment relied on an already-compromised session. |
| Recovery contact change | Step-up, cooldown, old-channel notification | New channel became usable too quickly. |
| Session lifecycle | Rotation, idle/absolute timeout, revocation | Old sessions/tokens survived security changes. |
| Token lifecycle | Rotation, reuse detection, revocation propagation | Incomplete reconciliation of token families and descendants. |
| Monitoring | Event correlation and risk detection | Signals logged without timely alerting. |
| Support recovery | Independent proof, dual control, audit | Verify absence of weak support overrides. |

These are hypothesized gaps for verification, not default conclusions. Final root causes are finalized only after checking policies, implementations, events, and interviews.

## 12. Technical Remediation

### 12.1. Passwords and Login Abuse

- Use purpose-built password hashing with unique salts and benchmarked cost.
- Check passwords against breached-password lists via privacy-safe designs.
- Rate limit by account, client, and source; never rely solely on IP.
- Detect credential stuffing/password spraying via correlation.
- Support password managers and passkeys; never block paste.
- Notify on password resets via verified channels.

### 12.2. Fatigue-Resistant MFA

- Limit challenges per account/device/time window.
- Use number matching or transaction details where appropriate.
- Enforce cooldowns after multiple denies/timeouts.
- Distinguish `issued`, `delivered`, `denied`, `timeout`, and `approved` events.
- Prevent approvals from applying to a different transaction.
- Alert on unsolicited challenge bursts.
- Offer phishing-resistant passkeys/security keys where feasible.

### 12.3. Protecting Post-Login Actions

The following actions require appropriate step-up:
- Changing password or recovery contacts.
- Adding/removing passkeys, TOTP, push factors, or security keys.
- Linking/unlinking external identities.
- Creating API keys or token grants.
- Modifying roles, payouts/payments, or class permissions.
- Disabling MFA or changing authentication policy.

Step-up must bind to action, subject, transaction, challenge, client/origin, and expiry. Never let stale authentication be reused indefinitely.

### 12.4. Sessions and Tokens

- Rotate session IDs after login and privilege changes.
- Revoke sessions when password, MFA, or recovery factors change per policy.
- Refresh token rotation with token families and reuse detection.
- Single-flight refresh on mobile to prevent races.
- Handle ambiguous timeouts per contract—never blind-retry old tokens.
- Maintain a revocation propagation SLA and multi-region tests.
- Never log raw cookies, access tokens, or refresh tokens.
- For sensitive APIs, verify audience, scope, issuer, expiry, and current authorization.

### 12.5. Identity Linking

- Link identities only from stepped-up sessions.
- Verify issuer and subject per OIDC.
- Never auto-link solely on matching email.
- Require user confirmation of the account/provider being linked.
- Require re-authentication on the current account and proof from the new provider.
- Notify via previously verified channels.
- Audit actor, subject, issuer reference, and outcome.
- Provide unlink/revoke flows and test account collisions.

## 13. UX and Operational Remediation

### 13.1. What Users Need to See

The Security page should display:
- Active sessions/devices and last used timestamps.
- Enrolled authenticators/passkeys.
- Linked external identity providers.
- Recovery contacts and verification status.
- Recent security-relevant actions.
- Clear scoped revoke/logout buttons.
- Guidance when receiving uninitiated push challenges.

Notifications should be specific without exposing secrets. Example: "A new passkey was added to your account. If you did not do this, open the Security page from the official app or website to revoke it and contact support." Never embed tokens or session IDs in notification links.

### 13.2. Support Workflows

- Support never asks for passwords, OTPs, recovery codes, or private keys.
- Verify users through independent procedures.
- Never use a recently changed recovery email as the sole verification channel.
- Require dual approval for high-impact overrides.
- Every support action records actor, subject, reason, approval, and ticket reference.
- Never allow support to view raw credentials.
- Escalation paths exist for privileged accounts and tenant admins.

### 13.3. Monitoring

Detection rules can correlate:
- Login failure burst followed by success from a new context.
- Multiple push challenge denies/timeouts followed by an approval.
- Recovery contact change immediately after a new login.
- Identity link or passkey enrollment following MFA fatigue signals.
- Token refresh or session creation after the above changes.
- Unusual API downloads/reads immediately following enrollment.
- Multiple security changes on an account within a short window.

Every alert needs confidence, severity, an owner, and a runbook. Never declare ATO solely from a different IP or geolocation.

## 14. Post-Remediation Test Plan

| ID | Scenario | Expected Result |
| --- | --- | --- |
| ATO-01 | Repeated password attempts on one account | Rate limits and failure events recorded. |
| ATO-02 | Password spraying across multiple accounts | Correlation detection spots multi-account pattern. |
| ATO-03 | New login followed by multiple push challenges | Cooldown/rate limit and alert triggered. |
| ATO-04 | Push approval for mismatched transaction | MFA service rejects. |
| ATO-05 | Correct password with incomplete MFA | No authenticated session created. |
| ATO-06 | Old session adds passkey without step-up | Enrollment rejected. |
| ATO-07 | Step-up proof reused for another transaction | Rejected by transaction binding/one-time challenge. |
| ATO-08 | Recovery email changed from high-risk session | Requires step-up/cooldown and notifies old channel. |
| ATO-09 | Identity link based on matching email | No auto-link; two-sided proof required. |
| ATO-10 | Passkey response with wrong origin/RP ID | Server rejects and stores no credential. |
| ATO-11 | Server commits enrollment but response lost | Client checks transaction state; no duplicate credential. |
| ATO-12 | Old refresh token reused | Token family revoked per policy and alert emitted. |
| ATO-13 | Password changed | Relevant sessions/tokens revoked per policy. |
| ATO-14 | Recovery factor modified | Session review and notification triggered. |
| ATO-15 | Logout/revoke in region A | Region B rejects within revocation SLA. |
| ATO-16 | Raw token appears in logs | Security test fails; redaction blocks at source. |
| ATO-17 | Support agent resets MFA unilaterally | Blocked without approval/dual control. |
| ATO-18 | Recovery using newly changed email | Insufficient proof to recover account. |
| ATO-19 | Account recovery completes | Credential inventory, session inventory, and notifications reconciled. |
| ATO-20 | API access post-revocation | Old tokens/sessions rejected within SLA. |
| ATO-21 | Instructor role account | Authorization checks resource/tenant, not just login success. |
| ATO-22 | Alert from single IP change | Raises risk signal only; does not auto-conclude ATO. |
| ATO-23 | Consecutive security changes | Correlation alert and step-up triggered. |
| ATO-24 | Audit pipeline disrupted | Critical events buffered or sensitive actions blocked per policy. |

### 14.1. Post-Containment Verification Testing

An incident test passes only when it proves:
- Revoked session references are no longer accepted.
- Refresh token families and descendants are revoked.
- Unauthorized passkeys/identity links can no longer log in.
- Unverified recovery contacts cannot reset the account.
- Regions/resource servers meet revocation SLAs.
- Audit timeline is complete with zero raw secrets.
- Legitimate user regains access using trusted factors.
- Course API requests after the revocation timestamp are rejected.

## 15. Incident Response Runbook

### 15.1. Detect and Declare

- Confirm report through verified support channels.
- Open incident ID and assign an incident commander.
- Preserve authentication, token, session, recovery, and API audits.
- Identify account, tenant, role, and sensitive data.
- Separate facts from hypotheses.

### 15.2. Contain

- Restrict the account and halt further security setting changes.
- Revoke suspected sessions/tokens/factors/links.
- Block sensitive API access per policy.
- Verify propagation across all regions.
- Never delete source evidence or raw events.

### 15.3. Eradicate and Recover

- Identify credential exposure source if possible.
- Reset password after proofing.
- Re-enroll factors on trusted devices.
- Restore recovery contacts.
- Audit identity links and device inventory.
- Notify user and tenant owner as needed.
- Audit permissions/resources and business changes.

### 15.4. Post-Incident

- Compile timeline and proven root causes.
- Assess data impact and notification obligations.
- Review detection gaps and response times.
- Assign remediation owners/deadlines.
- Run regression tests and tabletop exercises.
- Update runbooks, support scripts, and user guidance.
- Track action items to verified completion evidence.

## 16. Group Exercise: Decisions in the First 30 Minutes

Divide into Incident Commander, Identity Engineer, Security Analyst, Support Lead, and Product Owner. Each role receives the same facts but owns different decisions.

### Situation A — MFA Fatigue

The victim says they received 12 push notifications and tapped Approve once thinking it was their own login.

- What evidence must you collect?
- Should all sessions be revoked immediately?
- Should the push factor be locked or kept to aid recovery?
- How do you distinguish user approval from a hijacked notification?

### Situation B — Recovery Email Changed

The new email was added 40 minutes before the user reported. Notifications were sent to the old email, though it is unknown whether the user read them.

- Is the old email still trustworthy?
- Can the old email serve as partial proof?
- Is a cooling-off period needed?
- Who approves restoring the contact?

### Situation C — New Passkey Enrolled

The new passkey is active, but the provider may sync credentials. The server does not know exactly which devices hold copies.

- What can you revoke server-side?
- What can you not assert about copies inside the provider?
- How should the user be guided?
- Should all passkeys be revoked or only the new credential reference?

### Situation D — API Download

Course API logs show materials from three classes were downloaded. Storage egress logs are incomplete.

- Can you conclude exfiltration occurred?
- What evidence must be preserved?
- Should the tenant be notified immediately or wait for further verification?
- How do you document the limits of your conclusions?

### Situation E — Refresh Token Timeout

During containment, the token endpoint timed out after a refresh request that may have committed rotation.

- Should the old token be retried?
- How do you determine token family state?
- When the outcome is indeterminate, what is the safe action?
- How do you prevent mobile apps from triggering a retry storm?

## 17. Self-Assessment Questions

1. How does account takeover differ from a single failed login?
2. Why is password verification success insufficient to prove a legitimate user?
3. How can MFA fatigue lead to ATO?
4. Which events help reconstruct the case timeline?
5. Which facts are confirmed and which remain hypotheses?
6. Why are recovery email changes and passkey enrollments sensitive actions?
7. How must step-up bind to transactions/accounts?
8. Why is changing the password alone insufficient containment?
9. How do revoking sessions, refresh tokens, passkeys, and identity links differ?
10. Why should recovery not use a newly changed contact as the sole proof?
11. When can data exfiltration be concluded?
12. How do you determine the scope of affected tenants/accounts?
13. Why are IP/geolocation not proof of identity?
14. How do you verify multi-region revocation propagation?
15. Which events must never record raw credentials?
16. How do you ensure support-assisted recovery does not become a bypass?
17. What severity, confidence, owner, and runbook does a good detection rule need?
18. How do you prove remediation actually blocked the attack path?

## 18. Case Study Evaluation Rubric

| Criterion | Suggested Weight | Passing Evidence |
| --- | ---: | --- |
| Timeline and evidence quality | 15% | Timeline with sources, timestamps, correlation; facts separated from hypotheses. |
| Attack path and trust boundaries | 15% | Explains credential, MFA, session, identity link, and persistence. |
| Containment | 15% | Properly scoped revocation; misses no tokens/factors/links. |
| Recovery | 15% | Independent proof, matching assurance, avoids recovery takeover. |
| Root cause | 10% | Evidence-backed root causes; contributing factors assigned owners. |
| Remediation | 10% | Concrete controls for passwords, MFA, sessions, tokens, and enrollment. |
| Monitoring/detection | 10% | Event taxonomy, correlation, severity, and runbooks. |
| Verification | 10% | Tests prove attack path blocked and revocation propagates properly. |

Weights are illustrative. A containment plan may fail if it overlooks a critical persistence path, even if other sections score highly.

## 19. Key Takeaways

- ATO is an incident spanning the entire authentication lifecycle, not just passwords.
- MFA can be abused via fatigue, enrollment takeover, or recovery weaknesses.
- A valid session can still belong to an attacker if prior authentication was compromised.
- New recovery emails, identity links, and passkeys can establish persistence after initial login.
- Step-up must be fresh, use the right factor, bind to the transaction, and prevent replay.
- Revocation must cover sessions, token families, factors, identity links, and device bindings within scope.
- Recovery must rely on remaining trusted independent factors/channels.
- Events must suffice for investigation without containing raw credentials.
- IP, geolocation, and fingerprints are risk signals, not identity proofs.
- Remediation requires tests proving all old access paths are closed.
- Notification UX, device lists, and support workflows are part of security controls.
- Root causes must be proven; never turn plausible hypotheses into conclusions.

## 20. References and Further Reading

- **NIST SP 800-63B — Digital Identity Guidelines:** authenticators, authentication assurance, lifecycle, and recovery.
- **OWASP Authentication Cheat Sheet:** passwords, MFA, re-authentication, and account controls.
- **OWASP Multifactor Authentication Cheat Sheet:** MFA enrollment, recovery, and factor management.
- **OWASP Forgot Password Cheat Sheet:** recovery proof, reset tokens, and account takeover prevention.
- **OWASP Session Management Cheat Sheet:** session rotation, expiry, and invalidation.
- **OWASP OAuth 2.0 Cheat Sheet:** token handling, redirect validation, and refresh token protection.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** securing OAuth flows.
- **OpenID Connect Core:** issuer, subject, nonce, and identity validation.
- **WebAuthn specification:** passkey registration and assertion verification.
- **MITRE ATT&CK — Valid Accounts:** modeling abuse of valid accounts in investigations.
- **NIST SP 800-61 — Incident Response:** preparation, detection, containment, recovery, and lessons learned.

When applying to real systems, cross-check current standards, architecture, and organizational policies. This case is a practice model; conclusions in real incidents must rest on preserved and verified evidence.

**Conclusion:** An account takeover typically occurs when successive control layers are bypassed: credentials leak, MFA is abused, a session is established, and persistence factors are altered. Sound investigations reconstruct timelines from structured events, separate facts from hypotheses, and pinpoint trust boundaries. Containment must revoke all relevant sessions/tokens/factors/links; recovery requires independent proof; remediation must be verified with tests proving the attacker can no longer access the account via old persistence paths.
