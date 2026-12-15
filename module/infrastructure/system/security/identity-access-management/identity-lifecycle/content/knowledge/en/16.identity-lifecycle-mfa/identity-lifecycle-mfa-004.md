# Inherence Factor in Multi-Factor Authentication (MFA)

**Inherence factor** is an authentication factor category based on **inherent characteristics of a person** (*something you are*), commonly represented via biometric data such as fingerprints, faces, or irises. In **Multi-Factor Authentication (MFA)**, the inherence factor belongs to a different category from the knowledge factor (*something you know*, such as a password) and the possession factor (*something you have*, such as a security key). When designing Identity and Access Management (**IAM**), it is essential to understand **where biometrics are used, what they are verifying, and which controls they cannot replace**.

For example, an employee logs in with a **passkey** on a phone, touching the fingerprint sensor to unlock the authentication mechanism. The fingerprint may be used locally by the device to verify the user; meanwhile, the remote service receives and verifies the **cryptographic signature of the passkey**, not necessarily a fingerprint template. This differs from a system that directly captures a facial image and performs biometric matching on the server.

Across the **Joiner–Mover–Leaver (JML)** lifecycle, enrolling, using, recovering, and terminating authentication methods relate to IdP, SSO, credential management, auditing, and reducing residual access. However, **the inherence factor does not automatically determine RBAC/ABAC access permissions**, nor does it automatically prove an employee still has a valid relationship with the organization.

## 1. Distinguishing the three authentication factor categories

| Factor category | Common name | Examples | Typical risks |
|---|---|---|---|
| **Knowledge** | Something you know | Passwords, memorized PINs | Phishing, guessing, reuse, secret exposure |
| **Possession** | Something you have or control | FIDO2 keys, private-key devices, authenticators | Device loss, theft, enrollment hijacking |
| **Inherence** | Something you are | Fingerprints, face, iris | Sample spoofing, error rates, biometric data leakage |

**Two checks do not automatically create two factors.** A password plus a security question remains primarily a knowledge factor; two ways of scanning a face still belong to the same inherence category. True multi-factor authentication must rely on independent factors according to the designed mechanism.

The concept of *inherence* should not be equated with every behavioral signal. Keystroke dynamics, movement cadence, or voice characteristics may be analyzed by systems as risk signals, yet whether they are accepted as an authentication factor depends on the specific method and assurance policy.

## 2. What does an inherence factor verify?

Biometrics typically **match a sample captured during authentication against a previously enrolled reference template**. The system must answer: is the current sample sufficiently similar to the enrolled template within the allowed threshold?

The process usually involves:

1. **Enrollment:** Capture the initial sample using an approved method and device.
2. **Reference creation or storage:** Process into an appropriate representation; manage storage location and access permissions.
3. **Verification:** Capture a new sample and match per algorithm, threshold, and policy.
4. **Decision:** Allow proceeding with the authentication step, deny, or use a fallback option.
5. **Audit:** Record the outcome and necessary confidence details without writing raw biometric data into logs.

**A successful match does not automatically prove legal identity.** If the initial biometric template was enrolled for the wrong person, subsequent matches merely confirm the current person resembles the misbound template. Therefore, **identity proofing** and **authenticator enrollment** are stages that must be separated.

## 3. Common types of biometrics

| Type | Usage | Advantages | Limitations to consider |
|---|---|---|---|
| **Fingerprint** | Sensor scan on phone or device | Fast operation, widespread | Sensor issues, injured fingers, fake samples |
| **Face** | Camera and matching algorithm | Convenient on camera-equipped devices | Fake photos/videos, lighting changes, bias |
| **Iris** | Iris-imaging device | Can offer strong discrimination in appropriate environments | Specialized hardware, user experience, and capture conditions |
| **Voice** | Acoustic feature analysis | Useful for certain interactive channels | Replay, voice synthesis, noisy environments |
| **Behavioral** | Typing rhythm or interaction patterns | Can support continuous anomaly detection | Contextual variability; hard to treat as an independent factor |

The effectiveness of each technology depends on the device, algorithm, operating conditions, user population, and anti-spoofing processes. No biometric modality is **immutable, 100% accurate, or immune to attack**.

## 4. Local device biometrics vs. server-side biometrics

This is a critical distinction when evaluating MFA.

### 4.1 Local on-device matching

The device stores or manages the biometric reference in an appropriate protected area, using fingerprint/face to **unlock the authenticator or authorize cryptographic operations**. The remote service typically receives cryptographic evidence and the user verification result per protocol, rather than biometric images.

With **WebAuthn/FIDO2**, authenticators can support **user verification** via biometrics or PIN. Both approaches can unlock use of the private key, yet **PIN belongs to knowledge**, whereas biometrics belong to inherence. Relying parties must inspect attestation/assertion conditions and applicable policies; they must not assume a user verification flag always proves a fingerprint was used.

### 4.2 Server-side matching

A system may send biometric data to a service for matching against a stored template. This design expands the scope of sensitive data requiring protection: transmission, template storage, access permissions, vendors, retention periods, data deletion, and spoofing potential.

Risks include biometric data theft, template reuse, photo/video injection, replay, and the difficulty for users to change a physical trait if data is leaked. Hence, centralized biometric storage should not be chosen merely for convenience if goals can be met via cryptographic authentication with local matching.

## 5. Are biometrics inside passkeys MFA?

One must analyze **the entire mechanism**, not merely the user touching a fingerprint sensor.

```mermaid
flowchart TD
    A[User opens application] --> B[App redirects to IdP / WebAuthn]
    B --> C[Server sends challenge and origin scope]
    C --> D[Authenticator prompts for user verification]
    D --> E[Fingerprint / face or PIN on device]
    E --> F[Authenticator signs challenge with private key]
    F --> G[Server verifies signature and protocol attributes]
    G --> H{Meets authentication policy?}
    H -->|No| I[Deny or require additional auth]
    H -->|Yes| J[Create controlled session]
    J --> K[Application enforces RBAC / ABAC]
```

A passkey protected by user verification can combine **possession of the authenticator** with **inherence** when verified via fingerprint, or with **knowledge** when verified via PIN. Depending on evaluation and protocol attributes, this can constitute a **multi-factor authenticator**. However, a service must not claim to always know for certain which specific user verification method was used if the protocol and device do not supply that detail.

**A standalone fingerprint scan is not automatically MFA.** An application that merely compares a facial image against an image stored in a database does not prove an independent possession factor. Conversely, a strongly encrypted method still requires proper assessment of key enrollment, account recovery, and device limitations.

## 6. Specific security risks

### 6.1 Presentation attacks and spoofing

Attackers may present photos, videos, masks, or artificial replicas to a sensor in place of a real human body. **Presentation Attack Detection (PAD)** or *liveness detection* can reduce risk but does not eliminate spoofing completely; effectiveness must be tested under realistic conditions.

For voice, voice-synthesis technology adds replay and spoofing risks. A spoken passphrase or audio recording should not be trusted as the sole identification evidence for sensitive operations.

### 6.2 False accept and false reject

Biometric algorithms yield probabilistic results:

- **False Match Rate (FMR):** Rate at which a sample not belonging to the same person is falsely matched under test conditions.
- **False Non-Match Rate (FNMR):** Rate at which a legitimate person's sample is rejected.
- **False Accept/Reject Rate:** System-decision-level metrics that may additionally depend on PAD, retry counts, and workflow.

Adjusting thresholds typically creates a trade-off between security and usability. Tightening strictness to reduce false accepts can increase false rejects. Never advertise "100% accuracy," and evaluate performance across diverse user groups, devices, and conditions.

### 6.3 Physical characteristics cannot be changed easily

Users can change a leaked password; they cannot "change a fingerprint" in the same sense. Biometric samples or derived data must be treated as **sensitive data**, with minimal collection, strong protection, and clear retention limits. When template exposure or authenticator compromise is suspected, revoke the credential/device binding and transition to other methods per policy.

### 6.4 Coercion, compromised devices, and untrusted environments

Biometrics do not replace device controls. A compromised device or spoofed enrollment workflow can undermine the system even when the sensor matches accurately. For sensitive transactions, policy may require re-authentication, managed devices, or additional approvals.

## 7. Secure inherence factor enrollment workflow

The **Joiner** phase is typically when users are guided to enroll new authenticators. The workflow requires:

1. **Verifying the right identity:** Based on proofing and authoritative HR/engagement sources commensurate with risk.
2. **Binding to the right account:** Using stable identity IDs; avoiding binding one person's device to another person's account.
3. **Initiating from a trusted flow:** IdP or authentication system requests enrollment under an appropriate session/condition.
4. **Enrolling the device/authenticator:** Verifying the user locally or via an approved method.
5. **Verifying the binding:** Testing authentication post-enrollment, recording authenticator type and timestamp.
6. **Managing fallback methods:** Ensuring legitimate users can recover if a device is lost, a sensor fails, or biometrics cannot be used.
7. **Protecting privacy:** Never collecting more samples than needed, and never pasting photos/fingerprints into tickets or logs.

A new hire registering a fingerprint on a device **does not automatically permit login** if their employment start date has not taken effect. Authentication eligibility must align with account state and **Joiner** policy.

## 8. Mover and Leaver: do not confuse authentication with access permissions

| JML phase | Typical change | How to handle inherence/MFA |
|---|---|---|
| **Joiner** | New identity and account | Enroll authenticator after appropriate verification |
| **Mover** | Department transfer or receiving sensitive privileges | Consider requiring stronger authentication; revoke old RBAC/ABAC permissions |
| **Leaver** | End of employment/contract relationship | Disable account, revoke credentials/sessions, and remove app permissions |
| **Rejoiner** | Former leaver returns | Re-evaluate bindings and enrollment policy; do not restore all old permissions |

**Mover:** When an employee moves into an administrative position, the organization may require passkeys or security keys suited to a higher assurance level. Changing roles **does not inherently require recapturing fingerprint templates**; what matters is that authentication satisfies the new risk while permissions are recalculated per policy.

**Leaver:** A device continuing to recognize a departed employee's fingerprint does not mean the account retains access. The IdP and applications must block logins, revoke appropriate sessions/tokens, and remove entitlements. Removing a local fingerprint template from a personal device cannot substitute for deprovisioning in target systems.

If an organization-owned device is reassigned to someone else, apply device management workflows to wipe accounts, credentials, and local data per policy; never attempt to extract the previous user's biometric templates from the device.

## 9. How do IdP, SSO, SCIM, and RBAC/ABAC coordinate?

| Component | Role | Limitations to remember |
|---|---|---|
| **Identity proofing** | Establishes basis that the registrant is the true principal | Subsequent biometric matching cannot fix faulty proofing |
| **IdP** | Enrolls authenticators, enforces MFA, manages login | Does not automatically decide all resource permissions |
| **SSO** | Allows consuming authN results in trusted apps | App sessions can exist independently; logout needs verification |
| **SCIM/connector** | Creates, updates, disables accounts and groups | Not a universal protocol for exchanging biometric templates |
| **RBAC** | Grants permissions by business role | Biometric success does not automatically grant roles |
| **ABAC** | Restricts access by state, context, resource type | Requires fresh attributes and enforcement at the app |
| **Audit/IGA** | Tracks enrollment, device changes, recovery, and deprovisioning | Never stores biometric templates or secrets in logs |

Example: Lan signs in to CRM via SSO using a fingerprint-verified passkey. CRM must still check `teamId` and role before allowing ticket views. If Lan changes teams, **successful MFA does not validate old team permissions**. If Lan leaves the company, old sessions must be handled even if the device sensor still verifies her fingerprint properly.

## 10. Do service accounts and workloads have an inherence factor?

**Service accounts / workload identities** do not possess human biometric traits. Automated tasks should not rely on an operations engineer's fingerprint as a credential for background applications.

For workloads, authentication must rely on technical identities, certificates, cryptographic keys, workload identity federation, or managed secrets. IAM verifies **which workload, which environment, which owner, and which API scope** and applies the corresponding credential lifecycle.

Engineers may use biometric MFA when **administering** a service, yet that is authentication of a **human identity**; it does not turn the workload into a principal with an inherence factor. Keep administrative operation audits separate from the identity used by the workload when calling APIs.

## 11. Recovery, accessibility, and privacy

Some users cannot consistently use fingerprints or facial recognition due to disabilities, injuries, incompatible devices, or working environments. Systems need **alternative options with appropriate assurance**, such as PIN-protected authenticators or different security keys, rather than forcing all users into a single access path.

Lost-device recovery workflows must verify identity per risk, revoke old credentials when needed, and write audit trails. **The help desk must never open a bypass path weaker than the entire MFA policy** simply because a requester claims to have lost their phone.

Regarding privacy, explain the processing purpose, lawful basis, authorized accessors, storage location, retention period, deletion capability, and appropriate alternatives. Prefer designs that keep templates on protected devices rather than unnecessary centralization; never send face or fingerprint images over email/chat for "quick verification."

## 12. Auditing and operational metrics

Events that should be recorded: authenticator enrollment, device changes, authentication successes/failures, retry lockouts, policy changes, account recovery, credential revocation, and relevant Joiner/Mover/Leaver events.

| Metric | What it reflects |
|---|---|
| **Enrollment success rate** | Whether eligible users successfully enroll the method |
| **False rejection impact** | Rate and impact of rejecting legitimate users |
| **PAD effectiveness** | Presentation attack detection capability under appropriate test conditions |
| **Recovery failure rate** | Recovery cases that fail to complete or encounter errors |
| **Authenticator revocation delay** | Time from revocation event until the credential can no longer be used |
| **Residual access count** | Number of accounts/sessions/permissions remaining active contrary to JML policy |

Never record biometric images, templates, PINs, private keys, OTP codes, access tokens, or session cookies in routine logs. Audit data must suffice for traceability while remaining minimized, access-restricted, and subject to retention limits.

## 13. Self-check questions

**Scenario A:** A person logs in with a passkey and scans their fingerprint on their phone. Does the server necessarily receive the fingerprint? **No.** In the WebAuthn model, the server typically verifies a cryptographic signature; biometric checking can happen locally on the authenticator.

**Scenario B:** An application scans a face twice. Is that definitely two-factor MFA? **No.** Two checks of the same inherence type do not inherently create two independent factors.

**Scenario C:** A departed employee still unlocks their phone with their fingerprint. Can they still access CRM? **Not if Leaver was properly executed.** Account state, sessions, and entitlements must block access even though local verification still succeeds.

**Scenario D:** A user cannot scan fingerprints reliably. Must they be excluded from the system? **No.** Alternative methods with appropriate assurance and controlled recovery workflows are needed.

**Scenario E:** Facial recognition is enrolled for the wrong account, yet subsequent matches all succeed. Does the system know the right identity? **No.** Initial identity proofing or binding errors are not corrected by repeated matching.

## Key takeaway

**Inherence factor** is an authentication factor based on a user's inherent traits, commonly **biometrics**. Its value in MFA depends on **enrolling the right person, anti-spoofing mechanisms, template storage location, combination with independent factors, and secure recovery workflows**. With passkeys/FIDO2, biometrics are often used for local verification to unlock the authenticator; the server verifies cryptographic evidence. In **IAM Joiner–Mover–Leaver**, **IdP, SSO, SCIM, RBAC/ABAC, credential management, and auditing** must work together to authenticate the right principal without leaving residual access.
