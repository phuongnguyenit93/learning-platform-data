# Endpoint Malware and Loss of Independence Between Factors

Multi-factor authentication (MFA) is designed so that exposing one secret, such as a password, is not enough for an attacker to sign in. However, if malware controls the device where a user types passwords, receives OTPs, or operates an authenticator, **multiple layers of proof can be impacted by a single compromise point**. Another, even subtler case: the attacker does not need to break either factor at all, instead hijacking **the login session already authenticated by MFA**.

This lesson belongs to the **Threat Modeling** chapter of the multi-factor authentication module. It focuses on identifying realistic endpoint malware capabilities, assessing independence between factors, and designing defense in depth. This is **general information security** knowledge, independent of any programming language, operating system, or commercial product.

> **Key message:** Two factors from different categories may still qualify as MFA by taxonomy, yet **lack full independence against a compromised device or session**. Factor taxonomy, authentication assurance, and post-endpoint-compromise risk must be evaluated separately.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how **endpoint malware** can weaken passwords, TOTP, SMS, push notifications, security keys, and post-login sessions in distinct ways.
2. Distinguish **secret disclosure**, **unauthorized authenticator use**, **proof relay**, and **post-MFA session hijacking**.
3. Evaluate **attack independence** of two factors when they reside on the same device, share a sync vault, or depend on the same recovery workflow.
4. Build a threat model structured around **assets – attack paths – trust boundaries – controls – residual risks**.
5. Select fitting defenses: managed devices, cryptographic authenticators, user verification, session protection, and transaction confirmation.
6. Build detection, response, and tabletop drill checklists using simulated accounts **without deploying real malware**.

## 2. Concepts to Separate

### 2.1. Factor, Device, and Session

In MFA, the three familiar factor categories are:

| Category | Common Proof | Examples |
| --- | --- | --- |
| **Knowledge** (*something you know*) | A secret the user knows | Password, PIN verified as a memorized secret |
| **Possession / control** (*something you have*) | Ability to use an enrolled authenticator | TOTP device, security key, cryptographic authenticator |
| **Biometric** (*something you are*) | Verified biometric characteristic | Fingerprint, face verified through a proper mechanism |

A **device** is the physical object or environment housing an authenticator; a **factor** is the category of evidence; a **session** is the state allowing continued access after authentication. One phone can hold both a password manager and a TOTP app. Conversely, a cryptographic key can be used alongside a computer without its private key ever being exportable to the operating system.

**There is no universal rule that "two factors must live on two separate devices" for all MFA.** The more critical question is: if device A is compromised, what capabilities can an attacker gain over each piece of proof and over active sessions?

### 2.2. Taxonomic Independence vs. Compromise Independence

Suppose an account uses a password and a TOTP code:

- **Different categories:** the password is a knowledge factor; an enrolled TOTP generator normally represents possession/control of an authenticator. Two distinct categories satisfy MFA taxonomy.
- **Correlated risk:** if both the password and TOTP seed can be read from one compromised secrets vault, a single compromise event can expose both.
- **End-to-end assurance:** also depends on factor enrollment, device protection, retry limits, phishing resistance, recovery, and session management.

Therefore, do not conclude **"it is not MFA"** simply because two factors live on one phone; equally, never conclude **"we have MFA, so malware on the phone cannot matter."**

### 2.3. What Is a Compromised Endpoint?

In this lesson, an **endpoint** can be a personal computer, phone, tablet, or environment where the user interacts with a service. "Compromised" is a spectrum of states, not an on/off switch: malware might only read partial data, observe UI screens, hijack browser context, or hold elevated OS privileges. **Never assume every piece of malware can extract hardware keys or that every defense has failed.**

## 3. General Model: One Compromise Point, Multiple Assets

~~~text
                             User
                               |
                            Device A
              +----------------+----------------+
              |                |                |
           Browser       Password Vault   Authenticator
              |                |           OTP/passkey/push
              |                |                |
       Access session       Password       Seed/key or
       cookie/token                        signing trigger
              +----------------+----------------+
                               |
                        Device has malware?
                               |
          +--------------------+--------------------+
          |                    |                    |
     Observe data       Manipulate actions       Hijack already-
     if readable         within interface     authenticated session
          |                    |                    |
          +--------------------+--------------------+
                               |
                   Risk of unauthorized access
~~~

This diagram is a **map of assets and risk paths**, not a claim that all branches are simultaneously feasible on one device. For instance, a hardware key prohibiting private-key export can defeat **key copying**, yet still requires controlling **signing requests** and protecting **authenticated sessions**.

### 3.1. Assets to Protect

In the threat model, list assets beyond what appears on the MFA prompt:

1. **Credentials:** passwords, PINs, OTP seeds, recovery codes.
2. **Cryptographic keys:** private keys, synced data, or exportable credentials.
3. **Authenticator usage channel:** app access, push notifications, confirmation UI, and OS.
4. **Login sessions:** session cookies, access/refresh tokens, and "trusted device" state.
5. **Administrative flows:** adding/removing factors, changing phone numbers, account recovery.
6. **Sensitive actions:** money transfers, changing payout addresses, granting admin roles, changing passwords.

Protecting only the OTP seed while ignoring session tokens or factor-change permissions leaves MFA bypass paths overlooked.

## 4. Tiering Malware Capabilities: Avoid Over-Inferring

Malware capabilities vary by privilege level, active timing, and device protections.

| Assumed Compromise Level | Capabilities to Evaluate | Limits to Verify |
| --- | --- | --- |
| **UI observation** | Reads screen contents, input fields, displayed alerts | Does not equate to accessing seeds or private keys |
| **Browser context hijack** | Alters UI, reads data allowed in that context, acts in session | Does not automatically read `HttpOnly` cookies or hardware key storage |
| **App data access** | Reads files/caches/secrets accessible to that permission if unprotected | Sandboxing, encryption, and OS controls may restrict access |
| **Device control / high privilege** | Affects multiple apps, observes/abuses sessions, calls system services | Does not automatically export non-exportable keys, break secure hardware, or bypass UV |
| **Sync or recovery account control** | Adds devices, restores data/authenticators per supported mechanism | Depends on sync protections, step-up, and enrollment policy |

These are **analytical capability tiers**, not a standardized malware taxonomy. A browser extension might see page content without reading a TOTP app's storage; mobile malware might abuse accessibility/notification permissions while still blocked by hardware key protection.

**Good conclusion phrasing:** "Assuming an attacker holds capability X on device Y, secret Z could be read unless control W is present." Avoid blanket statements like "malware can always steal every factor."

## 5. Four Paths That Weaken MFA

| Risk Path | What Malware or Attacker Gains | What Is Impacted |
| --- | --- | --- |
| **A – Stealing secrets** | Passwords, recovery codes, or OTP seeds sit in readable locations | Proof can be regenerated outside the original device |
| **B – Unauthorized authenticator use** | Requests codes/signatures or abuses an unlocked authenticator app | Proof may be valid even without user intent |
| **C – Relay / tricked confirmation** | User enters a code or approves a prompt out of context | Genuine factor is consumed for a different session |
| **D – Post-MFA session hijacking** | Uses already-established access without solving both factors again | Post-login access path |

An incident may involve multiple paths, yet **path D is critical**: if an authenticated session is hijacked, adding OTP checks at login **does not stop** actions inside that session.

### 5.1. Path A: Copying Secrets

A TOTP seed read from a backup or secrets vault allows another device to generate valid codes. Likewise, exposed recovery codes or passwords can be used outside the original machine. Risk depends on secret storage, access permissions, and protection mechanisms.

**Defensive layers:** isolate secret storage, restrict seed export, protect backups, revoke/re-enroll upon suspected exposure, and separate recovery privileges.

### 5.2. Path B: Using a Key Without Exporting It

A non-exportable hardware private key prevents copying the key itself. However, if malware can drive a logged-in app, manipulate the UI, or trigger an auth request the user mistakenly approves, **key invocation** still requires evaluation.

**Defensive layers:** enforce timely user verification, require context-rich approval for sensitive actions, protect authenticator invocation paths, and govern device permissions.

### 5.3. Path C: Misinterpreting Requests

Malware or a spoofed UI can display a context that tricks the user into believing a request is legitimate. For typed OTPs, short expiration does not prevent immediate relay. For push prompts, tapping Approve does not prove the user confirmed **the right transaction**.

**Defensive layers:** prefer service-bound cryptographic authentication; use *number matching* and clear context in applicable push systems, alongside request limits and independent transaction confirmation for high-risk actions.

### 5.4. Path D: Leveraging Authenticated Sessions

After MFA, services issue a session so users need not reauthenticate on every click. If malware can act inside an active session or steal tokens where system conditions allow, it can execute actions **without passing MFA again**.

**Defensive layers:** session protection, appropriate lifetimes, token revocation, device controls, reauthentication for high-risk actions, and anomaly monitoring. This is a **session and device management** problem, not merely OTP algorithm quality.

## 6. Passwords and TOTP App on the Same Device

A common setup is logging in on a phone that holds both a password manager and a TOTP app. While these can belong to **two factor categories**, evaluators must check actual separation.

~~~text
                  User device
                  /          \
                 v            v
       Password manager    TOTP authenticator
           password               seed
                \               /
                 \             /
                Shared sync vault?
                Shared unlock session?
                Malware can read both?
                          |
                          v
             Risk of joint compromise
~~~

### 6.1. High-Risk Cases

- Password and TOTP seed are stored together where an attacker can decrypt both after **one compromise**.
- Setup OTP QR screenshots sync into a weakly protected photo library.
- Recovery codes sit in the same file as passwords.
- Malware can observe both password autofill and OTP entry during live login.

### 6.2. Cases with Stronger Protection Boundaries

- Apps/keys are isolated by OS permissions and protected storage.
- Secrets or keys are non-exportable; sensitive actions require fresh user verification.
- Password vault and authenticator maintain independent protection mechanisms.
- Cryptographic keys bind to the real service and fresh challenges rather than relayable OTP codes.

**Do not assume by default:** that every TOTP app exposes seeds, or that no password manager containing TOTP can be used safely. Conclusions must rest on **secret readability, isolation mechanisms, and the threat model**.

## 7. SMS OTP and a Controlled Device

If the same phone opens the login app and receives SMS, malware can raise risk through whatever permissions it genuinely holds, such as reading notifications, manipulating UI, or accessing SMS storage where platforms permit.

In parallel, SMS carries risks **requiring no endpoint malware at all**, such as number hijacking via SIM swap or code relay via phishing.

| Threat | Requires Device Compromise? | Primary Defenses |
| --- | --- | --- |
| Code exposed via notifications/UI | May need device-observation permissions | Limit sensitive lock-screen previews and protect endpoints |
| SIM swap / number hijacking | Not necessarily | Port/SIM-change controls, alerts, and carrier protections |
| Code entered on fake page | No | Service-bound authentication and phishing awareness |
| Post-login session hijacking | Does not require reading SMS | Session management, revocation, step-up |

**Conclusion:** password + SMS can provide a second factor category in some setups, yet is **not strong phishing-resistant authentication**, and its independence is shaped by the device, carrier, and recovery workflow.

## 8. Push Notifications and Accidental Approval Risk

Push prompts from an enrolled authenticator app can prove a registered device/user approved a request. However, "push MFA" design and assurance vary widely across products.

Scenarios to model:

1. **Push fatigue:** the user receives repeated unsolicited prompts and taps approve to make them stop.
2. **UI interference:** malware falsifies context or hides real request details.
3. **Unlocked authenticator session:** the device/app processes approvals without extra user verification by design.
4. **Device re-enrollment:** an attacker uses recovery to receive pushes on a new device.

Controls like **number matching**, displaying location/login context, and rate limiting cut down accidental approvals; yet they **cannot guarantee** the user sees the true transaction on an already-controlled device. High-value transactions require appropriate contextual confirmation verified by the server.

## 9. Passkeys, Security Keys, and Malware Limits

With WebAuthn/FIDO2, the authenticator generates cryptographic proof bound to a **challenge** and **relying party (RP)**. The verifier validates signature, challenge, RP ID/origin, and flags like **user presence (UP)** and **user verification (UV)** per policy.

### 9.1. What Is Better Protected Than Typed OTPs

- Private keys are never sent to the verifier.
- Assertions cryptographically bind to the service/challenge, resisting many code-relay phishing attacks.
- Non-exportable hardware keys make **key cloning** much harder.
- **UV** can require local user verification before the authenticator uses the key.

### 9.2. Remaining Risks

- Endpoint malware can **abuse the authenticated session** after login completes.
- UI tampering can mislead the user about the operation or trick approval of an unintended request.
- If policy permits **weak fallbacks** or insufficient account recovery, attackers may bypass the passkey altogether.
- For synced credentials, securing **sync accounts, added devices, and recovery flows** becomes part of the threat model.
- Some devices may allow software to trigger key **usage** under certain conditions; this differs from key **export**.

**Never conclude:** "Malware can always extract FIDO private keys," or conversely, "With a FIDO key, endpoint malware can do no harm." Both ignore real attacker capabilities and protection boundaries.

### 9.3. UP Is Not UV

| Signal | Meaning | Limitation |
| --- | --- | --- |
| **UP** | Physical tap/presence per authenticator mechanism | Does not prove a PIN or biometric was checked |
| **UV** | Authenticator verified the user locally via supported mechanism | Does not prove a malware-free endpoint or safe post-login session |

A key with UP but no UV can act as a well-protected **possession factor**. When policy demands a multi-factor authenticator, the verifier must require and check the appropriate flags rather than accepting any valid signature.

## 10. When Attackers Skip Breaking MFA: Session Hijacking

This is a distinct branch in every MFA threat model.

~~~text
Legitimate user
     |
  Password + MFA succeed
     |
     v
Service issues session cookie / token
     |
     v
Browser and app continue operating
     |
     +-------------------------------+
     |                               |
     v                               v
Legitimate user             Malware uses /
                           hijacks session
                                     |
                                     v
                        Requests may be treated
                        as previously verified
~~~

**Session hijacking does not prove both factors were broken.** It exploits access granted **after** both factors passed. Evaluating only "does it ask for an OTP?" completely misses this risk.

### 10.1. Session Protections to Evaluate

- Cookies/tokens protected appropriately for the platform, including `Secure`, `HttpOnly`, and `SameSite` flags in web apps where applicable.
- Avoid storing long-lived tokens unnecessarily or in easily accessible locations; restrict scope and lifetime.
- Ability to **revoke sessions**, terminate all devices, or lock the account when an incident is detected.
- Reauthentication/step-up for high-risk actions, especially changing authenticators or granting sensitive privileges.
- Detecting unusual new sessions, device shifts, location/context changes, and out-of-pattern actions.
- Determining whether the app supports suitable **client/device token binding** rather than assuming all cookies have that property.

Cookie flags and XSS defenses help against specific web attacks, **but are not absolute guarantees when an entire endpoint or browser is compromised**. Evaluation must include endpoint protection.

## 11. Does Using Two Devices Solve It Completely?

Keeping passwords on a computer and TOTP on a separate phone can reduce **some single-point-of-failure risks** if both devices are genuinely managed and secured independently. Yet physical separation alone is not enough.

| Design | Potential Benefit | Still Must Check |
| --- | --- | --- |
| Password on PC, TOTP on separate phone | PC-only malware struggles to read phone seed | PC can observe typed OTPs; phishing/sessions |
| Dedicated hardware key with UV | Hard to clone key, enforces activation step | User approval, endpoint compromise, post-login session |
| Two phones syncing the same seed | Convenient if one phone is lost | Shared sync account, seed copy count |
| Separate phone forwarding SMS to PC | Convenient | Loses separation of code-delivery paths |
| Separate devices with weak email recovery | Physical separation at login | One recovery path can replace both factors |

**Two devices reduce correlated risk only when real trust boundaries exist between them.** If an attacker already compromised the PC holding an active session, a separate phone may not stop unauthorized actions inside that session.

## 12. Attack-Tree Modeling to Find Shared Weaknesses

Instead of merely stating "malware is dangerous," decompose the attacker's goal into action paths.

~~~text
Goal: unauthorized actions in account
|
+-- A. New login
|   |
|   +-- Obtain password or bypass knowledge factor
|   |
|   +-- Obtain second-factor proof
|       |
|       +-- OTP seed copied if readable
|       +-- OTP observed/relayed
|       +-- Authenticator invoked without authorization
|       +-- Bypass via weak recovery/fallback
|
+-- B. Use active logged-in session
|   |
|   +-- Access active browser/session
|   +-- Capture token/session within accessible scope
|
+-- C. Alter authentication mechanisms
    |
    +-- Enroll rogue authenticator
    +-- Remove existing factor
    +-- Abuse under-protected recovery path
~~~

This tree shows how a change like "use non-exportable hardware keys" strongly blocks the **key-copying branch**, yet does not automatically block **using an active session** or **replacing authenticators via recovery**.

### 12.1. Correlated-Risk Principle

Suppose:

- \(P\) is the event an attacker obtains the password.
- \(O\) is the event an attacker can bypass the possession mechanism.

For a login flow genuinely requiring both:

\[
\Pr(P\cap O)=\Pr(P)\Pr(O\mid P)
\]

If the same malware or compromised secrets vault raises the odds of getting both password and OTP, you cannot assume \(\Pr(O\mid P)=\Pr(O)\). Never multiply two guessed security percentages as if events were independent. This formula is an **analytical framework**, not an exact probability predictor for real systems.

## 13. Six-Step Threat Modeling Practice

### Step 1 — Select Scenario and Assets

Example: employee account using password and TOTP on a personal device to access sensitive data.

Identify assets: password, seed, device, valid OTP codes, session tokens, data access rights, recovery codes, enrolled authenticator list.

### Step 2 — Draw Data Flows and Trust Boundaries

~~~text
User -> Login device -> Authentication service
              |
       Password vault / TOTP
              |
       OS, apps, backups,
       and sync accounts

Authentication service -> App session -> Sensitive actions

Helpdesk / Email recovery -> Re-enroll authenticator
~~~

Flag points where data crosses **unmanaged devices**, **sync vaults**, **third parties**, or **support channels**.

### Step 3 — Define Attacker Capabilities

State assumptions explicitly, for example:

- Attacker controls only a mis-permissioned browser extension.
- Or can read an unlocked secrets vault.
- Or can manipulate the phone's UI.
- Or hijacks the session after MFA completes.

Do not collapse these into "device hacked" and conclude all defenses are useless.

### Step 4 — Identify Compromise Paths

For each assumption, answer:

1. Which secrets, if any, can be read?
2. Which authenticators, if any, can be invoked unauthorized?
3. Can active sessions be used without repeating MFA?
4. Can new factors be enrolled through recovery?
5. What anomalies can the user or verifier observe?

### Step 5 — Choose Verifiable Controls

Examples: move from unmanaged personal accounts to managed devices; replace typed OTPs with origin-bound cryptographic methods; limit sessions and enforce step-up; apply factor-protection/replacement policies.

### Step 6 — Record Residual Risk

Do not just note "MFA enabled." State **which branches were reduced**, **which remain unmitigated**, and **who owns the improvements**.

## 14. Control Matrix: Which Path Does Each Control Address?

| Control | Primary Benefit | Cannot Solve Alone |
| --- | --- | --- |
| **Device management, patching, EDR/MDM where appropriate** | Lowers odds of malware taking over endpoint | Does not prove every endpoint is always clean |
| **Separating password vault and seeds/keys** | Reduces single-compromise exposure of both | Does not stop live session code observation |
| **Key-protecting, non-exportable authenticators** | Reduces private-key cloning | Does not eliminate unauthorized invocation or session theft |
| **Properly verified WebAuthn/FIDO2** | Defends against many OTP phishing attacks | Does not stop all endpoint malware impacts |
| **Appropriate UV / reauthentication** | Reduces credential use without user verification | Does not make post-login apps harmless |
| **Separate device for second factor** | Can isolate secret access paths | Does not stop fake-site OTP entry or session hijacking |
| **Session protection and rapid revocation** | Shrinks session-abuse window | Does not fix already-leaked seeds |
| **Transaction binding / step-up for transactions** | Strengthens high-risk actions | Fails if user-verified details are spoofed without verification |
| **Protected recovery and factor-change auditing** | Blocks bypass via authenticator reissuance | Does not remove existing malware |
| **Anomaly monitoring and drills** | Shortens detection and response time | Does not replace preventive controls |

Controls only matter when **properly implemented and tested on the right attack path**. For instance, supporting passkeys while leaving unrestricted password + SMS login enabled can keep the weak attack path open for the same account.

## 15. Device and Identity Defenses

### 15.1. Endpoint Protection

Common measures:

- Patch OS, browsers, and apps on a risk-managed schedule.
- Reduce user and software privileges; govern browser extensions, sideloaded apps, and sensitive permissions.
- Deploy appropriate endpoint protection/monitoring with alerts on permission changes, data access, and anomalous behavior.
- Check device posture before granting access to sensitive resources per accepted device-management models.
- Encourage screen locks, user verification, and protection of backups/synced data.

**Limitation:** a "device compliant" check reflects conditions measured at a point in time, not proof that the device cannot be compromised.

### 15.2. Identity Protection

- Prefer **phishing-resistant cryptographic authenticators** for sensitive accounts where deployable.
- Validate UP/UV, challenges, and binding per policy, not merely "user tapped key."
- Restrict authenticator management and recovery privileges proportionally to risk.
- Require reauthentication on factor edits, privilege grants, sensitive info changes, or anomalous contexts.
- Revoke sessions/tokens promptly on signals of account or device compromise.

### 15.3. Sensitive Action Protection

For critical transactions, separate **login authentication** from **action confirmation**.

Suppose a user signed in with MFA and initiates a funds transfer or admin grant. Demanding a generic OTP does not prove the user **confirmed the exact recipient, amount, or granted privilege**. Sound transaction confirmation binds proof to critical fields and displays/verifies them through a channel trusted under the threat model.

## 16. When Independent Transaction Confirmation Is Needed

Assume malware on the user's PC alters form contents. The user sees "Transfer 100 units to A," while the submitted request lists recipient B. If a second-device notification only reads "Approve login," it **provides insufficient context** to verify the transaction.

A stronger workflow can:

1. Service generates a **challenge bound to the specific transaction**.
2. Trusted confirmation channel displays **recipient, amount, and action type**.
3. User confirms the displayed details match their intent.
4. Verifier checks proof bound to the **exact transaction data**, freshness, and non-replay.

However, even "second-device confirmation" weakens if **both display interfaces are compromised** or the user ignores the details. This is where you must state the **trust boundary of the confirmation screen**, rather than merely claiming out-of-band approval exists.

## 17. Early Detection: Signals to Monitor

Certain indicators **do not prove malware alone**, yet warrant investigation when paired with context:

| Signal | What It May Reflect | What to Correlate |
| --- | --- | --- |
| Unusual burst of MFA/push requests | Exposed password, push fatigue, unauthorized login tries | IP/device/context and request history |
| New session inconsistent with history | Account or session possibly used unauthorized | Login method, device, network source |
| Unexpected authenticator add or revoke | Account-management or recovery compromise | Actor, reauthentication, notification channel |
| Endpoint anomalies | Unusual apps/permissions, malware behavior | Endpoint protection telemetry and device forensics |
| MFA login success followed by out-of-pattern actions | Session or account abuse | Behavior baseline, privileges, sensitive tasks |
| Repeated wrong OTPs or abnormal clock drift | Guessing, wrong clock, sync issue, or user error | Rate limits, operations, other indicators |
| Unexpected recovery code usage | Lost authenticator or abused recovery channel | Requester identity, source of new session |

Keep logs **sufficient for investigation** without recording OTP seeds, private keys, active codes, full session tokens, or unnecessary personal data. Log access and retention must align with security and privacy policies.

## 18. Response Runbook for Suspected Endpoint Malware Compromise

The goal is to **cut off unauthorized access, preserve evidence, and restore identity and device integrity** per organizational procedures.

### Phase 1 — Safe Containment

1. Record timestamps, accounts, devices, and observed anomalies.
2. Use a **trusted administrative device/channel** for account changes; stop entering sensitive secrets on the suspected device.
3. Coordinate with security/IT to isolate or handle the device per incident severity, avoiding accidental evidence destruction.
4. Assess which sensitive data or critical actions may have been exposed.

### Phase 2 — Access Revocation

5. Revoke relevant **sessions/tokens** per system capability; inspect trusted-device states.
6. Change passwords and revoke/re-enroll **seeds or authenticators suspected of being copyable** using proper user verification.
7. Review enrolled authenticators, recovery methods, and granted permissions; revoke anything anomalous.
8. If critical transactions or privileges changed, follow business-specific runbooks and incident procedures.

### Phase 3 — Recovery and Verification

9. Rebuild or replace the device per security guidance; never assume malware vanished just because you changed a password.
10. Enroll new authenticators only from **verified clean devices and channels**.
11. Re-verify account activity, sessions, MFA, recovery, and watch for recurrence indicators.
12. Document evidence, remediation decisions, approvers, residual risks, and lessons learned.

**Distinguish secret types:** if malware only saw an expired OTP code, response differs from a **compromised TOTP seed**. If a non-exportable private key is suspected of misuse rather than copying, still inspect the device, sessions, and credential-invocation rights instead of drawing conclusions from a single successful login log.

## 19. Safe Drills Without Running Real Malware

A *tabletop exercise* can test MFA design using **hypothetical profiles, test accounts, and synthetic logs**, without creating or running malware.

### 19.1. Scenario A — Password and Seed in the Same Vault

**Assumption:** an employee stores a test account's password and TOTP seed in the same secrets vault. An incident threatens unauthorized access to that vault.

Ask participants:

- Are these still two factor categories on the login diagram?
- What is the shared protection boundary?
- Is changing only the password enough?
- Which sessions, seeds, and recovery methods must be revoked?
- Which logs reveal whether a rogue authenticator was enrolled?

**Expected conclusion:** MFA may still hold taxonomically, yet **correlated compromise risk** rises; if seed exposure is suspected, revoke/re-enroll properly rather than changing only the password.

### 19.2. Scenario B — FIDO Key, Abused Session

**Assumption:** an employee signed in cleanly with a UV-enabled security key, then spotted an unauthorized sensitive action in the same session.

Questions:

- Is there enough evidence to conclude the FIDO private key was copied?
- Which threat-model branches explain the incident?
- How do we revoke the session and protect subsequent sensitive actions?
- Where should we inspect device, application, session events, and account privileges?

**Expected conclusion:** investigate **session or endpoint abuse** before claiming FIDO keys or cryptography broke. Strong login MFA does not automatically secure the whole session.

### 19.3. Scenario C — Push on a Separate Device

**Assumption:** a user receives an unexpected push prompt on their phone while their PC shows signs of UI interference.

Questions:

- What details should the user check before approving?
- How does number matching help, and when is it insufficient?
- If the push simply says "Approve," can it properly confirm a sensitive transaction?
- How should the system log, rate-limit, and alert?

**Expected conclusion:** reject unintended prompts; reduce push fatigue and require **context-bound proof** for risky operations.

## 20. Checklist for Assessing MFA Against Malware Risks

### A. Factors and Secret Placement

- [ ] Identified every factor and authenticator actually checked by the verifier.
- [ ] Inventoried devices, apps, secrets vaults, and linked sync accounts.
- [ ] Determined how seeds/keys can be exported, copied, or synced.
- [ ] Assessed the risk of one compromise exposing both password and second factor.

### B. Device Protection and Authenticator Usage

- [ ] Modeled malware capabilities explicitly instead of assuming "full control."
- [ ] Deployed device protection/monitoring commensurate with risk.
- [ ] For private keys, documented key protection and UP/UV requirements.
- [ ] Did not let "non-exportable private key" justify skipping session protection.

### C. Login and Action Flows

- [ ] Verified challenges, RP/origin, or context per active protocol.
- [ ] Protected against guessing, replay, and MFA prompt abuse.
- [ ] Deployed phishing resistance commensurate with account risk.
- [ ] Applied step-up/transaction binding to sensitive tasks where needed.
- [ ] Configured appropriate lifetimes, revocation rights, and monitoring for sessions/tokens.

### D. Lifecycle and Incident Response

- [ ] Authenticator enrollment/replacement enforces server-checked reauthentication.
- [ ] Recovery, backup codes, and helpdesk do not form an easier bypass than login.
- [ ] Alerts fire on factor additions/removals and anomalous sessions.
- [ ] Runbooks exist for clean-device recovery, session revocation, and re-enrollment.
- [ ] Periodic drills use safe environments/scenarios without real malware.

## 21. Self-Test Questions

**Q:** Do a password and TOTP on the same phone automatically stop being MFA?

**A:** No. They can still belong to two distinct factor categories. However, you must evaluate whether one device/vault compromise can expose or abuse both, and apply fitting protections.

**Q:** Does malware on a PC automatically extract the private key from a hardware security key?

**A:** No. Key exportability depends on the authenticator and protection mechanisms. Still, malware can abuse **authenticated sessions**, UI flows, or policy-permitted credential usage.

**Q:** Why does "using two devices" not prove complete independence?

**A:** Two devices can share a sync vault, recovery path, code-forwarding channel, or joint control. Moreover, a session on a compromised PC can be abused after MFA succeeds.

**Q:** Do short-lived OTPs stop real-time relay phishing?

**A:** Not reliably. Codes can be used while still valid. Cryptographic authentication bound to the true service/origin resists this phishing class much better.

**Q:** What is the difference between losing an OTP seed and losing a session token?

**A:** A seed allows generating valid future OTPs until revoked. A session token grants access within the active session's scope and lifetime; remediation requires revoking the session, investigating compromise conditions, and checking for additional leaked secrets.

**Q:** Does WebAuthn with UV eliminate all risks from a malware-infected device?

**A:** No. UV strengthens control over authenticator use, yet the device and app session remain targets. Protect endpoints, recovery, and post-login actions.

**Q:** Why must factor changes and recovery be threat-modeled?

**A:** Because an attacker can enroll a new authenticator or strip MFA through weak paths without breaking the primary factor. This is a major bypass vector across the whole authentication system.

**Q:** When endpoint malware is suspected, should you simply change your password on that same device?

**A:** Do not rely on a suspected compromised device to enter new secrets. Follow response procedures, prioritize clean channels/devices, revoke sessions, and inspect potentially affected authenticators or secrets.

## 22. Summary

**Endpoint malware threatens the practical independence of MFA in multiple ways.** It can:

1. Expose multiple secrets together if they sit in the same accessible boundary.
2. Abuse authenticator invocation rights without necessarily extracting keys.
3. Manipulate interfaces so users relay codes or approve wrong contexts.
4. Exploit **MFA-authenticated sessions**, bypassing the need to solve either factor again.
5. Abuse weak authenticator-replacement or recovery paths.

**Remember:** **MFA does not replace endpoint and session security.** Distinguish factor taxonomy from real trust boundaries, describe malware capabilities accurately, protect secrets/keys, prefer phishing-resistant methods where suitable, guard post-login actions, and rehearse response. The goal is not to prove "malware makes MFA useless," but to know **which layers still hold, which can be bypassed, and where extra controls belong**.
