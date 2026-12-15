# Recovering from Lost Phones, Security Keys, or All Factors

## 1. Scenario: Losing a Device Must Not Turn into Losing Security

A user has a password, a TOTP app, and push notifications on their phone. The phone is lost during a business trip. They can no longer receive SMS codes or open the authenticator app. Another employee loses a FIDO2 security key, but still has a **registered backup key**. A third person's administrative account loses **all** methods meeting the required assurance level.

These three situations cannot be handled with the same **“Disable MFA to sign in”** button. Someone who still has a suitable authenticator can authenticate using the registered method. Someone who loses all factors must go through **account recovery**. If there are signs of theft or secret exposure, the system must also **suspend or revoke authenticators and sessions** to protect the account before provisioning a new device.

This lesson belongs to the **Access Recovery** chapter in the **Multi-Factor Authentication (MFA)** topic, helping understand the nature of authentication, device control, and related factors. This is **general authentication security knowledge**, unrelated to any specific programming language or product.

**After this lesson, you can:**

- Classify cases of lost phone, lost hardware key, loss of all authenticators, and mere service connectivity loss.
- Choose correctly between **backup authenticators**, **suspending lost factors**, and **account recovery**.
- Understand the four classes of recovery methods and IAL/AAL requirements of NIST SP 800-63B-4.
- Design helpdesk workflows that cannot be abused to strip MFA, change emails, or bind an attacker's device.
- Build runbooks for key revocation, session inspection, notification, re-enrollment, and tabletop exercises with users under different conditions.

## 2. Diagnose First: What Was Lost and What Remains Under Control?

“Cannot sign in” is only a **symptom**. The first step is identifying what was lost or failed, whether any signs of control remain, and whether an attack is suspected.

| Condition | Questions to clarify | Potentially appropriate handling |
|---|---|---|
| **Phone lost/broken** | Are SMS, push, TOTP, and passkey all on the phone? Is there a backup device/key? | Use remaining sufficient authenticator; revoke components on lost device; if none remain, run recovery |
| **Lost FIDO2 key** | Is there a second key, passkey, or other bound authenticator allowed by policy? | Authenticate via sufficient backup, revoke lost key's credential, bind new key |
| **Lost all sufficient factors** | Are saved recovery codes, recovery contacts, verified recovery channels, or identity proofing conditions available? | Controlled **account recovery** workflow |
| **Forgot password, other authenticator remains** | Can the user authenticate at the level needed to change the password? | **Bind/replace authenticator** per policy, not necessarily account recovery |
| **Only not receiving SMS/push** | Authenticator still exists, but out of signal, dead battery, provider error, or IdP outage? | Troubleshoot channel or use another registered method; do not rush to revoke factor |
| **Signs of compromise** | Unfamiliar MFA prompts, SIM swap, unusual email change, unrecognized new authenticator? | Prioritize protecting account, sessions, and suspected exposed factors; investigate before re-issuing |

Never ask users for **passwords, OTPs, TOTP seeds, security key PINs, recovery codes, or session tokens** for support staff. Also never send unexpected sign-in links for users to “test verification”; use trusted interfaces and support channels.

### 2.1. Reporting Loss Does Not Mean Immediate Access Restoration

According to **NIST SP 800-63B-4 (2025)**, **reporting lost/stolen/damaged/compromised authenticators** can use a dedicated reporting method that is lighter than full access restoration; the standard permits a single factor under certain options to **report the incident** and suspend the authenticator. That **does not mean** someone who just reported a loss gets immediately signed into AAL2/AAL3 resources.

The system should support **rapid suspension/revocation** when factor theft is suspected, while only allowing **binding new factors or restoring access** after passing the corresponding verification level. Separating these two decisions avoids delaying locking a dangerous device just because the user does not yet have enough evidence for recovery.

## 3. Decision Flowchart from Incident to Recovery

```mermaid
flowchart TD
  A[User cannot complete MFA] --> B{Signs of theft / compromise?}
  B -->|Yes| C[Prioritize suspending suspected lost factor, review sessions, and alert]
  B -->|No| D[Check channel, device, verifier, and policy]
  C --> D
  D --> E{Verifier / IdP operational?}
  E -->|No| F[Service outage response plan, do not bypass MFA]
  E -->|Yes| G{Bound authenticator with sufficient AAL remains?}
  G -->|Yes| H[Sign in with valid backup]
  G -->|No| I[Separate account recovery]
  I --> J{Sufficient evidence per IAL / AAL?}
  J -->|No| K[Do not restore access; guide support and investigate]
  J -->|Yes| L[Bind new authenticator via secure workflow]
  H --> L
  L --> M[Revoke old factors as needed, handle sessions, notify, and audit]
```

On the **backup** branch, account recovery may not be needed because the user **can still authenticate themselves**. On the **recovery** branch, do not claim a recovery code has completed a normal high-AAL MFA event; it is evidence for the **recovery process**, after which an authenticator is bound for ongoing use.

## 4. Recovering from a Lost Phone

Phones often concentrate multiple functions: SMS reception, TOTP app, push app, passkeys, recovery email, and password managers. When a phone is lost, distinguish those elements rather than assuming everything disappears or safely syncs automatically.

| Method on phone | What happens when phone is lost | What to check before recovery |
|---|---|---|
| **SMS/voice OTP** | Can no longer receive codes on old number/SIM; risk of SIM swap or unauthorized porting | Control of number, carrier SIM replacement, registered backup methods, and PSTN risks |
| **TOTP app** | No codes if the seed only lived on the lost device | Whether seed backup/migration exists via an organization-allowed mechanism; if seed exposure is suspected, generate a new seed |
| **Push app** | Cannot receive or approve prompts on old device | Registration state, bound devices, and anomalous approval history |
| **Device-bound passkey** | Private key may no longer be accessible if device is lost | Whether another credential is registered or a valid synced passkey exists on a remaining device |
| **Synced passkey** | May be usable from another authorized device in the same ecosystem | Risk of **provider sync/recovery account** compromise, user verification, and AAL requirements |
| **Email and recovery codes stored on same phone** | Someone taking the device may gain extra access paths or user loses backup media too | Screen lock, email session state, code storage location, ability to extract data on lost device |

### 4.1. When an Independent Method Remains

The user registered a security key kept at home, a passkey on another computer, or an OTP token outside the phone. A sound workflow is:

1. **Do not jump immediately to a weak reset path.** Check remaining valid backup authenticators permitted for the required permissions/AAL.
2. Authenticate with that method at a **trusted service address**; for privileged accounts, do not downgrade to SMS/email when policy requires phishing resistance.
3. Review the authenticator list, **suspend/revoke credentials bound to the lost phone** if compromise risk exists.
4. Register the new device/authenticator, verify the initial challenge, log the event, and send an independent notification.
5. Inspect suspicious sessions, recovery channels, and contact details; revoke sessions/tokens when compromise risk exists.

**Remote phone lock or remote wipe** can reduce risk, but **does not replace revoking credentials and sessions at the service**. Similarly, replacing a SIM does not automatically invalidate passkeys, TOTP seeds, or old cookies.

### 4.2. When All Options Are on the Same Phone

Password + SMS + TOTP + push on the same device create **multiple mechanisms sharing a single physical point of failure**. If no acceptable backup remains, the user must enter **account recovery**. Do not force them to recover email or port a SIM first and then assume that alone restores AAL2.

**Preventive measure:** during MFA enrollment, encourage users to maintain a **second authenticator with a different dependency path** (such as a securely stored FIDO2 key) and pre-prepared recovery options. Two devices sharing the same sync account may still share a single point of failure in the cloud ecosystem.

## 5. Recovering from a Lost FIDO2/WebAuthn Security Key

A FIDO2 security key can hold private keys used to prove control of a credential; when properly used with WebAuthn, authentication is bound to the relying party, unlike manually entered OTP codes.

### 5.1. Registered Backup Key/Passkey Remains

For example, an employee uses key A daily, while key B is stored in a secure cabinet and **already registered with the same account**. When A is lost, B can be used to authenticate **if B meets current policy**. Then revoke A's credential, register a replacement key, and test signing in.

One cannot simply **buy a new key** and immediately sign in with it: the new key has no public-key credential bound to the account. New binding is a **sensitive event** requiring authentication per binding rules, independent notification, and lifecycle management.

### 5.2. Losing the Only Key

If the account has no remaining authenticator meeting requirements, this is a **recovery** case, not an opportunity to default from FIDO2 to email/SMS codes granting full privileges. For **AAL3 accounts or accounts with mandatory phishing-resistant policies**, fallback methods into the same resources must be evaluated particularly carefully to prevent **downgrade**.

Even if a hardware key was merely misplaced with no evidence of private key extraction, still **treat the lost factor as potentially compromised** per NIST guidance and suspend/revoke it. **A PIN on the key is not sufficient to delay revocation indefinitely.** Additionally, if the key was used across multiple services, credential revocation must consider **each relevant service/RP**; an action at one service does not necessarily disable credentials elsewhere.

### 5.3. Avoid Confusing Device-Bound Keys with Synced Passkeys

A **synced** passkey may exist on another device, so losing one phone does not necessarily mean losing all credentials. However, losing control of the sync account or provider recovery channel can affect multiple copies. Conversely, **device-bound** credentials typically have no transferable copy for a new key. Ask **which registered credentials remain usable**, rather than just asking whether the user still sees a passkey icon.

## 6. Losing All Factors: This Is Account Recovery

**Account recovery** is the process of restoring control when a user no longer holds the authenticators required to authenticate at the **desired AAL**. Per **NIST SP 800-63B-4 (2025)**, recovery is distinct from daily sign-in; it may involve pre-established evidence, trusted contacts, or re-verifying identity. Only upon completion are **one or more new authenticators bound**. Every recovery event must trigger **notification** so the account owner can detect unauthorized recovery.

NIST identifies **four main method classes**:

| Method | Mechanism | Control points |
|---|---|---|
| **Saved recovery code** | Random code received in advance and safely stored by the user | Long-term secret, hashed at rest in service, attempt limits, single-use |
| **Issued recovery code** | Code issued on demand and sent to a **registered/verified** recovery address | Channel control, expiration window, guessing resistance, not an MFA login by itself |
| **Recovery contact** | Pre-designated contact receives a code per workflow and relays it to the account owner | Impersonation, collusion, changed contact numbers, contact management |
| **Repeated identity proofing** | Repeating parts of previously performed identity proofing | Only applicable when the account **was previously identity-proofed**; must match identity against original record |

NIST allows CSPs to design additional application-specific options (e.g., interacting with support agents), provided they **perform risk assessments and document them**. An organization referencing NIST does not mean every product must deploy all four methods; it must define the **eligible methods and required combinations** for the account type being recovered.

### 6.1. Saved Codes Differ from Codes Just Sent via Email/SMS

| NIST 2025 property | Saved recovery code | Issued recovery code |
|---|---|---|
| Code generation source | Approved random generator, **at least 64 bits** | Approved random generator, **at least six decimal digits or equivalent** |
| How user receives it | Issued in advance, stored offline in a secure location | Sent on demand to a registered/verified recovery address |
| Storage/verification | Service stores **one-way hash** and limits attempts | Attempt limits, channel-based validity, code state protection |
| After use | **Invalidate old code and issue new saved code** | Must not serve as an indefinite credential; enforce expiration and recovery workflow |
| Expiration | Managed by lifecycle and policy, not a few-second OTP | **SMS/voice max 10 minutes**, **email max 24 hours**; postal mail has separate bounds |

A saved recovery code with 64 bits of randomness **does not mean** typing 64 digits. Strength is measured by **random source entropy**; representation may be printable strings, QR codes, or other formats. Do not issue predictable strings like birth dates, employee IDs, or security question answers.

**Note on email:** NIST **prohibits using email as an out-of-band authenticator for login** under SP 800-63B-4, whereas **recovery codes issued via email** are a distinct workflow described in the standard. Permitting email for a recovery step **does not mean** a single email code suffices to recover every AAL2/AAL3 account.

### 6.2. Recovery by AAL and IAL: Do Not Apply One Formula to Everyone

**AAL** (*Authentication Assurance Level*) refers to authentication assurance; **IAL** (*Identity Assurance Level*) refers to identity proofing assurance. NIST recovery requirements depend on the **maximum AAL of the account** and **IAL if identity-proofed**, not just the last AAL the user happened to use.

| Account category per NIST 2025 | Recovery requirements to know |
|---|---|
| **Not identity-proofed** | Cannot use *repeated identity proofing* as an available path; requires saved/issued recovery codes or recovery contacts per rules |
| **Maximum AAL is AAL2** | Must use **(1)** two recovery codes from **two different methods** among saved/issued/contact; **or (2)** one recovery code plus a **still-bound single-factor authenticator**; **or (3)** repeated identity proofing when already proofed |
| **Capable of AAL3 authentication, proofed at IAL1 or IAL2** | Recovery requirements are the **same as AAL2** under current NIST provisions |
| **Capable of AAL3 authentication, proofed at IAL3** | NIST requires **successful biometric comparison** against biometrics collected during the initial **on-site attended** identity proofing; may also require presenting previously used evidence |

**Do not assume every AAL3 account requires biometrics**. The special matching requirement in the last row applies specifically to **AAL3 combined with IAL3** as described in NIST. When organizations use other frameworks or have biometric data protection obligations, they must check legal obligations, policies, and applicable standards; do not collect biometrics merely because a user forgot a key.

**Example:** an AAL2 account with a saved code and an issued code sent to a registered recovery address can satisfy the **two different methods** branch, if all conditions of each method are met. **Two codes both sent via email** are not two independent methods just because they are two values. If the user still has a bound single-factor authenticator, one recovery code can accompany that authenticator under the separate branch. These are **account recovery** rules, not a statement that each code achieved AAL2 for a sign-in session.

## 7. Secure Recovery Workflow from Request to Re-enrollment

```mermaid
sequenceDiagram
  participant U as Requester
  participant C as Service / CSP
  participant R as Recovery Method
  participant N as Independent Notification Channel
  U->>C: Report loss of all required authenticators
  C->>C: Check account, risk, and IAL/AAL-eligible methods
  C->>R: Issue/verify recovery evidence per policy
  R-->>C: Result: sufficient methods, unexpired, unused
  C->>C: Verify combination; rate limit and prevent reuse
  C-->>U: Allow controlled binding of new authenticator
  U->>C: Bind new authenticator via protected protocol
  C->>C: Verify proof of possession and update binding
  C-->>N: Send recovery and authenticator-change notification
  C-->>U: Instruct to inspect sessions, devices, and backup contacts
```

The detailed workflow should follow these steps:

1. **Receive request via trusted channel.** Do not rely solely on sender address, caller ID, unverified ID photos, or the caller's sense of urgency.
2. **Classify max AAL/IAL and takeover risk.** Check for recent email changes, SIM swaps, odd push prompts, or privilege-granting actions.
3. **Select eligible recovery methods.** Accept only pre-registered evidence or matching-level identity proofing methods; do not alter requirements to match whatever the caller happens to have.
4. **Verify evidence belongs to the right account, is unexpired, unused, and satisfies the combination.** Limit attempts, keep codes out of logs/support, and prevent one code from completing multiple requests.
5. **Finalize recovery outcome and open binding workflow.** Recovery aims only to re-establish control; do not automatically grant all special privileges based on a help ticket.
6. **Bind new authenticator and verify usage.** Verify key/WebAuthn, TOTP app, or device per policy, confirm account match, and perform a real login test.
7. **Suspend/revoke lost authenticators and handle sessions/tokens.** If compromise is suspected, revoke old sessions, reset links, and abusable state; reconcile effective permissions.
8. **Notify and audit.** Alert across valid notification channels and provide instructions to report if the event was not initiated by the account owner.

**Do not automatically sign in with full privileges right after a password change.** Per OWASP guidance, password reset flows should not auto-login users; after recovery, inspect and control old sessions and credentials so attackers cannot continue using previously captured access.

## 8. Helpdesk: The Easiest Point to Deceive When Users Lose All Factors

Attackers may deliberately apply pressure: *“I am an admin, I lost my phone, strip MFA right now because production is down.”* A lenient support workflow turns **changing authentication factors** into a shortcut for account takeover.

| Trick or mistake | Why it is dangerous | Appropriate control |
|---|---|---|
| Caller knows full name, DOB, employee ID | Data may already be leaked, does not prove factor control | Use approved recovery/identity proofing evidence |
| Email from a familiar address requesting MFA change | Email may be hijacked or spoofed | Do not treat a single email as an authorization for high-privilege re-issuance |
| Claiming executive status/emergency | Pressures skipping steps and violating process | Pre-approved exception workflow, RBAC, and auditing |
| Helpdesk immediately binds caller's new passkey | Adversary gains a persistent registered authenticator | Verify recovery **before binding**, send independent notifications |
| Staff asks for OTP/recovery code over the phone | Could steal secret or store it in a ticket | Have user enter directly via trusted UI; log outcome, not code |
| Changing recovery address prior to verification | Diverts code delivery channel to attacker | Protect address changes with appropriate auth and alert old contacts |

For privileged accounts, consider **multi-person approval, time bounds, monitoring, and enhanced verification** based on risk assessment. These controls are **supplementary measures**, not claimed replacements for specific recovery requirements of an applicable standard.

### 8.1. Dedicated State Model for Recovery

```text
NORMAL_AUTH          : User has valid authenticators.
LOSS_REPORTED        : Suspected lost factor reported; suspend when appropriate.
RECOVERY_PENDING     : Checking sufficient recovery evidence; NO privileges granted yet.
RECOVERY_VERIFIED    : Eligible to start binding a new authenticator.
AUTHENTICATOR_BOUND  : New authenticator verified, lifecycle updated.
RECOVERY_CLOSED      : Notified, old sessions handled, audited, and monitored for anomalies.

Must not transition directly from RECOVERY_PENDING to full admin session
just because the user sent an email or a support agent clicked approve.
```

State names are design examples only, not mandatory NIST fields. State transitions must enforce **server-side validation checks**, never trusting client-supplied flags like `recovered=true` or `mfa_disabled=true`.

## 9. Revoking Old Authenticators, Sessions, and Tokens After an Incident

After evidence of device loss or compromise, the goal is not only **getting back in** but also ensuring **an attacker cannot retain access**.

| Object | What needs handling? | Why? |
|---|---|---|
| **Lost/compromised authenticator** | Suspend or disable the credential bound to the account | Prevent old key/token/seed from generating new proofs |
| **Suspected copied OTP seed** | Generate new seed, destroy old seed; don't just move app to new phone | Exposed copy can still generate valid OTPs |
| **WebAuthn key** | Revoke corresponding credential ID/public key on relevant services | Deleting key from device does not revoke credential at RP |
| **Session cookies, access/refresh tokens** | Inspect unfamiliar sessions, revoke/shorten lifetime per risk and system capability | Adversary may hold an existing session even if old MFA is removed |
| **Pending recovery codes/links** | Invalidate after use and retire old abusable codes/paths | Prevent unauthorized re-recovery |
| **Recovery contacts and permissions** | Check email, phone, contacts, roles, trusted devices | Detect changes made by an attacker who occupied the account |

**Suspension** may be temporary and reversible per policy; **revocation/invalidation** renders the credential unusable for authentication. If a user finds their phone again, do not automatically re-enable an authenticator marked compromised just because the phone still powers on. Re-verify control and assess risk before deciding.

### 9.1. Account Recovery Must Include Independent Notification

NIST 2025 requires recovery events to generate notifications to the account holder or designated party. CSPs must support **at least two notification addresses** per account; notifications are sent according to standard rules, including special conditions on **postal addresses for AAL3 recovery**. If there is only one notification channel matching the channel that received an issued recovery code, there is a risk the user will not receive an independent alert—NIST specifies sending postal mail in certain situations.

Notifications should state the type of change, timestamp, action to take when **not initiated by the account owner**, and trusted contact details. Do not send recovery codes, seeds, session secrets, or excessive private data via notification channels.

## 10. Usability and Accessibility During Recovery

A recovery process is only useful if legitimate users **can actually complete it**. Those without smartphones, unable to use biometrics, struggling to transcribe codes, or unable to access support channels must have suitable options without **arbitrarily lowering verification standards**.

| Barrier | Improvement path |
|---|---|
| No smartphone or phone lost | Prepare non-phone backup authenticators, securely stored recovery codes, independent contact channels |
| Cannot hear voice codes | Provide non-audio-dependent methods per policy |
| Hard to enter short codes within time limits | Support copy/paste, autofill, keyboard navigation, screen readers, and clear guidance; retain standard code lifetimes |
| Cannot use a biometric mechanism | For **login**, consider PIN/activation secrets or another sufficient authenticator; **NIST IAL3/AAL3 recovery** has specific rules requiring scoped evaluation of obligations |
| Cannot visit an in-person support desk | Choose recovery methods suited to account and assurance level, supporting remote paths when standards/policies allow |
| Lost all devices while traveling | Provide guidance for contacting official support, verifying via pre-prepared evidence, and incident handling within appropriate timeframes |

Do not require users to disclose medical conditions or share biometric templates just to switch to an accessible interface method. Testing under **WCAG 2.2 Accessible Authentication** must cover **enrollment, login, recovery, and notification**, not just password fields.

**Right balance:** recovery may take longer than everyday login if no trusted evidence remains. Accessibility does not mean every case receives instant access; there must be a **clear, fair, accessible, and secure process**.

## 11. Preparing Before an Incident to Reduce Recovery Needs

NIST encourages users to maintain **at least two distinct authentication methods** and requires CSPs to permit binding multiple authenticators. Preparing backups while the user still has access is usually far easier to govern than re-verifying after everything is lost.

A practical preparation checklist:

1. **Bind a backup method meeting AAL** and test signing in with it, rather than merely noting a device was added.
2. **Reduce common points of failure:** do not keep primary and backup keys in the same bag, do not store all recovery codes on a phone prone to loss, and do not place all passkeys/seeds under one sync account with weak recovery.
3. **Store saved recovery codes properly** if supported by the service; choose a safe place separate from the primary device and easy to locate when needed; never share with helpdesk.
4. **Maintain controllable recovery/notification addresses** and update them via properly authenticated sessions, never through unverified requests.
5. **Know official loss-reporting and support paths.** Stay alert against impersonators proposing “enter a code to disable MFA.”
6. **Periodically review** bound authenticators, sessions, registered devices, and permissions; revoke unused or untrusted ones.

**Two backup methods are not necessarily independent:** SMS, TOTP, and push on one phone can all be lost together; two passkeys synced through the same cloud account may share ecosystem risk. When selecting backups, evaluate **common points of failure**, not just the count of methods shown on screen.

## 12. Runbook for Support and Operations Teams

| Phase | Tasks | Completion criteria |
|---|---|---|
| **1. Intake** | Scope the incident, contact via trusted channel, collect no secrets in tickets | No credential leaks, request logged |
| **2. Protect** | For suspected theft/compromise: suspend factors, inspect sessions and anomalous events | At-risk credentials cannot continue being abused |
| **3. Branch** | Does a bound sufficient authenticator remain or are all factors lost? | Accurately select *backup authentication* or *account recovery* |
| **4. Verify** | Determine max AAL, IAL, eligible recovery evidence; enforce attempt limits | Required combination satisfied prior to new binding |
| **5. Re-issue** | Bind new authenticator, verify proof of control, grant access per policy | New device operational, no unauthorized entry paths |
| **6. Clean state** | Revoke lost factors, suspicious sessions/refresh tokens, old recovery links, unauthorized changes | No known compromised credentials remain |
| **7. Notify** | Send alerts and response path per policy, log secret-free audits | Account owner able to detect fake recoveries |
| **8. Review** | Inspect root cause, resolution time, accessibility friction, and preventive measures | Reduced recurring incidents and weak helpdesk paths |

If the **IdP/verifier suffers a widespread outage**, having a TOTP app still display codes or an intact FIDO key **does not help a remote service verify or issue sessions when the verifier is down**. That is an **authentication infrastructure incident**, requiring a service recovery plan and controlled emergency access—not disabling MFA broadly.

## 13. Secure Recovery Test Matrix

Use only **test accounts and authorized environments**. Tests aim to prove the workflow does not inadvertently become an account takeover vector.

| Test case | Expected result |
|---|---|
| Lost phone, sufficient backup key remains | Sign in with key, revoke exact phone factors, safely re-enroll |
| Lost primary FIDO2 key, sufficient secondary key remains | Use secondary key; do not auto-downgrade to weak SMS |
| Lost all factors, AAL2 account has only **one email code** | Disallow recovery with a lone email code under NIST AAL2 branch |
| AAL2 recovery via **saved code + issued code** (two distinct methods) | Succeeds only when both are valid, right account, unused, and other criteria met |
| AAL2 recovery with one recovery code + bound single-factor authenticator | Verify both components completely per rules |
| AAL3/IAL3 account lacking initial biometric match requirement | Do not claim NIST-compliant recovery using a replacement email code |
| Reusing a previously succeeded saved recovery code | Rejected, old code unusable; new code issued per rules |
| Multiple wrong issued codes entered | Rate limited, no unlimited guessing or silent privilege grant |
| Helpdesk changes recovery email from unverified phone call | Rejected; code channel is not switched to caller |
| Recovery finishes while hijacked session stays active | Risky sessions/credentials detected and revoked per policy |
| User cannot receive one notification channel | Multiple addresses exist, alert rules apply, and fake-event reporting path works |
| System accepts `recovery_success=true` flag from client | Must reject; recovery state verified strictly server-side |
| Same recovery code sent in two concurrent requests | At most one use succeeds per policy; no race yields two outcomes |

**Test evidence** should record method types, decisions, timestamps, and masked reference IDs; never store real recovery codes, session tokens, seeds, or personal ID numbers in reports.

## 14. Scenario Analysis

### Scenario A — Phone Lost, Backup Key Remains

A user loses a smartphone holding TOTP and push. The account already has a **second security key** meeting policy, kept at home.

**Handling:** sign in using the backup key, inspect sessions and authenticators, revoke the app/credentials on the lost phone, register a new device through proper binding, and receive notifications. **No need to jump straight to account recovery** since a valid authentication method remains.

### Scenario B — Admin Key Lost, Support Wants to Send Email OTP

An administrator uses a FIDO2 key satisfying phishing-resistant policy. Their sole key is misplaced; a support agent proposes emailing a code to immediately unlock full access.

**Risk:** the recovery path is weaker than primary login; attackers may deliberately target it. **Handling:** suspend/revoke the lost key as appropriate, execute recovery matching **max AAL/IAL** and internal policy, bind a new compliant key, and only then restore administrative privileges per workflow. **Never claim an email code alone satisfies AAL3.**

### Scenario C — Adversary Hijacks Email and Fakes Loss Report

An account's recovery email has been compromised. The attacker requests an MFA reset, knowing the victim's phone number and some HR data.

**Handling:** do not trust email/caller ID as independent proof; disallow changing recovery addresses prior to verification. Require pre-registered methods satisfying the recovery combination; notify across alternative contact channels, and monitor authenticator and session changes.

### Scenario D — Account Compromised Before Owner Reports Loss

A user regains access through recovery, but discovers an unfamiliar passkey, a new recovery email, and a session from an unknown device.

**Handling:** recovery does not end at signing back in. Inspect all **authenticators, recovery addresses, permissions, sessions, and tokens**; revoke unauthorized credentials, invalidate suspicious sessions, log an incident, notify, and strengthen anti-takeover controls.

## 15. Misconceptions to Avoid

| Misconception | Correct fact to remember |
|---|---|
| “Forgot phone so just turn off MFA for a few minutes” | Requires sufficient backup or policy-compliant recovery; bypassing is a vulnerability |
| “Having SMS, TOTP, and push means three independent backups” | On one phone, all three can be lost together |
| “A newly purchased FIDO2 key works immediately” | Credential must be bound and verified against the exact account before use |
| “Email recovery code equals AAL2/AAL3 MFA” | Recovery is separate; email is not an out-of-band login authenticator per NIST 2025 |
| “One recovery code recovers any account” | Recovery combinations depend on max AAL and IAL, especially for AAL2/AAL3 |
| “AAL3 always mandates biometrics during recovery” | NIST's special biometric matching rule applies to AAL3 **combined with IAL3** |
| “Changing the password alone makes it safe” | Attackers may hold sessions, rogue passkeys, or altered recovery channels |
| “Found the phone, just re-enable immediately” | Device/seed may have been compromised; must evaluate before trusting |
| “Reported loss means instant admin privileges” | Reporting loss to block a factor and restoring privileges are **two separate decisions** |
| “Helpdesk knowing employee name verifies identity” | Common personal data does not replace protected recovery methods |

## 16. Self-Assessment Exercises

### Exercise 1 — Choosing Between Backup and Recovery

An employee loses a phone holding TOTP/push, but has a registered and functioning FIDO2 key. Is this **account recovery** or authenticating with a **backup authenticator**? What should happen after regaining access?

**Guided answer:** use the sufficient backup; revoke factors bound to the lost phone, register a new device via proper workflow, and inspect sessions and recovery channels. No need to invoke recovery if the user can still authenticate per policy.

### Exercise 2 — Why Two Email Codes Do Not Suffice for AAL2

An account has max AAL2 and no remaining authenticators. Helpdesk sends two codes to the same email address and calls them “two recovery factors.” Check against NIST requirements.

**Answer:** the AAL2 recovery branch uses **two codes from two different methods**, or one code plus a still-bound single-factor authenticator, or reproofing if previously proofed. Two codes both from the issued-via-email method do not satisfy **two different methods**.

### Exercise 3 — Lost Key on an AAL3/IAL3 Account

An account was identity-proofed at **IAL3** and can authenticate at **AAL3**. The user loses all keys. An agent suggests just accepting an ID photo over email. Why does this fail NIST 2025?

**Answer:** AAL3/IAL3 requires **biometric comparison against samples captured during the initial on-site attended identity proofing** per NIST; additional evidence may also be required. Emailing ID photos does not satisfy that requirement.

### Exercise 4 — Responding to Device Loss with Suspected Takeover

A user loses their phone; afterward they see emails announcing a new authenticator and unfamiliar login sessions. List at least four items to inspect post-recovery.

**Answer:** bound authenticators, active sessions and tokens, recovery email/phone contacts, access permissions and change history; revoke unauthorized factors or sessions, send alerts, and audit.

### Exercise 5 — Designing Loss Reporting for Users Without MFA

Someone loses their phone and cannot complete AAL2, yet needs to report immediately to block their authenticator. Must they wait until full access is restored before processing the loss report?

**Answer:** no. NIST has a **separate loss-reporting/suspension mechanism** with appropriate verification conditions; reporting loss **grants no account privileges**. Mitigate risk early, then run IAL/AAL recovery to bind new factors.

### Exercise 6 — Advance Preparation

Propose a setup for a frequent business traveler who owns a smartphone but often loses cell signal and finds typing short codes difficult. What reduces lockout risk while preserving assurance?

**Hint:** consider passkeys/WebAuthn with user verification and a suitable independent backup key/device, test accessibility, store recovery codes safely; avoid relying solely on SMS/push. Note that the verifier still needs connectivity to complete remote authentication.

## 17. Access Recovery Implementation Checklist

- [ ] Distinguish **channel loss**, **authenticator loss**, **loss of all factors**, and **suspected account compromise**.
- [ ] Provide a **loss-reporting path to suspend factors** prior to completing full access recovery.
- [ ] Users with sufficient bound backups use backups; avoid unnecessarily triggering recovery.
- [ ] Accounts missing all factors enter **recovery** via IAL/AAL-appropriate methods and combinations.
- [ ] Saved codes have required entropy, are hashed at the verifier, rate-limited, single-use, and replaced after use.
- [ ] Issued codes have channel-based expirations, attempt limits, and go to verified recovery addresses.
- [ ] Recovery contacts and repeated identity proofing are used only when applicable preconditions are met.
- [ ] For AAL2 and AAL3/IAL3, verify **specific recovery rules**, never applying a single email code across all accounts.
- [ ] Helpdesk never collects OTPs/seeds/PINs/recovery codes via tickets or phone; never changes contacts before verification.
- [ ] Binding new devices verifies the right person/device, logs events, and notifies independently.
- [ ] Lost or suspected exposed authenticators are revoked; old sessions/tokens and recovery factors are re-evaluated.
- [ ] Maintain at least two notification addresses and enforce recovery notification rules per applicable standard/policy.
- [ ] Recovery offers accessible paths for people without smartphones or needing assistive tools.
- [ ] Tabletop exercises run for lost phone, lost security key, all lost, fake recovery, and IdP outages on lab accounts.
- [ ] Audit logging, attempt limits, alerts, recovery time tracking, and time-bounded exception management are in place.

## Official References

- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): authenticator loss/damage/revocation, recovery methods, IAL/AAL requirements, and account notifications.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): differences among authenticators, OTP, out-of-band, and secret protection requirements.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1/AAL2/AAL3 and method selection meeting required levels.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): secure reset/recovery design, avoiding auto-login, post-compromise session handling.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): recovery codes, backup factors, replacing authenticators, and avoiding MFA bypass.
- [W3C — WCAG 2.2](https://www.w3.org/TR/WCAG22/): accessibility in authentication and recovery flows.
