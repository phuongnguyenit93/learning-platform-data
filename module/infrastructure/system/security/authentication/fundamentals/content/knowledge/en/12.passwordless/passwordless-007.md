# Password fallback

> **Chapter:** Passwordless  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. Learners learn to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Designing a password login fallback within a passwordless system so users can recover access without turning the backup path into a shortcut exposed to phishing, credential stuffing, or account takeover abuse.

## Learning objectives

After this lesson, learners can:

1. Explain why a passwordless system sometimes still provides a **password fallback** and how a fallback path can reduce overall assurance.
2. Distinguish **login fallback**, **account recovery**, **authenticator replacement**, and **step-up authentication**.
3. Identify fallback risks: phishing, credential stuffing, password spraying, account enumeration, downgrades, reset abuse, and session hijacking.
4. Design policies when passkeys are unavailable, devices are lost, authenticators break, or users cannot complete verification.
5. Protect fallback passwords, recovery codes, email/SMS channels, and support processes across the credential lifecycle.
6. Enforce re-authentication and step-up conditions for sensitive operations while never trusting client-asserted state.
7. Translate fallback policies into test requirements, monitoring signals, and incident response workflows.

## 1. Why does a passwordless system have a password fallback?

**Passwordless authentication** is an approach where users do not have to enter a shared password with the service in the primary sign-in flow. A common example is a **passkey**: the device/authenticator holds the private key, and the server stores the public key and verifies cryptographic responses to fresh challenges.

However, a user may temporarily be unable to use their passkey:

- The phone or computer holding the passkey is lost, broken, or out of battery.
- The user switched devices without syncing or enrolling a new passkey yet.
- The current device, browser, or login environment lacks support for the desired method.
- A hardware security key is not on hand.
- The user cannot complete local verification due to accessibility or device issues.
- The platform account used to sync passkeys is experiencing issues or needs recovery.
- The user is in a temporary environment without access to their usual authenticator.

Without an alternative path, legitimate users can get locked out of their accounts. A product might therefore retain passwords, recovery codes, backup authenticators, or support workflows.

Yet adding a **password fallback** creates a path attackers can target by harvesting secrets on spoofed sites, replaying leaked credentials, or guessing passwords. Attackers usually pick the **easiest-to-exploit path** among all offered login and recovery options.

**Core principle:** passwordless provides meaningful security only when every access path—primary login, fallback, enrollment, reset, and recovery—is designed consistently. A phishing-resistant passkey cannot compensate for a weak password or recovery path.

## 2. Distinguishing four easily confused concepts

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Login fallback** | What alternative method can the user use to finish the current sign-in? | Using a password when the passkey is unavailable. |
| **Account recovery** | How does the user regain control when all credentials are lost or unavailable? | Using recovery codes, backup authenticators, or verified support workflows. |
| **Authenticator replacement** | How do we safely remove an old credential and attach a new one? | Revoking the lost device's passkey and enrolling a new passkey. |
| **Step-up / reauthentication** | Must the user re-prove or elevate assurance before a sensitive action? | Requiring a passkey or stronger method before changing recovery email. |

These flows are related but not identical. For example:

- The user still has a registered password and temporarily lacks passkey access: this can be **login fallback**.
- The user lost all devices and credentials: this requires **account recovery**.
- After recovery, the user wants to add a new passkey and revoke the old key: that is **authenticator replacement**.
- The user just signed in with a fallback password and wants to change MFA methods: the system may require **step-up** with stronger proof.

Never rely on one generic "forgot password" flow to solve every case. Each operation has distinct goals, evidence requirements, and security consequences.

## 3. How does password fallback change the trust model?

In the primary passwordless flow, passkey/WebAuthn binds the response to the service's origin and RP ID. Users do not send a shared secret that could be typed into a spoofed site.

Allowing a password fallback adds an attack surface where adversaries can try:

- Phishing to harvest passwords.
- Credential stuffing using passwords leaked on other services.
- Password spraying or guessing common passwords.
- Malware/keyloggers capturing typed passwords.
- Abusing password resets or recovery emails.
- Enumerating accounts via endpoint responses, timing, or behavior.
- Abusing fallback passwords to enroll attacker-controlled authenticators.

~~~mermaid
flowchart TD
    U["User opens sign-in"] --> C{"Select method"}
    C -->|"Passkey"| P["WebAuthn challenge"]
    P --> PV{"Valid assertion?"}
    PV -->|"Yes"| S["Establish session per policy"]
    PV -->|"No / unavailable"| F["Controlled fallback flow"]
    C -->|"Password fallback"| F
    F --> PW["Verify password and policy"]
    PW --> M{"Additional MFA required?"}
    M -->|"Yes"| MF["Verify additional factor"]
    MF --> OK{"Policy satisfied?"}
    M -->|"No"| OK
    OK -->|"Yes"| S
    OK -->|"No"| X["Reject / recover / bounded retry"]
    S --> A["API verifies session and permissions"]
~~~

The diagram shows that both passkeys and password fallback can produce a session, yet their **authentication contexts differ**. Applications must not assign equal assurance to both paths simply because both show "Sign-in successful."

### When does fallback become the weakest link?

- Passkeys are required for primary sign-in, yet a standalone password still unlocks the whole account.
- Password fallback lacks attempt limits or risk checks.
- Password resets require only access to an easily compromised email.
- Signing in with a password lets the user enroll a new passkey without strong re-authentication.
- The system fails to distinguish sessions minted via passkeys from sessions minted via passwords.
- Sensitive operations require no re-authentication even inside a fallback session.
- After a password change, old sessions/tokens and suspicious authenticators remain active.

When a fallback path carries lower assurance, the system must **record that state and enforce matching policies**. For instance, a user might browse normal content while needing a passkey or proper step-up before changing recovery contacts, adding credentials, exporting sensitive data, or approving transactions.

## 4. Alternatives to consider before passwords

Fallback does not have to mean passwords. Before enabling a password path, evaluate these alternatives:

| Method | When useful | Risks/what must be managed |
| --- | --- | --- |
| **Second passkey** | User has another registered device or a synced passkey in a suitable ecosystem. | Passkey-sync platform accounts and user devices also need protection. |
| **Backup security key** | High-value accounts where users can store a spare key safely. | Losing both primary and spare keys; requires revocation and replacement flows. |
| **Synced passkeys** | Users switching devices inside a sync-capable ecosystem. | Trustworthiness depends on sync account protection, recovery, and vendor policies. |
| **Backup authenticator** | TOTP or another pre-enrolled backup method. | TOTP codes remain phishable; must protect shared secrets and backup devices. |
| **Single-use recovery codes** | User saved backup codes in advance while controlling the account. | Codes are bearer secrets; need high entropy, secure storage, single-use, and revocation on use. |
| **Trusted device / active session** | User still holds a trusted device or authenticated session. | Sessions can be hijacked or stale; check status and freshness. |
| **Verified support recovery** | User lost every authenticator. | Social engineering, agent error, operational cost, and privacy. |
| **Password + additional factor** | Product must support legacy environments or users unable to use passkeys. | Passwords stay phishable; MFA must be independent with clear policies. |

No option is risk-free. For example, synced passkeys make device migration convenient yet require evaluating how the sync account itself is recovered. An independent spare security key helps, yet keeping both keys in the same bag means one incident loses both.

**Backups should be configured while the user still controls the account**, rather than waiting until device loss forces improvising a rushed alternative.

## 5. Policy when passkeys are unavailable

Not every WebAuthn error means the user lost their passkey. The user may have canceled the prompt, the device may lack a matching credential, the browser may lack support, the key may be revoked, or the challenge may have expired.

Systems should classify outcomes well enough to offer sensible UX without leaking account details to unauthenticated users.

| Scenario | Appropriate handling |
| --- | --- |
| User actively cancels passkey prompt | Allow retry or choosing another policy-permitted method. Never flag account compromise just for canceling. |
| Current device lacks matching passkey | Offer choosing another device/credential or permitted backup method. |
| Challenge expired | Start a new transaction and issue a fresh challenge; never reuse stale challenges. |
| Assertion has invalid signature or origin/RP ID | Reject, log appropriate event, and apply abuse controls; never silently downgrade to password. |
| Credential revoked or account locked | Stop using that credential; route to recovery/status verification. |
| User lost all devices | Transition to account recovery with commensurate verification. |
| User cannot use biometrics | Permit an authenticator-supported alternative UV method such as local PIN, if policy allows. |

### Never auto-downgrade after passkey errors

A dangerous pattern is immediately displaying a password form or switching to password fallback whenever WebAuthn returns an error. This can:

- Turn transient or attacker-triggered failures into a downgrade path.
- Condition users to type passwords right after a failed passkey prompt.
- Create an inviting surface for phishing and account enumeration.
- Blur the distinction between user cancellation, unsupported devices, and invalid assertions.

It is safer to distinguish trustworthy UX states, require explicit user selection of an alternative method, and enforce fallback policy on the server. Never leak sensitive details like account existence or exact credential types to unauthenticated callers.

## 6. When should password fallback be kept?

This decision depends on user base, risk level, accessibility needs, device support, and recovery operations.

### Consider keeping fallback when:

- The product must serve users on older devices or environments lacking passkey support.
- Users face legitimate situations where they frequently lose access to their primary device.
- The system can enforce password protections, MFA, attempt limits, and monitoring.
- Clear policies separate what fallback sessions can do from what requires step-up.
- The organization can support users and respond when fallback is abused.

### Avoid or heavily restrict fallback when:

- Accounts hold administrative privileges, financial assets, or high-impact data.
- Product goals mandate phishing-resistant authentication, and password fallback breaks that guarantee.
- Password fallback is protected solely by an easily compromised email or channel.
- The system cannot tell passkey sessions apart from password sessions.
- The system cannot revoke sessions/tokens or handle credential compromise.
- Fallback permits changing emails, removing MFA, or adding authenticators without extra verification.

Never retain passwords merely "in case a user needs it someday." Require a concrete product and threat-model justification; if kept, treat fallback as a **first-class authentication method** with full lifecycle management, not an unguarded side door.

## 7. If keeping passwords: protect credentials and sign-in attempts

### 7.1 Storing and verifying passwords

- Transmit passwords strictly over HTTPS/TLS.
- Store them with a dedicated salted password hash such as Argon2id tuned for your environment.
- Never store plaintext passwords, log passwords, or email passwords back to users.
- Check new passwords against common/breached password lists where policy and data sources permit.
- Encourage password managers and service-unique passwords.
- Rate-limit failed guesses across accounts, sources, devices, time, and behavioral signals; avoid brittle hard lockouts easily weaponized for DoS.
- Avoid leaking details through error messages, response times, or enumeration APIs.

Never use plain fast hashes like bare SHA-256 to store passwords. Hash protection must pair with secret management, backup security, credential-store access control, and parameter upgrade plans.

### 7.2 Is MFA required after password fallback?

If policy mandates MFA, a correct password completes only the **first factor**. The system must never issue a full session before the additional factor validates.

However, TOTP/SMS MFA is not inherently resistant to real-time phishing. If passwordless aims to curb phishing, password + OTP may not equal a passkey. For sensitive actions, require a phishing-resistant method or step-up meeting the target assurance level.

### 7.3 Recording authentication context

When creating a session, the server should record trusted context such as:

- Internal subject/account.
- Method used: password, passkey, recovery code, or IdP.
- Actual completion timestamp.
- Whether MFA passed and which policy conditions were met.
- Transaction ID, issuer source, and required session constraints.
- Whether step-up is needed before sensitive actions.

This data must be recorded by a trusted server/IdP, never from client-asserted `passwordless=true` or `mfaPassed=true` flags.

## 8. Fallback passwords must not self-elevate post-login

A useful principle is **differentiating session state by how authentication succeeded**. For example, a passkey session may satisfy phishing-resistance policy for certain operations, while a password fallback session may allow only routine tasks.

| Action | Policy-compliant passkey session | Password fallback session |
| --- | --- | --- |
| View non-sensitive content | Permitted if session and permissions are valid. | Permitted if product policy allows. |
| View personal profile | Check session, permissions, and freshness. | Check session and permissions; may require extra factor based on risk. |
| Change password or recovery email | May still require re-authentication/step-up. | Should not rely solely on the fallback session; require appropriate elevated auth. |
| Add new passkey or remove old passkey | Strong re-verification, operation binding, and alerts. | Needs policy-aligned step-up; if insufficient, transition to verified recovery. |
| Export sensitive data or high-risk transactions | Evaluate freshness, permissions, and business confirmation. | Do not permit by default; require sufficiently assured method. |
| Account administration or granting roles | Check separate permissions and strong policy auth. | Can be denied or require phishing-resistant step-up. |

This table is only a policy example; every product must define requirements by asset sensitivity and impact. Never assume passkeys automatically suffice for every action, nor assume password fallback must always be read-only. What matters is an **explicit server-side policy**.

### Example session context

~~~text
AuthenticationContext
  subjectId: "account-42"
  method: "password"
  mfaSatisfied: true
  phishingResistant: false
  authenticatedAt: 2026-11-22T08:30:00Z
  recoveryUsed: false
  sessionId: <opaque server-side reference>
~~~

This is an illustrative structure, not a mandatory schema. The `phishingResistant` field should only be set from verified execution and defined profiles—never inferred merely from a method name. Likewise, `mfaSatisfied` is insufficient if the application lacks provenance and semantics for that result.

## 9. Account recovery when users lose their passkey

If a user loses a device holding a passkey, recovery must determine which factors they still control. Not every case needs manual support; if the user has a synced passkey or backup security key, they can keep signing in via that path.

### 9.1 Fallback ordering

A policy might prioritize as follows:

1. Use another registered passkey or backup security key.
2. Use a synced passkey via a protected platform account, if policy accepts that trust model.
3. Use a backup authenticator or pre-issued recovery code.
4. Use a registered fallback method (e.g., password + MFA) if account and risk permit.
5. Transition to verified/assisted recovery when all methods are lost.

This ordering is not rigid across all products. Account for risk level, devices, users, and verification capacity; never treat standalone email or phone numbers as strong proof for every account.

### 9.2 Recovery codes

Recovery codes are typically high-entropy secrets usable once or within a managed set. Because anyone holding a code can restore access:

- Generate randomly from a secure source with adequate length/entropy.
- Display to the user at setup time while they still control the account.
- Instruct secure storage; never send plaintext codes via email or logs.
- Store server-side as hashes or appropriately protected verifiers; avoid plaintext storage.
- Mark consumed immediately upon acceptance and reject replays.
- Allow generating a new set via a trusted flow while invalidating the old set.
- Alert after a code is used and consider step-up before sensitive actions.

Recovery codes are **recovery credentials**, not reusable indefinite passwords. Never allow reusing the same code or letting a recovery code strip all defenses without limits.

### 9.3 Manual support recovery

If a user loses every authenticator, manual support may be necessary. Workflows should:

1. Accept requests through official support channels.
2. Verify using multiple risk-appropriate pieces of evidence, not easily searchable online facts.
3. Separate verifier, approver, and executor roles for high-consequence actions.
4. Enforce waiting periods or extra checks in high-risk situations where suitable.
5. Audit who requested, who checked, who approved, who changed credentials, and when.
6. Notify previously registered contact channels if still trustworthy.
7. Post-recovery, require enrolling a new authenticator and consider revoking old sessions/credentials.

Support staff must never ask users for passwords, OTPs, or private keys. Security questions with easily guessed or public answers should not serve as primary proof for critical accounts.

## 10. Designing a secure fallback flow

A fallback flow can be structured in these steps:

1. **User chooses alternative method:** UI clarifies they are using password fallback and notes which actions may require stronger auth.
2. **Server creates a fresh transaction:** bound to account/flow, time-limited, and replay-protected.
3. **Check account state:** is the account active, permitted to use fallback, and not locked/blocked due to an incident?
4. **Verify password:** check hash, rate limits, and risk signals; never leak account existence in responses.
5. **Complete additional factor if required by policy:** factor must bind to the exact account and transaction.
6. **Record authentication context:** method, timestamp, MFA status, policy assurance, and recovery state.
7. **Create a scoped fresh session:** rotate session ID, apply appropriate lifetime and scope; never grant permissions above policy.
8. **Notify relevant events:** especially if fallback is unusual or followed by security changes.
9. **Check permissions at APIs:** verify session and per-resource authorization; require step-up for sensitive actions.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Browser / App
    participant A as Authentication service
    participant D as Account / Credential store
    participant S as Session service
    participant API as Resource API
    U->>C: Choose "Use another method"
    C->>A: Initiate password fallback
    A->>D: Check account status and policy
    D-->>A: Account and credential eligible
    A-->>C: Time-limited form / transaction
    U->>C: Enter password and required factors
    C->>A: Submit evidence
    A->>A: Verify password, MFA, rate/risk policy
    A->>D: Record authentication context
    A->>S: Create fresh session per policy
    S-->>A: Session reference
    A-->>C: Result and protected cookies
    C->>API: Request with session
    API->>S: Verify session and context
    S-->>API: Subject and policy context
    API->>API: Enforce permissions and step-up if needed
    API-->>C: Return authorized data
~~~

Not every application needs a separate session service; the diagram illustrates logical responsibilities. **The client must never decide** what privileges a fallback session holds. The server must store and verify the authenticated context.

## 11. Managing credential changes after fallback

One of the highest-risk scenarios is signing in via password fallback and then altering passwordless factors.

For instance, an attacker obtains a password and bypasses weak MFA, then registers their own passkey. If the server permits enrollment solely on that fresh session without re-verification, the attacker keeps access even after the owner changes their password.

### Operation protections

- Adding passkeys, removing passkeys, changing passwords, changing recovery email/phone, and disabling MFA are all sensitive actions.
- Require re-authentication/step-up based on policy, session age, and prior authentication method.
- Never allow an MFA-pending or restricted session to modify authenticators on its own.
- Notify old or independent registered channels whenever possible.
- Support revoking suspected compromised credentials/sessions.
- Write audit logs and handle conflicts if a credential already binds to another account.
- Consider cooldowns or approvals for very high-risk edits.

### Example event sequence

~~~text
1. User authenticates using password fallback.
2. Server creates a session with fallback authentication context.
3. User requests to add a new passkey.
4. Server checks whether this session and its authentication age
   meet the enrollment policy.
5. If not, server requires step-up using an accepted authenticator
   or starts account recovery.
6. User completes WebAuthn registration.
7. Server validates challenge, origin, RP ID and registration data.
8. Server binds the new public key to the correct account.
9. Server notifies the account owner and records the change.
10. Server evaluates old sessions and authenticators under policy.
~~~

This is a conceptual sequence. Production WebAuthn registration must validate all registration payloads per protocol and RP configuration—never simply store a client-provided public key.

## 12. Detecting and monitoring fallback abuse

Fallback can become a dedicated attack target. Monitor both **usage volume** and **before/after event sequences**.

| Signal | What it may indicate | Assessment action |
| --- | --- | --- |
| Sudden spike in password fallback rate | Passkey/IdP outage or an active attack campaign. | Slice by app version, device, region, and time; verify root cause. |
| One source testing passwords across accounts | Credential stuffing/password spraying. | Rate-limit, cluster analysis, and abuse controls. |
| Fallback login after multiple WebAuthn failures | User hit an issue or attacker is forcing a downgrade. | Inspect failure type, device context, subsequent actions, and risk. |
| Fallback followed immediately by recovery email edit | Attacker may be cementing persistence. | Step-up, alert, delay, or extra review per policy. |
| Fallback followed by new passkey enrollment | Valid replacement or unauthorized enrollment. | Re-verify, check freshness, notify, and audit. |
| Many resets or recovery code redemptions | Recovery abuse or widespread device loss. | Rate-limit, sequence detection, and safe support. |
| Anomalies within the same session | Cookie/token may be shared or stolen. | Revoke/step-up based on evidence and impact. |

Never declare ATO solely because a user picked fallback. Legitimate users frequently switch devices or hit passkey issues. Combine signals, context, and subsequent actions to curb false positives.

### Logs to capture and logs to avoid

Capture structured events:

- Internal account ID or protected identifier.
- Sign-in method used and categorized fallback reason.
- Transaction ID, timestamp, outcome, reason code, and MFA state.
- Authenticator additions/removals, resets, recovery code uses, and session revocations.
- Actor and approver for support-assisted actions.
- Authorization check results for sensitive operations.

Never log passwords, OTPs, TOTP secrets, plaintext recovery codes, private keys, raw cookies/session IDs, or access/refresh tokens. Use dedicated audit IDs to correlate events.

## 13. Responding when fallback is abused

When password fallback compromise is suspected, resetting the password alone may fall short. The attacker may already have minted sessions, enrolled authenticators, grabbed refresh tokens, or swapped recovery contacts.

A response workflow should:

1. **Assess signals:** identify the fallback login, transaction, account, device, IP/risk signals, and subsequent actions.
2. **Restrict sensitive actions:** if needed, temporarily block credential edits, payments, exports, or admin actions until verified.
3. **Revoke sessions/tokens:** terminate sessions and refresh tokens per system mechanisms; account for still-valid self-contained tokens.
4. **Audit authenticators:** review recently added/modified passkeys, TOTP, security keys, and recovery methods.
5. **Verify the account owner:** use a secure recovery process without asking for passwords or OTPs.
6. **Remediate:** set new credentials, remove unauthorized authenticators, set up backup passkeys/keys, and notify.
7. **Assess impact:** review read/exported data, profile edits, transactions, and linked apps.
8. **Improve defenses:** determine why fallback was used, whether policy/rate-limit/recovery gaps existed, and update tests.

If a session issued via password fallback fails an operation's policy, the server must demand step-up or deny the action. Never promote assurance merely because a session is old or just refreshed a token.

## 14. Design example for a learning platform

Suppose a learning platform uses passkeys as the primary login method. Some learners lack compatible devices, so the product retains password fallback paired with TOTP.

### 14.1 Sample policy

| Action | Accepted methods in example | Notes |
| --- | --- | --- |
| Standard sign-in | Passkey; or password + TOTP per policy | Two paths carry distinct authentication contexts. |
| View enrolled courses | Valid session and enrollment permission | Never rely on `userId` from URL to determine principal. |
| Change recovery email | Sufficiently strong re-authentication per policy | Never accept merely because a fallback session is unexpired. |
| Add/remove passkeys | Step-up and account management permissions | Write audit log and send change alert. |
| View/export sensitive learning records | Check session, permissions, freshness, and risk | May require elevated authentication. |
| Recover when all devices are lost | Recovery codes or verified support workflow | Never assume email alone is sufficient proof. |

### 14.2 Concrete flow

1. A learner opens sign-in and picks passkey.
2. Passkey is unavailable on the current device; the user intentionally selects **"Use another method"**.
3. The server checks the account and policy to confirm password fallback is permitted.
4. The user enters their password and completes their registered TOTP.
5. The server records a session minted via password + TOTP with appropriate timestamp and policy state.
6. The learner views course progress; APIs check session and course permissions.
7. The learner asks to change recovery email; the API sees the action requires stronger step-up or freshness.
8. The system asks for another registered passkey, backup security key, or approved recovery workflow. If absent, the operation routes to recovery instead of auto-approving via email.
9. After sufficient verification, the system applies the edit, notifies, and writes an audit log.

This example shows how fallback preserves basic access while gating actions capable of transferring account control.

## 15. Testable security requirements

| ID | Requirement | Test evidence |
| --- | --- | --- |
| PF-01 | Fallback must be gated by account policy and system state. | Accounts barred from fallback are rejected even if the client opens the form. |
| PF-02 | WebAuthn failures/cancellations never auto-mint password sessions. | Test cancellation, timeout, bad assertions; no full session without completing another method. |
| PF-03 | Password fallback must enforce rate limits and safe credential checks. | Test brute-force, simulated credential stuffing, non-enumerating responses. |
| PF-04 | Mandatory MFA must finish before issuing a full session. | Stop after password; private data APIs reject pending state. |
| PF-05 | Server accurately records authentication method and timestamp. | Compare session context after passkey vs. password fallback; client cannot tamper. |
| PF-06 | Sensitive actions require policy-aligned step-up. | Insufficient fallback session cannot swap email or add authenticators. |
| PF-07 | Recovery codes are single-use and never stored in plaintext. | Test code reuse, expiry, rotation, and inspect logs/storage. |
| PF-08 | Reset/recovery leaves no unauthorized sessions or credentials behind. | Test session/refresh token revocation and authenticator audit post-recovery. |
| PF-09 | Email, password, or authenticator edits emit audits and notifications. | Verify events, actor, timestamps, and absence of secrets. |
| PF-10 | APIs never trust client-submitted fallback/MFA/role flags. | Tamper payload; server still reads context from trusted session and policy. |
| PF-11 | IdP linking never relies solely on matching email. | Two distinct `issuer`/`subject` pairs sharing an email do not auto-merge. |
| PF-12 | Sessions can be restricted or revoked upon suspected ATO. | Test incident/revocation; follow-up requests fail within SLA/policy. |

## 16. Fallback design checklist

- [ ] Documented the product rationale requiring password fallback.
- [ ] Distinguished login fallback from account recovery and authenticator replacement.
- [ ] Evaluated backup passkeys, security keys, recovery codes, and passwordless alternatives.
- [ ] Defined which accounts/user groups are permitted to use fallback.
- [ ] Defined which actions are restricted inside fallback-created sessions.
- [ ] Protected passwords with dedicated salted hashing, rate limits, and abuse controls.
- [ ] Enforced MFA without issuing full sessions before completion.
- [ ] Stored trusted authentication context server-side.
- [ ] Protected authenticator additions/removals, email edits, and resets.
- [ ] Designed secure recovery codes and manual support workflows.
- [ ] Implemented notifications, auditing, anomaly detection, and session/token revocation.
- [ ] Tested downgrades, replay, session fixation, account enumeration, and recovery abuse.
- [ ] Reviewed accessibility, false positives, privacy, and user ability to regain access.

## 17. Self-check

**Question 1.** An application advertises passkey sign-in yet still allows anyone to enter a standalone password to access the same account. What is the main risk?

**Answer:** Password fallback becomes the weakest link and undermines the phishing resistance of passkeys. Attackers can target the password via phishing, credential stuffing, or weak resets.

**Question 2.** A user cancels the WebAuthn prompt. Should the app automatically switch to password entry?

**Answer:** Never auto-downgrade. Canceling may be intentional or transient. Let the user deliberately choose another policy-permitted method, with the server enforcing fallback policy independently.

**Question 3.** How does login fallback differ from account recovery?

**Answer:** Fallback uses another already-registered method to finish the sign-in attempt. Recovery applies when the user has lost or lacks valid methods and must re-prove account ownership.

**Question 4.** Why is password + TOTP still not equivalent to passkeys for phishing resistance?

**Answer:** Users can enter both a password and a TOTP code into a spoofed website; attackers relay them immediately while the code is live. WebAuthn binds assertions to the RP ID/origin so another website cannot harvest an assertion valid for the real RP.

**Question 5.** Can an unexpired password fallback session freely add a new passkey?

**Answer:** Not by default. Adding an authenticator is sensitive; the server must check permissions, freshness, and assurance, requiring step-up or recovery if policy is unmet.

**Question 6.** Why should recovery email not automatically serve as sufficient proof for privileged accounts?

**Answer:** Mailboxes can be compromised, reassigned, or protected by the same weak password. If email alone suffices to swap every credential, attackers bypass passkeys/MFA.

**Question 7.** What properties should recovery codes have to curb abuse?

**Answer:** Cryptographically random with sufficient entropy, single-use, expirable or revocable, stored hashed/protected, never logged, and generating alerts when redeemed.

**Question 8.** If a user signs in via password fallback and tries to change their recovery email, what should the system do?

**Answer:** Treat the action as sensitive, require appropriate re-authentication/step-up, notify a previously trusted channel where possible, write an audit log, and review existing sessions/tokens.

**Question 9.** Why must passkey sessions and password fallback sessions be distinguished?

**Answer:** Both methods have different security characteristics and phishing resistance. The server needs authentication context to enforce permissions, freshness, and step-up accurately rather than treating all sessions identically.

**Question 10.** When fallback abuse is suspected, is changing the password enough?

**Answer:** No. Review and revoke sessions/tokens, refresh tokens, newly added authenticators, recovery emails/phones, linked apps, and altered permissions; verify the account owner and assess impact.

## Key takeaways

**Password fallback** prevents users from getting locked out when passkeys are unavailable, yet introduces a path exposed to phishing, guessing, or credential reuse. If retained, treat it as a real authentication path with clear policies, rate limits, appropriate MFA, session context, monitoring, and revocation.

Good design prioritizes pre-configured backup authenticators and recovery, separates fallback from recovery, protects credential changes, scopes actions by session assurance, and requires step-up where needed. **Never let a weak password or reset path nullify the phishing-resistance goal of passwordless.**
