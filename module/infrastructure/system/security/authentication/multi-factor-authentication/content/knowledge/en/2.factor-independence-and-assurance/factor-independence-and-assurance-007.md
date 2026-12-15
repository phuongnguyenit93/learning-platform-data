# Biometric Retry Limits, Anti-Spoofing, and Fallback Alternatives

A user unlocks their phone with facial recognition, yet the camera fails to recognize them while wearing a mask. Another user signs in with a fingerprint, yet the sensor repeatedly fails because their hands are wet. Meanwhile, an attacker may try using printed photos, masks, artificial fingerprints, or spoofed video streams to fool the system. Allowing unlimited attempts raises abuse risk; locking out the account too quickly prevents legitimate users from signing in.

Those are three problems that must be solved **together** when deploying biometrics: **attempt limiting**, **anti-spoofing**, and **secure fallback authentication**. The goal is not merely "matching the right person" but sustaining authentication assurance under real-world conditions, when sensors fail, users cannot use a modality, or attackers try to bypass the process.

This lesson sits in the **Factor Independence and Assurance** chapter of the `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` module, aimed at understanding the nature of multi-factor authentication and related factors. The content applies to general security, **independent of any programming language, platform, or vendor**.

After this lesson, you can:

- Explain why biometric matching has probabilistic error rates and why attempts must be limited.
- Distinguish false accept errors, false reject errors, sample quality issues, and spoofing detection.
- Identify attack surfaces targeting sensors, signal-capture paths, devices, and enrollment workflows.
- Design retry-counting, backoff delay, temporary lockout, alerting, and unlock policies without counterproductive side effects.
- Select alternative methods when biometrics are unavailable without inadvertently lowering account protection.
- Connect biometrics to factor independence, passkeys/WebAuthn, and privacy.
- Read evaluation metrics and build operational, accessibility, and recovery checklists.

## 1. What Does Biometrics Verify?

Biometrics uses physical or behavioral characteristics to compare a captured sample against enrolled reference data. Common modalities include fingerprint, face, and iris; voice recognition or behavioral biometrics carry different models and reliability levels.

Authentication typically involves two phases:

1. **Enrollment:** the system captures sufficiently high-quality samples, establishes reference data, and binds it to the right person/account/authenticator.
2. **Verification:** the system captures a new sample and decides whether it is close enough to the reference data under configured criteria.

An image resembling the user **does not prove a live authorized person is present**. That is why systems often add **Presentation Attack Detection (PAD)**, signal-source verification, and authentication policies.

```mermaid
flowchart TD
    A["User requests authentication"] --> B["Capture sample from sensor"]
    B --> C{"Sample quality sufficient?"}
    C -->|No| Q["Guide re-capture or switch method"]
    C -->|Yes| D["Check spoofing indicators / PAD"]
    D -->|Suspected spoof| X["Reject, record risk event"]
    D -->|Pass| E["Match against enrolled reference"]
    E --> F{"Exceeds acceptance threshold?"}
    F -->|No| R["Reject, apply retry policy"]
    F -->|Yes| G["Combine other authentication conditions"]
    G --> H["Create session only when full policy passes"]
```

This diagram is a conceptual model, **not asserting that every device runs PAD and matching in this exact sequence**. Some authenticators combine multiple signals within a security processor; external apps only receive the authentication outcome provided by the OS or authenticator.

### Verification vs. Identification

| Activity | Question | Notes |
| --- | --- | --- |
| **1:1 Verification** | "Does this sample match the reference bound to this account/authenticator?" | Fits most unlock and login flows |
| **1:N Identification** | "Who in the reference gallery does this sample resemble?" | Large candidate sets introduce different false-match and privacy risks |
| **Presentation Attack Detection (PAD)** | "Does the signal show signs of a spoof artifact or invalid presentation?" | Does not replace identity matching |
| **Initial Identity Proofing** | "Was this account registered to the genuine real-world person?" | Distinct from re-authenticating an already-registered user |

A selfie taken when opening an account may belong to **initial identity proofing**, whereas unlocking an app with facial recognition is **authentication**. Do not apply the same assurance conclusions across processes with different purposes.

## 2. Why Can't Biometrics Allow Unlimited Attempts?

Biometric matching relies on similarity scores and acceptance thresholds rather than exact comparisons between identical secret strings. Because of sensor noise, lighting, pose, aging, or other variations, a legitimate user is sometimes rejected. Conversely, a sample from the wrong person can also occasionally be accepted.

If an attacker is allowed to submit huge numbers of varied samples unrestricted, they gain more opportunities to find a sample crossing the threshold, probe system behavior, or exploit sensor/PAD weaknesses. Yet a legitimate user may also need retries due to wet hands, smudged cameras, or environmental conditions.

Therefore, sound policy must balance:

- **Preventing deliberate repeated attempts:** limiting rate, count, and conditions for generating requests.
- **Avoiding denial of service to legitimate users:** separating poor-quality captures, match failures, and attack indicators.
- **Maintaining backup access paths:** permitting fallback authentication with appropriate assurance.
- **Preventing cross-channel bypass:** never leaving a weak backup path or counting only per-device while ignoring distributed attacks.

Attempt limiting is only one defensive layer. If an attacker can **replace sensor outputs** or tamper with the software reporting "verified," a UI-level counter is not a sufficient barrier.

## 3. Reading False Match and False Rejection Metrics Correctly

Similar-sounding terms are often mixed up, leading to inaccurate security claims.

| Metric | What Does It Measure? | Impact If High |
| --- | --- | --- |
| **FMR — False Match Rate** | Proportion of comparisons of **non-mated** samples erroneously accepted by the matching algorithm under test conditions | Risk of false acceptance at the algorithm layer |
| **FNMR — False Non-Match Rate** | Proportion of comparisons of **mated** samples erroneously rejected by the matching algorithm under test conditions | Legitimate users forced to retry |
| **FAR — False Acceptance Rate** | Proportion of unauthorized attempts accepted by the complete authentication system under a defined measurement protocol | System may admit wrong subjects |
| **FRR — False Rejection Rate** | Proportion of legitimate attempts rejected by the complete system under a defined measurement protocol | Erroneous lockouts or higher support volume |
| **FTA/FTX — Failure to Acquire/Extract** | Failure to capture a usable sample or extract features for comparison | Users must reposition finger, adjust lighting, or switch methods |

**FMR/FNMR** usually refer to the sample-comparison layer. **FAR/FRR** may refer to *end-to-end* authentication outcomes depending on test design. Product documentation may use varying terms; before comparing numbers, read the **exact metric definitions, datasets, test conditions, and counted attempt rules**.

Illustrative example of how to read numbers: if out of **10,000 legitimate comparisons** 100 are rejected, the rejection rate in that test is 1%. This does **not** mean 1% of users can never log in permanently: a user can retry, and capture conditions vary. Likewise, a low laboratory FMR does **not** mean the probability of account takeover using masks, photos, or spoofed feeds equals that exact figure.

### Matching Thresholds Create Trade-Offs

Raising threshold strictness usually reduces false matches yet can reject more legitimate users. Loosening thresholds may improve convenience under certain conditions yet increases false-accept risk. No single threshold fits every device, user population, and risk level.

Questions to ask vendors or evaluation teams:

1. Were metrics measured on the isolated algorithm or on the complete device/workflow?
2. Do test samples represent real-world sensors, lighting, age ranges, and operating conditions?
3. Was error performance analyzed across demographic groups to catch uneven impact?
4. Are attempt counts, retries, and timeouts documented in the measurement protocol?
5. Were PAD, sample quality, and recovery channels included in the evaluation?

## 4. Anti-Spoofing: PAD, Liveness, and Signal-Path Protection

Biometric attacks are not limited to "finding someone who looks similar." They can target the **artifact presented to the sensor**, the **sensor data pipeline**, the **matching processor**, or **enrollment and recovery workflows**.

### 4.1. Presentation Attack

This occurs when an object or medium is presented to a sensor to elicit an unauthorized response. Examples:

- Printed photos, screen displays, or videos held before a facial-recognition camera.
- Masks or materials mimicking facial geometry.
- Artificial fingerprint molds applied to a fingerprint reader.
- Voice recordings played through a speaker to voice recognition.

The artifact used in a presentation attack is commonly called a **PAI — Presentation Attack Instrument**. How a PAI works and its success rate depend on sensor, environment, and defenses; not every photo or mask defeats a system.

**PAD** attempts to distinguish bona fide presentations from certain attack types. It may rely on depth sensing, infrared, physical material properties, challenge–response cues, temporal consistency, or other features. Implementation details vary by technology and are often proprietary.

### 4.2. "Liveness" Does Not Mean Immune to All Spoofing

*Liveness detection* is commonly understood as checking signs of a living subject or genuine presentation. One system may prompt users to blink, turn their head, or speak a phrase; another uses depth sensors or passive physical cues requiring no user interaction.

Yet **blinking is not a guarantee against deepfakes**, and having "PAD certification" does not eliminate every novel attack or spoofed signal-injection path. Effectiveness must be evaluated per attack class, adversary capability, and test conditions.

### 4.3. Injection Attack — Feeding Fake Signals After the Sensor

Attackers may target points after sensor capture—for instance, replacing a video/audio stream, intercepting the data pipeline, or forging verification results. This is a **different** risk from holding a photo before a camera.

Checks analyzing only image pixels often cannot tell whether an image came from a **real camera or a virtual feed**. Therefore, beyond PAD you also need:

- Protecting the transmission path from sensor to verifier where architecture supports it.
- Mechanisms ensuring integrity of the app, authenticator, and verification output.
- Fresh challenges/nonces, replay protection, and protocol-level session binding.
- Verifying device/authenticator identity if assurance policy requires it.
- Tracking and updating against attack patterns for which defenses were evaluated.

**Do not conflate two concepts:** a valid WebAuthn signature resists protocol-level phishing and login replay, yet **does not automatically prove a specific biometric sensor stops every photo, mask, or device-level tampering**.

### 4.4. Deepfakes and Voice Recognition

Synthetic photos/videos, face swaps, or AI-generated speech expand the variety of spoof inputs. For remote verification systems accepting **image, video, or audio files from uncontrolled devices**, pay special attention to signal provenance and session integrity.

Do not equate "analyzed deepfakes with an AI model" with "authentication solved." Anti-spoofing models also have error rates, face adaptive adversaries over time, and can burden legitimate users.

## 5. Evaluating PAD with Dedicated Metrics

Genuine-user match accuracy alone does not reveal presentation-attack detection performance. In PAD evaluation, you may encounter:

| Metric | Meaning in PAD Testing |
| --- | --- |
| **APCER — Attack Presentation Classification Error Rate** | Proportion of attack presentations misclassified by the PAD component as non-attack, per PAI type and test condition |
| **BPCER — Bona Fide Presentation Classification Error Rate** | Proportion of genuine presentations misclassified by the PAD component as attacks |
| **FMR/FNMR** | Biometric matching metrics; do not replace PAD metrics |

For example, a PAD module might block printed photos well while being weaker against certain masks, or reject genuine users more often in poor lighting. Therefore, a single marketing badge like "99.9% liveness" **is insufficient grounds** to infer comprehensive protection.

When reviewing PAD reports, check:

1. Which **PAI species** were tested, in what quantities, and how they were fabricated.
2. Whether tests used the exact deployed sensor and software version.
3. Whether genuine samples covered realistic user environments.
4. At which threshold APCER/BPCER were computed and how results broke down per test group.
5. Whether **post-sensor injection/bypass** was tested or only physical presentations.
6. Whether re-evaluation happens after model, firmware, camera, or vendor updates.

The **ISO/IEC 30107** standard family provides terminology and frameworks for presentation attack detection. Check the exact standard edition and certification scope; a standard name alone is not a blanket guarantee against every attack.

## 6. Designing Retry Limits

Attempt limiting (*attempt limiting / rate limiting*) must be enforced at the component holding **authentication decision authority**, not merely on a UI "Try again" button. If someone can open another browser, switch API endpoints, or clear app storage to reset the counter, the policy is ineffective.

### 6.1. Define "One Attempt" Before Counting

Not every finger placement or camera glimpse is a full authentication request. Distinguish:

| Event | Meaning | Handling Guidance |
| --- | --- | --- |
| Poor sample quality, no match run | Sensor failed to gather sufficient data | Guide user positioning; apply anti-abuse throttling if repeated incessantly |
| Match failed | Comparison ran and rejected | Count toward failure counter per policy |
| PAD detected attack indicators | Suspected fake presentation | Reject, flag risk; may apply stricter policy |
| Timeout / challenge error | Session incomplete | Invalidate challenge; prevent reuse and inspect anomalies |
| Verification succeeded | Valid evidence per policy | Reset/decrement counter per rules and complete any remaining factors |

If a system **exempts all low-quality samples from counting**, an attacker can exploit that classification to submit vast numbers of probes. Conversely, counting every out-of-focus camera frame as a "match failure" easily locks out genuine users. Maintain separate handling for sample quality while still curbing anomalous request floods.

### 6.2. Which Scope Should Counters Bind To?

Depending on the authentication model, combine:

- **Authenticator/device-level counter:** controls sensor or PIN attempts right where keys are protected.
- **Account-level counter:** blocks repeated attempts against the same account across devices/channels.
- **Session- or challenge-level limit:** never reuse an old challenge across multiple attempts.
- **Risk-signal monitoring:** distributed traffic, new devices, unusual spikes, or automation indicators.

A server counter may not see every **local** biometric comparison inside an authenticator. Conversely, a local counter does not replace tracking repeated login attempts against the same account from different authenticators. Design must specify **which component sees which event and which has enforcement authority**.

### 6.3. Choosing Blocking Policies: Delays, Temporary Locks, and Method Switching

Responses may include:

1. Guidance to correct sample capture after an initial failure.
2. Increasing wait delays or throttling frequency on consecutive match failures.
3. Temporarily suspending **the failing biometric method** on that device.
4. Requiring a fallback method with sufficient assurance, such as a device PIN or registered security key.
5. Flagging risk events and requiring extra verification as attack indicators rise.

**No single number of attempts is "right for every system."** Thresholds must match authenticator type, assurance level, error characteristics, hardware lockout capabilities, and applicable policy. Where a standard or OS mandates specific limits, follow that version/device's exact requirements.

Example **for policy-drill illustration only**, not normative thresholds:

| Event in a Lab Session | Illustrative Response |
| --- | --- |
| One to two poor-quality samples | Show guidance and permit recapture |
| Several consecutive match failures | Apply short increasing delay, continue monitoring |
| Configured attempt threshold reached | Pause biometrics temporarily; offer registered alternative authenticator |
| Severe PAD/injection indicators | Block suspicious flow, escalate monitoring, require appropriate verification workflow |

The table illustrates **decision structure**, intentionally omitting hardcoded numbers. Re-enabling biometrics or clearing counters must obey authenticator protections and authentication policy; never allow an untrusted client request to reset all failure counts.

### 6.4. Account Lockouts and Denial-of-Service Risk

Locking an entire account after just a few failures can hand attackers a **denial-of-service** capability: they deliberately submit wrong inputs so legitimate users cannot log in. Systems can reduce this risk by suspending the **at-risk method** first, requiring a sufficiently strong alternative factor, and providing controlled recovery paths.

Still, do not allow unlimited tries merely to avoid DoS. Balance locks across account, device, method, context, and abuse signals, paired with alerts, support, and legitimate recovery.

## 7. Attempt Limits Do Not Replace Protecting Sensors and Verification Results

Suppose an app builds a custom face-scan UI and stores failure counters in app memory. If an untrusted client sends the "success" decision to the server, an attacker can try tampering with the result or calling the login endpoint directly.

A stronger design establishes a **chain of trust**:

```mermaid
flowchart LR
    A["Sensor / hardware"] --> B["Sample processing + PAD"]
    B --> C["Protected user verification decision"]
    C --> D["Authenticator uses private key"]
    D --> E["Signature bound to challenge and service"]
    E --> F["Verifier checks signature, policy, and session"]
```

This diagram shows **one design pattern for a cryptographic authenticator with user verification**, not a mandatory blueprint for every biometric product. The key point is that the server relies on evidence from a **trusted component under the deployment model**, never blindly trusting a client-modifiable `face_ok=true` flag.

With WebAuthn/passkeys, the server can request and check **user verification (UV)** via protocol outputs. Whether the device used a PIN, biometrics, or another local mechanism depends on the authenticator. A valid UV flag neither directly reveals which face/fingerprint was used nor proves a specific sensor PAD rating.

### Where Does Factor Independence Lie?

- **Biometrics alone** is one *inherence* factor category; it does not turn into MFA by itself.
- **Password + independently verified biometrics** can form two factor categories (knowledge + inherence) if the system genuinely verifies both.
- **Device holding a private key + local user verification** can function as a multi-factor cryptographic authenticator when protection and verification conditions are met.
- **Fingerprint merely unlocking a password manager** does not prove the server verified two factors; the server may still only receive a password.

To evaluate assurance, ask: **what evidence reaches the verifier, what protects it, and which factors can a single incident defeat?**

## 8. Fallback Alternatives When Biometrics Cannot Be Used

Do not force users to **only** use fingerprints or facial recognition to access a service, especially when practical situations make those methods unavailable or unsuitable.

Real-world causes include:

- Wet, dirty, or injured hands, worn fingerprints, or unrecognized sensors.
- Masks, glasses, poor lighting, appearance changes, or broken cameras.
- Users unable to perform required physical motions.
- Lost devices, dead batteries, or device replacement.
- Privacy concerns or policies barring biometric sample capture.
- An authenticator lacking biometric support in the current access environment.

**Fallback** is another valid authentication method accepted by the system when biometrics cannot be used. **Recovery** is the process of restoring access when registered authenticators are no longer usable. The two are related yet carry different risk profiles.

### 8.1. Common Fallback Options

| Option | Strengths | Conditions / Risks to Control |
| --- | --- | --- |
| **On-device local PIN** | Easy to use when fingerprint/face fails | Strong enough only when bound to a protected authenticator/key with retry limits; a bare PIN sent to the server does not replace a possession factor |
| **Pre-registered backup security key** | Can provide phishing-resistant cryptographic authentication | Needs advance setup, safekeeping, and loss-revocation policy |
| **Passkey on another registered device** | Continue logging in when primary device is unavailable | Must define device control, UV, and sync/recovery risks |
| **Registered TOTP app** | Widely supported, independent of biometric sensors | Codes are phishable; keep seed and device secure |
| **Single-use recovery codes** | Helpful when routine methods are lost | Sensitive fallback path; issue, store, limit, and revoke carefully |
| **Verified recovery support** | Handles loss of all devices | Social engineering risk; needs account-ownership proof, approvals, and auditing |

Do not assume all fallbacks are **equivalent** in assurance. When a system requires phishing-resistant authentication, falling back to secret questions or an email link opens a vastly weaker bypass path.

### 8.2. Fallbacks Must Never Become an Easier Path for Attackers

Suppose a system requires facial recognition on a managed device yet lets users click "Face not recognized" and sign in using date of birth and mother's name. Attackers never need to defeat the sensor; they simply use easily gathered info to bypass the strong method.

Alternative mechanisms should be evaluated against these criteria:

1. **Does it prove real factor control?** Not merely knowing public personal data.
2. **Was it securely pre-enrolled or is it being newly added?**
3. **Does it have retry limits and phishing resistance commensurate with risk?**
4. **Can an attacker holding the primary factor trigger the fallback by themselves?**
5. **Do factor-change and recovery flows feature alerts, delays, independent checks, and audits where needed?**

A system can enforce varying **step-up policies** by action type. For example, a higher-risk fallback method might permit only restricted features or supervised recovery rather than immediately granting full administrative control.

## 9. Biometric Enrollment and Changes Are High-Risk Points

If a matching engine is highly accurate yet lets an unauthorized person add a new fingerprint or face template, matching accuracy no longer protects the account.

### Initial Enrollment

Verify that the person enrolling a template or authenticator is authorized to link it to the corresponding account. Identity verification at account opening (*identity proofing*) differs from subsequent biometric re-verification. For biometrics used at sign-in, enrollment must be designed not to accept templates submitted over an untrusted channel without required checks.

### Adding or Replacing Authenticators

When enrolling a new face, adding a fingerprint, switching devices, or adding a passkey:

- Require re-authentication using a method of appropriate assurance.
- Inspect the current session, device, and risk signals.
- Send change alerts to registered channels with a dispute workflow if unauthorized.
- Restrict add/remove factor privileges, log audit trails, and support revocation.
- Never allow someone knowing only basic profile data to overwrite existing factors.

A new phone number or backup email address **is not automatically** trustworthy proof to re-issue a strong authenticator.

## 10. Privacy and Biometric Data Security

Leaked passwords can be rotated; biometric traits cannot be easily replaced in the same way. Therefore, limit sample collection, retention, and sharing.

### Key Principles

1. **Data minimization:** request only the modalities and data needed for stated authentication purposes.
2. **Prefer local processing when appropriate:** keep templates/references on the device or protected authenticator, avoiding transmitting raw samples to servers unnecessarily.
3. **Protect reference templates:** encrypt, enforce access control, prevent tampering, and limit exports; "biometric template" does not mean harmless data.
4. **Purpose limitation:** do not repurpose authentication-collected data for surveillance or unrelated analytics.
5. **Lifecycle transparency:** communicate enrollment, storage, updates, revocation, and deletion per applicable policies/laws.
6. **Avoid retaining unnecessary raw images/voice clips, debug files, or logs containing sensitive details** solely for debugging convenience.
7. **Provide suitable options for users unable or unwilling to use biometrics**, where service policy permits.

In a typical WebAuthn/passkey model, fingerprint or face checks happen **locally**, and the remote verifier receives cryptographic proof and necessary protocol data without receiving fingerprint/face images. Still, template storage and privacy rules **depend on the specific authenticator**; do not extend this conclusion to every "face login" service—especially services uploading selfies to servers.

## 11. Accessibility and Uneven Error Rates

Attempt-limiting policies can create disproportionate burdens if certain user groups experience higher capture failure rates:

- Users with motor impairments having difficulty holding hands or faces in a required pose.
- Users with facial changes, injured hands, or medical conditions affecting sample quality.
- Users with older devices, lower-quality cameras, or unstable lighting.
- Workers wearing gloves, masks, or protective gear.
- Different demographic groups experiencing varying error rates depending on training/test data and algorithms.

When thresholds are tightened, **FRR/BPCER can rise**, causing more legitimate users to be rejected or forced to contact helpdesk. Anti-attack effectiveness should therefore be measured alongside accessibility and fallback usage rates.

Sound design includes:

- Clear sample-capture guidance that does not blame the user.
- Pre-arranged alternative methods ready from the outset.
- Not forcing users to disclose health conditions to obtain an insecure bypass.
- Measuring failure rates across devices, conditions, and user groups in privacy-respecting ways.
- Periodic re-testing whenever sensors, algorithms, firmware, or policies change.

**Accessibility does not oppose security:** fallbacks can be designed as another strong authenticator rather than a weak "backdoor."

## 12. Threat and Defense Matrix

| Scenario | Boundary Attacked | Primary Controls | Remaining Limitations |
| --- | --- | --- | --- |
| Repeatedly presenting different samples to reader | Matching attempt rate | Protected counters, backoff delays, temporary locks, monitoring | Does not stop direct tampering with verification output |
| Holding photo/video before camera | Physical input | Appropriate PAD / liveness checks | Cannot guarantee stopping all PAIs, especially untested ones |
| Using artificial fingerprint | Fingerprint sensor | Sensor-specific PAD, hardware protection | Depends on materials and specific device |
| Replaying synthesized speech | Audio sensor/source | Replay prevention, signal-source checks, suitable challenges | Deepfakes and adaptive attacks persist |
| Replacing camera feed with fake stream | Post-sensor data path | Device/signal integrity and output binding | Image-only PAD can be bypassed |
| Session theft after authentication | Session/token | Session management, lifetimes, revocation/detection | Login-time biometric matching does not stop all session incidents |
| Unauthorized enrollment of new factor | Enrollment and lifecycle | Re-authentication, approvals/alerts, auditing | Weak account recovery can still be exploited |
| Attacker tries to lock out victim's account | Retry policy | Method-specific locks, safe step-up, anti-DoS | Must balance usability and abuse |
| Lost sensor or user unable to use biometrics | Availability | Registered strong fallback, controlled recovery | Weak fallback lowers overall system assurance |

This combined defense matters more than a standalone PAD filter. A product might block printed photos effectively yet still suffer weak new-template enrollment or weak account recovery.

## 13. Example General Operational Policy

Suppose an organization wants to use a cryptographic authenticator with local user verification to protect accounts accessing sensitive systems. Without writing product-specific code, it defines a **policy contract**:

| Component | Recommended Rule |
| --- | --- |
| Routine verification | Registered authenticator; check cryptographic response and user verification per policy |
| Quality-related biometric failure | Guide retry, track quality failures, and curb abuse |
| Biometric match failure | Authenticator enforces protected attempt limits; never trust UI-side counters |
| Suspected PAD/injection | Reject challenge, raise risk scrutiny, do not leak detection thresholds |
| Attempt limit reached | Pause biometrics per authenticator policy; offer sufficiently assured alternative method |
| On-device fallback | Local PIN/passcode with anti-guessing and key protection, if permitted by policy |
| Total device loss | Dedicated recovery workflow with ownership-proof steps and auditing |
| Privileged administration | Do not allow weak fallbacks to grant privileges equal to phishing-resistant authenticators without compensating controls |
| Login sessions | Timeouts, token protection, re-authentication for sensitive actions |
| Periodic review | Measure error rates, PAD, fallback rates, user support, and emerging incidents |

This is a **design-requirements template**, not a mandatory standard or an evaluated solution. Specific policies must match target assurance, threat models, and actual standard/device versions.

### Decision Flow on Failed Attempts

```mermaid
flowchart TD
    A["Authentication request"] --> B{"Did sensor capture usable sample?"}
    B -->|No| C["Guide recapture, limit abuse"]
    C --> D{"Still unusable?"}
    D -->|Yes| F["Offer registered alternative factor"]
    D -->|No| E["Continue within attempt limits"]
    B -->|Yes| G{"PAD and match passed?"}
    G -->|Yes| H["Verify all authentication conditions"]
    G -->|No| I{"Limit reached or attack signal?"}
    I -->|No| E
    I -->|Yes| F
    E --> B
    F --> J{"Does alternative meet required assurance?"}
    J -->|Yes| H
    J -->|No| K["Controlled recovery workflow / reject"]
```

The loop in the diagram denotes **retrying within permitted bounds**, not unlimited tries. Real systems must enforce timeouts, connection limits, and checks on the authoritative decision component.

## 14. Pre-Production Testing

Verify **both security and usability** under conditions the system will genuinely face:

### Functional and Attempt-Limit Testing

- Valid samples succeed when meeting policy; invalid samples are rejected.
- Quality failures are clearly classified and handled.
- Counters are not reset merely by closing/reopening the app, switching UI, or re-issuing requests.
- Upon reaching thresholds, the system enforces expected delays/locks/method switches.
- Parallel sessions or devices cannot nullify intended limits.
- System errors (network loss, server timeout) are not blindly treated as fraud, yet never permit reusing stale challenges.

### PAD and Signal-Path Testing

- Test representative PAI categories under an authorized test program.
- Evaluate error rates across real users under varied lighting, poses, and devices.
- Test spoofed-signal scenarios **under a safe test plan**, not only physical presentation photos.
- Document which attack samples were tested and what remains out of scope.
- Re-verify behavior after firmware, algorithm, and authenticator updates.

### Fallback / Recovery Testing

- Users unable to use fingerprints can still authenticate via registered alternative methods.
- Attackers cannot click "Skip biometrics" to bypass mandatory assurance levels.
- Recovery codes work once per design and can be safely revoked/re-issued.
- Device or template changes require re-authentication and generate proper logs/alerts.
- Helpdesk cannot strip factors using easily found profile data.
- Alternatives work for users with device constraints or accessibility needs.

### Metrics to Monitor

| Category | Example Metrics | How to Interpret |
| --- | --- | --- |
| **Accuracy** | FMR, FNMR, poor-quality sample rate | Always inspect test conditions and thresholds |
| **Anti-spoofing** | APCER/BPCER across tested PAI types | Never treat one aggregate number as an absolute guarantee |
| **Experience** | Retry count, auth duration, fallback selection rate | Identify affected groups or error-prone devices |
| **Security** | Block counts, attempt-rate anomalies, requests to add/change factors | Separate attacks from widespread sensor failures |
| **Recovery** | Recovery request rate, handling time, fraud events | Assess whether backup paths are becoming weak points |

You do not need to collect or store raw biometric samples to compute these metrics. Use protected aggregate figures and appropriate retention policies.

## 15. Three Typical Scenarios

### Scenario A: Phone Facial Recognition Fails Repeatedly

A user wears a mask and the camera fails to recognize them. The device falls back to prompting for a local PIN/passcode; the authentication key is hardware-protected and permitted only when device policy is met.

**Assessment:** the fallback can be sound if the PIN is also retry-limited and bound to the key-holding authenticator, rather than simply sending an unprotected short PIN to the server. You cannot infer from "entered PIN instead of Face ID" that the process immediately lost its possession factor.

### Scenario B: Remote Onboarding Service Requires a Selfie

An applicant uploads a face video for initial identity proofing. The service uses PAD detecting some spoof cues, yet cannot guarantee the video-sending device is trustworthy.

**Assessment:** this is primarily an **identity proofing and capture-channel protection** problem. PAD is only one piece; inspect video provenance, reference data, document-spoofing potential, review workflows, and privacy. You cannot call the selfie result MFA just because the user also typed their name and phone number.

### Scenario C: Employees Wearing Gloves Must Unlock Devices

A fingerprint reader frequently fails due to workplace safety rules. The organization forces staff to remove gloves repeatedly; eventually staff share a single pre-unlocked account.

**Assessment:** a biometric policy lacking alternatives causes **riskier workaround behaviors**. The organization should provide strong, work-appropriate alternative authenticators alongside needed session timeouts and access controls—never lowering security via shared PINs or shared admin sessions.

## 16. Common Mistakes

| Mistake | Consequence | How to Handle |
| --- | --- | --- |
| Looking only at face-match accuracy | Misses spoofing and injection | Evaluate PAD, signal-path protection, and lifecycle |
| Confusing FMR with account-takeover probability | Misjudges threats | Read test conditions, retries, PAD, and full protocol |
| Allowing unlimited tries to reduce annoyance | Raises guessing, probing, and exploitation risk | Enforce limits at the authoritative decision component |
| Locking entire accounts too easily | Enables DoS against legitimate users | Lock at appropriate scope with secure fallbacks |
| Counting every autofocus glitch as identity mismatch | Inflates operational FRR | Separate quality errors and curb abuse independently |
| Assuming "liveness" stops every deepfake | Misses novel PAIs and injection | Evaluate PAD scope and signal provenance |
| Letting client send unprotected `biometric_ok` | Decision can be spoofed | Rely on trusted authenticator output and proper protocol |
| Fallback via security questions | Enables bypassing strong factors | Choose sufficiently assured backup authenticators |
| Replacing devices without re-authentication | Allows enrollment/recovery hijacking | Protect factor changes and send alerts |
| Mandating biometrics with no alternative | Erroneous lockouts, user exclusion | Design accessible, secure alternatives |
| Saving raw images/data for debugging | Increases sensitive leak risk | Minimize collection, enforce retention and access limits |
| Treating completed MFA as protecting all sessions | Sessions can still be hijacked | Protect tokens, sessions, and sensitive actions |

## 17. Case Exercises

**Question 1.** A facial-recognition engine has a very low FMR. Can attempt limits and PAD be omitted?

**Suggested answer:** No. FMR measures matching under defined test conditions; it does not prove anti-spoofing, injection resistance, or immunity to repeated probing. Each layer must be evaluated and controlled separately.

**Question 2.** After three failures when a camera cannot capture a sample in dim light, the system locks the entire account for a day. Where is the flaw?

**Suggested answer:** The system may be treating quality failures as match failures or attacks without distinguishing them. Curb abuse while still supporting re-capture, method switching, and avoiding unnecessary whole-account locks.

**Question 3.** An app calls an API with `face_ok=true` after checking the face itself. The server trusts that value and grants access. Is the verification outcome protected?

**Suggested answer:** Insufficient if the client can be modified or requests forged. You need a chain of trust and protocol-verifiable authentication evidence on the server, not a bare flag from the app.

**Question 4.** A camera blocks printed photos yet was never tested against post-sensor video injection. Can it claim resistance to all spoofing?

**Suggested answer:** No. Physical presentation PAD and injection are distinct layers; proven scope covers only tested PAI types and conditions.

**Question 5.** A user cannot scan their fingerprint, yet holds a pre-registered backup FIDO2 key. Does allowing the key necessarily lower assurance?

**Suggested answer:** No. A pre-registered alternative authenticator with commensurate or higher assurance preserves protection while supporting accessibility.

**Question 6.** An admin account uses passkeys, yet allows stripping all MFA methods by answering date of birth. Is overall protection strong?

**Suggested answer:** An overly weak recovery path lets attackers bypass primary authentication. Stronger evidence, support controls, alerts, and auditing are needed.

**Question 7.** A device uses a local PIN instead of a fingerprint to let a cryptographic key sign a challenge. Is this PIN always just single-factor login?

**Suggested answer:** Not necessarily. If the authenticator protects the private key and requires a retry-limited PIN to authorize key usage, the flow can combine possession and knowledge. Examine the mechanism and user-verification checking policy.

**Question 8.** A PAD system rejects more genuine users across certain skin tones, ages, or device conditions. Should thresholds simply be raised for everyone?

**Suggested answer:** Never alter thresholds arbitrarily, as that can raise spoof acceptance. Audit BPCER/FNMR under appropriate conditions, test datasets, hardware, accessible design, and fallbacks.

**Question 9.** Two independent phones let someone attempt logins against the same account while each device's local counter stays low. Why is an account-side policy still needed?

**Suggested answer:** Local limits may miss distributed attacks. Verifiers must monitor account-, device-, and session-level requests using observable data while avoiding easily abused account lockouts.

**Question 10.** A company saves all raw selfie videos in logs to investigate failed PAD events. What is the risk?

**Suggested answer:** Excessive collection of sensitive biometric data and creating a new leak surface. Enforce defined purpose, permissions, retention limits, access controls, and minimal aggregate data; never default to logging raw captures.

## 18. Biometric System Evaluation Checklist

| Audit Group | Questions to Answer |
| --- | --- |
| **Purpose** | Is it 1:1 verification, 1:N identification, or identity proofing? |
| **Factor assurance** | Is biometrics a verified independent factor, or merely unlocking a local app? |
| **Accuracy** | How are FMR/FNMR/FAR/FRR defined and measured? |
| **Sample quality** | Are capture errors and mismatches handled differently? |
| **PAD** | Which PAI species were tested, and what are published APCER/BPCER and limits? |
| **Signal protection** | Are replay, injection, and post-sensor output tampering blocked? |
| **Retry limits** | Who owns the counter? Can client actions reset it? |
| **Lockouts & DoS** | Can outsiders deliberately lock out accounts? |
| **Fallback** | Are pre-registered, sufficiently assured alternative methods available? |
| **Recovery** | Who may replace factors, what must they prove, and are alerts/audits in place? |
| **Accessibility** | Do users unable to use biometrics have a secure access path? |
| **Privacy** | Where are templates and raw data stored, for how long, and who has access? |
| **Session protection** | Are tokens, logout/revocation, and re-authentication controlled? |
| **Operations** | Are there post-update tests, error metrics, and incident-response workflows? |

## 19. Summary

1. **Biometrics is probabilistic matching with error rates**, not a secret password easily rotated. Understand both FMR/FNMR and operational failure rates.
2. **Attempt limits defend against repeated probing**, yet must be enforced at a trusted component; avoid locking whole accounts over a few low-quality captures.
3. **PAD defends against specific presentation attacks**; separately evaluate signal injection, output forgery, and device weaknesses.
4. **"Liveness" or impressive headline numbers do not mean immune to all deepfakes, masks, or injection.** Always read test conditions and out-of-scope vectors.
5. **Fallbacks must be both strong and accessible.** Protected local PINs, backup security keys, or registered methods are far safer than a secret-question backdoor.
6. **Enrollment and recovery often dictate actual assurance.** Adding, removing, or replacing factors needs protection equal to sign-in.
7. **Factor independence and the chain of trust matter more than interaction count.** Local biometrics can participate in a multi-factor authenticator without uploading samples to servers.
8. **Security and accessibility must be tested together.** A system that continually locks out valid users or hoards excess data is not a sound authentication solution.

### References for Deeper Study

- [NIST Digital Identity Guidelines — SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html): authentication, retry limiting, multi-factor authenticators, and biometric requirements per standard edition.
- [ISO/IEC 30107 — Biometric presentation attack detection](https://www.iso.org/standard/67381.html): standard family on presentation attacks and attack detection evaluation; verify exact edition before citing as certification criteria.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): passkeys and cryptographic authenticator usage.
- [W3C Web Authentication](https://www.w3.org/TR/webauthn-3/): challenges, origin/RP ID binding, and user verification.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA deployment, method selection, and recovery management.

Threshold parameters, attempt-counting logic, and certification requirements must be verified against **specific devices, standard versions, organizational policies, and risk models**; this lesson does not claim one template configuration secures every system.
