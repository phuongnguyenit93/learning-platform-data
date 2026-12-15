# Distinguishing Replay Resistance, Phishing Resistance, and Stolen-Device Protection

## 1. Three Threats, Three Different Defensive Layers

A system supporting **FIDO2/WebAuthn or passkey** sign-in is often described as "more secure than passwords and OTPs." Yet one must ask: secure **against which type of attack**, through what mechanism, and **what is still missing**?

Consider three independent scenarios:

1. Someone captures **yesterday's valid login response** and submits it verbatim today. That is a **replay attack**.
2. Someone sets up `https://login-example.com` to spoof `https://login.example.com`, tricking a victim into authenticating. That is **phishing / verifier impersonation**.
3. Someone picks up the account owner's phone or security key. That is **loss of control over the authenticating device**, which can lead to **unauthorized authenticator use**.

These three scenarios can occur separately or together; defenses stopping one **do not automatically** stop the others.

| Threat | Core Question | Primary Defense Mechanism | What That Mechanism Does **Not** Guarantee |
|---|---|---|---|
| **Replay** | Can an old auth response be reused? | Fresh random challenge (*challenge/nonce*), cryptographic signature, single-use challenge state | Does not verify who is holding the device |
| **Phishing** | Can a fake site obtain valid evidence for the real site? | Key bound to **RP ID**, server-side checks of **origin** and signature (*verifier-name binding*) | Does not block all business-logic scams or post-login session theft |
| **Device theft** | Can whoever found the phone/key use the passkey? | **User verification (UV)** via PIN/biometrics and on-device key protection; credential revocation on loss | Unsafe if PIN is leaked, device is compromised, or account recovery is overly weak |

This lesson belongs to the **FIDO2, Passkeys, and Biometrics** chapter in the `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` module, aimed at **understanding the nature of multi-factor authentication and related factors**. The content covers **general security**, requiring no specific programming language or vendor selection.

> **Key takeaway:** **Replay resistance** verifies the *freshness* of a login attempt; **phishing resistance** verifies evidence is valid only for the *right service*; **stolen-device protection** verifies whether the person using the authenticator *is authorized to activate it*. All three must work alongside session, privilege, and account recovery management.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish replay, verifier-impersonation phishing, authenticator theft, and session hijacking.
2. Explain public-key registration and sign-in diagrams in FIDO2/WebAuthn.
3. Identify the exact roles of **challenge**, **signature**, **credential ID**, **RP ID**, and **origin**.
4. Understand why a valid signature belonging to an **already finished** request must still be rejected.
5. Distinguish **User Presence (UP)** from **User Verification (UV)**; know when merely "touching a key" is insufficient.
6. Explain where biometrics reside in passkeys and why servers generally **do not receive fingerprint/facial data**.
7. Assess risks of **synced passkeys** and **device-bound passkeys** when a device is lost or a sync account is compromised.
8. Address limitations regarding cookie theft, malware, account recovery, and SMS fallback.
9. Propose policies for standard accounts and privileged accounts.
10. Design a testing checklist covering all three defensive groups without conflating them.

## 3. Foundational Terms: FIDO2, WebAuthn, CTAP, Passkey

| Term | Practical Meaning |
|---|---|
| **FIDO2** | Public-key authentication ecosystem, typically built on **WebAuthn** and **CTAP** |
| **WebAuthn** | Communication standard for websites/apps (*Relying Party – RP*) to register and authenticate public-key credentials |
| **CTAP** | Communication protocol between client and external authenticators, such as security keys over USB/NFC/Bluetooth |
| **Passkey** | FIDO credential based on cryptographic keys, used to sign in without typing passwords via user-friendly flows |
| **Authenticator** | Component storing or using private keys and fulfilling auth requests; may reside inside a device or be a roaming key |
| **Platform authenticator** | Authenticator built into a platform such as a phone, laptop, or device security subsystem |
| **Roaming/cross-platform authenticator** | Authenticator usable across multiple client devices, e.g., a portable security key |
| **Relying Party (RP)** | Service relying on WebAuthn results to authenticate users |
| **RP ID** | Scope identifier of the RP, usually the DNS domain permitted to use the credential |
| **Origin** | Web origin comprising scheme, host, and port, such as `https://login.example.com` |
| **User Presence (UP)** | User presence interaction occurred, e.g., touching a key |
| **User Verification (UV)** | Authenticator verified an activation factor like PIN or biometrics via its mechanism |

**Do not confuse:** FIDO2 does not mean every login uses two factors; **passkey** does not mean every private key stays permanently on one device; and **biometrics** are not automatically sent by WebAuthn to the server.

A cryptographic authenticator can operate in **single-factor** mode (proving key possession only) or **multi-factor** mode (key plus PIN/biometric check at the authenticator) depending on authenticator type and RP policy.

## 4. Public-Key Model: How It Differs from OTP

During WebAuthn registration, the authenticator generates or manages a **public–private key pair** for the RP. The service stores the **public key** and corresponding credential identifier. At sign-in, the authenticator uses the **private key** to create a signature for a fresh request, while the RP uses the stored public key to verify it.

~~~mermaid
flowchart LR
    U["User"] --> C["Browser / client app"]
    C --> A["Authenticator<br/>holds or uses private key"]
    C <-->|"HTTPS + challenge"| R["Relying Party<br/>holds public key"]
    A -->|"Signature + auth data"| C
    C -->|"Assertion"| R
    R --> V["Verify challenge, origin,<br/>RP ID, signature, UP/UV"]
    V --> S["Issue session if valid"]
~~~

This approach differs from passwords or TOTP in two ways:

- The RP **does not need to hold the user's secret private key**. Simply leaking a database containing public keys does not allow forging valid signatures.
- Responses are generated for **a specific challenge and specific RP**, not a shared code that can be entered on any site.

**However:** if the RP database is modified without authorization (e.g., an attacker swaps a registered public key), or if the **new-credential enrollment** flow is hijacked, cryptographic advantages cannot compensate for account-governance flaws. The system must still protect enrollment, permissions, logs, and recovery.

### Registration and Authentication Are Two Different Ceremonies

- **Registration:** binds a new credential to an account; RP receives the public key and relevant metadata. This is a sensitive operation because it decides *who can authenticate later*.
- **Authentication:** RP attempts to verify a **registered** credential; a valid signature only proves control over the corresponding key within defined policy bounds.

One person may have **multiple passkeys/keys** for an account; at the same time, one synced passkey may work across multiple devices. Do not infer credential count always equals physical device count.

## 5. WebAuthn Sign-In Flow: Critical Checks

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser/client
    participant R as Relying Party
    participant A as Authenticator
    U->>B: Request sign-in
    B->>R: Start authentication
    R->>R: Generate random challenge C1<br/>bound to request/session
    R-->>B: C1, RP ID, UV policy...
    B->>A: Request credential use for RP ID
    A->>U: Check UP and/or UV as required
    U->>A: Touch key / PIN / biometric
    A-->>B: Signature and authenticatorData
    B->>R: Assertion + clientDataJSON
    R->>R: Verify C1, origin, RP ID,<br/>signature, UP/UV, and state
    R-->>B: Success / reject
~~~

In WebAuthn, the authenticator signs data comprising **authenticatorData** and the **hash of clientDataJSON**; clientDataJSON holds the **challenge**, **origin**, and relevant ceremony type. The RP must not just inspect a "success" field sent by the browser.

To accept an *authentication assertion*, the RP must check at minimum the relevant parts of the standard:

1. **Credential:** credential ID is registered to the account being authenticated; public key is fetched from the RP's trusted record.
2. **Type:** `clientDataJSON.type` matches the login ceremony (e.g., `webauthn.get`).
3. **Challenge:** matches the random challenge issued by the RP for this request, unexpired, uncanceled, and unused.
4. **Origin:** belongs to the set of origins **genuinely trusted** by the RP, never trusting an arbitrary client-declared origin as ground truth.
5. **RP ID:** `rpIdHash` in authenticator data matches the expected RP ID.
6. **Cross-origin context:** if iframes/cross-origin embedding exist, also verify `crossOrigin` and `topOrigin` per policy and standard.
7. **Signature:** valid signature under that credential's public key over the specification-defined data.
8. **UP/UV:** verify presence flag, and verify **UV if required by policy**.
9. **State/risk:** consume challenge once only, log audit records, evaluate signals like sign counter or backup state if applicable.
10. **Session:** issue or refresh the session only after all checks succeed; do not equate successful authentication with permission to perform every action.

Standard reference: [W3C WebAuthn Level 3 – Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion). The steps above summarize for study and do not replace full specification verification procedures and tested libraries.

## 6. Replay Resistance: Challenge Freshness and Single-Use Outcomes

**Replay** is resending an authentication message accepted in the past hoping to be authenticated again.

### Scenario

On Monday, the RP issues challenge `C1`. The authenticator signs a response containing `C1` and sign-in succeeds. On Tuesday, someone copies that exact response and submits it again.

If Tuesday's RP is expecting challenge `C2` **different from C1**, the signature for C1—though cryptographically valid—**does not** satisfy the new request. This is the core of **replay resistance**.

~~~mermaid
flowchart TD
    O["Old assertion<br/>contains C1 + valid signature"] --> V{"What is RP expecting?"}
    V -->|"C2 differs from C1"| N["REJECT:<br/>challenge mismatch"]
    V -->|"C1 still exists"| Q{"C1 consumed / expired?"}
    Q -- Yes --> N2["REJECT:<br/>already used or expired"]
    Q -- No --> K["Continue checking other conditions"]
~~~

### Important Enforcement Conditions

- **Freshly generated, unpredictable:** RP generates challenges with sufficient entropy from a secure random source; never use predictable sequential counters or a static value.
- **Request-bound:** challenge is bound to the session and auth context expected by the RP, rejecting responses from other sessions.
- **Time-limited:** challenges remain valid only for a defined window for the ceremony, expiring afterward.
- **Atomic consumption:** once a response is accepted, challenge state transitions to **consumed** before issuing sessions/privileges; two concurrent requests must not both "win."
- **Bounded issuance:** when creating new requests, rate-limit challenge issuance and prevent abuse; never treat obtaining a fresh challenge as access permission.
- **Full verification:** challenge is just **one condition**; origin, RP ID, signature, UV/UP flags, and credential must still pass.

### Why Is HTTPS Not Enough?

HTTPS protects the transport channel, whereas **WebAuthn's replay resistance** comes from the fresh challenge included in signed data and verified by the RP. If the RP accepts a previously successful response again, HTTPS alone cannot fix that stateful logic flaw.

### Is Sign Counter the Primary Replay Defense?

**No.** WebAuthn has `signCount`; some authenticators increment the counter on each use. When a new counter fails to increment, it can be a **signal** of credential cloning, device bugs, or race conditions; it is **not definitive proof** of an attack.

Many synced passkeys report a `signCount` of **0** or fail to provide useful cross-device monotonicity. RPs **must not replace challenge freshness with signCount**, nor automatically lock out all valid passkey users due to false expectations that counters must increment every login.

## 7. Phishing Resistance: RP ID and Origin Scope Key Usage

Suppose the real service is at:

- **Valid origin:** `https://login.example.com`.
- **RP ID:** `example.com` (if this is the scope chosen and permitted by the RP).
- **Fake site:** `https://login-example.com`.

The fake domain may look similar, yet **does not fall within the real service's RP ID scope**. Browsers/platforms restrict credential calls by RP ID, and authenticators also check credential scope. If the fake site requests credentials for `example.com`, a compliant WebAuthn flow **will not produce a valid auth response for the real RP** from an unauthorized origin.

This is **verifier-name binding**: cryptographic evidence tied to the service identifier, rather than a six-digit code a user might mistakenly type into a phishing page.

### Roles of Commonly Confused Values

| Value | Meaning | Verification |
|---|---|---|
| **Origin** | Origin of the page/app requesting authentication; usually scheme + hostname + port | RP matches against a **trusted allowlist** |
| **RP ID** | Domain identifier within which credentials may be used; excludes scheme/port | Browser/authenticator enforce scope rules; RP verifies `rpIdHash` |
| **Credential ID** | Reference to a registered public-key credential | RP locates exact public key and associated account |
| **Challenge** | Fresh random value for current request | RP checks freshness and single-use |

An RP ID may be a registrable domain covering valid subdomains. That **does not mean** the RP must accept assertions from *every* subdomain: the RP must still verify exact origins per policy. A taken-over subdomain or overly broad origin config can elevate risk.

### Three Layers Must Work Together

1. **Browser/client app** controls which origin is requesting credentials and RP ID scope.
2. **Authenticator** uses keys within the RP ID scope bound to the credential.
3. **RP server** verifies `origin`, `rpIdHash`, signature, and challenge; never skip this assuming "the browser handled it."

**Do not trust the client side alone.** A server implementing WebAuthn poorly—such as accepting any `origin` or skipping signature checks—can forfeit phishing resistance even if the UI displays a passkey logo.

## 8. Why Do OTP and OOB Still Differ from WebAuthn Against Phishing?

In OTP/TOTP/SMS, users **read a code and type it manually**. A fake site can capture the code and relay it almost instantly to the real site within the validity window. Adding a second device or short code TTL does not automatically bind the code to the **right domain**.

WebAuthn uses keys selected by RP ID and signatures covering client-constructed context data, paired with RP-side origin/RP ID verification. Hence a fake site on another domain **cannot create an assertion for the real domain merely by capturing a user-typed code**.

| Method | Replay resistant? | Resists fake-site phishing relay? | Notes |
|---|---|---|---|
| Proper TOTP, single-use verifier | Yes, if single-use | **No** | Fake site can capture fresh code and relay |
| Expiring, consumed SMS OTP | Yes, if properly configured | **No** | Adds SIM swap / number hijacking risks |
| Push approval / number matching | Depends on challenge design | **Not by default** | Can be steered or socially engineered into approving |
| Properly implemented WebAuthn/FIDO2 | **Yes** | **Yes**, against verifier/origin impersonation | RP must verify origin, RP ID, signature, and other conditions |
| Multi-device passkeys | **Yes** | **Yes**, when protocol-compliant | Must assess key sync/recovery and UV risks |

A **phishing-resistant** method does not mean users can never be tricked into doing something else; it means the **authentication protocol** limits leaking/relaying valid evidence to an imposter verifier without relying on the user to spot fake sites visually.

## 9. Limits of Phishing Resistance

FIDO2/WebAuthn is not a silver bullet against all fraud.

### 9.1. Hijacked Cookies/Sessions

If malware steals a **valid session cookie** *after* the user signed in with a passkey, the application may continue accepting the session until tokens are revoked/expired per policy. WebAuthn does not automatically stop all reuse of stolen session cookies.

Endpoint, cookie, and session protection, revocation mechanisms, and step-up for high-risk actions remain necessary.

### 9.2. Users Tricked Into Acting **Directly on the Real Website**

Fraudsters can lure users to sign in to the **actual real site** and manually perform unwanted actions, such as submitting wrong info or approving a bad transaction. Origin binding only confirms the **right service**, not that the user understood and consented to the content of every action.

Authorization, clear transaction content display, independent confirmation for high risks, and anomaly monitoring are needed.

### 9.3. Compromised Endpoint or Browser Application

A malware-controlled endpoint can hijack sessions, manipulate the UI, abuse app permissions, or steal data **post-authentication**. Phishing-resistant MFA does not replace OS protection, device management, and application security.

### 9.4. Weaker Secondary Login Paths

If a service supports passkeys yet still allows **resetting via compromised SMS or email**, attacks can route through recovery. Overall security is only strong when **enrollment, passkey replacement, recovery, and secondary access** are all controlled.

## 10. Device Theft: A Completely Different Risk Factor from Phishing

Stealing a phone/security key differs from building a fake website. Here, the attacker **physically holds the real authenticator** or a device holding synced credential copies.

Scenarios to separate:

| Scenario | Risk | What Must Be Checked |
|---|---|---|
| Lost **locked** phone | Finder has device, yet may not activate passkey | Screen lock, UV, key protection, recovery path |
| Lost **unlocked** phone | Can access open sessions, apps, or some passkey flows | Does RP re-require UV? Are sessions/tokens alive? |
| Stolen **touch-only** security key | Finder may hold possession factor and touch key | Is PIN/UV or another factor required? |
| Stolen security key **with mandatory UV** | Finder must bypass PIN/biometric step | Was PIN exposed, are PIN retries rate-limited? |
| Lost one machine holding synced passkeys | Credentials may remain on other valid devices | Sync account protection, copy inventory, credential revocation |
| Sync account compromised | Attacker may try pushing passkeys to their own device per provider mechanism | Sync fabric security, recovery, and new-device registration |
| Account owner leaked **device PIN** | PIN-based UV may no longer sufficiently protect | Change PIN, lock/revoke authenticator, protect sessions |
| Attacker hijacks RP session without device | Can act using existing session | Session controls, step-up, token revocation |

**Never conclude "losing a phone means losing the passkey" or "losing a phone doesn't matter because passkeys resist phishing."** Assess device lock state, UV method, active sessions, sync capability, and revocation.

## 11. User Presence (UP) Differs from User Verification (UV)

This is the single most important distinction when evaluating **stolen devices**.

### UP — Action Indicating Presence

For example, touching the capacitive button on a security key. UP shows physical interaction with the authenticator during the ceremony. It **does not prove the toucher is the legitimate owner**.

A FIDO2 key configured for **touch-only** can provide phishing-resistant and replay-resistant public-key authentication, yet **someone holding a stolen key can also touch it** if no other verification layer exists.

### UV — Checking the Authenticator User

Examples:

- Entering a security key's **PIN**.
- Using **fingerprint/face** via the device's verification subsystem.
- Using an authenticator-supported user verification mechanism per policy.

When the RP requests `userVerification: required`, it must **verify the UV flag** inside signature-protected authenticator data. Passing the option client-side without checking the server-side result is **insufficient**.

| Scenario | UP | UV | Assessment |
|---|---|---|---|
| Touch USB key with no PIN/biometric step | May be `true` | May be `false` | Proves interaction/key control; does not prove user was verified |
| Touch key then enter right PIN | `true` | `true` when authenticator reports valid | Increases protection if key is stolen |
| Phone verifies right biometric when using passkey | `true` or per ceremony | `true` upon proper completion | Biometric used to activate key locally |
| Machine unlocked long ago, no UV for this login | Possibly present | Must not default to `true` | RP must rely on real UV signal, not guess from screen state |
| WebAuthn server skips UV check despite required policy | Uncertain | Not enforced | RP-side control failure |

A passkey with UV satisfies the **key possession + activation factor** model under proper conditions. Yet final assurance still depends on authenticator type, key storage, account binding, sync/recovery, and system requirements.

## 12. How Are Biometrics Used in FIDO2/Passkeys?

**Biometrics are not a fingerprint password sent over the Internet.** In a typical passkey flow:

1. Authenticator holds or can access the **private key** corresponding to the credential.
2. User touches the fingerprint/face sensor or enters a PIN **on the device**.
3. Local mechanism evaluates whether activation is permitted.
4. Authenticator generates the WebAuthn signature and sets the **UV** signal if user verification succeeded.
5. RP verifies the signature and UV flag, **without receiving facial photos or raw fingerprint templates** via WebAuthn.

### Why Is This Helpful When a Device Is Lost?

Someone who finds a phone does not automatically have the owner's fingerprint. If the credential requires UV and PIN-guessing defenses are well protected, merely holding the device is **typically insufficient** to authenticate.

However, do not absolutize:

- **PINs can be shoulder-surfed or disclosed**; not all devices have equivalent protection.
- Users may enroll **multiple faces/fingerprints** on one device; who can add them must be controlled.
- Biometric sensors have error rates and may face spoofing attacks depending on device capability.
- Some devices have **fallback PIN** paths when biometrics fail.
- A device compromised at OS level or by a high-privilege app poses risks outside the WebAuthn ceremony.
- A previously unlocked **lock screen** is not sufficient evidence for the RP to assume a UV flag.

According to NIST, **a biometric trait is not considered a standalone authenticator on its own**; it must be combined with a physical/key authenticator in an appropriate model. Biometric data protection, accessibility, and valid PIN options must all be evaluated.

## 13. Synced Passkeys and Device-Bound Passkeys: Different Trade-Offs

The FIDO Alliance distinguishes:

- **Device-bound passkey:** credential held on a single authenticator, e.g., a security key, **not synced to other devices** under that model.
- **Synced passkey:** credential that can be **synced/recovered** via a provider's key-management mechanism (*sync fabric*) for use across authorized devices.

Both can provide **replay and phishing resistance** when using WebAuthn properly. The big differences are **key management, recovery, risk of copying/moving to other devices, and assurance level**.

| Aspect | Device-Bound | Synced |
|---|---|---|
| Device-loss experience | Usually needs backup key or recovery | Can sign in from another synced device |
| Key export/transfer capability | By design does not leave authenticator | Has key transfer/recovery mechanism inside sync system |
| Scope requiring protection | Device/key and PIN/UV | Device, PIN/UV, **sync account, and sync/recovery mechanism** |
| When one device is stolen | Protect and revoke corresponding credential | Assess copies, sync state, sync account, and credential |
| Eligibility for NIST AAL3 | Possible, **if** all non-exportable key and hardware rules are met | **No**: synced keys are exportable, failing AAL3 |
| Phishing resistance | Yes if proper WebAuthn | Yes if proper WebAuthn |
| Protection against lost PIN/session theft | Not automatically eliminated | Not automatically eliminated |

**Do not infer "synced passkey = unsafe for everyone."** Syncing reduces reliance on SMS recovery and avoids complete lockouts when a device breaks. Yet for high-privilege accounts or very high assurance needs, a **device-bound, non-exportable** model may be more suitable.

### Backup State and Counter in WebAuthn

WebAuthn has flags:

- **BE – Backup Eligibility:** credential is eligible for backup/sync per declared capability.
- **BS – Backup State:** credential is currently backed up per authenticator-supplied info.
- **signCount:** counter that can help spot certain anomalies, though not necessarily incrementing in synced passkeys.

RPs can use these signals in risk policies, **yet must not treat them as sole proof** of which specific device holds the key or that a credential definitely cannot be copied. Nor should signCount replace challenge verification.

## 14. NIST Assurance Levels: AAL2 and AAL3 Are Not Alike

NIST SP 800-63B-4 distinguishes **Authentication Assurance Levels** by assurance requirements.

**AAL2** requires appropriate multi-factor authentication, replay resistance, and corresponding cryptographic/session conditions. NIST describes **syncable WebAuthn authenticators** as potentially suitable for AAL2 when meeting applicable rules, including **UV**; merely seeing a "passkey" label is not enough to conclude compliance.

**AAL3** has stronger requirements: authenticator uses **non-exportable** private keys, hardware protection, phishing resistance, and meets other conditions. **Synced passkeys do not satisfy AAL3** per NIST because the sync model makes keys exportable/transferable.

| Question | How to Evaluate |
|---|---|
| Valid WebAuthn signature? | Insufficient to confirm MFA; check UV/combined factors |
| UV flag actually verified? | An important part of confirming the activation factor |
| Can the key be synced/exported? | Suitable for some assurance levels, **insufficient** for AAL3 |
| Does authenticator have key-protection hardware? | Important when non-exportable keys are required |
| Origin/RP ID and replay protection verified? | Mandatory to realize WebAuthn's core benefits |
| Enrollment/recovery and sessions protected? | Required to preserve assurance outside the signature step |

Do not apply NIST AAL thresholds as an "automatic stamp" across all services. Organizations must choose assurance levels based on **risk, requirements, and actual deployment conditions**.

Source: [NIST SP 800-63B-4 – Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/).

## 15. Registering a New Passkey Is a Sensitive Security Event

An attacker need not break FIDO2 cryptography if they can **register their own passkey onto someone else's account** via a hijacked session or weak recovery path.

Credential registration/addition workflows should:

1. Identify the account and verify identity appropriately, especially at initial enrollment.
2. For active accounts, require commensurate **re-authentication/step-up** when adding new credentials.
3. Verify `origin`, RP ID, registration challenge, and WebAuthn conditions.
4. Accept the credential only after completing the registration protocol and accurately storing public key/credential ID.
5. Notify of credential addition via a **pre-verified channel**, not just the newly altered channel.
6. Log timestamp, credential type, request source, and applied policy; never log private keys, PINs, or biometric data.
7. Let users inventory, label, and revoke unused credentials.

**Never use a simple emailed link as strong identity proof** when provisioning privileged accounts; bootstrapping conditions must be risk-designed.

## 16. Lost Phone/Key: Safe Incident Response Workflow

When a device used for passkeys is lost, **do not just change the password**: the account may be passwordless, and risk may lie in credentials, sessions, sync accounts, or recovery channels.

### For Users

1. Use a **trusted remaining device and channel** to access account settings, avoiding urgent links in strange messages.
2. Report the lost device and **lock/locate/remote-wipe** if supported by the vendor/platform; do not assume remote wipe executes immediately while offline.
3. Review the list of **registered passkeys/security keys** and revoke at-risk credentials. With synced passkeys, assess whether revoking a credential impacts remaining devices.
4. Revoke suspicious **sessions and tokens**, checking recent device logins and sensitive actions around the incident time.
5. Protect the **sync account** and recovery channels if passkeys sync; audit authorized devices.
6. Register a new backup passkey/key via a verified flow, avoiding total reliance on weak SMS.
7. Monitor alerts, transactions, and unusual activity; contact financial/relevant services if needed.

### For Organizations/IdPs

| Stage | Action |
|---|---|
| **Verify** | Is the person reporting the lost device the identity owner or authorized party? |
| **Scope** | Which credential, which account, which device, synced or device-bound type? |
| **Contain** | Revoke credential where possible, lock/temporarily restrict access, revoke related sessions/tokens |
| **Investigate** | Any strange logins, new credentials added, recovery changes, privileges, or transactions? |
| **Recover** | Provision new methods via appropriate identity proofing/re-authentication |
| **Post-check** | Test revoked credential is rejected; old sessions handled per policy |
| **Lessons** | Review permissions, alerts, UV policies, sync, recovery, and session lifetimes |

**Special note on synced passkeys:** multiple devices may share the same credential. RPs sometimes **cannot revoke just one synced copy** while keeping other copies of the same credential active. When risk is high, it may be necessary to **revoke that credential at the RP then register a new credential** while securing the sync system; exact options depend on platform.

## 17. Recovery Flaws: How to Ruin a Good FIDO2 Design

Suppose admin staff can only sign in with a PIN-protected security key. Yet support allows **removing the key and registering a new one** after a phone call providing date of birth and an SMS OTP code.

In this model, the **recovery path is weaker than normal sign-in**. Attackers will not need to steal keys or build phishing sites for signatures; they can target support procedures.

### Recovery Policies to Review

- Is there a pre-registered **backup key/passkey**?
- If all devices are lost, how is **identity proofing** performed, by whom, and over which channel?
- Who has authority to **delete credentials**, grant temporary access, or add authenticators; is dual approval needed for high privilege?
- Are there **independent alerts**, temporary path expiration, and anomaly monitoring?
- Upon recovery, are **suspected compromised credentials and old sessions revoked**?
- Is **commensurate MFA/UV** required according to post-recovery risk?

**Principle:** recovery must be a **controlled authentication and identity-governance workflow**, not an unconditional "skip MFA" button.

## 18. Real-World Scenario A — Replaying an Old Login Signature

**Context:** A service uses passkeys. An old WebAuthn response was captured from a test environment. An authorized tester replays that exact payload to see how the server handles it.

**Correct outcome:** The RP is waiting for a fresh challenge and rejects the response containing the old challenge. Even if the same challenge happened to remain active, **consumed** state must block a second successful authentication.

**Lesson:** a "cryptographically valid" signature **is not enough**. Accurate challenge and challenge lifecycle are needed. `signCount` does not replace this mechanism.

## 19. Real-World Scenario B — Fake Site Resembling HR System

**Context:** Employee B is lured to `https://hr-example.com` while the real service lives at `https://hr.example.com` with RP ID `example.com`.

**Correct outcome:** browser/authenticator will not create a valid assertion for the real RP from the fake origin; the real RP also rejects unknown origins if any response is forwarded.

**Lesson:** WebAuthn's phishing resistance stems from **key scoping and origin checks**, not users' visual recognition ability. Yet if B is tricked into doing a wrong action **on the real site**, other controls must still engage.

## 20. Real-World Scenario C — Finding a Security Key Without Knowing the PIN

**Context:** Admin C loses a physical FIDO2 key. The RP requires user verification. The finder can touch the button yet does not know the PIN.

**Assessment:** possessing and touching the key is **insufficient** if the RP enforces UV and the authenticator properly resists PIN guessing. Conversely, if the RP only requires UP, the finder may have a chance to use the authenticator without knowing the owner, especially if the account lacks an additional factor.

**Lesson:** **replay resistance and phishing resistance may still work**, yet they do not replace user checks when a key is stolen.

## 21. Real-World Scenario D — Losing a Phone with Synced Passkeys

**Context:** User D loses their phone yet still has the passkey on a synced laptop; they want to keep signing in.

**Positive side:** may avoid SMS resets, reducing account lockout risk.

**Risk:** the lost phone may still have open sessions; an attacker might know the PIN; the sync account could be targeted. If the credential is synced, user/RP must understand revocation may affect **all copies of that credential**.

**Lesson:** **recoverability** and **stolen-device resistance** must be engineered together, rather than viewing key syncing as purely good or purely bad.

## 22. Real-World Scenario E — Safe Passkey, Stolen Web Session

**Context:** User E completes a passkey login with UV on the real site. Afterward the PC gets malware and the app's session cookie is copied.

**Risk:** the session can be reused without generating a new WebAuthn assertion. The system may still record that **MFA succeeded** earlier.

**Lesson:** session and device protection, token revocation, and step-up for sensitive actions are separate controls. **Never use "has passkey" as the answer for every form of account takeover.**

## 23. Negative Testing and Acceptance Criteria

The tests below must only run against **test accounts and systems authorized for testing**, never using someone else's credentials or devices.

| Test Case | Expected Result |
|---|---|
| Properly signed assertion containing an **old challenge** | Reject |
| Re-submitting an already-successful assertion | Reject, issue no additional session |
| Two concurrent requests trying to consume one challenge | At most one succeeds |
| Valid signature yet wrong **origin** | Reject |
| Valid key yet wrong **RP ID/rpIdHash** | Reject |
| `clientDataJSON.type` is not the expected ceremony type | Reject |
| Wrong credential ID / public key not bound to account | Reject |
| Config requires UV yet assertion has `UV=false` | Reject |
| UP-only by touching key in a UV-mandatory flow | Insufficient to complete |
| signCount equals 0 on valid synced credential | Do not automatically treat as replay when challenge and other checks pass |
| Device/key reported lost and credential revoked | Disallow new logins with that credential |
| Old sessions after loss report | Handled per defined revocation/session policy |
| Adding new passkey from high-risk session | Requires appropriate re-authentication/step-up and audit |
| Recovery via weak SMS-only on an FIDO2-required account | Must not silently downgrade authentication assurance |
| RP receives assertion from subdomain not in allowlist | Reject if origin is unapproved |
| Web session hijacked post-auth | Must have controls outside WebAuthn: detect, revoke, step-up |

**Three essential criteria:** (a) **old** responses cannot sign in; (b) **fake sites** cannot obtain valid evidence for the real RP; (c) **holders of lost devices** cannot bypass UV/policy and effective revocation paths exist.

## 24. Risk-Based Policy Matrix

| User Group | Auth Option to Consider | Supplemental Control Layers |
|---|---|---|
| General consumers | Passkey with UV and suitable backup | Device protection, OS updates, session management |
| Employees accessing sensitive data | FIDO2/passkey with UV, assessing assurance and sync | Step-up, permission checks, unfamiliar-device alerts |
| Privileged administrators | **Device-bound, non-exportable** security key, mandatory UV per assurance | PAM, just-in-time privileges, approvals, and monitoring |
| Accounts on shared devices | Personal authenticators or proper identity isolation | Never store passkeys/sessions in shared OS accounts |
| Users with diverse accessibility needs | Allow policy-compliant PIN/biometrics/devices | Secure recovery options, avoid forcing one sensor type |
| Users losing devices | Backup credential or controlled recovery | Revoke device/credential, sessions, and alert |
| Emergency / break-glass accounts | Separately governed emergency access mechanism | Clear owner, alerts, periodic drills, not for daily use |

**No "one size fits all" policy exists.** Systems must assess assets, privilege levels, recoverability, managed devices, and recovery risks. A synced passkey can fit general users very well; a device-bound credential may be necessary when targeting the highest assurance.

## 25. Misconceptions Leading to Design Flaws

| Claim | Verdict | Explanation |
|---|---|---|
| "A valid signature is enough to log in, no fresh challenge needed." | **False** | Must prevent replay and check request state |
| "Sign counter is the primary replay defense." | **False** | Challenge freshness and ceremony verification are central |
| "FIDO2 keys resist phishing because codes are longer than OTPs." | **Wrong reason** | Strength comes from public keys and RP/origin binding |
| "If a site looks identical to the real site, passkeys will run." | **Generally false** | Fake domains cannot arbitrarily use the real RP's credentials |
| "Passkey users never suffer session theft." | **False** | Post-auth cookies/tokens still require protection |
| "Touching a security key verifies the rightful owner." | **False** | Touch is UP, not synonymous with UV |
| "Every screen unlock produces valid UV for WebAuthn." | **False** | RP must verify UV inside assertions per policy |
| "Biometrics must be sent to the server for comparison." | **False in standard flows** | Typical passkey matching happens locally |
| "Every passkey exists on only one machine." | **False** | Both synced and device-bound types exist |
| "Synced passkeys automatically meet AAL3." | **False** | NIST AAL3 requires non-exportable keys and other conditions |
| "Losing one synced-passkey device always loses the account." | **False** | Valid copies and secure recovery may exist |
| "Exposed PIN has no impact because WebAuthn resists phishing." | **False** | Device theft + PIN is a different threat model |
| "Deleting a passkey on a lost phone kills all web sessions." | **False** | Sessions/tokens must be handled separately |
| "SMS account recovery doesn't matter since login uses FIDO2." | **False** | Weak recovery paths can nullify strong login methods |

## 26. Self-Assessment Exercises

### Exercise 1 — Classifying Three Threats

Given three event logs: (A) receiving an old assertion with yesterday's challenge; (B) access from a lookalike domain; (C) request using a lost security key.

**Task:** identify which scenario is replay, phishing, or stolen device; which decisive control must operate in each case.

### Exercise 2 — Replay and signCount

A synced passkey has `signCount=0` on every authentication. The RP generates a fresh challenge each time and fully checks origin, RP ID, signature, and UV.

**Task:** can every login be concluded as a replay? Explain why signCount cannot replace challenge.

### Exercise 3 — Fake Site and RP ID Scope

Real service at `https://login.example.com` has RP ID `example.com`. A fake site at `https://login-example.com` tries requesting the passkey used for the real RP.

**Task:** explain checks at browser/authenticator and RP; why checking only signature while skipping origin is wrong.

### Exercise 4 — Security Key with UP but No UV

An admin account allows signing in with a touch-only key. The key is lost.

**Task:** determine what might remain safe against replay/phishing, what is unsafe against key theft, and how to fix UV policy.

### Exercise 5 — Lost Synced Phone

Phone is lost yet user still has a laptop with the synced passkey. The cloud account holding passkeys shows unfamiliar login signs.

**Task:** propose an order for securing cloud/sync account, device, RP credentials, sessions/tokens, and recovery; distinguish revoking *one credential* from managing its *copies*.

### Exercise 6 — PIN and Biometrics

Someone argues "the server doesn't receive fingerprints so biometrics aren't involved in authentication at all."

**Task:** explain local key activation, UV flag, and the meaning of possessing an authenticator plus PIN/biometrics.

### Exercise 7 — Stolen Cookie

A user signs in securely with a passkey, then the browser's cookie is hijacked.

**Task:** explain why challenge/RP ID/UV checks could all succeed yet an incident still happens; propose session controls.

### Exercise 8 — Recovery via SMS

An app requires PIN-protected FIDO2 keys for privileged staff, yet support can reissue credentials using SMS codes.

**Task:** describe the lifecycle weakness and propose identity verification, approvals, alerts, and revocation without lowering assurance.

## 27. Short Review Questions

1. What three problems do replay resistance, phishing resistance, and stolen-device protection address?
2. Where is a challenge generated and what is it used for?
3. Should a valid signature with an old challenge be accepted?
4. How does `origin` differ from `RP ID`?
5. Why must WebAuthn verify both `rpIdHash` and `origin`?
6. Are two devices returning the same OTP code automatically phishing-resistant?
7. Does `UP=true` prove the rightful device owner?
8. What does `UV=true` tell you, and what must the RP do when requiring UV?
9. Must raw biometric data be sent to the RP in WebAuthn?
10. How do synced passkeys differ from device-bound passkeys?
11. Why are synced passkeys unsuitable for NIST AAL3?
12. Why does `signCount` equal to 0 not prove replay?
13. Does a phishing-resistant method automatically protect stolen session cookies?
14. If an attacker obtains both the security key and PIN, which risk rises?
15. Why is the new-credential binding workflow an important attack target?
16. When losing a phone with passkeys, is deleting the app alone enough?
17. When should sessions/tokens also be revoked after an incident?
18. Is a QR code used for passkey authentication always phishing-resistant proof on its own?

**Hints:** (1) freshness/right service/right activator; (2) RP generates fresh random value; (3) no; (4) origin includes scheme/host/port, RP ID scopes credentials by domain; (5) protects keys and requesting page origin; (6) no; (7) no; (8) local user check occurred, RP must verify signed flag; (9) no; (10) presence/absence of key sync mechanism; (11) fails non-exportable key rule; (12) synced credentials may lack incrementing counters; (13) no; (14) holder can pass PIN UV; (15) attacker can attach own key to account; (16) no; (17) when session/token theft, device loss, or sensitive credential change is suspected; (18) no, depends on protocol/origin and verification.

## 28. Conclusion

Three protective capabilities must be evaluated **separately**:

- **Replay resistance:** WebAuthn puts a fresh random challenge in signed data; the RP verifies the request and accepts it once only. Never use sign counter as the sole condition.
- **Phishing resistance:** credentials are scoped by RP ID; RP verifies origin, RP ID, and signature. This is a cryptographic advantage distinct from typing OTPs manually on a webpage.
- **Stolen-device protection:** requires **effective UV** (PIN/biometrics or equivalent), key protection, device/sync-account security, credential revocation capability, and trustworthy recovery workflows.

Phishing resistance **does not automatically prevent** malware, stolen cookies, users tricked into approving actions on the real website, or help desk issuing passkeys to the wrong person. A trustworthy MFA program must combine **cryptographic protocols, devices, sessions, privileges, credential lifecycle, and recovery**.

## Official References

- [W3C – Web Authentication Level 3](https://www.w3.org/TR/webauthn-3/): RP ID/origin terms, `clientDataJSON`, `authenticatorData`, `UP/UV`, `BE/BS`, `signCount`, and assertion verification procedures.
- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): replay resistance, verifier-name binding, key protection, and authenticator lifecycle.
- [NIST SP 800-63B-4 – Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL2/AAL3 requirements, UV, phishing resistance, and non-exportable keys.
- [NIST SP 800-63B-4 – Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): exportable/non-exportable keys, biometrics, stolen-device protection, and syncing.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): distinguishing synced/device-bound passkeys, cryptographic authentication, and on-device biometric processing.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA factors, device protection, recovery, and changing authentication methods.
