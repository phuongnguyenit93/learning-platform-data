# Enrolling Multiple Factors and Preparing Backup Methods

## 1. Losing One Device Should Not Mean Losing the Entire Account

A user signs in with a password and an authenticator app on their phone. The phone is lost; SMS, the OTP app, and push notifications were all on that same phone. Even though the service displays three MFA options, the user actually has **no method left to complete sign-in**. When calling support, they are offered the option to simply send an email to remove MFA. That very shortcut can allow an attacker to take over the account.

Enrolling multiple authenticators from the start helps reduce situations requiring emergency recovery. However, the goal is not **the more MFA buttons, the better**: each authenticator must be bound to the right person, the right account, have a sufficient assurance level, and have its **single points of failure** analyzed.

This lesson belongs to the **Factor Enrollment and Lifecycle** chapter of the Multi-Factor Authentication (MFA) topic, focusing on three areas: **secure enrollment**, **preparing backup methods**, and **maintaining the authenticator list throughout the account lifecycle**. The content covers general security principles, not tied to a specific programming language or product.

After this lesson, you will be able to explain how to bind multiple authenticators to one account; distinguish two authentication factors from two backup paths; select a set of methods matching the assurance level (AAL); prepare before changing or losing a device; and design controls against unauthorized enrollment and account takeover via recovery.

## 2. Concepts to Distinguish

| Concept | Meaning in MFA Policy | Example |
|---|---|---|
| **Factor** | Category of evidence: something you know, something you have, or an appropriate biometric characteristic | Password; a key held in a device; fingerprint verification on an authenticator |
| **Authenticator** | Mechanism/object that proves control of a factor | TOTP app, FIDO2 security key, passkey, hardware token |
| **Binding/enrollment** | Associating a specific authenticator with the **right user account** | Registering a new security key and verifying that it works |
| **Primary authenticator** | Method commonly used to authenticate | Passkey on a personal device |
| **Backup authenticator** | A **pre-enrolled** method that remains valid and eligible for use when the primary method is unavailable | A second FIDO2 key or another accepted authenticator |
| **Account recovery** | Process to regain control when no sufficient authenticators at the required level remain available | Recovery codes, recovery contact, or appropriate repeated identity proofing |
| **Notification channel** | Path used to alert the account holder of security events | Verified email/phone number, independent alert address |

**Two factors** does not mean **two backup authenticators**. A password plus one TOTP app can provide two factor types for a valid MFA event, but if the phone is lost, there may be no sign-in path left. Conversely, two FIDO2 keys bound to the same account can serve as **two backup authenticators**, and each key supports two factors when it has a user verification mechanism (PIN/biometric) meeting requirements.

**One device also does not mean only one factor:** a multi-factor cryptographic authenticator can verify both the possession factor and the activation factor inside the device. However, multiple methods on **the same device, the same sync account, or the same recovery channel** can fail together when a single incident occurs.

## 3. Why Enroll Multiple Authenticators in Advance?

Consider three different goals:

1. **Assurance:** the person signing in must still prove the required AAL and properties such as phishing resistance if policy requires it.
2. **Availability:** losing a device, sensor failure, changing phones, or provider outages do not wipe out every authentication path.
3. **Accessibility:** users without a smartphone, unable to use biometrics, or unable to press small buttons have at least one method that meets the assurance level and works for them.

NIST **SP 800-63B-4 (2025)** specifies that a Credential Service Provider (**CSP**) **shall allow binding multiple authenticators** to one account, and **should encourage users to maintain at least two distinct ways to authenticate** to reduce the need for account recovery. These are requirements and recommendations within NIST's scope of applicability; other organizations should cross-check their specific policies, obligations, and risks.

Examples of two method sets with the same count but **very different backup resilience**:

| Method Set | When the Phone Is Lost | Shared Risks to Evaluate |
|---|---|---|
| Password + SMS + push + TOTP on the same phone | All three possession paths may be lost | Same device, phone number, OS, and account recovery |
| Synced passkey across two devices | Can continue on the remaining device | Same sync account or provider recovery mechanism |
| Primary FIDO2 key + **separate backup key** stored safely | Second key remains when the first is lost | Needs PIN protection, provisioning control, and secure key storage |
| Appropriate passkey + FIDO2 key independent of sync ecosystem | Reduces some shared failure modes | Device compatibility, user verification, and AAL of each option |
| TOTP app + separate hardware OTP token | Reduces phone dependency | Manually entered OTP can still be phished; check AAL/policy |

**Quantity does not replace independence.** Two copies of the same TOTP seed on two apps are not necessarily two authenticators with independent lifecycles: if the seed is compromised, both copies are affected. For synced passkeys, having multiple devices helps recover from losing one device, but **does not eliminate the risk of the sync account being compromised**.

```mermaid
flowchart TD
  A[Account has a primary method] --> B[Assess risk of losing or exposing authenticator]
  B --> C[Select an additional method with sufficient assurance]
  C --> D{Shares single point of failure with primary method?}
  D -->|Yes| E[Adjust or add a more independent backup path]
  D -->|No or controlled| F[Bind new authenticator securely]
  E --> F
  F --> G[Test sign-in with both primary and backup]
  G --> H[Notify, log event, and review periodically]
```

## 4. Choosing an Authenticator Set by Assurance Level and Threat Model

Before allowing users to enroll, an organization must define **which methods are accepted for the corresponding roles and actions**. Do not assume that enrolling an additional weak method is an improvement if an attacker can deliberately choose that path to reach the same privileges.

| Reference Level / Requirement | Notable Conditions | Consequence for Choosing Backup Methods |
|---|---|---|
| **AAL1** | Can use one valid factor | Backup still needs proper account binding, abuse protection, and lifecycle controls |
| **AAL2** | Two factor types or an appropriate multi-factor authenticator; meets verifier requirements | Under NIST 2025, verifiers **shall offer at least one phishing-resistant option**; evaluate the protocol type of each authenticator |
| **AAL3** | Phishing-resistant, non-exportable private key, hardware protection, factor verification, and other requirements | Backups for AAL3 access must also meet these conditions—do not downgrade to SMS/TOTP just because a key is lost |
| **Privileged accounts** | Account takeover impact can be very high | Prioritize phishing-resistant cryptographic keys, sufficient-level backups, managed admin devices, and controlled recovery |

A **syncable passkey** can be useful for AAL2 when configured appropriately and is typically phishing-resistant when WebAuthn is used properly; because its private key can be exported/synced, it **does not meet AAL3's non-exportable key requirement**. A key labeled FIDO2 also does not automatically prove AAL3: exportability, hardware protection, user verification, and relevant standard requirements must be checked.

When policy mandates **phishing-resistant MFA**, **password + SMS/TOTP codes** should not be used as a fallback path to the **same privileges**. Manually entered OTPs can be relayed by an attacker while still valid, even when generated by a hardware token.

## 5. First-Time Authenticator Enrollment Flow

**Initial enrollment** binds an authenticator to a newly created/verified user according to system requirements. How identity is verified during account creation is a separate topic; here the focus is on authenticator binding.

Sample workflow:

1. **Identify the right account and required level:** who is enrolling, what privilege group does the account belong to, and does the intended method meet the required AAL?
2. **Issue/select an accepted authenticator:** personal or organization-issued device; avoid accepting technology with insufficient assurance simply because the user already owns it.
3. **Establish a secure link:** use an authenticated, protected channel; do not accept secrets or keys from unsolicited messages.
4. **Verify proof of control:** require the authenticator to perform the proper authentication protocol or prove a valid code before completing binding.
5. **Record state:** mark *active* only after verification; store details needed for revocation and investigation, and never write plaintext seeds/private keys to logs.
6. **Notify and guide next steps:** explain usage, lost-device handling, official support channels, and **encourage enrolling a backup while valid access still exists**.

For **WebAuthn/FIDO2**, the service registers the public-key credential and checks the challenge and relevant attributes; **the private key must remain on the authenticator side** and never be sent to the service in plaintext. For **TOTP/HOTP**, the shared seed must be randomly generated, delivered over a protected channel, kept out of logs and provisioning QR screenshots, and **verified with an initial code** before activation.

## 6. Binding a Second Authenticator: The Most Sensitive Step in This Lesson

Adding a new key or app effectively **opens an additional entry path into the account**. If an attacker holding a hijacked session can bind their own authenticator, even the strongest primary MFA method can be bypassed.

According to **NIST SP 800-63B-4, Section 4.1.2.1**, when binding an additional authenticator, the CSP shall require authentication at the **lesser of**: (a) the maximum AAL currently available on the account and (b) the maximum AAL at which the new authenticator will be used. For example, an AAL2-capable account adding an authenticator to be used at AAL2 requires authentication at AAL2. **Do not treat an active session cookie alone as sufficient proof** if the binding policy requires reauthentication.

### 6.1. Recommended Additional Enrollment Flow

```mermaid
sequenceDiagram
  participant U as Account Holder
  participant S as Service / CSP
  participant N as New Authenticator
  participant C as Saved Notification Channel
  U->>S: Request to add authenticator
  S->>S: Check permissions, AAL, and anomaly signals
  S->>U: Require reauthentication at specified level
  U->>S: Complete authentication with existing authenticator
  S->>N: Initiate binding over protected channel
  N->>S: Prove control / valid challenge response
  S->>S: Bind to right account and log event
  S-->>C: Send independent notification about newly added authenticator
  S-->>U: Confirm and prompt to test sign-in with backup
```

Checkpoints at each step:

- **Right requester:** account, session, risk state, and MFA modification permissions must be verified server-side; protect both API endpoints and mobile apps.
- **Right new authenticator:** verify the challenge/response bound to the exact binding session and account; codes/challenges must expire and not be reusable.
- **Sufficient assurance level:** know whether the authenticator performs user verification and how keys are protected; only record the AAL actually proven.
- **Independent notification:** per NIST, a new binding event **shall be notified through a mechanism independent of the binding transaction itself**. This gives the user a chance to detect unauthorized enrollment.
- **No secret leakage:** binding codes, seed-bearing QR codes, and recovery codes must not appear in tickets, analytics, logs, or public screenshots.

### 6.2. Enrolling on Another Device and Binding Codes

When the authenticated session is on a computer while the new authenticator is on a phone, NIST sets specific rules for **binding across endpoints**: use a randomly generated binding code transferred between the two devices manually or via a local method such as a QR code, valid for **single use**, with a lifetime of **at most 10 minutes**, while protecting the connection channel between the new endpoint and the CSP.

When the binding code is accompanied by an identifier entered as part of the flow, the standard requires at least **40 bits**; without that identifier, it requires at least **112 bits**. These are specific thresholds for that NIST model, **not guidance to invent a six-digit code as a replacement**. Do not transmit binding codes via email or insecure channels. A code for **enrolling an authenticator** is also not equivalent to an OTP for **signing in**.

### 6.3. Fake Enrollment QR Codes Are an Attack Vector

Malicious actors may send a fake QR code asking the user to "scan to update security," thereby linking the authenticator to the attacker's session. Users should only start from **a trusted security management page they navigated to themselves**, verify the exact service name, and understand **which device they are adding**. TOTP provisioning QR codes can also contain **a long-term secret seed**; never screenshot and send them to support staff.

## 7. Enrolling Multiple Methods While Controlling Single Points of Failure

Common options:

| Method | Backup Role | Shared Risks / Dependencies |
|---|---|---|
| **Second FIDO2 security key** | Backup when primary key is lost; can be phishing-resistant | Storing both keys in the same bag, using the same guessable PIN, or lacking revocation management |
| **Passkey on a second device** | Continue when the first device breaks | If synced via the same cloud account, not a fully independent recovery path |
| **FIDO2 key outside the synced passkey ecosystem** | Reduces dependency on one sync account or phone | Compatibility, cost, usability, and provisioning |
| **TOTP app** | Generates codes when SMS/push fails, if app and seed remain | Lost phone, malware, copied seed; OTP is not phishing-resistant |
| **Hardware OTP token** | Does not require a smartphone to generate codes | Lost/dead battery, harder to copy codes, still vulnerable to OTP phishing/relay |
| **SMS/voice OTP** | Sometimes an option for users with device constraints | PSTN *restricted* per NIST, SIM swap, roaming, carrier issues, and relay |

For users facing high phishing risk, prioritize a **phishing-resistant** method set and ensure **every method permitted to access the same resources meets the required level**. Do not force everyone to carry the same number of devices: users differ greatly in accessibility, connectivity, and circumstances.

### 7.1. Independence Checklist Questions

1. If **one phone is lost**, are SMS, push, TOTP, and passkeys all lost together?
2. If **access to the sync account is lost**, can multiple passkeys be locked out or illicitly recovered at once?
3. If **the IdP provider goes down**, can different authenticators still authenticate against that same IdP?
4. If **the recovery email is compromised**, can an attacker remove both MFA methods?
5. If **an attacker holds an active session**, can they add a new key without reauthentication?

**Having two authenticators does not guarantee always being online** when a shared verifier goes down; that is an infrastructure redundancy and service recovery issue that cannot be solved merely by adding TOTP or a FIDO key.

## 8. Binding Backup Methods in Practical Scenarios

### 8.1. Users Signing In Primarily with Synced Passkeys

A synced passkey enables signing in across multiple devices within a compatible ecosystem, reducing the risk of losing access when one device is lost. To hedge against the single point of failure of the **sync account**, consider binding an independent FIDO2 key or another **policy-accepted** authenticator. Check whether the sync/cloud account has any weak recovery flow or credential exposure.

### 8.2. Staff with High Administrative Privileges

For groups assessed as requiring high phishing-resistant authentication, **two compliant security keys** can be issued—one for regular use and one stored separately in a controlled location. Verify the device, user verification, attestation details when needed, and evidence of meeting the actual AAL. **Do not allow SMS or email code fallback** to grant the same privileges if it fails policy.

### 8.3. Staff Working Without Smartphones

Consider hardware OTP tokens or workstation/device-compatible security keys depending on risk. **Manually entered OTP tokens are not phishing-resistant**, so if policy mandates phishing resistance, a compliant and accessible method must be found rather than choosing a token solely because it is independent of a phone.

### 8.4. Users with Different Accessibility Needs

Someone unable to use a fingerprint sensor can use a **PIN/activation secret** on an appropriate multi-factor authenticator; someone unable to press a small key button may need another method or device. Test **enrollment**, sign-in, and support escalation—not just the password screen. Never force users to disclose health information or biometric templates to obtain an alternative method.

## 9. Preparing Recovery: Distinct from a Backup Authenticator

Losing *a primary method while still having a compliant backup key* is **normal authentication using another bound authenticator**. Losing *all compliant authenticators* is **account recovery**, governed by separate rules. Do not label a single email code as "backup MFA" and use it to re-grant full access.

NIST SP 800-63B-4 describes four categories of recovery methods: **saved recovery codes**, **issued recovery codes**, **recovery contacts**, and **repeated identity proofing** when the account qualifies. Other provider-designed approaches must be based on **risk analysis and documented**.

| Recovery Option | Proper Use | Risks / Limitations |
|---|---|---|
| **Saved recovery codes** | Issued at enrollment if supported, with guidance to store safely off devices prone to loss | If exposed, attackers can use them; codes need lifecycle management, attempt limits, and single use |
| **Issued recovery codes** | Sent to a pre-registered recovery address and verified via a defined flow | Insufficient if only a lost or compromised address remains |
| **Recovery contact** | Pre-registered trusted contact assisting under a controlled process | Must protect against impersonation/collusion and let users manage contacts |
| **Repeated identity proofing** | Used for accounts previously identity-proofed at an appropriate level | Cannot "re-verify" an identity that was never vetted beforehand |

### 9.1. Do Not Confuse Recovery Codes with Sign-In OTPs

Under NIST 2025, a **saved recovery code** must contain at least **64 bits** from an approved random generator, be stored **hashed** by the verifier, have attempt limits, be invalidated after use, and trigger replacement issuance. **Issued recovery codes** have separate lifetime rules (e.g., email up to **24 hours**, SMS/voice up to **10 minutes**). These are requirements for **account recovery** in applicable contexts, **and do not mean email is accepted as an out-of-band authenticator for everyday sign-in**.

For an account up to **AAL2**, NIST requires recovery to follow one of these paths: **two recovery codes of two different method types**, or **one recovery code combined with a single-factor authenticator still bound**, or **repeated identity proofing** where the account was previously proofed. AAL3 accounts have IAL-dependent requirements that must be reviewed separately; **do not assume every case can be recovered with a six-digit code**.

### 9.2. Guidance for Storing Backup Codes Before an Incident

- Provide codes over a **protected session/channel**; require the user to confirm storage, and never send secret codes in chat/support tickets.
- Encourage storage where only authorized persons can access them and **independent of easily lost devices**; this may be a secure offline copy or a managed vault aligned with risk.
- Explain that **lost or suspected-exposed codes must be revoked/regenerated**, and never shared with support staff over the phone.
- Do not let a *generate new recovery codes* feature become a bypass via a hijacked session; protect it as a sensitive operation.

## 10. Notifications and Authenticator Lifecycle Records

A system that enables users to detect unauthorized enrollment needs **authenticator binding records** and **notifications separate from the enrollment action itself**.

Under NIST SP 800-63B-4, a CSP shall maintain a list of bound authenticators and timestamps of key lifecycle events; **notification of a new binding** must be sent independently of the enrollment transaction. Under NIST's notification policy, the CSP must also support **at least two notification addresses** per account so users still have a chance to receive alerts if one channel is unavailable.

| Management Field | Purpose | What Not to Store / Display |
|---|---|---|
| Method name, normalized device/credential identifier | Distinguish primary key, backup key, old app | Do not expose serial numbers, fingerprints, or unnecessary detailed metadata |
| Status `pending/active/revoked/expired` | Prevent accidental use of unverified or revoked devices | Do not let `pending` authenticate as `active` |
| Timestamp, binding source, and last used time | Auditing and detecting anomalous enrollment | Avoid excessive location/device data collection |
| AAL capability and authenticator type | Enforce policy by privilege and transaction | Do not infer AAL solely from an "MFA enabled" label |
| Replace, revoke, recovery events | Investigate account takeover and assist users | Never write OTPs, PINs, private keys, or plaintext seeds to logs |

Notification addresses **do not automatically become authenticators**: an email confirming a new key was added is a **fraud detection** mechanism, not sufficient proof to bind a key or sign in at high AAL.

## 11. Lifecycle Management: Renewal, Loss, Compromise, and Revocation

| Event | Recommended Action | Verification Points |
|---|---|---|
| **Changing phones** | Enroll/migrate via permitted flow while old device still works; verify new device, then revoke untrusted old path | Do not leave uncontrolled seed copies behind |
| **Key nearing expiration** | Prompt to enroll replacement key **before** expiration | Can backup be used if primary key expires? |
| **Lost device/key** | Report loss, suspend/revoke that authenticator; use remaining valid backup | Should open sessions be revoked/reviewed? |
| **Suspected seed/private key compromise** | Revoke affected device/credential, bind new one through secure process | Do not simply copy the old seed onto a new device |
| **Unauthorized enrollment** | Block/revoke binding, investigate account takeover and active sessions | Did an API/helpdesk path bypass checks? |
| **Employee departure / role change** | Revoke privileges, sessions, and organization-bound authenticators per policy | Avoid leaving active tokens after privilege loss |
| **Replacing due to inaccessibility** | Issue an equivalent method meeting AAL with appropriate support | Do not force the user onto a weaker path |

**Revoking a lost authenticator** and **recovering access for someone claiming to be the account holder** are two separate decisions. A loss-reporting channel should exist to curb abuse quickly, but reporting a loss does not automatically grant special sign-in rights until the requester passes the appropriate process.

## 12. Sample Policy: Who Should Have Which Methods?

| User Group | Method Set to Consider | Rationale and Conditions |
|---|---|---|
| General users, modern devices | Passkey with user verification + independent backup option when feasible | Convenient, phishing-resistant; check compatibility and recovery |
| Users without smartphones | Security key or appropriate token, with a second sufficient-level option | Ensures accessibility; does not mandate a mobile app |
| Staff often lacking cellular signal | WebAuthn or pre-enrolled TOTP/token | Does not rely on SMS to generate codes; verifier must still be reachable |
| High-privilege administrators | Two phishing-resistant authenticators meeting AAL/policy, stored independently | Prevents downgrade, protects key changes and privileged approvals |
| Users with accessibility needs | Methods usable with PIN/assistive devices, accessible enrollment flow | Does not force biometrics, rapid code transcription, or tiny buttons |

Do not impose one method set on everyone. Ask **whether users can enroll, use, and back up safely**, then verify usability with real devices and assistive tools.

## 13. Attack Vectors to Test Before Going Live

| Attack Vector | Symptom | Defense at Enrollment / Lifecycle |
|---|---|---|
| **Unauthorized binding** | Attacker with hijacked session binds their own key | Reauth at proper AAL, server-side authorization checks, independent alert |
| **Stolen provisioning QR/seed** | Outsider can generate the same TOTP codes as account holder | Protect seed, do not log/screenshot QR, rotate seed if suspected exposed |
| **Binding code phishing** | Attacker tricks user into forwarding code to fake session | Initiate only from trusted service, session-bound single-use challenge |
| **Downgrade via backup** | System allows SMS when primary login requires phishing resistance | Enforce assurance level on **every authentication**, not just enrollment |
| **Cloud sync compromise** | Multiple passkeys/seeds recovered illicitly together | Protect sync account, consider out-of-ecosystem backup |
| **Loss of both device and recovery** | Cannot authenticate legitimately; helpdesk pressured to skip steps | Encourage backup beforehand, controlled recovery |
| **Inconsistent revocation** | Reported lost key still works on another system/replica | Synchronize revocation state, check sessions and permissions |

Do not only display *MFA added successfully* in **the same session** and treat it as a sufficient alert. If the session is hijacked, the attacker sees that notice too. Use **verified contact addresses and independent channels** per policy, and give the account holder a way to report enrollments they did not perform.

## 14. Practical Runbook: Enrolling a Backup and Simulating Device Loss

The steps below are solely for **test environments/dummy accounts** and do not require creating or using real credentials.

### Part A — Enrolling a Second Authenticator

1. Create a lab account with one primary method meeting the target level; note the expected AAL.
2. From an **authenticated session**, open the add-authenticator feature; the system must require reauth at the appropriate level.
3. Bind a permitted second device/method and **prove control using a valid challenge**.
4. Confirm status is **active**, displaying an identifiable method name without secrets.
5. Verify event notification arrives on a channel **separate from the active binding session**.
6. Sign out, then sign in using the **backup authenticator** on a permitted device/context; verify assurance level is not downgraded outside policy.
7. Test negative cases: challenge reuse, expired code, switching accounts mid-enrollment, calling API without reauth—all must be properly rejected.

### Part B — Simulating Loss of Primary Method

1. On the lab account, simulate the primary device being lost/unusable.
2. Use the bound backup method to sign in; **do not use an MFA bypass feature**.
3. Revoke the primary authenticator from the list; verify it can no longer be used.
4. Enroll a replacement authenticator in a sufficient-level session, receiving an independent notification.
5. Simulate losing **both** methods and observe: the system must transition to **account recovery**, not immediately grant a privileged session via an unqualified email.

### Acceptance Criteria Table

| Test | Expected Result |
|---|---|
| One active method exists; adding a second | Requires reauth per binding rules; not relying solely on cookie |
| New authenticator has not completed challenge | Cannot be used to sign in |
| Binding completes successfully | Bound to right account, event logged, independent notification sent |
| Primary method lost | Sufficient-level backup still allows sign-in |
| Old method removed/revoked | Old method rejected, no leftover entry path |
| TOTP seed suspected exposed | Old seed invalidated, new seed generated, not reusing old secret |
| All methods lost | Recovery follows applicable requirements; no MFA bypass |
| Admin account has weak backup | Weak backup cannot be used to gain the same privilege level |

## 15. Self-Assessment Exercises

### Exercise 1 — Are Two Options Truly a Backup?

A user has SMS, TOTP, and push on one phone. When the phone is lost, what authentication methods remain? Propose one **pre-incident** change to reduce the single point of failure.

**Suggested answer:** All three depend on the same device; an independent pre-enrolled authenticator is needed, such as a security key or another suitable device with sufficient assurance.

### Exercise 2 — Adding a Key from a Hijacked Session

An attacker steals a session cookie and calls the API to bind a new key without re-proving any factor. Why is this a severe flaw even though the account already uses WebAuthn?

**Answer:** The attacker can enroll an authenticator they control, creating a persistent sign-in path. Binding must require authentication at the appropriate level, verify the challenge against the right account, and send an independent notification.

### Exercise 3 — Synced Passkey and Out-of-Ecosystem Key

A user has two phones with passkeys synced via the same cloud account. When does this help, and what risks remain? If the threat model specifically fears sync account takeover, what would you add?

**Answer:** It helps when one device breaks/is lost while the other remains; a shared point of failure exists in the sync fabric/recovery. Consider an independent FIDO2 key or another policy-accepted authenticator.

### Exercise 4 — Choosing a Backup Method for High Privileges

An admin uses a FIDO2 key meeting phishing-resistant policy. The system proposes password + SMS when the key is lost to regain full privileges. Evaluate this and state a better approach.

**Answer:** SMS fallback is not phishing-resistant and can downgrade assurance. Use a compliant phishing-resistant backup authenticator, or a controlled recovery flow that grants full privileges only after binding a valid method.

### Exercise 5 — Confusing Recovery Codes with Backup Authenticators

A user loses both keys and only has pre-saved recovery codes. Does that code automatically permit signing in to every system at AAL2/AAL3? What must be checked before granting access?

**Answer:** No. Recovery codes belong to a recovery flow with IAL/AAL-dependent rules and may require additional factors/codes/methods. Only after qualifying recovery should new authenticators be bound, sessions checked, and old methods revoked as needed.

## 16. Checklist Before Publishing a Multi-Factor Enrollment Policy

- [ ] Accounts can bind multiple authenticators and users are encouraged to maintain **at least two distinct ways to authenticate** when appropriate.
- [ ] Accepted methods are defined by **AAL, threats, and privileges**, not merely by technology name.
- [ ] Single points of failure are evaluated: same phone, same cloud account, same seed, same IdP, or same recovery channel.
- [ ] New enrollment and binding verify **the right account holder, right authenticator, and right level**; API paths are protected.
- [ ] Binding codes/challenges are time-limited, single-use, session-bound, and never sent over insecure channels.
- [ ] **Independent** notifications are sent when adding an authenticator; at least two notification addresses are managed within the applicable standard scope.
- [ ] Authenticators become `active` only after proving control; users have tested that backups actually work.
- [ ] Provisioning QR codes, seeds, private keys, recovery codes, and PINs are protected; never output to logs/support tickets.
- [ ] Recovery is distinct from backup authentication and cannot become an AAL/phishing-resistance bypass.
- [ ] Mechanisms exist for replacement, renewal, loss reporting, revocation, and related session review.
- [ ] Users without smartphones, unable to use biometrics, or needing accessibility have sufficient-level, accessible options.
- [ ] Device loss, loss of all authenticators, seed leakage, and unauthorized enrollment have been rehearsed on test accounts.

## Official References

- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): binding/enrollment, binding across endpoints, renewal, loss/revocation, and account recovery.
- [NIST SP 800-63B-4 — Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-notifications): independent notifications on new binding/recovery and managing notification addresses.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1/2/3 requirements and phishing-resistant methods.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OTP, cryptographic authenticators, secret protection, and activation factors.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): factor enrollment/change, recovery, bypass risks, and user interaction.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): public-key registration and challenge-based authentication.
- [W3C — WCAG 2.2](https://www.w3.org/TR/WCAG22/): designing accessible enrollment and authentication flows.
