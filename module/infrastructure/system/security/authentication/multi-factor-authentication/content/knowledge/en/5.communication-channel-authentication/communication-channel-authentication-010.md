# Choosing Fallback Methods When SMS, Email, or Push Is Unavailable

## 1. Scenarios and learning objectives

One user is traveling in an area without cellular coverage and cannot receive SMS. Another has lost access to their mailbox. A third employee still has Internet on their computer, but the authenticator app does not receive push notifications. All three say they *cannot receive verification codes*, yet **their root causes and appropriate fallback methods are completely different**.

In multi-factor authentication (MFA) systems, availability enables legitimate users to finish their work. However, an *MFA bypass* button or routing everything to an unverified email lets attackers pick the easiest path to take over accounts.

This lesson belongs to the **Communication Channel Authentication** chapter and centers on the question: **When SMS, email, or push stops working, how do we continue or recover access while maintaining the required authentication assurance?** Content covers general security, independent of programming language, software, or vendor.

After this lesson, you will be able to:

- Distinguish failures of the **communication channel**, **authenticator**, **verifier/IdP**, and **account takeover**.
- Distinguish *pre-registered backup authenticators*, *account recovery methods*, and *notification channels*.
- Compare WebAuthn passkeys, security keys, TOTP apps, hardware OTP tokens, and recovery codes by risk and dependencies.
- Select fallbacks based on assurance level (AAL), disruption scenario, and accessibility.
- Design device replacement, old-factor revocation, and all-factors-lost response workflows.

## 2. Distinguish four incident types before choosing a fallback

**"Not receiving notifications"** is a symptom, not a diagnosis. Ask *which component failed* before making a choice.

| Incident type | Examples | Solution not to confuse |
|---|---|---|
| **SMS/voice channel** | No signal, no roaming, blocked messages, expired number, SMS gateway down | Repeatedly resending SMS does not help when there is no cellular signal |
| **Email channel** | Mailbox locked, mail routed to spam, delivery delay, email outage | Sending a link to the very mailbox you lost access to is not effective recovery |
| **Push channel** | Phone lacks data connectivity, notifications disabled, dead battery, push gateway failure | Reinstalling the app may wipe the registered authenticator if unplanned |
| **Lost/broken authenticator** | Lost phone holding passkey/TOTP, lost security key, hardware token dead battery | Switching delivery channels cannot recover a lost seed/private key |
| **Verifier/IdP unavailable** | Code-verification or session-issuing system is disrupted | An offline TOTP app still cannot sign in remotely if the verifier is down |
| **Signs of attack** | SIM swap, push bombing, unusual password resets, many unfamiliar MFA prompts | Do not automatically downgrade to a weak channel when the disruption may be attacker-caused |

First check whether there is **a sign-in session actively initiated by the user**. If not, yet SMS/push prompts keep arriving, the right action is *deny and report an incident*, not telling the user to enter codes to "test the service."

```mermaid
flowchart TD
  A[Cannot complete MFA] --> B{Did user initiate sign-in?}
  B -->|No / unfamiliar requests| C[Deny, report, investigate account takeover risk]
  B -->|Yes| D{Is Verifier/IdP operational?}
  D -->|No| E[Handle service outage; do not treat offline OTP as bypass]
  D -->|Yes| F{Is a registered backup authenticator available?}
  F -->|Yes| G[Check assurance level and use qualifying authenticator]
  F -->|No| H[Controlled account recovery workflow]
  G --> I[Verify state, alert, and add safe backup]
  H --> I
```

## 3. Three concepts that cannot be used interchangeably

| Concept | Role | Design conditions |
|---|---|---|
| **Backup/alternate authenticator** | A method **already bound to the account** that can authenticate instead of the primary method | Verified for the right factor, AAL, permissions, and active status |
| **Account recovery** | Restoring control when not enough authenticators remain to authenticate at the required level | Controlled workflow, independent verification, event logging, and binding new authenticators |
| **Notification channel** | Alerts of factor changes, incident warnings, sending instructions or policy-compliant recovery codes | Not automatically a sufficient authenticator; must protect data and prevent spoofing |

For example, a code sent via email to **confirm an address** or assist **account recovery** does not make email an accepted *out-of-band authentication* method under NIST.

Under **NIST SP 800-63B-4 (final 2025)**, **email must not be used as an out-of-band authenticator**; however, **email verification codes and recovery codes sent via email** serve distinct purposes and are not barred solely by that rule. Distinguish **recovery** from **routine login** and comply with each workflow's conditions.

**Foundational rule:** a backup authenticator lets login proceed if it **meets current policy**; recovery restores account control and **does not automatically create a high-AAL session** merely because a user successfully entered a support code.

## 4. Fallback options and dependency levels

| Option | Works when SMS fails? | When email fails? | When push fails? | Conditions/limitations |
|---|---|---|---|---|
| **WebAuthn passkey** on another accessible device | Usually yes | Usually yes | Usually yes | Registered, appropriate user verification, verifier up; ecosystem/device dependent |
| **Hardware FIDO2/WebAuthn key** | Yes | Yes | Yes | Key present, device supports USB/NFC..., meets actual AAL requirement |
| **Registered TOTP app** | Yes, if app/seed remain | Yes | Yes, if app still works | Code generated offline, yet still needs connectivity to verifier to sign in |
| **Hardware TOTP/HOTP token** | Yes | Yes | Yes | Registered/synced, not lost or dead battery, verifier operational |
| **Backup push app on another device** | Possibly | Possibly | Only if issue is on primary device/channel | If the shared push gateway or IdP fails globally, this backup also fails |
| **SMS to a second number** | Possibly, if different number/carrier works | Possibly | Possibly | PSTN is classified *restricted* by NIST; not independent of all SIM swap or carrier failures |
| **Pre-saved recovery codes** | Usable for **recovery** | Usable for **recovery** | Usable for **recovery** | Must follow corresponding recovery workflow; not automatically equal to login AAL |
| **Recovery code issued via contact channel** | Depends on delivery channel | Depends on delivery channel | Depends on delivery channel | Only per designed workflow; never arbitrarily replace MFA directly |

In the table, **yes** means *not directly dependent on the failed channel* under assumed conditions, **not a guarantee of successful sign-in**. The authenticator must be bound to the account, policy must allow it, and the central authentication system must be operational.

### 4.1. Why should phishing-resistant options be prioritized?

Manually typed codes from SMS, TOTP, or communication channels can be **relayed in real time** by attackers. A properly implemented WebAuthn/FIDO2 key binds the cryptographic challenge to the verifier, reducing relay risk through fake websites. Therefore, when users have compatible devices, **passkeys or security keys** are often strong fallback options, especially for high-risk accounts.

However, **not every passkey or physical key automatically meets AAL3**. Check whether the private key can be exported/synced, hardware protection, second-factor activation, and other requirements of the applicable standard.

### 4.2. TOTP apps are independent of code delivery, not every device

TOTP apps **compute codes locally from a seed and time**. If SMS fails while the phone still works and the app is enrolled, the user can generate TOTP codes **without receiving SMS or push**. Yet if that phone **is lost, broken, locked, or the seed only lives on that lost device**, TOTP is not an effective fallback.

Do not confuse **generating codes offline** with **signing into a remote service while offline**. The verifier still must receive and verify the code over a valid connection. TOTP seeds also risk copying, cloud syncing, or extraction if a device is compromised.

## 5. When SMS or voice OTP is unavailable

### 5.1. Diagnose before switching methods

You may ask the user **without asking them to reveal codes**:

1. Did the user **actively initiate sign-in**, on the right service and account?
2. Does the phone have signal, roaming, other incoming texts, and does the registered number remain under the user's control?
3. Have there been recent **SIM change/porting/number change** notices or strange authentication requests?
4. Is the SMS delivery system reporting widespread failures, or just one phone number?
5. Does the user already have a **pre-bound** passkey, security key, TOTP, or backup token?

**Do not tell users to resend codes repeatedly.** That increases cost, creates confusion across multiple pending codes, and opens guessing windows. The verifier must rate-limit sends/attempts and accept a valid secret only once within an appropriate window.

### 5.2. How to choose

- **Qualifying passkey/FIDO2 key present:** use that option; PSTN channel not needed.
- **Registered TOTP/hardware token present:** consider if that OTP plus additional factors meet required AAL/policy.
- **Only another phone number exists:** assess independence, number origin, SIM swap/porting risks, and PSTN *restricted* status; do not treat a second number as an automatic fix.
- **No suitable authenticator remains:** transition to **controlled account recovery**; never enable email OTP as a bypass for high-privilege login sessions.

NIST SP 800-63B-4 classifies **PSTN (SMS/voice) as a restricted authenticator**. Where NIST applies, organizations must assess/accept risk, **offer unrestricted alternatives at the same AAL**, inform users of risks, and maintain a migration plan as needed.

## 6. When email is unavailable

Email is commonly used for **security alerts, contact address verification, account recovery**, or in some legacy systems as login codes. Because these functions differ, specify **what job email is performing**.

| Email is being used to... | When mailbox is inaccessible | Handling approach |
|---|---|---|
| Receive authenticator-change alerts | Warnings may not arrive | Try an independent registered notification channel; never pause auditing or assume all is well |
| Receive **address verification** codes | Cannot verify that address | Update the address via an authenticated session/contact workflow, then verify the new address |
| Receive **issued recovery codes** | No channel to receive code | Use pre-saved recovery codes, valid recovery contacts, or another policy-compliant proofing/recovery flow |
| Act as **login email OTP** in legacy systems | Cannot finish required step | Switch to a **registered, qualifying authenticator**; never let email OTP masquerade as NIST AAL2 out-of-band |

If a mailbox is compromised, **changing the contact email via an unauthenticated request** can be an account takeover path. When adding/changing a recovery address, enforce appropriate verification, log the change, and notify other registered addresses if required.

**Standard distinction:** Email is permitted as a **delivery channel for policy-issued recovery codes**, but **not as an out-of-band authenticator for login** under NIST 2025. Receiving a link in email also does not prove the person opening it controls an independent possession factor at the required assurance level.

## 7. When push is unavailable

Missing pushes have many causes: phone offline, OS blocking notifications, app uninstalled, dead battery, push gateway outage, or revoked authenticator binding.

### 7.1. Distinguish no notification from no authentication capability

Some apps support **opening the app for manual verification**, TOTP, or multiple methods; **not every push app includes TOTP** and not every app action preserves registered keys. If the app remains bound to the account, check **alternative verification modes supported by the system itself**. Avoid advising users to uninstall and reinstall the app before checking fallbacks, as that can destroy local seeds/registrations.

### 7.2. When to switch methods?

- **Registered WebAuthn/passkey, security key, TOTP, or hardware token** meeting AAL: use per policy.
- **Widespread push gateway failure:** **adding another push app on the same infrastructure** will not help if it shares the same service; prefer a different method class.
- **Repeated pushes arrive while user is NOT signing in:** possible MFA fatigue/push bombing; **deny, report, and investigate**—do not switch to SMS just to silence alerts.
- **App/phone lost or compromised:** **revoke the old authenticator**, use verified backup or recovery before binding a new device.

**Number matching** reduces mindless approvals when push works, but **does not fix a disconnected push gateway** and **does not turn push into a phishing-resistant method**. For high phishing risk, consider WebAuthn/FIDO2 instead of relying solely on push with digit entry.

## 8. Choosing fallbacks by AAL and threat model

Starting from impersonation impact, organizations choose the **required assurance level**, then filter/select fallback methods. Never invert the order into *whichever channel can still receive a code gets in*.

| Level/condition | Selection approach | Warning |
|---|---|---|
| **AAL1** or low-risk privileges | Select a valid authenticator per standard/policy; protect sessions and channels | Single factor may suffice, but never use uncontrolled reset paths |
| **AAL2** | Requires two factors or a compliant multi-factor authenticator; **verifier must offer a phishing-resistant option** per NIST 2025 | Manually entered OTPs are not phishing-resistant; do not claim AAL2 merely from two screens |
| **AAL3** | Must use an authenticator meeting non-exportable cryptographic key, hardware, phishing resistance, and corresponding activation/factor rules | Do not drop to password + SMS/TOTP simply because a hardware key was misplaced |
| **Policy mandates phishing resistance** | Use a verifier-bound method such as compliant WebAuthn/FIDO2 | Push, SMS, and TOTP do not meet this requirement even with number matching |

**AAL is a property of the completed authentication transaction**, not a label on an MFA app. A system offering both FIDO2 keys and SMS can still complete a session at lower assurance if users/attackers are allowed to pick SMS.

### 8.1. Selection matrix by common failure mode

| Failure to tolerate | Less directly dependent fallback | Likely shared failure |
|---|---|---|
| Mobile network/PSTN outage | WebAuthn keys, registered TOTP/tokens | SMS to same carrier or another number on the same signal-less device |
| Email provider outage | Passkeys, hardware keys, OTP app/token | Recovery links resent to the same mailbox |
| Push system outage | TOTP/token, WebAuthn | Secondary push sharing the same gateway |
| Phone lost or dead battery | Separate security key/token, passkey on an independent device | TOTP, push, and SMS all on **the very lost phone** |
| Device sync account compromised | Authenticators outside that sync ecosystem, separately managed hardware keys | Multiple passkeys or seeds synced under the same compromised account |
| IdP/verifier outage | Authentication continuity/recovery plans, fault-tolerant design | All OTPs/passkeys still need the same downed verifier |

**Two devices do not guarantee two independent paths.** If passkeys, TOTP apps, and email all recover via the same cloud account, one compromise of that account can affect all three. Conversely, a single multi-factor authenticator can verify two factors on one device when properly designed; evaluate **single points of failure** and practical assurance.

## 9. Designing fallback methods right from enrollment

Do not wait until a user loses their phone to ask how they will recover. A sound availability policy should:

1. **Encourage at least two distinct authentication methods** where possible; for high-value accounts, prefer authenticators with **independent failure modes**.
2. Let users **add backups before an incident occurs**, protecting additions with appropriate re-authentication so a hijacked session cannot enroll an attacker's key.
3. **Verify the backup actually works** immediately upon enrollment; do not merely display *added successfully*.
4. Record permissions, corresponding AAL, user/device, enrollment timestamp, and verification source; protect privacy.
5. Generate/deliver **recovery codes** securely if supported; instruct users to store them separately from easily lost devices and never print secrets in support logs.
6. Register and verify an additional **alert/recovery channel**, reducing sole reliance on one email or phone number.
7. Drill lost-device and revocation scenarios; provide accessible options for users unable to use smartphones, USB keys, or biometrics.

```mermaid
flowchart LR
  A[User still has primary authenticator] --> B[Reauth per policy]
  B --> C[Enroll sufficiently strong backup]
  C --> D[Test backup works]
  D --> E[Notify change via independent channel]
  E --> F[Manage/revoke across lifecycle]
```

NIST SP 800-63B-4 requires providers to allow binding multiple authenticators to an account and **encourages users to have at least two distinct authentication methods**. When adding one, the workflow must authenticate at an appropriate level and notify via a mechanism independent of the binding transaction. This reduces recovery demand and spots unauthorized additions.

## 10. When no suitable method remains: account recovery

**Recovery** is not a button switching to a weaker OTP to get right in. It is the workflow to **restore account control** and then **bind new authenticators**. It may take longer than daily login; security requirements do not vanish just because a user has an issue.

NIST SP 800-63B-4 recognizes several recovery classes:

- **Saved recovery code:** pre-stored code kept secret by the user and used once per workflow.
- **Issued recovery code:** code issued on demand and sent to a registered recovery address (email, text, voice, or postal mail per applicable conditions).
- **Recovery contact:** pre-designated trusted contact assisting per workflow.
- **Repeated identity proofing:** re-verifying identity at appropriate scope if the account previously underwent identity proofing; not automatically applicable to unproofed accounts.

### 10.1. Key rules to avoid confusing recovery codes with login OTPs

Under SP 800-63B-4, saved recovery codes must have **at least 64 bits of randomness** as required, be stored at the verifier as a **hash**, succeed only once, and trigger new code issuance after use. Issued recovery codes have different rules: e.g., codes sent by **SMS/voice expire in at most 10 minutes**, codes sent by **email in at most 24 hours**, and must be attempt-limited; these are **rules for recovery codes**, not permission for email to become a login out-of-band authenticator.

For accounts authenticating **up to AAL2**, NIST requires one of: **two recovery codes of two different method types**, or **one recovery code combined with a still-bound single-factor authenticator**, or **repeated identity proofing if the account was proofed**. Do not assume *one six-digit email code suffices to recover every AAL2 account*. For AAL3 accounts, workflows also depend on IAL and have distinct rules; read the exact specification rather than applying a blanket formula.

### 10.2. Secure recovery workflow

```mermaid
flowchart TD
  A[Insufficient authenticators remain] --> B[Route to dedicated recovery flow]
  B --> C[Verify via recovery method matching IAL/AAL]
  C --> D{Requirements met?}
  D -->|No| E[Do not grant sensitive access; support/investigate]
  D -->|Yes| F[Bind new authenticator over protected channel]
  F --> G[Revoke lost/compromised authenticator]
  G --> H[Notify registered channels, audit]
  H --> I[Review session states and permissions]
```

**Distinction needed:** reporting an authenticator **lost/stolen** may have a dedicated emergency procedure to **suspend** it; that **does not mean** the reporter immediately regains high-AAL login access. If loss/compromise is evidenced, the old authenticator must be suspended/invalidated promptly.

## 11. Designing fallbacks without breaking accessibility

Fallback paths must serve people who **lack smartphones, cannot hear calls, cannot use biometrics, or cannot operate tiny-button tokens**.

| Practical barrier | Handling to consider |
|---|---|
| No smartphone/mobile app | Compatible security key/hardware token or policy-compliant option; organization may issue devices |
| No cellular signal, international travel | Registered TOTP/token or WebAuthn; verify connectivity to service still exists |
| Visual/dexterity limitations | Screen-reader-compatible authenticators, PIN instead of biometrics when suitable, ergonomic keys; avoid forcing small-print code transcription |
| Cannot bring phone into workplace | Alternate hardware device or method on managed computer per risk; prepare before entering restricted zones |
| Cannot read/memorize many codes | Support autofill/copy-paste, clear error messages, and codeless methods like WebAuthn |
| Cannot reach support channels easily | Accessible support options, independent verification, and clear guidance without demanding OTP disclosure on calls |

Do not block **paste/autofill** merely thinking it weakens authentication. Under **WCAG 2.2**, authentication accessibility must be tested end-to-end—from enrollment and login to lost devices and recovery—not just one OTP input box.

**Right trade-off:** give users **multiple qualifying methods** to choose from, rather than forcing a group onto a weaker path or locking them out completely.

## 12. Four fallback selection scenarios

### Scenario A — No mobile signal, phone still works

A user has password + SMS OTP and currently cannot receive SMS. They already enrolled a **TOTP app** and still have their phone.

**Choose:** try TOTP if the system permits and the overall flow meets required AAL/policy. TOTP generates codes without cellular service, though verifier connectivity is still needed to sign in. Long-term, encourage phishing-resistant options. **Do not choose:** sending SMS dozens more times or treating email as an automatic swap.

### Scenario B — Mailbox locked; system sends recovery link there

The user still has a **registered WebAuthn key** and access to account settings.

**Choose:** authenticate with the key at the appropriate level, use the recovery-address change workflow with re-authentication, and notify via independent registered channels. **Do not choose:** switching mail to a new address requested unauthenticated, or stripping MFA to fix an email outage.

### Scenario C — Widespread push gateway outage

Many users are not receiving pushes, while the main login system remains up. Some have **security keys or TOTP apps**; others only have push.

**Choose:** let the group with other qualifying authenticators switch to their registered methods. For push-only users, apply appropriate recovery/outage plans; do not allow mass password-only logins. **Do not choose:** enrolling a new push app relying on the same downed gateway and calling it a backup.

### Scenario D — Lost phone holding SMS, push, and TOTP

A user loses their phone; all three channels/methods lived on one device. The user has a **backup FIDO2 key** or **safely stored recovery codes**.

**Choose:** authenticate with the backup key if sufficient; if no suitable authenticator exists, route through standard/policy-compliant recovery, revoke authenticators on the lost device, bind new methods, and inspect suspicious sessions. **Do not choose:** treating three options on the same phone as three independent fallbacks.

## 13. Minimum runbook for support and operations teams

### When receiving a "not receiving OTP/push" ticket

1. **Confirm scope:** single user or many users; is the verifier running; which channel failed.
2. **Rule out attack signs:** unfamiliar pushes, SIM swap, email changes, unusual login attempts. Never ask the user to read OTPs/seeds/recovery codes to support staff.
3. **List registered authenticators** in a role-restricted system without exposing secrets; identify which methods remain usable.
4. **Check AAL and policy:** pick a valid method; if none exist, follow the defined recovery workflow.
5. **Post-recovery checks:** revoke compromised old factors, notify over independent channels, inspect sessions and permission changes.
6. **Log incident without secrets:** failure type, method used, approval decision, and handling time.

### When many users fail simultaneously

This may be an infrastructure outage. Trigger incident management for the SMS/push gateway, email provider, or IdP; publish status via trusted channels, **do not broadly turn off MFA**. If the primary IdP/verifier goes down, even working TOTP/FIDO2 authenticators cannot verify themselves or create new sessions. Rely on **fault tolerance and service recovery plans**, not inventing unmonitored bypasses.

## 14. Table of common mistakes to avoid

| Misconception | Why dangerous | Right understanding |
|---|---|---|
| "If SMS fails, emailing a code is equivalent MFA" | Email is not an out-of-band authenticator under NIST 2025 | Use a registered valid authenticator or separate recovery |
| "Offline TOTP app lets you log in even if IdP breaks" | Nowhere to verify code/issue session | Needs operational verifier or IdP recovery plan |
| "If push doesn't arrive, drop MFA for a few minutes" | Attackers can deliberately disrupt push to force downgrades | Only use qualifying backups or controlled recovery |
| "Two phone numbers are independent backups" | May share carrier/device, both carry SIM swap/PSTN risks | Diversify technology, not just add numbers |
| "One-time recovery code = AAL3 login" | Recovery is a separate flow, does not satisfy AAL3 authenticator rules | Enforce IAL/AAL recovery rules and re-bind valid authenticators |
| "User still has a session so they can swap MFA freely" | Session may be hijacked; changing authenticators is sensitive | Require appropriate reauth, audit, and alerts |
| "Two passkeys synced to the same cloud are two independent sources" | May share account/recovery path | Assess single points of failure; consider cross-ecosystem backups |
| "One strong method fits everyone" | Devices/accessibility vary | Provide compliant choices with reasonable support |

## 15. Practice exercises

### Exercise 1 — Choosing fallback when losing a channel

An employee only loses SMS reception while traveling abroad, still has Internet, and has a **registered passkey**. Recommend the right option and explain why opening a new email OTP channel is unnecessary.

**Suggested answer:** use the passkey at the appropriate assurance level while the verifier is up. Email must not be used as an out-of-band authenticator replacing SMS under NIST; changing channels does not mean substituting an equivalent factor.

### Exercise 2 — Push failure or intrusion sign?

A user reports not receiving pushes, while logs show many push requests the night before when the user was not signing in. List the steps to take **before** issuing a fallback option.

**Answer:** review session history, check for push bombing, deny unfamiliar requests, verify credential and device status; do not automatically switch to SMS/email when signs indicate an attacker is triggering MFA.

### Exercise 3 — Losing all authenticators on one phone

An account has password, SMS, TOTP, and push on a lost phone. Explain why the three options after the password lack strong independence, how to prepare beforehand, and how to recover after loss.

**Answer:** all three depend on the same device. Bind an independent FIDO2 key/token or suitable backup beforehand. After total loss, use verified recovery, revoke old factors, and add new authenticators; never grant access solely via an unexpected email.

### Exercise 4 — AAL2 recovery under NIST 2025

An account has a maximum AAL of AAL2 and no usable multi-factor authenticators left. Support proposes a single email code. According to recovery options in NIST SP 800-63B-4, which combinations or methods must be evaluated?

**Answer:** two recovery codes from two different method classes; or one recovery code plus a remaining bound single-factor authenticator; or repeated identity proofing if the account was previously proofed. A single email code alone does not meet that requirement.

### Exercise 5 — Simultaneous SMS/IdP disruption

The phone's OTP app still shows codes, yet the central authentication server does not respond. Why can't that code create a remote session, and what should operations prioritize?

**Answer:** OTPs must be verified by the verifier. When the IdP is down, restoring/failing over authentication infrastructure is the primary fix; never skip code verification to issue sessions.

## 16. Decision and operations checklist

- [ ] Incident categorized: SMS, email, push, lost authenticator, verifier/IdP, or attack indicator.
- [ ] Identified **which authenticators are currently bound**, factor types, and assurance level of each.
- [ ] At least one **alternative option not directly dependent on the primary channel** where user conditions and policy allow.
- [ ] Do not use email as an out-of-band authenticator; clearly separate email recovery codes from email OTP login.
- [ ] Assess PSTN/SMS/voice as restricted under NIST if applicable; provide unrestricted methods at the same AAL.
- [ ] Fallbacks do not lower AAL/mandatory phishing-resistance policies or turn recovery into a bypass.
- [ ] Users encouraged to enroll and **test backups before incidents**; supported when lacking smartphones/sensors/compatible hardware ports.
- [ ] Adding new authenticators, changing contacts, revocation, and recovery enforce verification, anti-abuse, notifications, and auditing.
- [ ] Recovery codes have proper lifecycles and attempt limits; never stored in plaintext in logs/tickets.
- [ ] Have a playbook for widespread outages; verifier/IdP downtime is never "solved" by skipping MFA.
- [ ] Monitor fallback rates, recovery time, account takeover incidents, and user accessibility.

## Official references

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): methods, AAL, OTP, out-of-band, and handling lost authenticators.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): email not used as out-of-band authenticator, PSTN restrictions, cryptographic/OTP authenticator types.
- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): backup registration, account recovery, recovery codes, notification channels, and revoking compromised factors.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): selection by AAL1/AAL2/AAL3 and phishing-resistance requirements.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): recovery codes, multiple MFA methods, changing factors, avoiding bypasses, and lost-device response.
- [W3C — WCAG 2.2](https://www.w3.org/TR/WCAG22/): Accessible Authentication and accessibility principles for authentication workflows.
