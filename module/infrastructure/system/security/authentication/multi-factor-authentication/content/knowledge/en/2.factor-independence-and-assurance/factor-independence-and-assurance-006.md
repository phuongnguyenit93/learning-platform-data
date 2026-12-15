# Biometrics for Authenticator Activation: Boundaries and Sensitive Data

A user unlocks their phone with a fingerprint and then signs into an account with a passkey. They might think: "The service received my fingerprint and compared it against data stored on its server." In many modern authentication systems, **that is not what happened**. The device may simply use a biometric check **locally** to allow an authenticator to use a cryptographic key. The remote service then verifies a **cryptographic signature**, not a fingerprint or face image.

This distinction determines how you assess **factor independence**, **authentication assurance**, **trust boundaries**, and **how biometric data is protected**. Without understanding it, organizations easily make two opposite mistakes: collecting excessive sensitive biometric data unnecessarily, or treating any fingerprint tap as equivalent to high-assurance multi-factor authentication (MFA).

This lesson belongs to the **Factor Independence and Assurance** chapter within general MFA security. The knowledge applies to personal devices, online accounts, enterprise systems, and financial services; **it does not depend on any programming language, operating system, or manufacturer**.

After this lesson, you can:

- Distinguish **biometric characteristic**, **captured sample**, **stored template**, **local matching result**, and **cryptographic evidence sent to the service**.
- Explain how biometrics or a PIN **activates an authenticator**, rather than automatically becoming login data sent over the network.
- Properly interpret **user presence (UP)**, **user verification (UV)**, and **multi-factor authenticators**.
- Pinpoint where a claim of "two independent factors" stops being proven by the UI alone.
- Evaluate risks of spoofing, matching errors, device loss, authenticator re-enrollment, fallback mechanisms, and account recovery.
- Establish principles for protecting biometric data during capture, processing, storage, logging, sharing, and deletion.

## 1. Separating Three Activities Commonly Mistaken for One

Imagine a login displaying "Use fingerprint to continue."

| Activity | Question to Answer | Typically Involved Systems |
| --- | --- | --- |
| **Biometric matching** | Does the sensor data sufficiently match the template enrolled on the device? | Sensor, operating system, biometric processing component |
| **Authenticator activation** | Should the key or authenticator be permitted to produce authentication evidence right now? | Authenticator, protected key store, user verification mechanism |
| **Remote service verification** | Is the evidence valid, bound to the current request, and tied to the right account/service? | Server or *verifier* |

**Decisive point:** a successful local match may only unlock **use of a key**. The service does not need to know which finger, which face, or whether a fallback PIN was chosen instead, unless a specific protocol and policy provide that information in a protected manner.

Compare two statements:

- "Fingerprint recognized on device": describes a **local verification** outcome.
- "Authenticated with service": requires additional proof that the **remote login protocol completed validly**.

The first statement does not automatically entail the second.

## 2. Concepts to Distinguish

### 2.1. Biometric Characteristic, Sample, and Template

- **Biometric characteristic:** human trait used for matching, such as fingerprint, face, or iris traits.
- **Biometric sample:** data captured from a sensor during enrollment or verification, such as an image or measurement signal.
- **Biometric template/reference:** feature representation extracted for future comparisons. A template **is not necessarily the raw image**.
- **Matching:** comparing a newly captured sample against reference data according to an algorithm and decision threshold.
- **User verification result:** local conclusion per the authenticator's mechanism, not necessarily indicating which biometric modality was used.
- **Authenticator:** medium generating evidence for the service, e.g., a device holding a private key and signing a challenge.

Even though a template differs from a raw photo, it remains **sensitive biometric data**. Never assume templates are harmless or impossible to reverse, link, or abuse. Security depends on the algorithm, storage model, system attack surface, and how data is used.

### 2.2. Which Factor Is Biometrics?

In traditional MFA classification:

| Factor Category | Examples |
| --- | --- |
| **Something you know** (*knowledge*) | Password, PIN |
| **Something you have/control** (*possession*) | Security key, device holding cryptographic key |
| **Something you are** (*inherence*) | Fingerprint, face verified through an appropriate mechanism |

Biometrics belongs to **inherence**, yet **is not a secret that can be rotated as simply as a password**. Fingerprints can be left on surfaces, faces appear in photos, and a compromised biometric sample can be difficult or impossible to "change" the way you change a password.

Consequently, sound designs typically **avoid using biometrics as an access credential sent directly to every service**; instead, they use biometrics to activate a protected authenticator, while a cryptographic protocol supplies remote evidence.

## 3. Reference Flow: Biometrics Unlocks Key Usage, Service Verifies Signature

In a FIDO2/WebAuthn-style architecture, the authenticator can hold a **private key** tied to an account registration at the service; the service stores the corresponding **public key** or credential record.

```mermaid
sequenceDiagram
    participant U as User
    participant D as Device / Authenticator
    participant B as Browser / App
    participant S as Authentication Service
    U->>B: Request sign-in
    B->>S: Start login session
    S-->>B: Fresh challenge and authentication requirements
    B->>D: Request evidence generation
    D->>U: Prompt for on-device verification
    U->>D: Fingerprint / face / PIN per policy
    D->>D: Verify locally; allow key usage only on success
    D-->>B: Cryptographic result and appropriate status info
    B-->>S: Protocol evidence
    S->>S: Check signature, challenge, origin/RP, policy
    S-->>B: Accept or reject authentication
```

**Enrollment occurs beforehand:** there must be a process binding the credential to the account and protecting authenticator enrollment. The diagram illustrates only a single use of an already-registered credential.

Key takeaways:

1. The server issues a **fresh challenge** to limit replay of old evidence.
2. The device component prompts the user to perform an action per policy, which may be biometric verification **or a device PIN**.
3. Once activation succeeds, the authenticator uses the private key to generate a **signature** over protocol-defined authentication data.
4. The service verifies via the public key and related security attributes.
5. **Raw biometric data is not required to be sent to the server**, and in typical WebAuthn designs is absent from the assertion sent to the relying party.

Do not assume every solution labeled "sign in with face" works this way. A remote selfie-check system may **genuinely upload photos or videos to a server**—a different architecture with different data risks.

### What the Remote Service Can and Cannot Conclude

The service can verify that an authenticator produced valid evidence for the request and that protocol-supported flags/fields meet policy.

The service **does not inherently know**:

- Which finger the user used or whether they used a fingerprint instead of a PIN.
- Who holds the device in terms of legal identity.
- That the sensor used has high anti-spoofing strength simply because the UI shows a biometric icon.
- That the device is completely uncompromised.
- That the user is authorized to perform every post-login action.

Additional conclusions require **dedicated evidence and policies**, and cannot be inferred from a single successful unlock.

## 4. Trust Boundaries: Where Does Data Travel?

The system can be divided into zones:

```text
[Human]
   │ biometric characteristic
   ▼
[Sensor / biometric processing]
   │ matching result per device mechanism
   ▼
[User verification / authenticator component]
   │ key usage right and cryptographic proof
   ▼
[Browser or app]
   │ authentication message over protected channel
   ▼
[Verification service / remote account]
   │ authentication decision and policy
   ▼
[Login session / resource request]
```

Each arrow is a **boundary** requiring evaluation. Specifically:

- **Sensor → matching algorithm:** data can be spoofed, substituted, or over-collected if hardware/software is untrusted.
- **Matching → key activation:** attackers may try to bypass user verification or invoke key-usage APIs improperly.
- **Authenticator → app:** the OS, malicious apps, system permissions, and transaction-confirmation mechanisms can affect what the user sees.
- **App → service:** must protect challenge, origin, service identity, and evidence integrity.
- **Service → session:** a session hijacked after login can be abused even if the preceding biometric step was valid.

Many devices feature key-protection or matching components like a secure element or isolated execution environment. **Do not assume all devices share equal protections, or that all biometric templates always stay inside specific hardware.** Check the properties and limits of the deployed platform/device.

## 5. Can "One Tap" Represent Multiple Factors?

**Yes, it can**, though you must never conclude this solely from the number of UI actions.

For example, an authenticator designed to use a device-controlled private key (**possession**) and permit proof generation only after verifying the user with a fingerprint (**inherence**) or PIN (**knowledge**). By structure and evaluation criteria, it can function as a **multi-factor authenticator** even if the user taps once.

Still, security assumptions must be proven:

| Question | Why Ask It? |
| --- | --- |
| How is the private key actually protected? | If the key can be easily copied/extracted, authenticator control is weakened |
| Is user verification mandatory before signing? | If signing happens without UV, assertions cannot be treated as user-verified evidence |
| Is fingerprint, PIN, or presence-only touch used? | These mechanisms have different assurance properties |
| Is there a weaker fallback unlock method? | Attackers can choose the easier route |
| Can a new credential be enrolled via a weak session? | Accounts can be hijacked through enrollment/recovery |
| Is the device shared or are other people's biometrics enrolled? | "Someone accepted by the device" does not suffice to prove the rightful account owner |
| How is the authenticator backed up/synced? | Risks and recoverability differ between device-bound and synced credentials |

**Factor independence** does not mean two factors never share a device. The core question is how easily a single incident can break both mechanisms, and whether safeguards prevent simultaneous abuse.

### Examples to Distinguish

| Experience | What Can Be Concluded? | What Must Not Be Inferred |
| --- | --- | --- |
| Enter account password + PIN | Two values in the knowledge category | Does not automatically make MFA |
| Password + code from registered OTP app | Can be two factor categories | Not inherently resistant to phishing or device malware |
| Unlock screen with fingerprint, then enter website password | Device passed local unlock | Website does not necessarily know or verify biometrics |
| Tap fingerprint then WebAuthn signs with protected key | Can use an authenticator with UV and key control | Cannot assume server knows fingerprint was used instead of PIN |
| Unlock OTP app with face | App has a local lock layer | Does not automatically make the OTP protocol phishing-resistant |
| Facial recognition from camera sent to server | Service may be processing biometric data remotely | Not equivalent in privacy and evidence to WebAuthn security keys |

## 6. User Presence and User Verification Are Not the Same

In supporting protocols and authenticators, distinguish:

- **User presence (UP):** interaction demonstrating a user is present, such as touching a key or performing a confirmation gesture designed for this purpose.
- **User verification (UV):** the authenticator executed a local user-verification mechanism per its capability and policy, such as PIN or biometrics.
- **Service authentication success:** the verifier validates evidence, session requirements, and related attributes before accepting.

In WebAuthn, **status flags inside authentication data protected by cryptographic proof** allow the relying party to check whether UP/UV was reported. When policy requires UV, the service must enforce it rather than trusting UI text like "please use your fingerprint."

Several important boundaries:

1. **UP does not equal UV.** Touching a key shows presence without verifying who is touching it.
2. **UV does not reveal the exact biometric modality.** The UV flag may be set after another supported method such as a PIN.
3. **Successful UV does not establish legal identity.** Linking the authenticator to the account and managing users enrolled on the device remain critical.
4. **A single flag cannot convey full hardware or anti-spoofing quality.** Evaluating authenticators requires product/policy attributes when risk demands.
5. **The server must verify the entire protocol**, including challenge validity, contextual service identity/origin, signature, and credential status—not just a UV field.

### User Verification and Step-Up

For sensitive transactions, a service may require **fresh authentication evidence with UV or a stronger method**, rather than assuming the prior login session remains sufficient. This is **step-up authentication**.

Step-up does not grant new business permissions. If a user lacks permission to approve a transaction, they are still denied after completing UV successfully.

## 7. Authentication Assurance Is Not a "Has Fingerprint" Label

Assurance depends on the **whole system**, not just sensor accuracy.

An evaluation must check:

- **Identity and credential enrollment:** who binds the authenticator to the account, via what workflow, and with what checks?
- **Authenticator control:** how can the private key be exported, copied, synced, or shared?
- **User verification:** is UV present, which methods satisfy UV, and can attackers bypass it?
- **Biometric anti-spoofing:** how do sensor/algorithms handle fake photos, physical artifacts, and anomalies?
- **Protocol:** is evidence bound to service and challenge; does it resist phishing/replay?
- **Lifecycle:** are adding authenticators, resetting PINs, replacing devices, recovering accounts, and revoking credentials commensurately protected?
- **Sessions and authorization:** once logged in, are sessions/tokens and each action properly protected?
- **Device condition:** how do OS, patches, app permissions, root/jailbreak, malware, and key-protection zones affect risk?

An authenticator with high biometric matching accuracy that lets accounts be recovered via a weak verification phone call still creates an **account takeover path easier than primary login**.

Similarly, **assurance levels in a specific standard** are outcomes evaluated against prescribed criteria and conditions, never self-assigned merely for having a fingerprint sensor or passkey. If an organization applies AALs or compliance obligations, it must evaluate **the full method, authenticator, session, and operational workflow** against the genuinely applicable standard/version.

## 8. At Which Layers Is Biometric Data Sensitive?

Data can appear in many forms:

| Data Type | Examples | Risks |
| --- | --- | --- |
| Raw sample | Face photo, fingerprint image, audio or video clip | Exposure of identifying traits, reuse, or unintended repurposing |
| Template / features | Feature vector, biometric reference data | May be misused for matching, identity linking, or attack assistance depending on design |
| Matching score | Similarity score, pass/fail decision | Leaks matching information; may assist probing under broad access |
| Enrollment metadata | Device, timestamp, biometric modality, enrollment state | Reveals user, device, and security history information |
| Authentication events | "UV completed," authenticator type, login outcome | May be needed for auditing yet still constitutes personal behavioral data |
| Secondary copies | Crash dumps, logs, backups, telemetry, screenshots | Left behind outside primary data-deletion lifecycles |

**Do not protect only raw images while treating templates, score data, and backups as non-sensitive.** Risk depends on linkability, exploitability, data correlation, and user impact.

### Why Is This Data Different from a Password?

Passwords can be changed by creating a new string and revoking the old one. A person **cannot change their fingerprint or face the same way**. If a biometric sample is misused, "deleting the leaked copy" in one system does not ensure copies elsewhere vanish or that the biological trait can no longer be exploited.

Template-generation techniques may be designed to hinder reconstruction or cross-service linking, yet **never promise that all templates are irreversible or completely harmless**. Specific security evidence is required for the algorithm and operations.

## 9. Local Verification and Remote Biometric Verification Are Two Different Architectures

### Architecture A — On-Device Authenticator Activation

```text
User → device sensor
          ↓
     local matching
          ↓
   permits key usage
          ↓
 cryptographic signature
          ↓
 service verifies signature
```

When properly designed, the remote service needs no fingerprint/face images to process this sign-in. It still must manage **public keys, credential IDs, authentication outcomes, account metadata, and appropriate logs**.

### Architecture B — Service Receives Photos or Videos for Matching

```text
User → camera / capture app
          ↓
   image/video or features
          ↓
 transmitted & processed server-side
          ↓
  matching / liveness check / decision
```

This architecture may be used for **identity proofing**, document checks, or remote biometric verification for specific needs. It raises additional questions regarding consent, purpose, data transmission, processors, retention, deletion, template protection, error rates, and dispute rights.

**Not every app with a selfie step is MFA in the sense of two independent factors.** Taking a face photo to match against a profile can be a biometric check; you must examine what other factors exist, whether evidence can be substituted, and whether the account was accurately bound.

### First Question When Reviewing a Product

**"Do raw biometric data and templates leave the device; if so, who receives them, for what purpose, and how long are they kept?"**

Do not accept "we use AI and encryption" as a complete architectural description. Transport encryption does not address read access on the receiving side or data copies in analytics systems.

## 10. Failure Points in Matching and Spoofing

Biometrics is a **probabilistic measurement with error rates**, not an exact string comparison between identical passwords.

Two scenarios to distinguish:

- **False accept:** the system accepts a sample not belonging to an authorized person, or accepts a spoofing attack.
- **False reject:** the system rejects a legitimate user due to capture conditions, noise, or physical changes.

Metrics such as *false match rate* and *false non-match rate* measure matching errors under defined test conditions. **Matching error rates alone do not represent the probability of complete system account takeover**, because systems also have anti-spoofing, retry limits, key protection, and recovery.

### Biometric Spoofing and Presentation Attacks

Attacks to consider:

- Presenting printed photos, screen displays, or videos to a facial-recognition camera.
- Masks or materials simulating facial structure.
- Artificial fingerprint molds applied to a fingerprint reader.
- Playing synthesized or recorded voice audio over a speaker to voice recognition.
- Replaying captured input data or tampering with matching component outputs where boundary protection is lacking.
- Exploiting another person whose fingerprint/face is enrolled on a shared device.
- Coercing a user to verify under duress; biometrics do not inherently protect against coercion.
- Bypassing user verification via software flaws or device exploitation.

**Presentation Attack Detection (PAD)** aims to detect certain types of fake sample presentations. Do not translate PAD into a guarantee of "unspoofable"; detection depends on sensor, algorithm, attack type, and test conditions.

Appropriate controls include protecting the sensor→authenticator path, retry limits, lockout/backoff policies, trusted hardware and software, anti-spoofing testing, and incident-reporting channels. Never use real people's biometric data for testing without proper authorization and privacy safeguards.

### Fairness and Accessibility

Capture or matching quality can vary across users, lighting, biological traits, disabilities, or devices. Therefore:

- Do not treat a failed match as conclusive proof of user fraud.
- Provide **proportionately secure**, non-discriminatory alternative verification paths.
- Check false-rejection rates and experiences across representative user groups/devices under lawful bases and privacy principles.
- Offer support if a user cannot use fingerprints or facial recognition.

A secure method that locks out legitimate users can force the organization to open overly weak support overrides, inadvertently lowering overall security.

## 11. Risks of Shared Devices and Multiple Enrolled Templates

Suppose a phone holds three fingerprint templates: the device owner, a relative, and someone who borrowed the phone once. An app requesting "verify with fingerprint" may receive a local user-verification pass from the device, yet the remote service **does not by default know which template was used**.

That creates a critical boundary:

- **The device verified someone accepted by the device.**
- **The service wants to authenticate the rightful account owner.**

The two statements are not always equivalent.

Questions to resolve per product and policy:

1. Who is allowed to add or remove biometric templates on the device?
2. When a new template is enrolled, is the credential for the service still permitted to be used?
3. Does the platform lock/invalidate keys when biometric configuration changes?
4. Can an account be used by multiple people on the same device?
5. Are separate per-user or per-device credentials required for sensitive actions?

**Never assume every biometrically protected key automatically invalidates when a new fingerprint is added.** Behavior depends on platform, key-creation flags, and hardware/software policy.

## 12. Fallback PIN: Necessary Utility That Impacts Assurance

Many authenticators permit a **PIN or another method** when biometrics fail, a sensor breaks, or a user cannot use biometrics.

This can be a reasonable design because:

- Biometric traits are not always capturable (injured hand, environment, appearance changes).
- Biometrics have a false-rejection rate.
- Some people cannot or prefer not to use biometric methods.
- Accessible continued use of the account is necessary.

Yet you must assess the **easiest path for an attacker to activate the authenticator**.

| Mechanism | Benefit | What Must Be Controlled |
| --- | --- | --- |
| Local biometrics | Fast, convenient | Anti-spoofing, template protection, error rates, enrollment changes |
| Authenticator PIN | Alternative when biometrics are unavailable | Guessability, retry limits, online/offline brute-force resistance per design |
| OS password | Supports device and recovery | Who knows/can reset it and whether it can unlock credentials |
| Recovery code | Helps when authenticator is lost | Issuance, storage, single-use, revocation, and alerts |
| Helpdesk recovery | Needed in some cases | Anti-social-engineering, evidence-based checks, audit logging |

**A PIN remains a knowledge factor.** When used with the same key-holding authenticator, it can act as the UV method in place of biometrics. However, **having a fallback PIN does not mean all activation paths are equally strong**. Organizations must know which fallback methods are supported and whether they match risk levels.

## 13. Device-Bound Passkeys vs. Synced Passkeys

In passkey environments, credential storage and backup capabilities matter greatly.

### Device-Bound Credentials

The private key is managed by the authenticator, and policy may restrict export/migration. Device loss may require a backup credential or a protected recovery flow.

### Syncable Credentials

Some ecosystems support syncing credentials across devices via a sync account/service. This improves usability and recovery, yet introduces boundaries such as:

- Sync account security.
- Policy for adding new devices.
- Key protection during sync and storage.
- Sync account recovery capability.
- Access when one device is lost or compromised.

Do not equate all synced passkeys with insecurity, nor assume every device-bound key automatically achieves the highest assurance level. **Evaluate the lifecycle and actual protections** of the ecosystem alongside transaction risk.

An authentication server usually checks evidence from the registered credential; whether the credential is synced can affect policy, yet **does not make the server automatically know which specific device's fingerprint the user used**.

## 14. Enrollment and Replacing Authenticators: An Easily Overlooked Boundary

Protecting primary sign-in is not enough. An account can be hijacked by:

- Adding a new passkey/device from a stolen session.
- Changing recovery phone number or email via weak verification.
- Disabling MFA requirements through an under-verified support workflow.
- Enrolling a new biometric template on a shared or compromised device.
- Using exposed backup codes.
- Abusing overly long trusted-device policies after personnel leave an organization.

A lifecycle governance process should distinguish:

| Event | Suggested Controls |
| --- | --- |
| First authenticator enrollment | Proper account verification and commensurate evidence |
| Adding a new authenticator | Sufficiently fresh session, step-up if needed, alert old channels |
| Changing or resetting unlock factor | Check platform rules and risk signals |
| Device loss | Revoke at-risk credentials/sessions, support secure recovery |
| Switching phones or devices | Bind new device to account via controlled workflow |
| Suspected account compromise | Temporarily lock, preserve evidence, inspect credentials and recovery |
| User leaves organization | Revoke privileges, sessions, and organization-managed authenticators |

Any recovery method needs an **owner, eligibility criteria, audit logs, and abuse limits**. A "call support and strip MFA" flow can become a critical vulnerability.

## 15. Privacy: Minimize Collection Before Thinking About Encryption

The best principle for biometric data is: **if the problem can be solved with cryptographic proof without sending biometric samples to the server, consider that architecture first**.

Design questions:

1. **Purpose:** is capture truly required for authentication or just convenience?
2. **Data minimization:** are raw photos/videos needed, or only proof that an authenticator verified the user?
3. **Processing location:** can matching occur locally on the device?
4. **Purpose limitation:** will data be used for tracking, advertising, behavioral analytics, or training other systems?
5. **Transparency:** do users understand where data goes, who processes it, and when it is deleted?
6. **Choice:** is there a safe, accessible alternative suitable for people who do not use biometrics?
7. **Retention and deletion:** what retention period is reasonable, and do copies remain in backups/telemetry?
8. **Sharing:** which third parties can read or process the data?
9. **Access permissions:** who may view raw data/templates and for what purpose?
10. **Impact:** if data leaks, what long-term harm will users suffer?

Biometric data may be subject to **special legal regulations** depending on jurisdiction, system type, and purpose. Evaluate applicable rules with qualified legal/privacy teams instead of assuming clicking "agree" justifies processing all data types.

### Controls When Data Truly Must Be Processed

- Restrict access and segregate environments.
- Encrypt in transit and at rest according to the threat model.
- Keep photos/templates out of logs, crash dumps, analytics systems, and support tickets.
- Control copying, exports, backups, and retention limits.
- Separate identity from biometric templates where feasible to limit cross-linking.
- Maintain deletion workflows, deletion confirmation, incident response, and user recourse.
- Test template protection and anti-spoofing, not merely "unlock works."

**Encryption does not eliminate risk from parties granted decryption keys** or from users coerced into providing samples. That is why minimizing collection and choosing processing boundaries matter just as much as cryptographic controls.

## 16. Logs and Evidence: What Should Be Kept?

Systems need audits to investigate suspicious logins without collecting more biometric data than necessary.

| May Need to Log (Per Policy) | Avoid Logging |
| --- | --- |
| Timestamp and authentication event ID | Raw face photos, fingerprints, or video |
| Account/credential ID in suitable reference form | Biometric templates |
| Success/failure outcome | PINs or unlock input data |
| Permitted method metadata (e.g., UV yes/no) | Detailed biometric features unnecessary for the service |
| Data-minimized device or login source info | Memory dumps containing sensitive data |
| Credential enrollment/revocation events | Private keys or recovery secrets |
| Policy reason codes and incident correlation | Unnecessary legal identity details |

Also never infer **"fingerprint scanned" from the UV flag** in audit logs: it could have been PIN verification. Log descriptions must accurately reflect data the system actually possesses.

Illustrative data-minimized logical record:

```yaml
event: authentication_completed
account_reference: "user-042"
credential_reference: "cred-7"
result: success
user_verification: true
method_detail: "not_asserted_by_server"
risk_decision: permitted
```

This is merely an illustrative structure, not a universal log format. The field `user_verification: true` **does not mean the server knows the user used a fingerprint**.

## 17. Evaluating a Design via a Boundary Matrix

Suppose an enterprise considers three solutions:

| Option | Data Sent to Server | Strengths | Points to Clarify |
| --- | --- | --- | --- |
| A. Passkey with local UV | Cryptographic proof and necessary metadata | Limits remote biometric capture, supports origin binding | Credential protection, UV, recovery, device sharing |
| B. Password + TOTP; OTP app unlocked via fingerprint | Password and OTP code over login protocol | Can improve security over password alone | OTP remains phishable; unlocking app with fingerprint does not prove verifier checked fingerprint |
| C. Selfie uploaded to server for matching | May include photo/video and feature data | Can support remote identity-proofing problems | Purpose, necessity, PAD, privacy, retention/deletion, error rates, access controls |

No single "security score" fits all use cases. Selecting a solution must start from **risks to mitigate**, **authentication or identity-proofing objectives**, **user rights**, and **cost of handling sensitive data**.

### Review Questions for Design Meetings

1. Are we **verifying the authenticator's user**, **authenticating a remote account**, or **proofing a real person's identity**?
2. Where does biometrics happen: locally or server-side?
3. What data does the service receive; does it need samples/templates?
4. If cryptographic keys are used, how are keys protected and bound to the service?
5. Does the server properly enforce UV/challenge/credential checks?
6. Which PIN, reset, or recovery path can bypass biometrics?
7. When someone adds a new fingerprint template, under what policy does the registered key remain usable?
8. On device loss or sync-account compromise, what can be revoked?
9. Do users unable to use biometrics have an equivalent option?
10. Which logs, backups, and sub-processors can access sensitive data?
11. Are claimed assurance levels grounded in testing and specific criteria?
12. When a user revokes consent or deletes their account, how are data and credentials handled?

## 18. Recommended Test Cases

Real fingerprint photos need not enter the test suite to evaluate architecture. Using test environments and authorized accounts, verify:

| Case | Scenario | Expectation |
| --- | --- | --- |
| T1 | Authenticator reports UP only while policy requires UV | Service does not accept as a UV-satisfied login |
| T2 | User cancels verification step on device | No valid login proof issued for that request |
| T3 | Multiple wrong PIN attempts on authenticator | Authenticator's retry-limit/lockout policy is enforced |
| T4 | Stale challenge replayed | Verifier rejects invalid proof for current session |
| T5 | Proof not bound to genuine service/origin | Verifier rejects per protocol checks |
| T6 | New authenticator added during weak session | Must have step-up verification or proper approval workflow |
| T7 | Device lost and credential revoked | Revoked credential is rejected |
| T8 | Account has multiple biometric templates on same device | Policy reflects limits on who the device accepts |
| T9 | User cannot use biometrics | Secure, accessible alternative path exists |
| T10 | System logs login event | Contains no images/templates/PINs or private keys |
| T11 | Login succeeds yet lacks business authorization | Action request is still denied |
| T12 | Role revoked or session terminated | New requests comply with updated policy |

For T4/T5, exercises should use **authorized protocol test harnesses or simulators**, never attacking others' accounts or services. The goal is verifying policies and boundaries, not collecting real biometrics.

## 19. Three Scenarios Requiring Reasoning

### Scenario A — Phone Has Multiple Enrolled Fingerprints

Someone shares a phone with a family member and stores a passkey for a work account. The OS allows multiple fingerprint templates to unlock.

**Question:** does a "UV succeeded" status prove the person signing in is the rightful work-account owner?

**Analysis:** not automatically. The authenticator can prove the device accepted someone per local policy, yet the specific biometric template owner may not be communicated to the remote service. For sensitive accounts, require dedicated, unshared devices or enrollment/recovery controls. Never assume the server can recognize "the owner's finger."

### Scenario B — App Requires Selfie on Every Login

An enterprise wants to boost security by requiring a face photo on every app launch, despite already using cryptographic key login with UV.

**Question:** does collecting selfies always make authentication stronger?

**Analysis:** you cannot conclude that. You must prove which threat the extra check stops, whether it is independent of existing factors, and why biometric data must be uploaded to the server. Without specific justification, it may increase privacy risk, matching errors, and user friction without commensurate benefit.

### Scenario C — Lost Phone, Helpdesk Restores Access via Phone Call

An organization uses passkeys with fingerprint verification, yet lets helpdesk wipe all factors and enroll a new device after a caller gives employee ID and date of birth.

**Question:** where is the weakest boundary?

**Analysis:** in the **recovery / new-authenticator enrollment workflow**, because easily known personal details do not prove account control. Strong, anti-social-engineering recovery verification, privilege controls, alerts, and auditing are needed. High quality of the old fingerprint sensor cannot compensate for a recovery loophole.

## 20. Practical Exercises and Discussion

**Exercise 1 — Trace the Data Path.** For an app logging in via a passkey with local UV, draw the boundaries human → sensor → authenticator → app → service. At each boundary, note the type of data/values transmitted and where biometric data may appear.

**Exercise 2 — Compare UP/UV.** Explain a scenario where a security key requires only touch and one where an authenticator also requires a PIN. What evidence differs? Why does touching a key not prove user verification?

**Exercise 3 — Classify Evidence.** Evaluate four experiences: password + PIN; password + TOTP; unlocking an OTP app with fingerprint; passkey using private key with UV. Identify factors, independence, phishing resistance, and assumptions needing verification.

**Exercise 4 — Review a Selfie Product.** A vendor says "we encrypt face photos." Write eight questions clarifying collection, storage, matching, sharing, deletion timelines, spoofing weaknesses, and alternatives.

**Exercise 5 — Evaluate Fallback.** A device allows fingerprint or PIN to activate the same credential. Write criteria for PIN controls and retry limits; explain why an organization cannot simply claim "100% of users authenticate by fingerprint."

**Exercise 6 — Shared-Device Policy.** Design rules for sensitive work accounts when multiple people share a phone. Separate controls at the device, authenticator, account, and service levels.

**Exercise 7 — Authenticator Recovery.** Outline a lost-phone and replacement-device scenario. State identity checks, alerts, risk-based delays/approvals, old credential revocation, and session checks.

**Exercise 8 — Non-Leaking Audit.** Design minimal audit events for a successful WebAuthn login, a failed UV, and adding an authenticator. Explain why fingerprint images or match scores need not appear in these logs.

**Exercise 9 — Assurance Matrix.** Compare the three solutions in Section 17 across: service binding, captured data, device control, recovery, spoofing risk, accessibility, and revocability.

**Exercise 10 — Policy Testing.** Pick at least six cases from Section 18, write expected results and observable evidence in an authorized test environment without collecting real biometric samples.

### Self-Assessment Questions

1. How does biometrics used to activate an authenticator differ from direct server-side biometric verification?
2. Is a biometric template necessarily the raw image? Is it sensitive data?
3. In a standard WebAuthn flow, what does the service verify instead of receiving fingerprint images?
4. Why does the UV flag not definitively prove a fingerprint was used?
5. How do UP and UV differ?
6. Under what conditions can a single tap correspond to a multi-factor authenticator?
7. Why must two factors residing on the same device be analyzed for common failure modes?
8. Does unlocking a TOTP app with Face ID/fingerprint automatically make TOTP phishing-resistant?
9. Why can a fallback PIN determine the security of the entire authenticator?
10. What issues arise when multiple people enroll fingerprints on one device?
11. How do synced passkeys and device-bound keys differ in lifecycle?
12. Which risks does PAD address and why is it not an absolute guarantee?
13. How do matching error rates affect security and user experience?
14. Why is exposed biometric data harder to remediate than changing a leaked password?
15. When might uploading a selfie to a server be an identity-proofing step rather than MFA?
16. Why must re-enrollment, recovery, and credential revocation be considered when assessing assurance?
17. What evidence should be logged for audits, and what data should be avoided?
18. Does strong authentication automatically grant access to sensitive objects or actions?

## 21. Glossary

| Term | Meaning in This Lesson |
| --- | --- |
| **Biometric sample** | Biometric data captured from a sensor |
| **Biometric template/reference** | Reference feature data used for matching |
| **Local biometric matching** | Matching on the device or a local component |
| **Authenticator** | Medium generating authentication evidence |
| **Possession / inherence / knowledge** | Possession / biometric trait / knowledge factors |
| **User presence (UP)** | Presence interaction signal per authenticator mechanism |
| **User verification (UV)** | Authenticator mechanism verifying the user via a supported method |
| **WebAuthn/FIDO2** | Family of public-key authentication mechanisms supporting credential-to-service binding |
| **Challenge** | Fresh challenge data to which authentication evidence must bind |
| **Origin / RP** | Web origin and relying party service in protocol context |
| **PAD** | Mechanism detecting certain types of fake biometric sample presentations |
| **False accept / false reject** | Erroneous acceptance / erroneous rejection in matching |
| **Step-up** | Requiring additional authentication when an action needs higher assurance |
| **Credential recovery** | Process of restoring or re-issuing authentication capability |
| **Privacy by design** | Architecture-level design minimizing personal/sensitive data processing |

## 22. Key Takeaways

- **Biometrics can simply be an authenticator-activation mechanism**, not data that must be uploaded to the server to log in. In typical WebAuthn flows, the service verifies cryptographic evidence.
- **Local matching, key usage, and remote authentication are distinct steps**; understanding these boundaries is essential to properly evaluate independence and assurance.
- **UP does not equal UV**, and UV does not prove the system knows exactly which fingerprint/face was used; a PIN can also satisfy UV depending on design.
- **A single UI interaction can correspond to a multi-factor authenticator**, yet you must inspect key protection, unlock conditions, common failure modes, and fallback methods.
- **Raw samples, templates, and biometric-related data all require protection**; never treat templates as harmless or as easily revocable as passwords.
- **Minimizing collection is a powerful privacy control**: if you can authenticate via cryptographic signature without receiving remote biometric samples, evaluate that design first.
- **Assurance comes from the entire lifecycle** including enrollment, usage, device, anti-spoofing, fallback, sync, recovery, and revocation—not from a sensor alone.
- **MFA and biometrics do not replace authorization or session protection.** Every sensitive action still requires appropriate access policies and controls.
