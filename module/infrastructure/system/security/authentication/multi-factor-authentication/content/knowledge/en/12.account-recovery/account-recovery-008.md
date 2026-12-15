# Independent Backup Methods and the Risk of Recovery via Compromised Channels

> **Chapter:** Access Recovery  
> **Scope:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — understanding the nature of multi-factor authentication (MFA), related factors, and the assurance level of proving account control. Content is **general security knowledge**, independent of programming languages, operating systems, or identity providers.

## 1. Why Does a Fallback Option Sometimes Become the Weakest Link?

An account is protected by a password and a FIDO2 security key. The owner loses the key. The app shows an option: **“Lost your key? Get a recovery link via email.”** If an attacker already controls the mailbox, they can use that very recovery flow to bind their own authenticator—despite lacking the owner's FIDO2 key.

In another scenario, a user has two ways to receive codes: SMS and a TOTP app. Both live on **one stolen phone**. When the owner loses the phone, two different MFA buttons do not constitute two independent fallback options.

Thus, the design question is not merely **“Is there a Forgot MFA button?”** but:

> **When the primary method becomes unusable, is the backup path truly independent of the cause of access loss, and does it prevent an adversary controlling a weak channel from seizing the account?**

This lesson aims to design backups that help **legitimate users recover access** without turning recovery into a **weaker default login path**.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **bound backup authenticators**, **recovery codes**, **recovery delivery addresses**, **recovery contacts**, **security notifications**, and **identity recovery**.
2. Evaluate independence across devices, accounts, vendors, communication channels, physical storage locations, and support workflows.
3. Analyze why compromised email, phone numbers, sync accounts, or helpdesk can defeat strong MFA.
4. Apply key principles of **NIST SP 800-63B-4 (2025 edition)** for recovery methods and AAL cases.
5. Design recovery workflows with appropriate evidence, rejecting codes from destinations newly altered by an attacker.
6. Govern new authenticator binding, old revocation, issued sessions/tokens, and independent post-recovery notifications.
7. Write test scenarios to uncover bypasses and common-dependency bugs.
8. Balance security, privacy, accessibility, and operations when users lose devices.

## 2. Five Objects Easily Confused

| Object | Role | Example | What must not be inferred |
|---|---|---|---|
| **Bound backup authenticator** | Used during **normal authentication** when primary method is unavailable | Second security key; passkey on separate device | Having two registered entries means two independent failure points |
| **Saved recovery code** | **Pre-issued** secret stored by user to participate in recovery | Printed codes stored separately | Any single code always suffices to recover an AAL2 account |
| **Issued recovery code** | Code issued **on demand during recovery** to an established recovery address | Code sent via email, SMS, voice, or postal mail | The receiving inbox or number surely belongs to the rightful person |
| **Recovery contact** | Trusted contact receiving codes/coordinating recovery workflow | Registered family member or support person | Contact can arbitrarily drop MFA or prove owner's identity alone |
| **Notification address** | Destination for alerts so owner detects suspicious changes | Secondary email, alternate number, postal address | Receiving an alert equals proving recovery authority |

Beyond these five, **repeated identity proofing** is a recovery path for accounts previously identity-verified within standard scope, distinct from entering OTPs.

### 2.1. Authentication Differs from Account Recovery

Per NIST SP 800-63B-4, **account recovery** occurs when the account owner no longer controls authenticators needed to authenticate at the **desired AAL**. Upon satisfying recovery, they can **bind new authenticators**.

Conversely, if the owner forgets a password yet can still use one or more other authenticators to authenticate appropriately, changing the password can be **binding a new authenticator**, not recovery under NIST's definition.

Account recovery is used infrequently, can take time, and demands more checks than routine login. **Never collapse it into an “MFA bypass” button just to cut support call volume.**

### 2.2. Is a Recovery Code an MFA Factor?

A recovery code is **evidence within a distinctly defined recovery workflow**. It does not inherently carry the full AAL of the lost MFA method; nor should it be treated as **TOTP, a passkey, or a normal MFA login** merely because it is a long character string.

A system may use recovery codes to help a user bind a new key and re-authenticate. Yet letting someone holding **a single recovery code** access all sensitive data without further checks may fail AAL2 recovery procedures and organizational policy.

## 3. “Independence” Must Be Assessed by Failure Points, Not Login-Button Count

Two distinct ideas exist:

- **Factor-category independence:** a password is knowledge; a security key is possession. Two passwords still belong to one factor category.
- **Recovery-path independence:** when the primary factor is lost or compromised, is the backup lost/compromised for the **same reason**?

Two factors from different categories form MFA, yet the backup option may still suffer **common-mode failure**. For instance, both account password and TOTP seed reside in the same password manager; compromising the manager account impacts both.

### 3.1. Independence Assessment Matrix

| Axis | Question to answer | Two options appearing independent yet not |
|---|---|---|
| **Physical device** | Lost together if one machine breaks/is stolen? | Passkey and TOTP on a single phone only |
| **Secret/credential** | Sharing same seed, key, or secret store? | Two TOTP apps importing the **same seed** |
| **Recovery account** | Sharing one email, Apple/Google account, or password manager? | Synced passkey and recovery codes inside the same compromised vault |
| **Communication channel** | Sharing one number, SIM, email forwarding, or receiving device? | SMS and voice to the same SIM-swapped number |
| **Verification infrastructure** | Does verifier/IdP still run if provider fails? | TOTP and push both requiring the same downed IdP |
| **Storage location** | Lost simultaneously to theft, fire, flood, lost luggage? | Two security keys in the same wallet |
| **People/processes** | Can the same support staff reset both? | Helpdesk able to strip all MFA with personal data alone |
| **Modification authority** | Can one compromised channel alter another recovery address? | Hijacked email used to confirm switching phone number to attacker's SIM |

**“Absolute independence” is unnecessary.** The goal is eliminating major **common-mode failures** within the threat model and documenting residual risk.

### 3.2. Run the “Lose One Component” Test

Test each assumption and check what valid path remains:

- Lost phone: is there a security key kept elsewhere?
- Cannot open primary email: does recovery depend on **that exact email**?
- SIM ported out: does the system still accept SMS to verify authenticator-change requests?
- Passkey sync account hijacked: is there an independent recovery path outside the sync provider?
- MFA provider suffers outage: can the verifier authenticate backups while the IdP is down?
- Support agent deceived: does policy block using one phone call to wipe all factors?

If the answer is “every path goes through the exact lost or compromised component,” the plan is not yet a meaningful backup.

### 3.3. Common Dependency Diagram

~~~mermaid
flowchart TB
    U["User"] --> P["Primary key/passkey on phone"]
    U --> T["Backup TOTP app on same phone"]
    U --> E["Recovery email logged in on phone"]
    P --> D["Phone lost/compromised"]
    T --> D
    E --> D
    D --> R["No independent path left; may lose both codes and recovery channel"]
    U --> K["Separate backup key stored elsewhere"]
    U --> C["Saved recovery codes stored offline separately"]
    K --> S["Backup path with distinct failure point"]
    C --> S
~~~

The diagram **does not assert** that using a phone for multiple roles is always wrong. It shows you must evaluate the fallout when **one device or account** is lost/compromised and verify backups remain genuinely usable.

## 4. Attack Vector: Recovery via a Compromised Channel

### 4.1. Compromised Recovery Mailbox

~~~text
Service account:
  Primary login: password + FIDO2 key
  Recovery: one-time link via email

Assumption:
  Attacker already compromised recovery email.

Risk:
  Attacker requests recovery;
  receives link in compromised email;
  replaces or adds their own authenticator.

Failure point:
  Recovery path relies on a weaker channel than primary login.
~~~

This is a **risk model**, not attack instructions. Email compromise can stem from password leaks, active mail sessions on a lost device, auto-forwarding rules, or compromise of the email provider's own recovery mechanism.

**Never treat “sent to a long-verified email” as proof the rightful user is receiving it.** An address may remain syntactically intact while control changed hands. For high-assurance recovery flows, **one email code does not satisfy all requirements**.

### 4.2. SIM Swap or Unauthorized Port-Out

Attackers seize control of SMS/voice OTP numbers via SIM swaps, eSIM transfers, or subscriber takeovers. When a system permits recovery using only a **code sent to the swapped old number**, codes are validly generated and single-use yet reach the wrong person.

Core mitigations:

- Treat PSTN numbers as endpoints whose **ownership/control can change**.
- Evaluate SIM-change, number-porting, unfamiliar-device, and account risk signals.
- Never automatically switch authenticators to a new number merely because the requester proved code receipt at that number.
- Provide alternative recovery paths not reliant on the at-risk number.
- If SIM hijacking is suspected, **stop sending more recovery codes to that exact number** as sole verification.

### 4.3. Compromised Sync Account or Password Manager

A user keeps synced passkeys, TOTP codes, and recovery codes all inside **one cloud account vault**. Convenience lowers single-device loss risk, yet creates a **common dependency on the sync account and its recovery flow**.

Ask:

1. Who can restore the vault onto a new device?
2. How are keys encrypted and governed inside the sync system?
3. Are copies of recovery codes/seeds stored independently?
4. If the sync account is compromised, can the user revoke credentials at the origin service?
5. Do offline backups exist and work without signing into the compromised cloud vault?

**Do not assume all syncable passkeys are easy to steal**; examine the actual protection model. Yet also never call two items “independent” when they are **two entries inside the same hijacked vault**.

### 4.4. Deceived Helpdesk and Trusted Contacts

A call impersonating the owner or manager can apply pressure: “I lost both phone and email, turn off MFA now.” If helpdesk asks only name, DOB, department, or secret questions, that data may be public or leaked.

**Recovery contacts** can also lose email/phone access, get tricked into forwarding codes, or have conflicts of interest. Maintain pre-registered workflows, limit contact privileges, monitor, and plan for when the contact itself is compromised.

### 4.5. Recovery Notifications Sent to the Exact Compromised Channel

Suppose recovery codes go to a compromised email; upon success, the system also sends “MFA changed” alerts solely to **that exact email**. The attacker deletes the alert and the real owner remains oblivious.

**Recovery proof delivery channels** and **fraud-detection alert channels** must be treated as distinct functions, preferring independent paths where feasible. Notifying a phone/email **newly entered by the requester** is not proof the prior account owner was alerted.

## 5. Bound Backup Authenticators: Prevention Before Recovery

NIST SP 800-63B-4 encourages users to maintain **at least two distinct authentication methods** and requires CSPs to support binding multiple authenticators to an account. This reduces how often true account recovery is needed.

### 5.1. Selection Examples

| Primary method | Suggested backup | Where is independence? | Limits to inspect |
|---|---|---|---|
| Passkey on phone | Separate FIDO2 key stored safely | Different device, potentially different sync account | Both may still need the same RP/IdP to verify |
| Security key on keychain | Second security key at separate site | Physically separate and stored apart | Same firmware/vendor flaw could be a shared dependency |
| Password + TOTP on device A | Independent crypto authenticator on device B | Different device/secret | Must meet action's AAL/phishing-resistance |
| Push MFA on phone | Pre-bound TOTP/key, verifier still up | Can be independent of push gateway | If IdP/verification API crashes, fallback may fail |
| Synced passkey | Independent security key stored apart | Not wholly reliant on cloud sync recovery | Need real login test and policy check |
| No smartphone owned | Compliant hardware key/token and alternate backup | Independent of personal phone number | Must address accessibility and issuance costs |

### 5.2. When to Bind Backups?

**Before trouble hits**, while the user still holds valid authenticators. Adding an authenticator is a sensitive security event; never allow someone knowing only a password to enroll a new device merely by clicking “I lost MFA.”

Per NIST, when adding an authenticator post-enrollment, the CSP must require authentication at the **lesser of two levels**: the account's highest existing AAL and the new authenticator's highest intended AAL. The CSP must send an alert independent of the binding transaction.

A safe sequence:

1. User authenticates strongly enough to **add a new authenticator**.
2. System checks permitted usage type/scope and requester authority.
3. New credential is generated/enrolled over a protected channel.
4. User **tests authenticating with the new authenticator**.
5. System records binding, emits alerts, and lets user inspect their method list.
6. User stores backup method at a **location separate from primary failure point**.
7. Rapid revocation exists if backup is lost or used by someone else.

### 5.3. Two Copies Are Not Automatically Two Independent Authenticators

Two phones importing one **TOTP seed** produce identical codes. Losing/exposing the seed is a shared risk. Two apps fetching the same credential from one cloud vault likewise do not create two independent secret-layer protections.

Meanwhile, two security keys holding **independent private keys/credentials** provide better redundancy against losing one key, if enrolled and stored separately. Degree of independence still depends on manufacturer, firmware, and verification infrastructure.

**Enrolling multiple methods does not automatically raise AAL.** A session's AAL still depends on the actual evidence presented during that authentication.

## 6. Saved Recovery Codes: A Backup Secret Kept Apart

**Saved recovery codes** are pre-issued by the CSP for users to safeguard and present during recovery. They are **not rolling six-digit TOTP codes**.

Per NIST SP 800-63B-4:

- Codes must hold at least **64 bits of randomness** from an approved generator.
- Codes should be kept **offline**, e.g., printed or written down and safely stored.
- CSPs must store codes as **hashes using an approved one-way function**, not plaintext for re-display.
- Verifiers must **rate limit failed attempts** per applicable clauses.
- Once used, a code must be **invalidated**, and the CSP must **issue a new saved recovery code**.
- Issuing replacement codes also triggers **recovery notification** rules per standard.

### 6.1. Keeping Codes Truly Independent

**Good pattern:** primary account uses a phone passkey, while recovery codes are printed and locked elsewhere. If the phone is lost, the codes are not lost with it.

**Common-failure pattern:** recovery codes screenshotted and stored solely in the same phone's photo library; or saved in a password manager whose recovery **relies on the exact compromised email**.

Storing in a password manager is not always wrong; assess encryption, governing account, devices, and recoverability. What matters is that **retrieval still works and remains trustworthy when primary channels are lost or compromised**.

**Never send real saved recovery codes in chat/tickets**, paste into demo screenshots, or log them. Users may need guidance on storage, retrieval after device loss, and destroying old codes after use.

### 6.2. A Recovery Code Alone Does Not Suffice for AAL2

Suppose someone holds **one saved recovery code** and no other authenticators. For accounts with maximum AAL2, NIST mandates an **approved recovery combination**, not simply one saved code granting full recovery. Section 9 details exact conditions.

## 7. Issued Recovery Codes: Delivery Channels Can Change Hands

**Issued recovery codes** are generated upon recovery request and sent to a **registered, procedure-verified recovery address** (email, SMS/voice number, or postal address).

NIST SP 800-63B-4 requires:

- Codes have at least **six random decimal digits** or equivalent from an approved generator.
- Verifiers must enforce **throttling**.
- Channel-specific max lifetimes: **10 minutes for SMS/voice**, **24 hours for email**; postal mail has separate longer bounds by geography and standard rules.
- Any new recovery address not established via identity proofing must be **verified prior to setup**.
- CSPs must allow users to maintain **at least two recovery addresses**.

**Important note:** NIST **prohibits using email as an out-of-band login authenticator**; however, email can **deliver issued recovery codes** in an account recovery workflow. These are two distinct purposes and not interchangeable.

### 7.1. Delivery Channels Are Not Sole Proof of Account Ownership

A code reaching a hijacked email or ported SIM can be validly entered before expiry. That only proves the entrant can **receive codes on that channel**, not necessarily that they are the registered account owner.

When designing recovery:

- Use only **pre-established, verified addresses** per policy; never accept an arbitrary new address mid-flow and send a code there to “prove ownership.”
- Check signals indicating address control may have shifted.
- Require **second evidence from a different recovery method** or another bound authenticator per level rules.
- Never let one compromised channel **receive codes**, **alter other addresses**, and **receive sole alerts** without independent checks.
- Enforce attempt/send limits, expirations, anti-replay, and audits.

### 7.2. Are “Two Codes Sent Two Places” Truly Independent per NIST?

Suppose AAL2 requires **two recovery codes from two different methods**. The user receives:

- First code via primary email.
- Second code via SMS.

Both are **issued recovery codes**. Despite distinct delivery channels, they are **not two different methods under NIST's taxonomy** (saved, issued, recovery contact).

A compliant combination under this option could be **saved code + issued code**, or **issued code + recovery contact code**, if all other criteria hold. NIST's other recovery option is **one recovery code + one bound single-factor authenticator**.

This is a crucial distinction between **technical channel separation** and **satisfying normative recovery method definitions**. Both matter; do not merely count total messages.

## 8. Recovery Contacts and Repeated Identity Proofing

### 8.1. Recovery Contacts Assist; They Are Not “Account Admins”

NIST recognizes **recovery contacts** as a method class. CSPs may let users register one or more trusted contact addresses to receive issued recovery codes and relay them to the user.

Checks required:

1. Contact was **pre-linked by the user** properly, not a caller claiming acquaintance.
2. Contact has **reliable communication**, not wholly reliant on the lost account.
3. CSP lets the user **view and manage the contact list**.
4. Changing contacts is sensitive, never approvable solely by the attacker-added new contact.
5. Contacts gain no right to reset passwords, add authenticators, or transfer assets merely by being listed.
6. Fallbacks exist if a contact is unresponsive, unreachable, or compromised themselves.

NIST allows extended validity for codes routed through recovery contacts under specific conditions so they can relay codes to the subscriber. **Do not treat longer lifetimes as a reason to drop attempt limits or allow bulk sending.**

### 8.2. Repeated Identity Proofing

For accounts previously identity-proofed at an appropriate level, one recovery route can be **repeating necessary identity verification steps** and confirming the requester matches the prior identity.

This differs from:

- Asking birth date, mother's name, or online-discoverable addresses.
- Having a coworker say “I know this person.”
- Sending codes to a new inbox just typed by the requester.

Identity reproofing requires **pre-established data/processes**, aligned with IAL benchmarks, privacy, retention, and evidence verification. **Never “reproof” an account that never underwent identity proofing** by inventing a document file post-incident.

### 8.3. Helpdesk Controls

If an organization supports staff-assisted recovery:

- Use **documented, audited procedures**, not gut feelings.
- Never use easily known personal facts like DOB or employee ID as sole proof.
- Limit who can open recovery, approve by risk, and segregate duties when appropriate.
- Never let support read or export TOTP seeds, private keys, or active recovery codes.
- Record case ID, satisfied criteria, decision makers, and added/revoked authenticators.
- Send alerts over pre-linked independent addresses per standard.
- For privileged accounts, consider heightened checks, cooling-off periods, and post-recovery transaction monitoring.

These are **recovery governance controls**, not an endorsement of phone calls substituting for MFA.

## 9. Recovery Conditions per NIST SP 800-63B-4

NIST SP 800-63B-4 (July 2025) bases requirements on **IAL** and the **highest AAL the account can use**. The table summarizes policy concepts and **does not replace normative standard text**.

| Case | Primary recovery requirement / condition |
|---|---|
| **Unproofed account** | Use saved recovery codes, issued recovery codes, or recovery contacts per policy; **no reproofing** if never proofed |
| **Account max AAL2** | One of three: **(1)** two recovery codes from **two different methods** among saved/issued/recovery contacts; **(2)** one recovery code from that set **plus** auth via a bound single-factor authenticator; **(3)** repeated identity proofing if proofed |
| **Account capable of AAL3, proofed IAL1 or IAL2** | Recovery requirements **same as AAL2** per applicable clauses |
| **Account capable of AAL3, proofed IAL3** | Must perform **biometric comparison** against biometrics captured during the initial **on-site attended** proofing session per NIST SP 800-63A; may also require original evidence presentation |

**Never oversimplify to “AAL3 just needs two codes”**: conditions also depend on **proofed IAL**. Conversely, do not claim every AAL3 account mandates IAL3 recovery if not proofed at IAL3.

### 9.1. What Does Completed Recovery Mean?

Successful recovery enables **binding a new authenticator** to the account. Only afterward can **normal authentication** occur at the target AAL.

Never elevate a password-only session to AAL2/AAL3 merely due to a recovery event. Track:

- Recovery state/decision.
- Newly bound and verified credentials.
- Which old authenticators were revoked.
- Sessions issued after an **actual authentication event**.
- Post-recovery restrictions per risk policy.

### 9.2. Reporting Compromise Can Be Simpler Than Recovery — Yet Grants No Login Access

NIST permits offering a way for account owners to **report lost or suspected compromised authenticators**, where a backup password/physical authenticator can suffice for **reporting** per rules. This **does not equate** to sufficient proof for restoring full AAL2 access.

Separate **“Report loss to suspend factor”** from **“Prove recovery rights to bind new factor / sign in.”** Swift defensive action can occur on suspected leaks without automatically letting the reporter swap authenticators.

## 10. Secure Recovery Workflow When a Channel Is Compromised

A viable workflow needs **two branches**: user retains another eligible method vs. user lost all required methods.

~~~mermaid
flowchart TD
    A["User requests help for lost MFA"] --> B["Identify incident type: lost / broken / suspected takeover"]
    B --> C{"Another eligible bound authenticator exists?"}
    C -->|Yes| D["Authenticate via backup; protect binding action"]
    C -->|No| E["Enter account recovery per IAL/AAL"]
    E --> F["Map potentially compromised channels/secrets"]
    F --> G{"Sufficient recovery proof from still-trusted paths?"}
    G -->|No| H["Deny access; investigate / supervised support"]
    G -->|Yes| I["Check risk and confirm valid recovery"]
    D --> J["Bind new authenticator, test usage"]
    I --> J
    J --> K["Revoke lost/compromised factors, review sessions/tokens"]
    K --> L["Notify independently via existing addresses"]
    L --> M["Audit, monitor anomalies, and finalize"]
~~~

### 10.1. Invariants to Preserve

1. **A suspected compromised channel must not be sole proof** for re-provisioning when policy demands multiple pieces of evidence.
2. **An address newly added by the requester** never suffices alone to verify recovery rights for an old account.
3. **Each recovery request has an ID, expiration, state, attempt count, and accountable party.**
4. **Never reuse recovery codes** once accepted; prevent replay and multi-node races.
5. **Never arbitrarily reset failure counters** via resend, channel switch, or opening another tab.
6. **Never skip binding policies** just because recovery opened; verify the new credential meets requirements.
7. **Never raise a session's AAL** merely from a successful recovery state.
8. **Never leave compromised factors active longer than needed** just to spare user friction.
9. **Never equate a sent alert with an alert read by the rightful owner**.
10. **Never assume revoking an authenticator auto-revokes previously issued sessions/access tokens**.

### 10.2. Three Distinct Outcomes to Surface to Operators

~~~text
RECOVERY_VERIFIED:
  Sufficient recovery proof met per policy.
  Does not automatically yield a target-AAL session.

RECOVERY_REJECTED:
  Evidence failed, expired, wrong method, or unacceptable risk.

RECOVERY_PENDING_REVIEW:
  Cannot conclude reliably yet; needs extra matching or approved support.
  NEVER convert this state into "authenticated."
~~~

These are **illustrative state specifications**, not a mandatory NIST API.

### 10.3. If a Delivery Channel Is Truly Compromised

Suppose recovery email is controlled by an attacker:

- Flag that email as **suspected compromised**; disallow as sole independent proof.
- Check remaining usable authenticators, offline saved codes, other contacts, and identity reproofing (if applicable).
- Demand evidence matching account AAL/IAL and risk.
- If insufficient, **withhold new credentials** and move to supervised support.
- Once the rightful user is verified, secure/swap the email channel, bind new authenticators, and revoke methods an attacker might hold.
- Audit **sessions, refresh tokens, access tokens, recovery addresses, forwarding rules, and permission changes** during the suspected compromise window.

Recovering the mailbox itself rests with the email provider; the service CSP must **not assume** the inbox becomes trustworthy again just because the owner changed their email password.

## 11. Security Notifications: Never Route to a Single Point of Failure

NIST SP 800-63B-4 requires account recovery to **generate a notification** to the subscriber or designated party. For adding authenticators, notifications must be **independent of the binding transaction**.

Notification address requirements include:

- CSPs must support **at least two notification addresses** per account.
- Address types may include email, SMS/voice, push, or postal mail.
- Alerts go to addresses per NIST rules, including **special postal mail conditions**, particularly for AAL3 recovery or when the remaining channel coincides with the issued recovery code's address.
- Notifications must state how recipients can **dispute/report transactions they did not initiate**.

### 11.1. What Useful Notifications Should Contain

~~~text
[SERVICE] A request was made to recover access to your account.
Timestamp: [time].
Action: adding a new authentication method following recovery.

If you did not make this request:
  - Visit the official app/website using the address you already know.
  - Use the incident reporting feature or contact official support.
  - Never share verification or recovery codes with anyone claiming to be support.

No seeds, recovery codes, private keys, or secret links inside notifications.
~~~

**Never replace an independent notice with an email sent solely to the new address just typed by the recovery requester.** That lets an attacker both generate proof and intercept the alert.

### 11.2. Notifications Are Not Verification of Recovery Authority

Notifications aid fraud detection, never proving the owner acted. An email marked `delivered` does not mean the rightful person read it. Complete **recovery checks prior** to granting new bindings, while maintaining a dispute-handling channel.

## 12. Revoking Factors, Sessions, and Privileges Post-Recovery

When recovery succeeds or compromise is found, distinguish three objects:

| Action | Effect | What it **does NOT automatically do** |
|---|---|---|
| **Revoke authenticator** | Old seed, passkey/key, or OTP number unusable for **new logins** | Does not cancel already-issued session cookies/tokens by default |
| **Revoke session** | Stops accepting selected sessions | Does not delete an exposed TOTP seed |
| **Revoke refresh/access tokens or grants** | Blocks/bounds API rights per token mechanics | Does not alter authenticator bindings |
| **Change recovery address** | Updates future code/alert destination per policy | Does not cut old channel's access to previously delivered data |
| **Temporarily lock account** | Curbs risky actions while rightful owner is unclear | Does not replace controlled verification and recovery |

Example: a stolen phone holds passkey, TOTP, and app sessions. Removing only the passkey prevents new key-based logins, yet device sessions/refresh tokens still need revocation review. Logging out sessions blocks old sessions, yet an attacker holding the TOTP seed can retry later.

### 12.1. When to Revoke Broadly?

- Evidence of **session hijacking or authenticator compromise**: consider revoking related sessions/tokens, restricting sensitive actions, and re-binding methods.
- Losing one PIN-protected hardware key with no signs of misuse: still revoke the lost key, while session revocation scope can follow risk assessment.
- **SIM swap**: stop trusting the hijacked number channel, audit related OTP events and transactions.
- **Abused recovery**: revoke attacker-added credentials, kill related sessions/tokens, investigate email/phone/contact edits.

No single “delete everything” command replaces pinpointing **which paths the attacker still controls**.

## 13. Risk-Tiered and Accessibility-Aligned Policies

The examples below are a **design suggestion matrix**, not NIST mandates across all sectors.

| Account / scenario | Recommended advance backup | Workflow if all factors lost | Special attention |
|---|---|---|---|
| Ordinary personal account | Second authenticator and separately stored saved codes | Recovery per actual AAL/IAL | Do not lock everyone onto a single smartphone/number |
| Sensitive personal data | Favor phishing-resistant methods and distinct-failure-point backups | Adequate recovery proof, check compromised channels | Protect sessions and alerts |
| IAM/IdP administrators | Multiple independent hardware keys kept in separate places | Strict workflow, monitoring, and appropriate approvals | Never let helpdesk password-only swap keys |
| User without smartphone | Compatible key/token or sufficient-assurance solution | Pre-built accessible recovery | Avoid mandating SMS/biometrics as sole choice |
| Device lost while traveling | Differently located backup or reasonably stored offline codes | Do not blindly trust email/SIM on same lost phone | Check common failure points |
| Suspected compromised recovery channel | Pre-established independent channels and methods | Suspend suspected channel, use other proof | Never send codes to arbitrary new addresses |
| Org suffers IdP/MFA outage | Emergency admin path with distinct dependencies | Dedicated infra recovery runbook | Backup authenticators still need verifier/IdP running |

### 13.1. Never Trade Accessibility for a Default Bypass

Users unable to use biometrics, lacking phones, visually impaired, or with poor connectivity need alternative methods meeting required assurance. Public services should never force users to maintain expensive hardware as the sole way not to lose their accounts.

Yet **never solve usability friction with an easily guessed secret question**. Design recovery early, offer support, explain waiting periods clearly, and show status without leaking sensitive details.

## 14. Acceptance Test Suite: Hunting Paths Through Compromised Channels

All testing must use **authorized** accounts/addresses/devices and mock secrets in a test environment. Never hijack real people's mailboxes, SIMs, or accounts.

| Code | Scenario | Expected result |
|---|---|---|
| T01 | Lost primary phone, other bound security key remains | Can sign in if AAL met; no recovery needed if method remains compliant |
| T02 | Two TOTP apps import same seed | Identified as **same secret**, not two independent recovery paths |
| T03 | Backup key kept in same wallet as primary key | Common failure noted in risk assessment |
| T04 | Recovery codes stored solely on newly lost phone | Backup found unusable |
| T05 | Valid use of saved recovery code | Code invalidated once; new saved code issued per NIST |
| T06 | Resubmit consumed saved code | Rejected, even on another node |
| T07 | Guess multiple saved/issued codes | Throttled by account and policy |
| T08 | Issued code goes to registered email flagged compromised | Not auto-accepted as sufficient sole recovery proof |
| T09 | Issued code goes to **newly typed address** | Never auto-set/accept recovery address unverified by workflow |
| T10 | SMS recovery code past 10 minutes | Rejected per NIST |
| T11 | Email recovery code past 24 hours | Rejected per NIST |
| T12 | Two issued codes across SMS and email for AAL2 account | Not counted as **two distinct recovery method types** under NIST two-code option |
| T13 | Saved code + issued code with related conditions | Can satisfy two-method recovery option at AAL2 |
| T14 | One recovery code + one bound single-factor authenticator | Can satisfy AAL2 option after verifying each piece |
| T15 | Unproofed account requests reproofing | Rejected as NIST recovery option for unproofed accounts |
| T16 | AAL3 account proofed at IAL3 | Enforces specific biometric comparison requirement pre-recovery |
| T17 | Holder of recovery email tries adding new phone and recovery contact | Blocks changing those channels solely from at-risk email |
| T18 | Helpdesk given only name/DOB | Cannot remove MFA and bind new key |
| T19 | Unauthorized removal/change of recovery contact | Requires adequate auth, audit, and notification |
| T20 | Recovery succeeds and adds new authenticator | New credential verified; new binding recorded |
| T21 | Old authenticator revoked post-incident | Unusable for new logins |
| T22 | Old session/token left on lost device | Separate revocation scope checked, not assuming removing factor suffices |
| T23 | Alert sent only to compromised email | **Fails independent alert channel design**; use alternate path per policy |
| T24 | User reports “I did not perform recovery” | Blocking, investigation, restoration, and evidence preservation workflow runs |
| T25 | Two concurrent recovery requests use same code | At most one consumes code successfully |
| T26 | Resend recovery code after multiple failed entries | Attempt budget not reset improperly |
| T27 | Legitimate user without smartphone/biometrics | Viable, sufficient-assurance, accessible recovery option exists |
| T28 | Sign in at AAL1 post-recovery then access AAL2 action | No auto-elevation; policy-compliant auth event required |
| T29 | MFA/IdP provider unavailable | Cannot use recovery code as an “offline login session” without working verifier |
| T30 | Inspect logs and tickets | Zero plaintext recovery codes, seeds, private keys, tokens, or excess PII |

### 14.1. Testing Common Dependency Paths

Beyond happy-path code tests, QA teams should intentionally **kill one dependency** in a simulated setup:

~~~text
Test R1 — Lose same phone:
  Primary: device passkey.
  Backup: TOTP app on same phone.
  Expected: both recognized lost; only an independent option counts as real backup.

Test R2 — Untrusted recovery email:
  Flag email as compromised.
  Expected: refuse privileges solely from that email's code/link.

Test R3 — Parallel recovery requests:
  Same saved code, two verifier instances.
  Expected: atomic code consumption; no two recoveries succeed.

Test R4 — Notification and recovery share channel:
  Code sent over recently SIM-swapped SMS.
  Expected: do not treat SMS alert to that number as reliable fraud detection.

Test R5 — Post-compromise credential revocation:
  Old TOTP seed revoked, yet old session lingers.
  Expected: detect and handle sessions/tokens separately by risk level.
~~~

The goal is proving **backups truly exist when the primary fails**, while **preventing someone controlling one hijacked channel from bypassing remaining controls**.

## 15. Practical Scenarios and Self-Check Questions

### Scenario A — Primary Key Lost, Recovery Codes in Same Bag

An employee had two security keys and a printed saved recovery code sheet. All three were inside one stolen laptop bag.

**Assessment:** three physical items yet **one physical failure point**. Prepare an independent backup method stored elsewhere under control. If theft is suspected, revoke lost credentials and inspect existing sessions/tokens.

### Scenario B — Email Compromised, Owner Retains Backup Key

User suspects mailbox hijack and lost primary phone, yet keeps a registered backup security key for the service.

**Assessment:** prioritize using the **independently bound authenticator** to authenticate and secure the account. Concurrently remediate email, recovery addresses, alerts, and suspicious sessions. Never choose recovery via the compromised email when safer paths exist.

### Scenario C — Two Codes Sent via Email and SMS

A dev team claims “two codes = two recovery factors.” Both codes are generated and sent as **issued recovery codes**.

**Assessment:** technically email/SMS have differing risk profiles, yet under **NIST's AAL2 recovery classification**, these two codes **do not belong to two distinct recovery methods**. Select an eligible combination or appropriate reproofing path.

### Scenario D — Customer Suffers SIM Swap and Calls Support to Change Number

Someone claiming ownership says they lost old-number SMS and asks for codes on a new number. They know the password and several personal details.

**Assessment:** new numbers require verification if configured, yet receiving a code at a new number **does not verify authority to change authenticators**. If old SMS is compromised, run independent policy recovery without helpdesk waiving checks because the caller “seems knowledgeable.”

### Scenario E — Lost Passkey Yet Retains Logged-In Session

User lost the passkey device yet holds an active web session on another machine. The app permits adding a new passkey immediately based solely on that cookie.

**Assessment:** sessions may be stolen; adding authenticators is sensitive. Require **reauthentication or an appropriate recovery flow** before binding, never treating an active cookie as sole proof that the rightful owner requests a key change.

### Applied Exercise

A service has three groups: customers, support staff, and identity admins. It supports passkeys, TOTP, SMS/voice, saved recovery codes, issued recovery codes, recovery contacts, and helpdesk. Do the following:

1. Tabulate **login** methods vs. **recovery** methods without mixing them.
2. Draw dependency graphs of each method across device, email, SIM, cloud sync, verifier/IdP, support agent, and code storage.
3. Select at least one independent backup authenticator for identity admins.
4. Propose saved code issuance and safe offline storage guidance.
5. Design a workflow when **both email and phone are suspected compromised**.
6. Draft an AAL2 recovery policy compliant with NIST evidence options.
7. Detail changes needed when an AAL3 account was identity-proofed at IAL3.
8. Specify who may alter recovery addresses/contacts and pre-change auth requirements.
9. Draft a recovery alert delivered independently of the transaction.
10. Show how to block one recovery code from succeeding concurrently on two nodes.
11. Plan authenticator, session, and token revocation upon detecting unauthorized recovery.
12. Walk through a case where a user without a smartphone still has a valid path without disabling MFA.

**Passing criteria:** explain “failure-point independence,” distinguish recovery codes from active authenticators, spot compromised channels, differentiate AAL/IAL recovery combinations, and prove notifications, binding, revocation, and tests leave no attacker shortcuts.

## 16. Summary and References

A strong backup strategy must be both **ready when the primary device fails** and **immune to takeover by the same attack vector that compromised the primary channel**. Therefore, never evaluate merely by the count of on-screen options.

Four points to remember:

1. **Separate login from recovery.** Bound backup authenticators authenticate; codes/contacts/reproofing belong to dedicated account recovery workflows.
2. **Assess common points of failure.** Two tools on one device, one seed, or one cloud account are not two independent paths.
3. **Never trust a compromised channel.** Hijacked email, phone, cloud sync, or deceived helpdesk must not become sufficient proof to swap all MFA.
4. **Finishing recovery is not the end.** Bind and test new authenticators, revoke lost factors, review sessions/tokens, notify independently, and monitor anomalies.

**Official references:**

- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): backup authenticators, recovery codes, recovery contacts, AAL/IAL evidence, binding, invalidation, and notifications.
- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OTP, OOB, expirations, throttling, and PSTN/email constraints.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL tiers and authentication evidence rules.
- [NIST SP 800-63A-4 — Identity Proofing and Enrollment](https://pages.nist.gov/800-63-4/sp800-63a.html): IAL tiers and proofing requirements usable in appropriate recovery workflows.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): backup methods, anti-downgrade during factor swaps, and recovery risks.
- [OWASP — Web Security Testing Guide: Multi-Factor Authentication](https://wstg.owasp.org/latest/08-Authentication/10-Multi-Factor_Authentication/): testing recovery codes, anti-reuse, and MFA reset workflows.
