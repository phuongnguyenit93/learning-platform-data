# Biometrics, Local PIN, Attestation, and Trust Boundaries

> **Chapter:** FIDO2, Passkeys, and Biometrics  
> **Module scope:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — understanding the nature of multi-factor authentication, its factors, and related assurance levels. Content covers **general security**, independent of any programming language, operating system, or vendor.

## 1. The Problem: What Does "Signing In with a Fingerprint" Actually Prove?

A user registers a passkey to sign in to a service. On the next login, the browser shows a dialog, the user touches the fingerprint sensor, and access succeeds. The operations team reports: "The server verified the user's fingerprint using FIDO2."

That statement is **inaccurate in the standard WebAuthn/passkey model**. The server (*Relying Party*, RP) does not receive fingerprint images, facial scans, or local PINs. The device performs **user verification (UV)**, authorizes using the registered private key, and signs a cryptographic challenge bound to the RP. The server verifies **the signature and flags inside the signed data**, rather than matching fingerprints itself.

In another case, a security team mandates hardware security keys only. They see an `AAGUID` or `attestation` info and conclude "every passkey registered through here cannot be copied." That conclusion is also insufficient: **attestation must be verified per policy**, and one must distinguish **key backup/sync capability**, key-protection hardware, account registration, and the current authentication event.

This lesson answers four questions:

1. **What do biometrics or local PINs do?** Are they secrets sent to the website?
2. **What does the server prove?** Signature, *origin*, RP ID, presence/user verification flags, and credential state.
3. **What does attestation prove?** Evidence about authenticator provenance/type at registration, with trust and privacy limits.
4. **Where do trust boundaries lie?** Among user, sensor, OS, authenticator, browser, RP, sync provider, and recovery workflow.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish **user presence (UP)** from **user verification (UV)**; understand why touching a key is not automatically two factors.
- Explain the role of **local PIN** and **biometrics** as authenticator activation factors, not web passwords.
- Distinguish **local biometrics** from server-side biometric collection/matching systems.
- Describe **WebAuthn registration** and **authentication** flows along with the evidence verified by the RP.
- Distinguish **attestation at registration** from **signed assertions at login**.
- Understand the meaning of `UV`, `UP`, `BE`, `BS`, `AAGUID`, and `signCount` without over-inferring.
- Evaluate synced passkeys, device-bound passkeys, hardware keys, and AAL2/AAL3 eligibility based on evidence.
- Establish security and privacy policies for registration, authentication, device changes, recovery, and users unable to use biometrics.

## 2. The FIDO2/WebAuthn Ecosystem and Participating Parties

**FIDO2** combines the **WebAuthn** standard (interface/protocol between web apps and clients for public-key use) with **CTAP** (protocol for client–authenticator interaction, e.g., external security keys). Platforms can have a **platform authenticator** built into the device or a **roaming authenticator** like a USB/NFC security key.

**Passkey** usually refers to a FIDO public-key credential used for authentication. A passkey can be **bound to one device** or **synced** via a passkey-management ecosystem. How biometrics/PIN are used to activate the credential depends on the authenticator and configured policy.

| Component | Responsibility | What Not to Assume |
|---|---|---|
| **User** | Initiates registration/sign-in, operates device | That whoever the sensor recognizes automatically holds access authority |
| **Sensor and biometric processor** | Captures samples, matches within threshold, may run anti-spoofing | That biometric samples/templates are always accurate or impossible to steal |
| **Authenticator** | Generates/holds credential private key, enforces UP/UV, signs challenges | That every authenticator keeps keys non-exportable |
| **OS/device** | Orchestrates prompts, sensor access, security hardware | That the device cannot be tampered with by malware |
| **Browser/WebAuthn client** | Enforces origin/RP ID checks, invokes authenticator, relays results | That RP can trust any field forged by JavaScript |
| **Relying Party (RP)** | Generates challenges, verifies assertions/attestations, enforces policy | That RP directly received the PIN or fingerprint |
| **Passkey sync provider** | Syncs/recovers sync-eligible credentials | That all passkeys sync or cannot be compromised via recovery |
| **CSP/IdP (if any)** | Manages accounts and authentication/federation results | That SSO results automatically reflect accurate AAL without a trust contract |

### 2.1. Typical Trust Boundaries

~~~mermaid
flowchart LR
    U["User"] -->|"PIN / fingerprint / face"| L["Local verification"]
    L --> A["Authenticator: private key"]
    A -->|"Signed WebAuthn assertion"| B["Browser / client"]
    B -->|"TLS + challenge response"| R["RP / verifier"]
    R -->|"Verify with public key"| D["Credential record"]
    S["Sync provider (if any)"] -.->|"Distributes valid credential"| A
~~~

The diagram above simplifies a sign-in process. **PIN/biometric samples enter the local verification boundary**, while the RP receives **signatures and protocol metadata**. Passkey syncing, if enabled, is **an additional trust boundary**, distinct from the sign-in transaction.

In typical WebAuthn deployments, biometrics are checked at the authenticator and **not transmitted to the RP**. However, that **is not a guarantee that the OS, other apps, or sensors never access biometric data**. Every platform must be evaluated against its specific implementation.

## 3. Biometrics: Who the User Is, Not the Signing Key

Biometrics may use fingerprints, facial features, iris, or certain behavioral traits. In **local biometric user verification**, a fresh sample is compared against a reference template stored in an area managed by the platform/authenticator; a match authorizes using the private key for **an appropriate authentication operation**.

Distinguish three artifacts:

1. **Fresh biometric sample:** image/features captured in one scan.
2. **Reference/biometric template:** data the device uses for matching; not necessarily the raw photo, yet still sensitive.
3. **Credential private key:** cryptographic key used to sign WebAuthn challenges; **not** a fingerprint or face.

Example: user touches fingerprint → local system confirms match → authenticator uses private key to sign the service's challenge. The service verifies the signature. It **does not decrypt the signature to retrieve the fingerprint**, because the signature does not contain the fingerprint.

### 3.1. Biometrics Differ from Passwords

| Trait | Biometrics | Password/PIN |
|---|---|---|
| Nature | Physical/behavioral trait, probabilistic matching | Character secret, generally deterministic matching |
| Rotatable if leaked? | Hard or impossible to change biological traits | Can be changed |
| Observable risk? | Facial photos, latent fingerprints left on objects | Can be shoulder-surfed, recorded, guessed |
| Matching outcome | Has false match / false non-match probabilities | Exact match/mismatch per secret and retry controls |
| Role in FIDO2 | Often an **activation factor** | Local PIN can be another activation factor |
| Sent to RP? | **No** in standard WebAuthn local UV | **No** for authenticator local PIN |

**Biometrics are not secrets that can be rotated like passwords.** Leaking templates, images, or sensor data can have long-term privacy impacts. Thus WebAuthn's preference for on-device biometric processing is advantageous for minimizing RP data collection, yet protecting devices and local data remains critical.

### 3.2. Recognition Errors and Anti-Spoofing

Two fundamental metrics:

- **False Match Rate (FMR):** probability the system falsely accepts a comparison from an impostor attempting to match a legitimate user.
- **False Non-Match Rate (FNMR):** probability of falsely rejecting a legitimate user under corresponding test conditions.

Low FMR does not mean immunity to fake photos, masks, prosthetic fingerprints, or **presentation attacks**. **Presentation Attack Detection (PAD)** and sensor trustworthiness must be evaluated. An attacker controlling the device may also try injecting fake data into the sensor pipeline (*injection attack*); that risk differs from holding a photo in front of a camera.

Under **NIST SP 800-63B-4**, within the scope of standard requirements: biometric systems must achieve an FMR **no worse than 1 in 10,000** across relevant demographic groups, FNMR **should be below 5%**, PAD is **mandatory for facial recognition** and **recommended for fingerprint/iris**; **voice biometrics matching must not be used** for the NIST-specified mechanisms. These thresholds do not automatically certify any specific device: appropriate testing/evaluation is required.

**Note:** an automated voice reading an OTP over a phone call is a communication channel, **not** *voice biometrics* matching. Do not confuse the two concepts when reading NIST restrictions.

### 3.3. Never Force Everyone to Use Biometrics

Users may be unable to provide fingerprints or faces, or may decline biometric processing. NIST SP 800-63B-4 requires offering a **non-biometric authentication option**. With WebAuthn, a qualifying local PIN can substitute for biometrics to activate the authenticator.

Usability design must account for gloves, injuries, lighting conditions, facial changes, shared devices, disabilities, and privacy. **Never automatically downgrade to weaker email/SMS** solely because a user cannot use biometrics; provide an alternative meeting the action's assurance level.

## 4. Local PIN: Key Activation Factor, Not a Website Password

A device or authenticator **local PIN** is used to **authorize private key usage**. It differs from a login password directly verified by the RP.

~~~text
Account password:
  user -> website/verifier -> service-side secret check

FIDO authenticator local PIN:
  user -> device/authenticator -> checked on device
  authenticator -> signs challenge -> RP verifies signature + UV flag
~~~

**Local PINs are not sent to the RP in standard WebAuthn flows.** The RP neither knows what the PIN is nor how many characters it has; the RP receives cryptographic evidence and the user verification flag per protocol.

### 4.1. Why Can a Short PIN Still Be Suitable in a Protected Device?

With online passwords, attackers can attempt remote guessing if the verifier lacks good controls. With a **local PIN**, the authenticator can limit wrong attempts in secure hardware/software, enforce delays, lock temporarily, or trigger a reset procedure when thresholds are exceeded.

**The key condition is not "a four-digit PIN is always enough,"** but rather:

- Is the PIN verified **within an appropriate trusted boundary**?
- Are retry attempts limited and protected against unauthorized counter resets?
- Is the private key protected if an attacker steals the device or gains OS control?
- If the PIN is forgotten, does the reset mechanism preserve the safety of registered credentials?
- Does policy require PIN/UV at the time of high-assurance authentication?

A short PIN **without retry limits** or transmitted to a server like a weak password is a different design and does not benefit from local UV mechanisms.

### 4.2. Unlocking a Phone Does Not Always Mean FIDO Just Authenticated

A user may unlock their phone minutes before a website requests authentication. A device being in an "unlocked" state is **insufficient evidence** for the RP to arbitrarily claim UV just occurred for this challenge.

The authenticator must generate a **protocol-level UV result**, and the RP must verify it. Platform mechanisms may manage a valid UV/activation session under device rules; the user might not see a PIN prompt on **every** request. However, it must meet the chosen assurance level's requirements. In NIST contexts using biometrics as an activation factor, presentation/matching must bind to the required authentication event rather than arbitrarily substituting a prior host unlock.

### 4.3. PIN and Biometrics Are Two **Options** for UV, Not Necessarily Additive Factors

If an authenticator uses a fingerprint or PIN to activate a private key, then:

- **On-device private key** represents the authenticator possession factor.
- **PIN** is a knowledge factor used for activation.
- **Biometrics** are an inherence factor used for activation.

You do not need **both PIN and fingerprint** to have MFA; a cryptographic authenticator with proper UV can already be a **multi-factor cryptographic authenticator** when other requirements are met. Conversely, two checks in the **same category** (such as two passwords) do not add a second factor category.

## 5. User Presence (UP) and User Verification (UV) Differ

These are two core signals in WebAuthn:

| Signal | Meaning | Example | What It Does Not Prove |
|---|---|---|---|
| **UP — User Presence** | Authenticator detected a sign of user interaction/presence | Touching a security key | User verified PIN/biometrics |
| **UV — User Verification** | Authenticator performed local user verification via a supported method | PIN or biometric match | Which exact modality the RP knows was used |
| **UP + UV** | Both results may appear together in authentication data | Fingerprint in one action on a platform authenticator | Automatically achieving AAL3 or non-copyable device |
| **UP = 1, UV = 0** | Interaction occurred, no UV evidence | Touching a key with no PIN | Multi-factor cryptographic authenticator |
| **UP = 0** | Missing presence signal | Protocol failed to meet corresponding UP condition | That RP can arbitrarily skip all checks |

### 5.1. The UV Flag Is Inside Signed Data

In a WebAuthn assertion, the authenticator creates `authenticatorData` containing `rpIdHash`, `flags`, and other info, then signs specified data alongside the hash of `clientDataJSON`. **The UV flag is not a mere promise from website JavaScript**; it is part of the data protected by the authenticator's private key signature.

Even so, the RP must **verify signature, challenge, origin, RP ID, and UV policy itself**. A UI library displaying "Biometrics successful" does not replace server-side verification.

### 5.2. Requiring UV Needs Both Client and RP Sides

When a sensitive operation needs UV, the RP can set `userVerification: "required"` in the WebAuthn request. Yet **sending the request is not enough**. The RP side must verify `UV = 1` in the verified response; if `UV = 0`, reject per that policy.

The `preferred` and `discouraged` modes govern user-interaction behavior, but must not be treated as an implicit basis that the authenticator verified an extra factor. In NIST contexts for synced passkeys, without UV they cannot be counted as a **multi-factor cryptographic authenticator**.

### 5.3. Can You Tell Whether the User Used Fingerprint or PIN?

**The UV flag only indicates local verification completed**, not specifically **fingerprint, face, or PIN**. Extensions exist that provide additional signals on UV modality in certain configurations, yet support, privacy, and trustworthiness must be evaluated separately.

For many services, the RP **does not need to know the exact modality** to permit sign-in. Policy should prioritize UV outcomes and authenticator protection levels rather than collecting biometric types without legitimate justification.

## 6. Two WebAuthn Ceremonies: Registration and Sign-In

**Attestation** and **assertion** appear in two distinct phases. Placing them side by side avoids confusion about evidence.

### 6.1. Registration (Credential Creation)

~~~mermaid
sequenceDiagram
    participant U as User
    participant R as RP / service
    participant C as Browser/client
    participant A as Authenticator
    U->>R: Request passkey registration
    R-->>C: Challenge + RP ID + policy
    C->>A: Create credential for RP
    A->>A: Check UP/UV per policy; generate key pair
    A-->>C: Public key + credential ID + attestation object
    C-->>R: Client data + registration result
    R->>R: Verify challenge/origin/RP ID and attestation policy
    R->>R: Store public key, credential ID, and needed metadata
~~~

In this phase:

1. RP generates a **single-use random challenge**, providing RP ID and registration configuration.
2. Browser/client enforces origin checks on the WebAuthn request.
3. Authenticator creates a key pair for the RP; the private key is managed within the authenticator or permitted credential ecosystem.
4. Authenticator returns **public key**, **credential ID**, **authenticator data**, and **attestation statement** (if present).
5. RP verifies challenge, origin, RP ID, and policy conditions; verifies attestation if required.
6. RP binds the credential to an account **authorized to register an authenticator**.

**Attestation does not make account binding safe if the registrant is an attacker.** Before adding a new passkey, the RP must authenticate/authorize the binding according to risk and protect against session hijacking.

### 6.2. Sign-In (Authentication/Assertion)

~~~mermaid
sequenceDiagram
    participant U as User
    participant R as RP / service
    participant C as Browser/client
    participant A as Authenticator
    U->>R: Request sign-in
    R-->>C: Fresh challenge + RP ID + UV requirement
    C->>A: Request assertion
    A->>A: Check UP/UV; use private key
    A-->>C: authenticatorData + signature + credential ID
    C-->>R: assertion + clientDataJSON
    R->>R: Verify public key/challenge/origin/RP ID/UV flag
    R-->>U: Valid session if policy and permissions allow
~~~

In WebAuthn, signed data during sign-in conceptually comprises:

~~~text
signedData = authenticatorData || SHA-256(clientDataJSON)
signature  = Sign(credentialPrivateKey, signedData)

RP checks:
  - type / challenge / origin in clientDataJSON;
  - rpIdHash corresponding to valid RP ID;
  - credential ID belonging to permitted account or userHandle;
  - signature using registered public key;
  - UP and UV flags per policy;
  - credential state/attributes and session policy.
~~~

This is a **protocol interpretation**, not production source code. A successful outcome shows that a party authorized to use the credential private key signed the challenge for the right RP along with verified local verification flags. The RP **does not** receive the private key, PIN, or biometric data.

### 6.3. Why Does RP ID/Origin Binding Resist Phishing?

WebAuthn credentials are scoped to an RP ID. Browsers and authenticators enforce origin checks, and the RP verifies **origin**, **challenge**, and `rpIdHash` upon receiving an assertion. A fake site on another domain cannot obtain an assertion usable on the real RP by asking the user to "enter a signed code" like an OTP model.

This provides **protocol-layer phishing resistance** when implemented properly. Yet it does not stop all attack types: stolen session cookies, compromised endpoints, authorization bugs, or weak recovery processes remain separate risks.

## 7. What Is Attestation, and What Is It Not?

**Attestation** is a mechanism allowing the RP to receive **evidence about the provenance or characteristics of the authenticator creating a credential** during **registration**. Attestation may include device type info, certificates, or signed statements, depending on format and browser/authenticator policy.

In brief:

- **Attestation at registration:** *"Which type of authenticator created the credential, and what trustworthy provenance/characteristic evidence exists?"*
- **Assertion at authentication:** *"Did the registered credential sign a fresh challenge for this RP, and what are the UP/UV flags for the current operation?"*

The two pieces of evidence **do not replace each other**.

### 7.1. Evidence Chain and Trust Policy

~~~text
Registration result
   |
   +-- Credential public key and credential ID
   |
   +-- Authenticator data (including AAGUID, flags...)
   |
   +-- Attestation statement (if provided)
           |
           +-- Signature / certificate / attestation format
           |
           +-- Trust anchors / accepted metadata
           |
           +-- RP device policy check
~~~

If an RP needs assurance that a device belongs to an approved model line, the proper workflow must:

1. Verify the exact **attestation format** and relevant fields.
2. Check signatures and the **trust chain** if the attestation type supplies certificates.
3. Cross-check **trust anchors** and metadata from an organization-accepted source (e.g., FIDO Metadata Service when appropriate).
4. Evaluate certification status, security advisories, and device attributes from verified metadata.
5. Apply an accept/reject policy with risk justification, plus recovery options for other devices.
6. Record **minimal sufficient evidence** for auditing, avoiding retaining personally identifying certificates if unnecessary.

**Never infer device authenticity solely from a self-declared AAGUID**; WebAuthn states an AAGUID cannot prove provenance without appropriate attestation.

### 7.2. Attestation Conveyance Preference

When an RP requests credential creation, the `attestation` setting can take typical values:

| Value | General Intent | Policy Consequence |
|---|---|---|
| `none` | Do not request authenticator provenance evidence | Good for privacy; cannot be used to prove a specific hardware model |
| `indirect` | Allow client to return anonymized/modified attestation form | RP must verify the actual evidence received |
| `direct` | RP wants to receive authenticator-provided attestation | Browsers/platforms may restrict for privacy; not guaranteed to arrive |
| `enterprise` | For enterprise-managed devices with permitting policy | May expose device-identifying info; requires strict org controls and privacy |

**Requesting `direct` does not mean the browser will definitely send the certificate the RP wants.** If attestation is stripped or invalid, the RP must have a clear policy: accept at another assurance tier, require an alternative method, or reject operations requiring certified devices.

### 7.3. What Attestation Does Not Prove

- Does not prove the **legal identity** of the person holding the device.
- Does not prove the user **performed UV on every future login**.
- Does not prove the browser/OS is completely free of malware.
- Does not prove every credential of that model currently has a non-exportable private key without checking required attributes/validation.
- Does not guarantee the account was registered by the right person if **binding/recovery** is weak.
- Does not automatically grant access: **authorization** must still be evaluated independently.

Good attestation is an evidence source for **device/authenticator policy**, not a "valid user certificate" or a new authentication factor.

## 8. Flags and Metadata: Knowing the Limits of Each Signal

WebAuthn Level 3 defines flags in `authenticatorData`. The RP must handle them per protocol and policy.

| Field/Flag | Basic Meaning | Used to Evaluate | Do Not Infer |
|---|---|---|---|
| `UP` | User Presence | Whether user interaction occurred | PIN/fingerprint present |
| `UV` | User Verification | Whether local user verification occurred | Biometric modality, automatic AAL3 |
| `BE` | Backup Eligibility | Whether credential is multi-device/backup eligible | Whether key has actually been backed up |
| `BS` | Backup State | Whether credential is currently backed up per authenticator | Who viewed private key or security of the entire sync system |
| `AAGUID` | **Authenticator model** identifier | Model hint and check alongside attestation | A unique identifier for an individual user or device |
| `signCount` | Signature counter if used by authenticator | Investigative signal for cloning/misuse on anomalous changes | Absolute proof the key was not copied |

### 8.1. Backup States Have Multiple Levels

Four basic `BE/BS` combinations:

| BE | BS | Interpretation |
|---:|---:|---|
| 0 | 0 | **Single-device** credential per protocol |
| 0 | 1 | **Invalid** combination |
| 1 | 0 | **Multi-device** credential, not yet backed up |
| 1 | 1 | Multi-device credential, currently backed up |

**BE = 1 does not prove the key has synced.** **BE = 0 does not prove the key is protected in secure hardware meeting AAL3**. If an RP needs to verify non-exportability, it needs device/key evidence and policies stronger than the BE flag alone.

### 8.2. `signCount` Is Not a Perfect Clone-Detection Tool

Some authenticators do not maintain per-credential counters and may return `signCount = 0`. With multiple devices syncing a credential, the counter may not increment monotonically in an event sequence easily tracked by the RP.

Counters **can help spot anomalies**, yet do not prove "never cloned" if unchanged, and should not be the sole evidence to bulk-reject synced passkeys. Compare against policy, credential type, and threat model.

### 8.3. Handling Missing Evidence

If an RP receives no verifiable attestation, it must not silently label it "certified compliant hardware." If `UV = 0`, it must not label it "biometrically verified." If `BE = 1`, it must not advertise "non-exportable private key."

**Assurance assessments always rest on actually received evidence**, not commercial names of authenticators or UI elements.

## 9. Synced Passkeys and Device-Bound Credentials

Both types can use WebAuthn, yet key retention and recovery paths differ.

| Aspect | Device-bound / single-device credential | Syncable / multi-device credential |
|---|---|---|
| Private key | Usually kept within a specific authenticator | Managed to be usable across multiple devices per provider |
| Changing devices | Usually requires registering a new authenticator or using backup | Can recover through the sync ecosystem |
| Key risks | Device loss, lack of backup, recovery workflow | Sync account takeover, recovering to wrong person, encryption/sync management |
| Usability | Generally lower across many devices | Higher for multi-device users |
| Meaning for AAL | Can serve as a foundation for high assurance if all rules are met | Can meet AAL2 if conditions are met; **fails AAL3** when keys can be synced/exported |
| Evidence needed | Hardware attestation/validation, keys, and UV | UV, BE/BS state, sync/recovery protection policy |

**NIST SP 800-63B-4** permits syncable authenticators at **AAL2** when meeting applicable conditions, whereas **AAL3 requires non-exportable private keys** and key-protection properties, making syncable credentials unsuitable for that non-exportability requirement.

### 9.1. Cross-Device Authentication Does Not Equal Passkey Syncing

A user can sign in on a computer using a passkey residing on a phone via a platform-supported cross-device authentication flow. In this case, **the private key can stay on the phone**; the computer's browser receives the signed result rather than receiving the private key.

Do not confuse:

- **Using a passkey on another device via cross-device authentication protocol**: the key-holding device can remain singular.
- **Syncing credentials to another device**: keys can be distributed/recovered per provider mechanisms.

Evaluation must inspect actual **credential properties**, not merely a user saying "I scanned a QR from my phone."

### 9.2. The Sync Provider Is Another Trust Boundary

Questions to assess:

- How are keys encrypted during sync and at rest?
- Who can restore credentials onto a new device?
- Which factors are needed to recover the provider account?
- Can users view/remove synced devices and credentials?
- If the sync provider account is compromised, how does passkey revocation at the RP work?
- Are sync event logs recorded and protected for auditing?

One cannot conclude whether a sync system is secure merely from the feature's existence. You must examine the model/implementation and **provider recovery**.

## 10. AAL Assurance Levels: Needed Evidence and Limits

AAL (**Authenticator Assurance Level**) describes the assurance of the **actual authentication process**, not how many devices a user owns.

Under NIST SP 800-63B-4:

- **AAL1:** single-factor or appropriate multi-factor methods may be used.
- **AAL2:** requires two distinct factors; a multi-factor cryptographic authenticator with **qualifying UV** can suffice when simultaneously meeting standard conditions. At AAL2 there must be **a phishing-resistant option**; its use is encouraged.
- **AAL3:** requires a **phishing-resistant** cryptographic authenticator, **non-exportable** private keys, and additional conditions on hardware protection, authentication intent, replay resistance, and other specified rules.

### 10.1. Evidence-Based Conclusion Matrix

| Actual Configuration | Reasonable Assessment | What More Is Needed Before Concluding Compliance |
|---|---|---|
| Touch-only security key; `UP=1, UV=0` | Interaction present; second activation factor not proved | If policy requires MFA/AAL2, add qualifying factor/UV |
| Passkey with local PIN UV | Can be a multi-factor cryptographic authenticator | Verify assertion and all AAL2 requirements |
| Passkey with local biometric UV | Can be a multi-factor cryptographic authenticator | Ensure biometric protection, verifier, session, and applicable standard |
| Passkey with `BE=1` and UV | May be AAL2; cannot be claimed as non-exportable AAL3 | Evaluate sync fabric, recovery, policy |
| Attested, non-exportable hardware key with PIN/UV | **AAL3 candidate** | Key/hardware validation, phishing resistance, intent, verifier policy, and full requirements |
| `attestation: none` yet login has UV | Has login evidence, lacks trusted registration provenance | Must not claim hardware model certification |
| Screen says "Face ID succeeded" yet RP skips UV check | No evidence RP enforced UV policy | Must verify UV flag inside valid assertion |

**AAL3 cannot be inferred from a single flag, a single sensor type, or a single attestation certificate alone.** A hardware key without UV can still combine with another factor under NIST-permitted combinations; classification must rest on the entire authentication event.

### 10.2. Is Attestation Mandatory for Every Service?

No. For public services serving diverse devices, requiring detailed attestation from every authenticator can **reduce compatibility, hinder accessibility, and introduce privacy risks**. When risk requires proving devices are managed or hardware meets specific properties, the RP can treat verifiable attestation as part of policy.

The right question is **what evidence policy requires**, not "the more attestation data the better."

## 11. Attack Boundaries and Protection Requirements

| Boundary | What Can an Attacker Do? | Key Countermeasures |
|---|---|---|
| User ↔ sensor | Use fake photos/samples, coercion, observe PIN | Appropriate PAD, retry limits, safe guidance |
| Sensor ↔ OS/authenticator | Replace sensor, inject data, device malware | Sensor pipeline protection, integrity, security hardware |
| PIN ↔ authenticator | Guess PIN, unauthorized reset, use shoulder-surfed PIN | On-device rate limiting, secure activation, recovery workflow |
| Authenticator ↔ browser/client | Tampered client or wrong origin | WebAuthn origin/RP ID checks, TLS, platform updates |
| Browser/client ↔ RP | Replay/mix-up challenge, flawed signature verification | Fresh challenge, validate origin, RP ID, signature, UP/UV |
| Credential registration ↔ account | Hijack session to bind attacker's own key | Step-up before binding, alerts, audit, and account limits |
| Attestation ↔ device policy | Trust self-declared AAGUID, forged cert chain | Validate trust path/metadata, handle absent attestation |
| Sync ↔ new device | Compromise sync/recovery account | Protect recovery, trusted devices, key management |
| Post-auth session ↔ application | Steal cookies, authz bugs, session fixation | Session protection, authorization, risk controls, step-up |
| Support/recovery ↔ account owner | Bypass passkey via weak channel | Commensurate recovery process, least privilege, monitoring |

### 11.1. Do Not Confuse Phishing Resistance with "Account Cannot Be Compromised"

WebAuthn binds signatures to RP/challenge, protecting well against fake login sites tricking users into entering OTPs. However:

- Malware or a hijacked browser can abuse an authenticated session.
- An attacker may convince support to **add their passkey**.
- Device loss or sync account loss can open a path to credential takeover.
- Authorization bugs can let a legitimate account view unauthorized data.

Hence FIDO2 must combine with **session protection, binding/recovery, auditing, and least privilege**, rather than replacing them.

### 11.2. Do Not Confuse Biometric Login with Initial Identity Proofing

If someone registers an account under another person's name and creates a passkey, the system can strongly verify afterward that **the same party controlling the credential is signing in**, yet has not proved they own the declared legal identity. **Identity proofing (IAL)** is a separate domain from **AAL**.

Similarly, using a passkey does not automatically grant administrative rights. The RP must enforce **authorization** after successful authentication.

## 12. Risk- and Privacy-Driven Design Policies

A sample design principle template across three sensitivity tiers:

| Context | Recommended Policy | Why |
|---|---|---|
| General consumers | Allow diverse passkeys; require UV when MFA needed; offer non-biometric options | Reduce phishing, support accessibility, avoid RP biometric collection |
| Sensitive operations | Require session with recent/appropriate UV; control recovery/binding | Do not rely on stale "already has passkey" state |
| Privileged accounts targeting AAL3 | Compliant non-exportable/hardware-protected authenticator, phishing-resistant, proper activation; evidence-based attestation/device policy | Demands key and device assurances beyond the "passkey" label |

This is a **guidance matrix**, not a regulatory table mandating legal AAL levels per industry. Final decisions must rest on risk assessment, users, compliance rules, and deployability.

### 12.1. Privacy Rules

1. **Do not collect biometric samples at the RP solely to perform WebAuthn.** The RP only needs protocol evidence verification; biometrics stay on-device.
2. Do not store images, templates, sensor captures, or PINs in telemetry/support tickets.
3. Minimize unnecessary attestation collection; **enterprise attestation** can reveal device identifiers and must be restricted to authorized contexts.
4. Treat `AAGUID` and metadata as potential fingerprinting info; limit retention and access rights.
5. Be transparent about whether passkeys sync, what data the RP stores, and how users manage/revoke them.
6. Ensure **non-biometric** authentication options exist without arbitrarily degrading required assurance.
7. Account for minors, shared devices, and delegated/assisted access per organizational rules.

### 12.2. Registration Must Be Authorized

Adding a new credential is a high-impact security event. An appropriate workflow must:

- Require sufficiently strong current authentication before adding passkeys or changing methods.
- Protect against CSRF/session takeover on sensitive actions.
- Record device and credential type minimally; avoid storing excessive data.
- Alert via trusted channels that the account just added an authenticator.
- Permit viewing and revoking registered authenticators with proper permission checks.
- Prevent a session hijacker from easily adding a passkey and locking out the legitimate owner.

## 13. Acceptance Testing Checklist

### 13.1. Testing WebAuthn and Authentication Evidence

| ID | Test Case | Expected Result |
|---|---|---|
| T01 | Register valid credential, matching challenge/origin | Store public key/credential ID after verification |
| T02 | Replay old registration or authentication challenge | Reject |
| T03 | Assertion with mismatched `rpIdHash` | Reject |
| T04 | `clientDataJSON.origin` outside RP's allowed domain | Reject |
| T05 | Invalid signature against registered public key | Reject |
| T06 | Policy requires UV, assertion `UV=0` | **Reject** |
| T07 | Authenticator returns `UP=1, UV=0` | Do not automatically record two factors solely due to touch |
| T08 | UV via qualifying local PIN | RP accepts per policy, **never receives PIN** |
| T09 | UV via qualifying local biometrics | RP accepts per policy, **never receives biometric sample** |
| T10 | Browser/client requests UV yet server skips flag check | **Fail** in policy audit |
| T11 | Flags `BE=0, BS=1` | Reject invalid state combination |
| T12 | `BE=1` in flow requiring non-exportable AAL3 | Must not claim AAL3 achieved |
| T13 | `signCount=0` from authenticator supporting that mode | Do not conclude cloning solely from non-incrementing counter |
| T14 | Authenticator omits attestation yet policy requires device evidence | Reject or route to another method per policy |
| T15 | Signed attestation with untrusted trust anchor | Do not treat device as certified |
| T16 | AAGUID without verified attestation | Treat only as hint, not hardware proof |
| T17 | User lost authenticator and recovery is weak | Disallow bypass via unapproved workflow |
| T18 | Sign-in succeeded yet user lacks authorization | Still deny resource access |
| T19 | Synced passkey restored on a new device | Evaluate AAL policy and sync/recovery governance |
| T20 | Adding new passkey in stolen or non-stepped-up session | Block unauthorized binding |

**Safe testing:** use authorized lab accounts, authenticators, and devices; never include real biometric images, real PINs, or personally identifying certificates in public labs.

### 13.2. Audit Evidence to Retain

| Group | Minimum Evidence |
|---|---|
| **WebAuthn protocol** | Challenge/origin/RP ID checks, signature verification, UP/UV decisions |
| **Registration** | Account authorized to bind credential, attestation verification results if any |
| **Authenticator** | Credential type, backup eligibility/state, attestation verdict, acceptance policy |
| **Biometric/PIN policy** | Evidence device has proper local UV, retry limits, and non-biometric options |
| **AAL policy** | Per-action requirements, authentication event outcomes, session lifetimes |
| **Lifecycle** | Add/remove authenticators, sync/recovery, alerts, and auditing |
| **Privacy** | Types of metadata collected, retention, access control, and attestation collection review |

Do not log full assertions containing every piece of metadata or **biometric samples** into production logs just to prove the system works. Log verification decisions, policy context, and fields needed for auditing under data minimization principles.

## 14. Analytical Scenarios

### Scenario A — Touching USB Key Without Entering PIN

An application claims "we have a security key so we already have two factors." The authenticator returns `UP=1, UV=0`.

**Analysis:** touching is evidence of presence/intent, not a knowledge or biometric factor. If the session requires MFA/AAL2 and only uses a single-factor cryptographic authenticator, an appropriate additional factor or UV must be required. Do not claim AAL2 solely from a touch action.

### Scenario B — User Unlocked Phone with Face in the Morning

In the afternoon, the browser runs WebAuthn; the service saved "face verified" state from the earlier device unlock without checking `UV` on the assertion.

**Analysis:** a device unlocked in the past does not prove the current WebAuthn operation had compliant UV. The RP must verify the signature-protected UV flag satisfying freshness/activation policy, rather than substituting host UI state.

### Scenario C — Requesting `direct` Attestation Yet Receiving `none`

A service accepts credentials only from approved corporate devices. It requests `attestation: "direct"`, yet many browsers return `none` or an insufficiently verifiable chain.

**Analysis:** the RP cannot conclude device model solely from a self-declared AAGUID. If policy requires verified provenance, it must reject registration or route to supported authenticators. For public consumer services, consider accepting passkeys without attestation when risk allows, avoiding unnecessary privacy hurdles.

### Scenario D — Synced Passkey with UV

A user creates a passkey on their phone, then credentials can be recovered on a new machine via the sync account. Each sign-in uses valid PIN/fingerprint UV.

**Analysis:** the credential can support AAL2 if meeting NIST and sync conditions, yet **does not automatically achieve AAL3** because private keys are exportable/syncable. Higher assurance requires choosing suitable authenticator types and evaluating keys/hardware, not merely checking `UV=1`.

### Scenario E — Shared Computer

Multiple people can unlock a device and share an OS account holding passkeys. The service only sees valid assertions with UV.

**Analysis:** manage **who can use the local authenticator**, on-device biometric/PIN enrollment, separate OS accounts, and user lifecycles. UV only confirms the device performed its local check; it **does not replace** authorization and user identity governance in shared environments.

## 15. Misconceptions to Avoid

| False Claim | Accurate Correction |
|---|---|
| "Websites store fingerprints to verify WebAuthn." | In standard local UV, fingerprints are not sent to RP; RP checks signatures and UV |
| "A fingerprint is the private key." | Biometrics are an activation factor; the private key is a separate cryptographic secret |
| "Device PIN is sent up to the website." | Local PINs are verified inside the device/authenticator per appropriate mechanism |
| "Touching a USB key = two factors." | UP differs from UV; touch alone does not prove a second factor |
| "UV=1 means face was scanned." | UV can be met by PIN or biometrics; the flag does not specify modality |
| "Having attestation means knowing the right user." | Attestation concerns authenticator provenance/type, not identity proofing |
| "AAGUID proves a device meets FIPS/AAL3." | Requires trusted attestation/metadata/validation; AAGUID alone is insufficient |
| "Requesting `direct` always returns a real certificate." | Browsers/platforms may anonymize or omit attestation |
| "BE=0 proves the key sits in a secure element." | BE only expresses backup eligibility, not hardware architecture |
| "Every passkey syncs." | Both device-bound and syncable credentials exist |
| "One strong login makes the session unhijackable." | Session hijacking and recovery bypass can still occur |
| "Biometrics are always convenient and fair." | False rejects, accessibility limits, and privacy risks exist |
| "Passkeys resist phishing so authorization isn't needed." | Access permissions, binding, sessions, and auditing remain independent |

## 16. Self-Study Exercises and Completion Criteria

**Context:** an organization wants to offer passkeys for regular users while requiring high assurance for identity-management staff. One group wants to force biometrics and attestation on everyone; another group only wants to check "passkey login succeeded."

### Tasks

1. Draw trust boundaries among user, sensor, authenticator, browser, RP, and sync provider.
2. Identify where **private key, public key, PIN, biometric template, challenge, and assertion** are processed.
3. Explain why the RP verifies `UV` without needing to know whether the user used a fingerprint or PIN.
4. Set `userVerification` policy for a low-sensitivity data viewer vs. an admin action requiring MFA.
5. Build a comparison table between UP and UV; give an example with UP but no UV.
6. Explain why unlocking a phone earlier is insufficient to claim a WebAuthn event had UV.
7. Describe passkey registration: challenge, origin, RP ID, public key, credential ID, and attestation if present.
8. Describe sign-in: signature, public key, `clientDataJSON`, `rpIdHash`, UP, and UV.
9. Choose when attestation should be required and when `none` should be used to protect privacy.
10. Provide accurate assessments of `AAGUID`, `BE/BS`, `signCount`, and each signal's limitations.
11. Evaluate synced passkeys with UV for AAL2 and authenticator requirements suitable for NIST AAL3.
12. Design a non-biometric method for users unwilling/unable to use biometrics.
13. Test the scenario where an attacker hijacks a session and adds their own passkey.
14. Create a checklist for shared devices and lost/changed device workflows.
15. Explain why attestation and biometric verification do not replace identity proofing/authorization.

### Self-Check Questions

- What is the difference between local biometric verification and storing biometric templates on a server?
- In WebAuthn, what does the RP verify from `UV=1`?
- How does an authenticator PIN differ from a login password?
- Is UP sufficient to claim a multi-factor authenticator?
- What evidence does attestation provide, and at which step?
- Why can an AAGUID not prove a trusted device model on its own?
- Can a passkey with `BE=1` achieve non-exportable AAL3?
- Why does `signCount=0` not prove a credential was cloned?
- Is a hardware security key with valid UV and attestation sufficient to conclude AAL3?
- Why does phishing-resistant WebAuthn still require protecting sessions and account recovery?

**Completion criteria:** learners can describe the local UV flow, distinguish PIN/biometrics from private keys, accurately read WebAuthn flags, understand attestation vs. assertion, properly evaluate device-bound/syncable and AAL levels from evidence, and propose policies protecting privacy, accessibility, and recovery paths.

## 17. Summary and Reference Sources

**Biometrics and local PINs primarily protect permission to use the credential private key at the authenticator; attestation helps the RP evaluate authenticator provenance or characteristics at registration time; assertions help the RP verify credential control during a specific login.** These three functions are distinct and sit at different **trust boundaries**.

Do not ask "does the website have fingerprints?"—ask instead:

1. **Did the authenticator perform appropriate UV, and did the RP verify UV in a valid assertion?**
2. **Is there a need to prove devices/keys belong to an allowed type, and is attestation sufficiently trustworthy?**
3. **Can credentials sync/export or must they be hardware-bound, per chosen AAL/risk?**
4. **Do binding, session, recovery, and authorization processes weaken assurance?**
5. **Is privacy protected and is a suitable non-biometric authentication option provided?**

**Official standard documentation:**

- [W3C Web Authentication — Level 3](https://www.w3.org/TR/webauthn-3/): registration/authentication flows, UP, UV, BE/BS, attestation, AAGUID, and RP-side verification.
- [W3C WebAuthn — Authenticator Attestation](https://www.w3.org/TR/webauthn-3/#sctn-attestation): attestation formats/evidence, trust chains, and privacy considerations.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): biometric requirements, activation, authenticator protection, and AAL definitions.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL2/AAL3, phishing resistance, and non-exportable private key requirements.
- [NIST SP 800-63B-4 — Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/): syncable credentials, WebAuthn UP/UV/BE/BS, and AAL3 limits.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): passkey model, local verification, and cross-device authentication.
