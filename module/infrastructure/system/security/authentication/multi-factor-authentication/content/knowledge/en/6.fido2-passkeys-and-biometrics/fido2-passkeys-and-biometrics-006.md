# User Presence, User Verification, and Meeting MFA Requirements

One security key requires a **finger touch** at sign-in. Another passkey requires a **PIN or face recognition**. Both use FIDO2/WebAuthn technology and both can resist many phishing attacks, yet they **do not necessarily prove the same number of authentication factors**.

In FIDO2, two signals must be distinguished:

- **User Presence (UP):** the authenticator confirms a presence interaction occurred, such as the user touching the key.
- **User Verification (UV):** the authenticator verifies the person authorized to use the key, such as via a local PIN or biometrics.

Touching a key does not automatically become user verification. Conversely, **a passkey with properly verified UV** can combine control over a cryptographic key (*something you have*) with a PIN (*something you know*) or biometrics (*something you are*) in **a single sign-in**, without needing an additional OTP screen.

This lesson belongs to the **FIDO2, Passkeys, and Biometrics** chapter in general **multi-factor authentication (MFA) security** knowledge. The content is independent of programming languages, operating systems, and service providers.

> **Key takeaway:** UP answers "was there interaction with the authenticator?", while UV answers "did the authenticator verify the user?" To claim a flow **satisfies MFA**, you must also examine **which independent factors were actually verified**, the service's policy, and the authenticator's assurance level.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the roles of **authenticator**, **relying party (RP)**, browser/client, and **public–private keys** in FIDO2/WebAuthn.
- Distinguish UP, UV, local PIN, biometrics, device unlock, and touching a key.
- Read the conceptual meaning of the **UP** and **UV** flags in WebAuthn responses.
- Distinguish WebAuthn `userVerification` policies: `required`, `preferred`, and `discouraged`.
- Determine when a UP-only key is **single-factor**, when **password + key** becomes MFA, and when **passkey + UV** can be a multi-factor authenticator.
- Understand why **passwordless, phishing-resistant, and MFA** are three related but non-synonymous properties.
- Evaluate PINs/biometrics regarding security limits, privacy, and accessibility.
- Recognize the impact of **synced passkeys**, device-bound credentials, AAL policies, and attestation.
- Build checklists for verifiers, factor enrollment, re-authentication, recovery, and security testing.

## 2. What Does FIDO2/WebAuthn Prove?

FIDO2 typically comprises **WebAuthn** – the standard/API between service, browser, and authenticator – along with **CTAP** used when the client communicates with certain authenticators, such as external security keys over USB, NFC, or Bluetooth.

During registration, the authenticator generates or manages a **public-key credential** for the service. The service stores the public key and credential identifying information; the **private key** is held and protected by the authenticator's mechanism. During sign-in, the authenticator **signs a fresh challenge**, and the service verifies the result against the registered public key.

```mermaid
sequenceDiagram
    participant U as User
    participant C as Browser / Client
    participant A as Authenticator
    participant R as Service (RP)
    U->>C: Open legitimate service
    C->>R: Request authentication
    R-->>C: Challenge + RP ID + UV policy
    C->>A: Request assertion
    A->>U: Touch / PIN / biometric per policy
    U-->>A: Required interaction
    A-->>C: Signature + authenticatorData (UP, UV...)
    C->>R: Return WebAuthn assertion
    R->>R: Verify challenge, origin, RP ID, signature, flags
    R-->>C: Authentication result
```

WebAuthn's strength lies in cryptographic evidence **bound to the expected RP ID/origin**. A fake site on an unmatched domain generally cannot obtain a valid signature to sign in to the real RP when client and verifier follow the standard.

**Phishing resistance does not automatically mean MFA.** A cryptographic key proving only key control can still resist phishing, even without proving a second factor.

## 3. What Is User Presence (UP)?

**User Presence** is a check at the authenticator indicating the user **performed a presence interaction** for the cryptographic operation.

Common examples:

- Touching a button or capacitive pad on a security key.
- Approving a presence prompt according to the authenticator's mechanism.
- Performing an interaction that the device uses as a sign that a user is present.

In WebAuthn authenticator data, the **UP** flag indicates the presence test succeeded. For standard WebAuthn assertion flows, the verifier checks UP per protocol rules.

### What Does UP Not Prove?

UP **does not implicitly prove**:

- That the person touching is the legitimate account owner.
- That a PIN was entered or fingerprint/face was checked.
- That the person read and understood the transaction being executed.
- That the device verified the user's real-world identity.
- That the authenticator meets a specific AAL assurance level.

Example: a security key without a PIN enabled—anyone holding the key and able to touch it **can** satisfy the UP check. That can be evidence of **control over a physical possession**, but not yet evidence of **knowledge** or **biometrics**.

**UP is not equivalent to "confirming the exact transaction."** For money transfers or major privilege grants, systems need separate context confirmation, authorization, and session controls.

## 4. What Is User Verification (UV)?

**User Verification** is the process where the authenticator **locally verifies someone authorized to use the credential**, prior to or during the cryptographic operation via an authenticator-supported mechanism.

Some methods:

| UV Mechanism | Contributing Factor Type | Scope |
| --- | --- | --- |
| **Security key PIN** | Something the user knows | PIN checked inside the authenticator's mechanism |
| **Local device PIN/passcode** | Something the user knows | Can be used by the platform to activate the credential per policy |
| **Fingerprint** | Biometric characteristic | Matched on the device/authenticator |
| **Facial recognition** | Biometric characteristic | Matched via on-device verification mechanism |
| **Other local method** | Depends on certified mechanism | Authenticator and applicable policy must be evaluated |

When the local check succeeds, the authenticator can set the **UV** flag in signature-protected WebAuthn data. The RP verifies the **flag and signature**, and normally **does not receive the PIN, facial image, or raw fingerprint template**.

### What Does UV Mean, and What Does It Not Mean?

UV gives the RP evidence that **the authenticator reports having verified the user** via its mechanism. However:

- The UV flag **does not necessarily reveal whether a fingerprint or PIN** was used.
- It **does not by itself determine the legal name or identity** of the person who just verified.
- If multiple people know the PIN or have enrolled biometrics on a shared device, UV cannot distinguish them at the RP level.
- UV trustworthiness depends on the **authenticator, configuration, key protection, client path, and device provenance evidence** when required by policy.

**Do not use "touched the key" interchangeably with "verified the user."** The two events serve different security purposes.

## 5. Comparing UP and UV

| Question | **UP – Presence** | **UV – Verification** |
| --- | --- | --- |
| What is confirmed? | Interaction occurred with the authenticator | The person authorized to use the authenticator was verified |
| Example | Touching the key | PIN, fingerprint, facial recognition |
| Requires a secret/personal trait? | Not necessarily | Requires a corresponding local verification mechanism |
| Flag in WebAuthn | `UP` | `UV` |
| Sufficient alone to form MFA? | **No** | **Cannot conclude without considering key control and policy** |
| Can both occur in one action? | Yes | Yes |
| Relation to proof of key possession? | Demonstrates interaction with authenticator | Adds an activation factor for using the key |
| Proves exact transaction or real-world person? | No | No |

**Neither UP nor UV replaces the WebAuthn signature.** The signature proves control of the credential's key; UP/UV provide information about **how the authenticator authorized performing that operation**.

## 6. When Is an Authentication Operation Considered MFA?

MFA requires **at least two different authentication factor categories** proved through a sufficiently trustworthy process.

Three common factor categories:

1. **Knowledge:** password, PIN, or activation secret the user remembers.
2. **Possession/control:** security key, device/authenticator holding cryptographic keys.
3. **Inherence:** biometrics verified through an appropriate mechanism.

In WebAuthn, two ways of constituting MFA must be distinguished.

### Approach A — Two Coordinated Authenticators/Factors

A service requires:

- **Account password** verified by the verifier.
- **UP-only FIDO key** verified by the verifier via valid signature.

If the password and key control are **two independent pieces of evidence**, this can be MFA: *knowledge + possession*. The FIDO key does not necessarily need its own PIN in this case.

### Approach B — One Multi-Factor Cryptographic Authenticator

A passkey/authenticator has:

- A protected cryptographic key usable only by the authenticator.
- **Local PIN or biometrics** required to activate the authentication operation.
- WebAuthn data with **valid UV**, checked and enforced properly by the RP.

When technical and policy conditions are met, this can act as a **multi-factor cryptographic authenticator**: key control + activation factor. Users can sign in **without an account password** and still have MFA.

**Do not just count screens in the UI.** One passkey use with UV can verify two factors; two screens asking for a password and a security question still belong only to *knowledge*.

## 7. Case Matrix: UP, UV, and MFA

| Flow | Has UP/UV? | Factors Actually Participating | Can Satisfy MFA? |
| --- | --- | --- | --- |
| Password only | WebAuthn N/A | Knowledge | **No** |
| Touch-only FIDO key, no password | UP, no UV | Key control | **Not solely via UP** |
| Password + touch-only FIDO key | UP, no UV on key | Knowledge + key possession | **Yes**, if both are properly verified |
| Passkey + local PIN, no password | Valid UP/UV per protocol | Key possession + knowledge | **Possibly**, if authenticator/policy qualify |
| Passkey + local biometrics, no password | Valid UP/UV per protocol | Key possession + inherence | **Possibly**, if authenticator/policy qualify |
| Passkey accepted when UV is absent | UP, UV = 0 | Usually proves key only | **Does not satisfy MFA alone** without another factor |
| Two consecutive passwords | WebAuthn N/A | Two instances of "knowledge" | **No** |
| Password + passkey with UV | UP/UV if enforced | Can involve multiple factors | **Yes**, though high AAL cannot be inferred solely from step count |

**"Possibly"** is not an AAL or FIPS certification. One must verify the activation mechanism, key control, exportability/syncing, how the verifier handles UV, and the enrollment/recovery lifecycle.

### Common Pitfall Example

A service **does not require UV**; users sign in with a touch-only key. The vendor markets the product as "passwordless MFA" because there is no password and a FIDO key is used. That claim **cannot be inferred from the described flow alone**: the service has phishing-resistant cryptographic authentication, yet has not proved a second factor.

Conversely, a touch-only key can be a **very useful second factor** when paired with an account password.

## 8. At What Level Does WebAuthn Request UV?

WebAuthn lets an RP express its need for user verification via three values:

| `userVerification` | RP Intent | Consequence for Authentication |
| --- | --- | --- |
| `required` | **Mandatory UV** | If UV cannot be performed, the flow must fail; RP checks UV in response |
| `preferred` | **Prefer UV** | May accept a response without UV, depending on policy |
| `discouraged` | **Not requested/not desired** | Should not rely on UV to confirm MFA; does not prohibit all authenticators from verifying anyway |

This is a policy sent in the **credential creation/retrieval request**, yet **the final trust decision must reside in the verifier**.

### The Pitfall with `preferred`

If an application intends to **enforce MFA** yet sends `preferred`, an authenticator may return a response with **UV = 0**. If the backend still allows sign-in as an MFA case, the system has **falsely elevated the assurance level**.

Therefore, for passwordless flows needing UV to satisfy MFA:

- RP requests `userVerification: required` in the protocol.
- RP checks the UV flag in the signature-verified result.
- If UV is absent, RP **must not mark "MFA satisfied"**; reject or require another factor per policy.
- Enforce consistently across both **registration** and **sign-in**, avoiding configuring one way at registration and enforcing another way later.

**However, `required` + UV = 1 is not yet a complete AAL certification.** Authenticator mechanisms, credential management, account recovery, and other requirements must still be considered.

## 9. How Are UP/UV Included in Cryptographic Evidence?

In WebAuthn, the authenticator returns **authenticatorData**. It contains:

- Hash of the **RP ID** (`rpIdHash`).
- Flags byte, including **UP** and **UV**.
- Related state/metadata, potentially including a counter or extension data.

During authentication, the authenticator creates a signature over authenticator data and the hash of client data containing **challenge/origin**. Thus the verifier can check that the relevant flags are part of the signature-protected output **from the right credential**.

```text
Request from RP:
  challenge + RP ID + userVerification policy
                     |
                     v
Authenticator performs authentication:
  (UP interaction) + (UV verification if needed)
                     |
                     v
Result:
  authenticatorData { rpIdHash, flags: UP/UV/... }
  clientDataJSON { challenge, origin, type, ... }
  signature
                     |
                     v
RP verifies signature + challenge + RP ID + origin
  and checks UP/UV per policy
```

**Do not read the UV flag from an unprotected client-declared value and immediately trust it.** State must come from the **properly verified WebAuthn response**, and the credential must be bound to the requested account.

## 10. What Must the Verifier Check?

An RP implementing WebAuthn must enforce at minimum the conditions matching the standard's verification algorithm:

1. **Challenge** matches the recently issued request, is unexpired, and is bound to the active transaction/session.
2. **Origin** matches an application/domain accepted by the RP, including special rules only when explicitly configured.
3. **RP ID** matches and `rpIdHash` in authenticatorData is accurate.
4. **Operation type** is right: an authentication response is not confused with registration.
5. **Credential ID/public key** belongs to the right account and is permitted for the current request.
6. **Signature** is valid and covers the specification-defined data.
7. **UP** satisfies the WebAuthn presence check requirement.
8. **UV** equals 1 if the RP requires user verification.
9. Supplemental data like **counter, backup flags, and extensions** are processed correctly per definitions and policy.
10. **Replay prevention and session controls:** a response cannot be reused for another request, and post-login privileges are granted appropriately.

**The process is not merely "looking for UV = 1."** A UV flag taken from a response without a valid signature or bound to the wrong challenge/RP **proves nothing trustworthy**.

### Sample Decision Flow (Language-Neutral Pseudocode)

```text
Upon receiving WebAuthn result:
    If challenge / origin / RP ID / credential is invalid:
        REJECT

    If signature is invalid:
        REJECT

    If UP is missing per protocol conditions:
        REJECT

    If policy requires UV:
        If UV != 1:
            REJECT or require another factor
        Else:
            mark UV requirement satisfied for transaction

    If policy requires two factors:
        VERIFY two distinct factor categories were actually proved
        Do not infer solely from device name or the word "passkey"

    If all conditions pass:
        ISSUE SESSION and permitted assurance level
```

This is a **verification model**, not runnable source code; real implementations need standards-compliant WebAuthn libraries/stacks alongside appropriate session, registration, and revocation controls.

## 11. Authenticator PIN Differs from Account Password

Two strings entered by a user can look alike yet differ in **where they are verified** and **their purpose**.

| Feature | Account Password | Authenticator Activation PIN |
| --- | --- | --- |
| Verifying component | Service/verifier or corresponding auth system | Authenticator or trusted local environment |
| Purpose | Proves something known to the service | Authorizes use of the protected private key |
| Sent raw to RP? | N/A for PIN; password goes through service auth flow | **No**; RP typically receives only WebAuthn evidence |
| Is exposing PIN enough to use passkey remotely? | Different context | Usually **insufficient** if attacker lacks control of credential/device |
| Primary risks | Phishing, reuse, password guessing | Weak PIN, entering on wrong UI, device loss, retry limits |

An internal security-key PIN is an **activation secret**; it does not turn into a "website password" merely because the user has to type digits. The authenticator must limit wrong attempts and protect private-key usage per required assurance level.

**Do not automatically conclude an unlocked device means the RP received UV for a new assertion.** Inspect the actual WebAuthn mechanism executed and verify the UV flag in the result.

## 12. What Role Do Fingerprints, Faces, and Biometrics Play?

Biometrics can be used by an authenticator to **activate key usage permission**. In the standard WebAuthn model:

1. Device captures a biometric sample (e.g., fingerprint/image).
2. Local mechanism compares against protected reference data.
3. If matched, the authenticator permits performing the cryptographic operation.
4. RP receives the **signature and UV signal** per WebAuthn, **without needing the original fingerprint/face template**.

NIST SP 800-63B-4 emphasizes that **a biometric characteristic is not a standalone authenticator on its own**: when used as an authentication factor, it must be bound to a physical authenticator per appropriate requirements.

### Specific Risks

- **False match/false non-match:** falsely accepting an imposter or falsely rejecting a legitimate user.
- **Presentation attack:** using spoofed fingerprints, photos, masks, or sensor-deceiving techniques.
- **Exposed biometric data:** hard to "rotate" a fingerprint like changing a PIN.
- **Shared devices:** multiple people may enroll biometrics on one device; UV does not identify which person at the service level.
- **Accessibility:** not everyone can use a given sensor type.

**Best practices:** prefer on-device biometric processing, protect reference data, enforce retry limits, implement appropriate anti-spoofing, and permit an alternative activation method such as a PIN **when policy allows**.

### UV Does Not Mean "The Website Just Scanned Your Face"

The RP normally lacks data to know **whether face, fingerprint, or PIN was used**. It receives an authenticator-protected signal. If regulatory/device policies require an exact verification modality or specific hardware, supplemental assessment and evidence are needed; do not infer solely from UV = 1.

## 13. Biometrics Are Not Real-World Identity Proofing

Three concepts must be separated:

- **Biometric recognition:** machine checking whether a biometric trait matches reference data.
- **User Verification (UV):** authenticator confirming a person is permitted to use a credential via a local mechanism.
- **Identity proofing:** organization verifying a registrant's real-world identity, a separate process.

An attacker can register **their own device** to someone else's account via a weak recovery flow. Afterward they use **their own real fingerprint** to pass UV on that device. UV succeeds, yet **the account–authenticator binding was wrong from registration**.

Therefore, **UV cannot fix abused enrollment**. Security requires protecting credential issuance, passkey addition/removal, recovery, and account revocation.

## 14. Re-Verify Every Time or Just Device Unlock?

For sensitive operations, many assume **UV = 1** means the user scanned their fingerprint one second ago. This inference does not always hold.

Depending on the authenticator/platform, local verification may be **managed by a session or activation cache**. A UV result proves the authenticator reports applying user verification in the transaction per its rules; the RP **must not assume the exact timestamp of a biometric scan or a specific UI prompt** solely from the UV flag.

For systems needing re-authentication on high-value transactions:

- Define the **assurance level** and **session freshness** required by the business process.
- Issue a **fresh WebAuthn request** with its own challenge and appropriate UV requirement.
- Ensure authenticator/activation factor policies match requirements; for strict standards, review per-event activation requirements.
- Combine with **transaction context confirmation** if needed (recipient, amount, privileges to grant).
- Never use the UV flag to replace endpoint protection, session protection, or authorization checks.

**Step-up authentication** is requesting higher assurance at high-risk moments. It is not synonymous with merely showing another generic confirmation button.

## 15. Passwordless, MFA, and Phishing-Resistant Are Three Different Properties

Evaluate them separately:

| Property | Question | Example |
| --- | --- | --- |
| **Passwordless** | Is entering an account password omitted in this flow? | Direct passkey sign-in |
| **MFA** | Are two independent factor categories proved? | Key possession + PIN/biometrics, or password + key |
| **Phishing-resistant** | Is evidence cryptographically bound to the target service so it cannot be reused from typical fake origins? | WebAuthn with properly verified RP ID/origin |

For example, a touch-only FIDO key can be **passwordless and phishing-resistant** yet fail **MFA** without another factor. A password + TOTP flow is **MFA** but neither passwordless nor possessing WebAuthn's origin-based phishing resistance. A passkey with properly enforced UV can combine **all three**, depending on configuration and assurance requirements.

**Never substitute a marketing label for technical evaluation.**

## 16. FIDO Authenticator Forms and MFA Impact

| Authenticator | Presence Signal | UV Capability | Notes When Concluding MFA |
| --- | --- | --- | --- |
| **Touch-only FIDO key** | Touch key | Possibly none | Possession factor; requires an independent additional factor |
| **Security key with PIN** | Key interaction | PIN if requested/checked | Can be a multi-factor authenticator |
| **Key with biometric sensor** | Key interaction | Biometric/PIN by design | Check UV policy and device provenance |
| **Phone platform authenticator** | Phone interaction | OS PIN/biometrics | Do not infer assurance solely from phone brand |
| **Synced passkey** | Interaction on key-holding device | Local UV per policy | Assess sync account protection and key exportability |
| **Device-bound passkey** | Interaction on key-holding device | UV by design | Verify actual non-exportability if required by policy |

**Device name does not guarantee UV always happens.** The same key can be used with different UV policies across services or operations.

### Signing In on a Computer Using a Phone Passkey

When using cross-device authentication (*cross-device/hybrid*), the browser can coordinate with a phone to fulfill a WebAuthn request. Device count is not a direct MFA criterion. What still matters is **credential, key control, UP/UV, RP binding, and verifier verification of results**.

A QR code used to establish device pairing **does not itself become an authentication factor**; assurance comes from the cryptographic steps and actual user verification that occur.

## 17. Synced Passkeys, Device-Bound Keys, and Assurance Levels

**Synced passkeys** allow a private key/credential to be recovered or synced to other devices via a *sync fabric*. **Device-bound credentials** are designed so the key does not leave a specific device/authenticator.

Both can use WebAuthn and resist phishing when properly implemented. However, **key exportability and management mechanisms** affect assurance level.

According to **NIST SP 800-63B-4**:

- **AAL2** requires two factor categories; can use a multi-factor cryptographic authenticator or an appropriate combination of two factors.
- Synced passkeys may be used at **AAL2**, subject to key protection, sync fabric, user verification, and required control conditions.
- **AAL3** requires a cryptographic authenticator with **non-exportable private keys**, phishing resistance, hardware protection, and additional conditions; **syncable authenticators are not permitted at AAL3** under this standard.

**There is no inference "UV = 1 → AAL3"**, even when UV uses biometrics. AAL3 also depends on many conditions beyond UP/UV, including non-exportable key protection and appropriate validation requirements.

### WebAuthn Backup Flags

Alongside UP/UV, WebAuthn provides:

- **BE – Backup Eligibility:** whether the credential is permitted to be backed up/synced by design.
- **BS – Backup State:** whether the credential is currently reported in a backed-up state.

BE and BS can support policy evaluation; **BE = 0 or BS = 0 does not by itself prove** a credential meets all hardware/AAL3 requirements. An RP must examine additional evidence regarding the authenticator, attestation, and key-protection conditions for the target assurance level.

## 18. What Can Attestation Do, and What Can It Not Do?

**Attestation** can provide information about **authenticator type, provenance, or attributes** during registration, helping the RP increase confidence in key protection and UV mechanisms.

However:

- Not all authenticators provide identical attestation.
- An RP may not need detailed attestation for moderate-risk consumer services.
- Attestation does not replace verifying **signatures and UV flags in every assertion**.
- It does not prove the person authenticating is the individual identity-proofed by the organization.
- Overly restrictive attestation policies can push users toward **weaker** methods like SMS OTP.

**Balance security and deployability.** In enterprise environments requiring managed hardware keys, attestation/controlled devices may be important; for general consumers, evaluate risks before mandating a single key ecosystem.

## 19. Threat Scenarios: Valid UP/UV Yet Account Still Compromised

### Scenario A — Lost Touch-Only Key

An attacker steals a FIDO key that requires no PIN. If the service only requires this key to sign in, whoever holds the key can try using it.

**Conclusion:** UP only confirms interaction; it does not prove the holder is the account owner. UV or another factor, credential revocation, and backup options are required.

### Scenario B — Passkey with UV, Yet Abused Enrollment

An attacker hijacks an account session and registers their own passkey because the service did not require re-authentication. Afterward they use their own valid PIN for UV.

**Conclusion:** UV only proves someone authorized to use the **registered credential**; if registration was wrong, UV cannot save account ownership. Protecting enrollment/recovery is mandatory.

### Scenario C — Malware-Infected Device

The attacker cannot export the private key, yet controls the browser after the session is created, or abuses operations inside the user's session.

**Conclusion:** Phishing resistance and UV do not replace endpoint protection, cookie/session protection, authorization, and transaction controls.

### Scenario D — No UV, Yet Backend Records "MFA = true"

The RP sends WebAuthn with `preferred`, receives UV = 0, and still labels the session as multi-factor despite no password or second method.

**Conclusion:** This is an **authentication policy failure**. The RP must enforce UV or combine another factor before granting MFA assurance.

### Scenario E — Fallback Weaker Than Passkey

A service requires passkey + UV at the main screen, yet permits deleting passkeys via email or a help desk using easily obtainable info.

**Conclusion:** A strong primary flow does not secure the whole lifecycle. Recovery controls, alerts, logs, and session revocation are needed.

## 20. Designing Step-Up Authentication for Sensitive Operations

Operations that should be evaluated for requiring **higher assurance or re-authentication**:

- Adding/removing passkeys, security keys, or trusted devices.
- Changing recovery email/phone number.
- Modifying administrative privileges or exporting sensitive data.
- Transferring funds or changing payee details.
- Opening a new session on an unusual device/location when risk policy dictates.

### Decision Matrix

| Condition | Sample Decision |
| --- | --- |
| Fresh session, valid WebAuthn UV, and sufficient policy | Allow operation within granted permissions |
| Stale session needing sensitive operation | Require a fresh WebAuthn assertion with UV or another step-up |
| UP-only WebAuthn, yet operation demands MFA | Require an additional factor; do not auto-upgrade assurance |
| No authenticator meeting policy | Reject operation or route to controlled recovery workflow |
| MFA/account recovery recently changed | Additional monitoring; optionally impose temporary limits on sensitive actions per policy |

**Re-authentication must bind to the right purpose and session.** Do not accept a WebAuthn result from transaction A as proof for transaction B without appropriate bindings. For critical transactions, pay attention to ensuring **users see and approve the exact content**, not merely touching a key.

## 21. Registration, Replacement, Revocation, and Recovery

An MFA mechanism depends on the entire authenticator lifecycle.

### At Registration

- User is sufficiently strongly authenticated to **add a new credential**.
- RP issues a fresh challenge and verifies the registration response.
- RP writes the exact **credential ID/public key** to the account.
- RP verifies UV if enrollment policy requires it.
- RP records necessary attributes on authenticator type/backup capability per policy and privacy.
- Notify via existing verified channels when a new credential is added.

### When Replacing Devices

- Never assume anyone holding a valid session may add a new passkey.
- For lost devices, have pre-registered backup methods or an independent recovery verification workflow.
- Revoke untrusted credentials; review **living sessions and tokens**.

### At Account Recovery

- Do not allow recovery paths to easily downgrade to email/SMS-only when higher assurance is required.
- Support staff with reset authority must be authorized, verify the right person, and have appropriate logging/approvals.
- Ensure legitimate users retain accessibility when unable to use biometrics.

**The weakest path is usually the one an attacker will pick**, even when UP/UV on the primary flow is implemented properly.

## 22. Testing by Input/Outcome Matrix

The cases below must only be executed against **authorized test accounts, devices, and services**.

| Test Case | Expected Result |
| --- | --- |
| Touch-only key returns UP=1, UV=0; service requires UV | **Reject** |
| Passkey UV=1, invalid signature/challenge | **Reject** |
| Passkey UV=1, RP ID or origin mismatch | **Reject** |
| Correct password + UP=1 key; policy accepts two independent factors | Can **satisfy MFA** |
| UP=1 key without password, no UV; policy requires MFA | **Reject or step-up** |
| Using `preferred` and receiving UV=0 | Must not automatically record MFA |
| UV=1 yet credential belongs to another account | **Reject** |
| Replay assertion from already-used challenge | **Reject** |
| User cancels PIN/biometric when `required` | Authentication does not complete |
| Revoked key attempts sign-in | **Reject** |
| Adding new passkey from a low-assurance session | Require appropriate re-authentication/controls |
| Device lacks biometrics but supports PIN | Valid alternative path exists if policy permits |
| Synced passkey used for NIST AAL3 requirement | **Must not be treated as meeting AAL3** |
| Authenticator removed while old session stays alive | Handle per session revocation policy; do not assume credential removal alone suffices |
| Factor changed via help desk with public info | Must not auto-accept reset |

**Do not only test "login succeeded."** Each case should log: requested UV policy, actual UP/UV in the **verified** response, account/credential, accept/reject decision, and impact on the session.

## 23. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Touching a key verifies a fingerprint." | Touch is typically **UP**, not necessarily UV. |
| "UP = 1 means legitimate user." | UP confirms presence/interaction, not user verification. |
| "Just having a passkey always gives MFA." | Two factors must be proved; a passkey without UV can be single-factor. |
| "Only keys with PINs resist phishing." | UP-only keys can also resist phishing via WebAuthn bindings; MFA is a separate question. |
| "Two login screens always equal 2FA." | Requires two factor categories, not two steps. |
| "`preferred` mandates UV." | `preferred` can receive UV=0 responses. |
| "RP requesting `required` removes the need to check the flag." | RP must still **verify UV in the signed result**. |
| "UV = 1 proves the user just scanned their face." | Modality or exact scan timing cannot be inferred solely from the flag. |
| "Biometric templates are uploaded to the website." | In standard WebAuthn, biometric checks happen locally. |
| "Having a fingerprint is enough for MFA even without a key/device." | Standalone biometrics are not a multi-factor authenticator. |
| "Synced passkeys definitely meet AAL3." | NIST AAL3 does not permit syncable authenticators. |
| "Device-bound key + UV = AAL3 certification." | Requires additional hardware, key, validation, and procedural controls. |
| "UV fixes an account that added the wrong passkey." | Enrollment/recovery can be separate takeover paths. |
| "MFA prevents session hijacking." | Sessions/tokens still require independent protection. |

## 24. Self-Check Exercises

**Exercise 1 – Touch-Only Key**

An app allows passwordless login with a FIDO key, touch only, no PIN/biometrics.

**Question:** Is it phishing-resistant? Is it MFA?

**Answer:** It can resist phishing when WebAuthn properly verifies RP/origin, yet **does not prove MFA** since only key control and UP are seen. MFA requires valid UV or an independent additional factor.

**Exercise 2 – Password Plus UP-Only Key**

A user enters an account password then touches a FIDO key. No PIN is on the key.

**Question:** Can this be considered MFA?

**Answer:** **Yes**, if the password and key possession/control are verified independently and per policy. UP is not a third extra factor; it is an interaction signal with the authenticator.

**Exercise 3 – Using `preferred` for a Mandatory MFA Flow**

The RP requests `userVerification: preferred`, receives UV=0, and still marks MFA complete.

**Question:** Where is the bug?

**Answer:** `preferred` does not guarantee UV. Without a second factor, the backend recorded the wrong assurance level. Enforce `required` and verify UV, or mandate another factor.

**Exercise 4 – Passkey with Fingerprint**

The authenticator holds the private key and needs a fingerprint to sign; RP verifies the valid signature and UV.

**Question:** Can the website tell which finger the user scanned?

**Answer:** No under standard WebAuthn signals. The RP knows the authenticator performed UV, without receiving fingerprint templates or identifying specific modalities solely from UV.

**Exercise 5 – Weak Recovery**

A service mandates passkeys with UV at sign-in, yet needs only an email to ask support to delete all passkeys.

**Question:** Where is the attack path?

**Answer:** **Authenticator recovery/reset**. Strong verification, support privilege limits, approvals/logs, and change alerts are needed; increasing UV on the login page does not fix this weakness.

**Exercise 6 – Evaluating AAL3**

A passkey is synced across multiple devices, has UV, and resists phishing.

**Question:** Does it satisfy NIST AAL3?

**Answer:** **No** under SP 800-63B-4 because syncable keys are exportable/syncable, whereas AAL3 requires non-exportable private keys and numerous additional conditions.

## 25. UP, UV, and MFA Assessment Checklist

- [ ] Clearly distinguish **UP** (presence) and **UV** (local verification).
- [ ] Identify where keys are protected and who can use them.
- [ ] When requiring MFA, identified **which two independent factor categories** are actually checked.
- [ ] Do not treat button touch or UP=1 alone as user verification.
- [ ] If using passwordless passkeys to meet MFA, require UV at the proper level and verify it.
- [ ] Do not rely on `preferred` to assume UV will always occur.
- [ ] Verify signature, challenge, origin, RP ID, credential/account, and flags per WebAuthn.
- [ ] Do not take the UV flag from unprotected client-declared data.
- [ ] Treat biometrics as an **on-device activation factor**, not legal identity.
- [ ] PIN/UV are protected and retry-limited per appropriate assurance level.
- [ ] Suitable PIN/alternative options exist for people unable to use biometrics.
- [ ] Evaluated **synced passkeys** and **device-bound credentials** against key-export requirements.
- [ ] Do not infer AAL2/AAL3 solely from "has passkey" or UV=1.
- [ ] Attestation/managed-device evidence exists if policy requires it.
- [ ] Protected enrollment, passkey addition/removal, recovery, and revocation.
- [ ] Appropriate step-up before sensitive actions, without relying on stale sessions indefinitely.
- [ ] Controls for sessions/tokens, malware-infected devices, and phishing at other layers.
- [ ] Tested UV=0, UP=0, wrong challenge/origin, replay, and wrong-account credentials.
- [ ] Audit logging present without storing PINs, raw biometric data, or private keys.
- [ ] Cross-checked standard versions, industry requirements, and organizational assurance levels.

## Key Takeaways

- **UP shows interaction occurred with the authenticator; UV shows the person authorized to use the authenticator was verified** via a local mechanism.
- **UP is not an independent authentication factor** separate from key possession; **PIN or biometrics** can add a factor when properly checked and bound.
- **Password + UP-only key can be MFA**, whereas a **UP-only key used alone** does not satisfy two factors.
- **A passkey with properly enforced UV can be passwordless, MFA, and phishing-resistant**; these three properties must be evaluated separately.
- **The RP must verify the UV flag in a valid WebAuthn response** when policy requires it, not merely trust UI options.
- **Biometrics are typically verified on-device**, without sending raw samples to the service; UV does not prove legal identity.
- **UV does not guarantee AAL3**, does not replace enrollment/recovery controls, and does not protect already-stolen sessions.
- **Real assurance is the result of the whole system**: authenticator, keys, verifier, sessions, lifecycle, and policy.

### References

- [W3C – Web Authentication Level 3, Recommendation (2026)](https://www.w3.org/TR/webauthn-3/): definitions of User Presence, User Verification, `userVerification`, UP/UV flags, assertion verification, and RP ID/origin.
- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authentication factor types, cryptographic authenticators, activation factors, biometrics, and AAL.
- [NIST – Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL2/AAL3 conditions and phishing-resistance/non-exportable key requirements.
- [NIST – Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): single-factor/multi-factor cryptographic authenticators, PIN, biometrics, and retry limits.
- [NIST – Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/): synced passkeys, UV/BE/BS flags, attestation, and assurance-level requirements.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): how passkeys work and user protection practices.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA, enrollment, recovery, and common risks.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): re-authentication, rate limiting, and login protection.

**Note:** Conclusions on MFA and AAL in this lesson are technical evaluation principles, not compliance certifications for any specific product. When building real systems, consult active standards, permitted devices, hardware evidence, and operational policies.
