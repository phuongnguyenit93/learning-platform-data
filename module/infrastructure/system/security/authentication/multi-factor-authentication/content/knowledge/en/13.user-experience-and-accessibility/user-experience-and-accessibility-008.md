# Privacy When Collecting Device Signals and Biometric Data

## 1. Objectives and Opening Scenario

A financial app wants to reduce account takeovers. It plans to collect IP addresses, browser configurations, device identifiers, locations, typing cadence, and facial photos; whenever risk scores spike, it will require MFA. The product team assumes collecting more data automatically creates better security.

Yet these data types **differ in sensitivity, accuracy, human-tracking potential, and valid uses**. Some help detect anomalies; others build behavioral profiles or biometric records that are hard to revoke if leaked. In particular, when users unlock a passkey with a fingerprint, **websites typically do not need to receive fingerprint templates** to authenticate.

This lesson belongs to the **User Experience and Accessibility** chapter in the multi-factor authentication (MFA) module. This is **general security** knowledge, independent of programming language or vendor platform.

After this lesson, you will be able to:

1. Classify **device signals, device identifiers, biometrics, and cryptographic authentication proofs**.
2. Distinguish **locally verified biometrics** from services **directly collecting/storing biometric images or templates**.
3. Design risk-adaptive MFA that limits tracking and over-collection.
4. Evaluate purpose, legal/processing basis, retention limits, data recipients, and deletion/revocation capability.
5. Ensure users can authenticate securely **without being forced to use a specific biometric trait**.

**Overarching principle:** Collect only data that is **necessary, purpose-bound, protected, and has a clear lifecycle**. When cryptographic proof or low-sensitivity signals suffice, never collect raw biometric data simply because the system can.

## 2. Classify Data Before Deciding to Collect

| Data type | Examples | Potential security value | Privacy risks |
|---|---|---|---|
| **Connection / device signals** | IP, browser type, OS, timestamp, known/unknown device | Detect context shifts, prioritize step-up | Track activity history, infer location, link sessions |
| **Device posture** | Managed status, screen-lock state, policy compliance result | Verify corporate endpoint conditions | Exposes personal software and device status |
| **Device fingerprint** | Combination of browser, display, font, and network attributes | Can help spot anomalies | Re-identification and cross-session or cross-site tracking |
| **Persistent identifiers** | App-assigned device ID, install ID, "remember device" cookie | Recognize previously trusted devices | Builds long-term profiles tying activity to an individual |
| **Raw biometric data** | Face photos, voice recordings, fingerprint images | Can support dedicated identity verification if lawfully designed | Highly sensitive, unchangeable if leaked, easily repurposed |
| **Biometric templates** | Extracted features for face/fingerprint matching | Matches templates in dedicated biometric architectures | Can act as long-term identifiers; not harmless just because not raw photos |
| **Behavioral biometrics** | Keystroke rhythm, swipe patterns, mouse motion, gait | Can act as a risk signal | Continuous surveillance, personal trait inference, bias against disabilities |
| **Cryptographic auth proof** | WebAuthn assertion/signature, credential ID, UV/UP flags | Verifies registered authenticator without taking prints | Still requires managing metadata, IDs, and usage logs |

**Signals are not authentication factors.** A familiar IP, browser fingerprint, or "device looks safe" flag never proves the user completed MFA. They are merely **risk-evaluation inputs**; access decisions still depend on authenticators and policy.

### 2.1. "Hashed" Data Is Not Automatically Anonymous

A hashed device fingerprint that **stays stable over time** still links activity across the same device. Likewise, replacing real names with random IDs hides direct labels, yet records can remain **re-identifiable** when combined with IP history, locations, or login timestamps. Always distinguish **pseudonymization** from **true anonymization**.

### 2.2. Signals Can Be Inaccurate

IPs do not always pinpoint user location; VPNs, corporate networks, and mobile carriers reroute traffic. Viewport sizes, browser languages, and typing speeds also change with software updates, assistive tech, or situational context. Never **use a weak signal alone to declare fraud or permanently lock an account**.

## 3. Passkeys/WebAuthn and Biometrics: Where Does the Data Go?

In many FIDO2/WebAuthn designs, users unlock an authenticator using a **PIN, fingerprint, or face on their device**. The authenticator uses its private key to sign a challenge bound to the exact relying party (RP). The website validates **signature, RP ID/origin, challenge, and user verification (UV) flags** per policy—**without needing facial photos, fingerprint templates, or local PINs**.

```mermaid
sequenceDiagram
    actor U as User
    participant RP as Website / RP
    participant Client as Browser / OS
    participant Auth as Authenticator
    U->>RP: Request sign-in
    RP-->>Client: Challenge + RP ID
    Client->>Auth: WebAuthn authentication
    Auth->>U: Local verification via PIN or biometrics
    U-->>Auth: Complete on-device step
    Auth-->>Client: Signature + authenticator data
    Client-->>RP: WebAuthn assertion
    RP->>RP: Verify signature, challenge, origin, RP ID, UV
```

**Keep this clear:** "Website supports fingerprint login" **does not mean** the website stores fingerprints. The device/OS vendor manages local biometric storage for on-device verification; exact storage rules depend on platform and hardware.

### 3.1. Three Easily Confused Concepts

- **User presence (UP):** interaction occurred with the authenticator, e.g., touching a security key button; does not prove who touched it.
- **User verification (UV):** the authenticator performed designed local user verification, such as a PIN or biometrics.
- **Specific biometric modality:** from a valid `UV=true` flag, the RP **cannot reliably deduce** whether the user used fingerprint, face, or PIN. Fallback options vary by device and setup.

Applications can **require UV** to meet policy without demanding biometric images at the RP. Allowing PIN fallback is a valid accessible path when permitted by authenticator policy.

### 3.2. Attestation and Metadata Also Affect Privacy

During WebAuthn registration, some devices supply **attestation** or authenticator-model metadata. While useful for enforcing approved hardware models, excessive collection enables **device identification/profiling** and erodes privacy.

Do not demand detailed attestation, unique identifiers, or high-entropy metadata **just to show a "Sign in with passkey" button**. Where privileged-account policy demands attestation, define usage scope, retention, access limits, and options for users lacking supported hardware.

### 3.3. Synced Passkeys Do Not Mean the RP Sees Biometrics

Passkeys can be device-bound or synced under ecosystem protections. Syncing affects **key management, backups, and recovery**, without turning the RP into a recipient of biometric templates. Separate **authentication secrets managed by the authenticator/ecosystem** from **data collected directly by the service**.

## 4. Privacy by Design Principles in MFA

Before adding a device-fingerprinting SDK, capturing selfies, or logging behavioral telemetry, teams must answer **one concrete question**: what action does this protect that **cannot be handled well enough by a less intrusive method**?

| Principle | Practical question | Sound implementation |
|---|---|---|
| **Clear purpose** | Does the signal support anti-fraud, auth, or analytics? | Never repurpose anti-fraud data for ads or productivity scoring |
| **Minimization** | Do you need raw data or just a state result? | Prefer "managed device: yes/no" when sufficient rather than listing all installed apps |
| **Access restriction** | Who can view the data and why? | Separate permissions across security, support, analytics, and third parties |
| **Retention limits** | How long does the signal stay useful for incident detection? | Set per-type TTLs; delete or coarsen once purpose ends |
| **Transparency & control** | Do users know what is collected and how it is used? | Just-in-time explanations, readable policies, and support paths |
| **Full-lifecycle security** | Is data protected in transit, at rest, in analysis, backups, and deletion? | TLS, encryption as needed, RBAC, audits, key management, and backup purging |
| **Verifiability** | How do you prove real collection matches documentation? | Inspect SDKs, logs, telemetry, recipients, and lifecycle deletion |

**Technical ability to collect does not equal legal or ethical permission to use.** Depending on jurisdiction and data class, processing may fall under personal-data, biometric, and employment regulations. Owners must establish a **valid processing basis**, subject rights, and compliance—never assuming a single "I agree" checkbox suffices, especially in employer–employee contexts.

### 4.1. Build a "Data Map"

For **each signal**, document at least:

1. **Source:** browser, app, OS, MDM, IdP, sensor, or third party.
2. **Purpose:** e.g., strictly deciding whether to trigger step-up on a transaction.
3. **Granularity:** raw values, buckets/ranges, risk score, or boolean state flag.
4. **Processing and storage locations:** device, auth service, fraud engine, warehouse, logs/backups.
5. **Recipients and access:** internal teams, SDK vendors, support, regulators where applicable.
6. **Retention and deletion:** when coarsened, raw data purged, backups expired, and access revoked.

For instance, if you only need to know **whether a device is corporate-enrolled**, never pull contacts, personal photos, or continuous location history.

## 5. Risk-Adaptive MFA: Use Signals to Decide Challenges

**Adaptive/risk-based MFA** evaluates context to trigger stronger authentication when warranted rather than imposing uniform friction everywhere. It reduces friction, yet **must never treat a low risk score as proof of MFA the user never performed**.

```mermaid
flowchart TD
    A[Sign-in or sensitive action request] --> B[Check account and session]
    B --> C[Collect minimum purpose-bound signals]
    C --> D[Assess risk and signal reliability]
    D --> E{What does policy require?}
    E -- Sufficient level and freshness --> F[Check authorization and grant scoped access]
    E -- More proof needed --> G[Step-up with compliant authenticator]
    G --> H{Auth succeeded?}
    H -- Yes --> F
    H -- No --> I[Deny or controlled recovery]
    E -- Unacceptable risk --> I
```

### 5.1. Minimum Signal Patterns

| Security need | Sufficient data | Data to avoid when unnecessary |
|---|---|---|
| Spot login from unusual environment | Coarse IP geo-bucket, known-device signal, timestamp | Continuous exact GPS, detailed travel history |
| Check corporate management compliance | Verified posture assertion from trusted platform | Personal app lists or private files |
| Require local user verification | WebAuthn with `userVerification` per policy, check UV flag | Website-captured face photos/fingerprints |
| Spot automated credential stuffing | Aggregate rate, failed attempt counts, attack patterns | Continuous mic, camera, or keylogging without clear need |
| Distinguish authorized login devices | Registered credentials and session state per policy | Persistent cross-site tracking fingerprints |

**Example:** Inside a fresh, MFA-verified session, users browse a dashboard without extra prompts. When transferring funds, the app checks risk and triggers passkey reauthentication if policy requires. An unfamiliar IP can **raise protection demands**, while a familiar IP **never replaces required WebAuthn signatures or MFA proof**.

### 5.2. When Signals Are Missing or Untrusted

Users disable location, run VPNs, use anti-fingerprinting browsers, or rely on assistive tools. Missing signals **do not prove fraud**. Systems can issue a policy-compliant challenge or approved check instead of forcing raw GPS or biometrics.

Never write rules like "block all connections using screen readers, VPNs, or unusual browser configs"—those often reflect legitimate privacy or accessibility needs.

### 5.3. Separate Risk Scores From Access Authority

A `risk_score=12` is not a credential. It is a **model output** with noise and assumptions, combined with **authentication decisions** and **authorization**. Never trust a client-supplied `trusted_device=true` flag to bypass MFA; posture and risk results must come from verified sources and be enforced server-side.

## 6. Storage and Transmission: Protective Boundaries

If a solution avoids server-side biometric storage, **prefer it**. When a service genuinely must process biometrics on the server (such as dedicated identity proofing under specific legal/business mandates), architect an independent sensitive-data lifecycle; **never conflate it** with standard WebAuthn local verification.

### 6.1. Data Stores to Keep Separate

| Data store | Appropriate contents | Primary controls |
|---|---|---|
| **Auth credential records** | Public key, credential ID, account binding, minimal metadata | Access control, integrity checks, lifecycle/revocation |
| **Short-term risk records** | Login events, device flags, IP region, challenge decisions | Minimization, short TTL, purpose isolation, restricted access |
| **Logs and monitoring** | Event ID, status, authenticator type, aggregate errors | Zero secrets, tokens, or biometric images/templates |
| **Dedicated biometric store (only if genuinely needed)** | Images/templates strictly for specified function | Strictest access control, encryption, separation of duties, audited access, deletion TTL |
| **Support systems** | Request ID, high-level verification outcome | Zero access to prints, PINs, or private keys "to help log in" |

Never let sensitive data spill across systems for search convenience: facial photos must never end up in **APM traces, crash reports, tickets, heatmaps, or session-replay analytics**.

### 6.2. Encryption Alone Does Not Solve Privacy

Encryption in transit and at rest reduces breach impact, yet overly broad **decryption**, export, or copy rights still invite abuse. Combine encryption with:

- Least privilege, separation between ops/viewers, and audited access to sensitive records.
- Independent key management, key rotation, and restricted decryption environments.
- Data minimization across **backups**, exports, test environments, and vendor tools.
- Per-type deletion/coarsening deadlines and verification that expired data is purged.
- Anomaly monitoring, rapid access revocation, and incident response.

**Biometrics cannot be "reset like a password."** If a template leaks, rotating storage encryption keys **cannot undo copied templates**. Treat biometrics as hard-to-revoke assets: minimize collection and lifetime from day one.

## 7. Transparency With Users Without Exposing Defenses

Explanations should be **clear, timely, and honest**. Users need to know what data categories are processed, why, whether photos/voice are saved, available alternatives, retention durations, and how to seek help or exercise applicable rights.

**Good WebAuthn copy example:**

> "You can verify on your device using a PIN or biometrics depending on device support. The service receives only the required cryptographic verification result; we do not ask you to upload face photos or fingerprint templates to sign in."

Use such copy **only when true to your real implementation**; never paste it into apps running server-side facial recognition SDKs.

**Good risk-check copy example:**

> "This sign-in requires an extra verification step because signals differ from your usual activity. You can use a registered authenticator or choose an appropriate support option."

Do not publish detailed fraud-scoring formulas or internal thresholds to avoid aiding evasion. Yet general reasons, user instructions, and support paths **should be explained clearly** rather than displaying a dead-end "access denied."

### 7.1. Never Mandate Sensitive Permissions Unconditionally

If a user denies precise GPS or camera access, check whether another method **meets policy with less data**, such as passkeys/WebAuthn, external security keys, or procedural support verification. If a specialized step truly requires a camera, explain its exact purpose and scope rather than silently turning "sign-in" into "continuous surveillance."

### 7.2. Avoid Illusory "Consent"

In workplaces, schools, or essential services, consent may face pressure or lack real alternatives. Evaluate **valid legal/processing bases and necessity**, rather than just sticking a checkbox in front of users to let them continue.

## 8. Accessibility: Never Equate Users With One Biometric Trait

Biometrics are convenient for many, yet **are not a method everyone can or should use**. People may be unable to scan fingerprints, struggle with cameras, experience facial appearance changes, have speech impairments, use older devices, lack app-install rights, or depend on assistive technologies.

| Need / barrier | Common design flaw | More inclusive option |
|---|---|---|
| Cannot use fingerprint | Accepts only one successful finger scan | Allow PIN / security key / other policy-compliant passkey |
| Cannot or prefers not to use camera | Forces selfie capture on every login | Prefer WebAuthn/hardware keys or alternative verification |
| Screen reader user | MFA buttons lack clear names; state updates silent | Proper labels, logical focus order, accessible status updates |
| Motor / timing limits | Short OTP timeouts, tiny targets | Reasonable pacing, paste/autofill support, alternative methods |
| Memory / character-entry difficulty | Memorizing multiple secret questions or complex codes | Support password managers, autofill, passkeys, and recovery help |
| Privacy-hardened device | Blocking VPNs or anti-fingerprinting as certain fraud | Use step-up verification; never infer fraud from missing signals alone |
| No personal smartphone | Forcing corporate biometric apps on personal phones | Issue dedicated security keys or organization-owned devices |

### 8.1. Key UI Principles

- **Clear names and instructions:** distinguish "Use a security key" from "Use a passkey on this device"; never say "Fingerprint required" when a PIN option exists.
- **No needless memory tests:** support password managers, paste, autofill, or memory-free methods.
- **Zero assistive-tech blockers:** control labels, focus, error states, and auth prompts must work with keyboards and screen readers.
- **Reasonable timing and recovery:** keep security TTLs on OTPs while explaining expiry, throttling resends cleanly, and avoiding lockouts over legitimate slower input.
- **Secret-free errors:** guide fixes without exposing seeds, tokens, other accounts, or fraud-scoring internals.
- **Equivalent-assurance alternatives:** when primary options fail, alternatives must uphold policy and resist abuse; never add a "skip MFA because user had trouble" path.

WCAG 2.2 covers **Accessible Authentication**, emphasizing avoiding cognitive function tests without suitable options. Accessibility standards **do not mandate a single MFA technology for every service**; evaluate exact criteria, conformance levels, and usage context.

### 8.2. Fairness in Biometrics and Behavioral Models

Sensor noise, lighting, background noise, medical factors, or assistive-tool usage can skew **false reject** and **false accept** rates. A keystroke-dynamics model can misclassify assistive typing tools or motor variations as anomalies.

Product reviews should track **error rates and fallback frequency** across relevant accessibility scenarios in privacy-preserving ways. Never harvest sensitive personal health attributes merely to "prove model fairness"; provide clean fallback resolution for false rejects, audit regularly, and limit service disruption.

## 9. Threat Model for Device and Biometric Data

| Threat | Primary impact | Mitigation |
|---|---|---|
| SDK collects undocumented extra data | Hidden user tracking, vendor data leakage | Audit SDK traffic/config, tighten contracts and settings |
| Persistent fingerprint across sessions/sites | Re-identification, behavioral profiling | Avoid unneeded IDs; cap linkage, TTL, and purpose |
| Leaked biometric images or templates | Irreplaceable sensitive data compromised | Prefer local verification; if stored, enforce strict RBAC/encryption/caps |
| Internal staff over-accessing data | Abuse of location or sensitive profiles | Least privilege, separation of duties, access audits and alerts |
| Data leaking into logs and backups | Expanded blast radius, hard to delete | Redaction, retention policies, backup and telemetry audits |
| Compromised endpoint | Attacker hijacks sessions, reads signals, or triggers local key use | Endpoint security, step-up, session controls, risk management |
| Flawed or missing risk signals | False lockouts or unfair discrimination | Never decide on one signal alone; provide alternatives/appeals |
| Repurposing anti-fraud data | Violates privacy expectations, erodes trust | Purpose limitation, access controls, change-approval governance |

### 9.1. A Major Threat: Anti-Fraud Systems Becoming Tracking Systems

Suppose an SDK gathers fingerprints, locations, and mouse behavior for millions of users. If records carry persistent IDs and later join marketing datasets, a login defense tool becomes a **cross-purpose surveillance system**. Security is never a blank check to hoard data forever or share profiles with unrelated teams.

Organizations should require formal approval for **new purposes, new recipients, new models, or longer retention**. "Legitimately collected for anti-fraud" does not authorize arbitrary secondary analytics.

### 9.2. When Biometric Exposure Is Suspected

First pinpoint **exactly what leaked**: raw photos, templates, behavioral logs, WebAuthn assertions, or merely a `UV` boolean in logs. Their **impacts differ vastly**.

For actual image/template breaches, isolate access, preserve forensics per procedure, trace copies, assess re-identification risk, and notify per applicable obligations. Never claim "we rotated storage encryption keys so leaked biometric templates are safe again." For metadata-only leaks, respond cleanly without **exaggerating that private keys or prints were stolen** without proof.

## 10. Three Real-World Scenarios and Design Decisions

### Scenario A — Corporate Portal Using Passkeys

**Requirement:** Staff access an internal portal with strong MFA. Product proposes snapping a selfie on every login to "verify a real person."

**Analysis:** If WebAuthn/passkeys with user verification meet policy, the RP verifies signatures and protocol flags without receiving selfies. Adding selfies **increases sensitive data collection** without commensurate security gain. Prefer local verification and policy-compliant alternatives like PINs or security keys.

**Acceptance check:** RP stores zero facial images/templates for login; UV verified accurately; non-biometric users retain an approved login path.

### Scenario B — Sign-In From an Unseen Device

**Requirement:** An app spots an unfamiliar device and wants stronger MFA.

**Better design:** Collect bounded signals like credential/known-device state, appropriately coarse IP, and anomaly flags. Under high risk, require a registered authenticator or reauthentication. Never demand continuous exact GPS, equate VPNs with attacks, or plant persistent cross-site tracking fingerprints.

**Acceptance check:** Disabling location permissions leaves valid sign-in paths intact; risk signals never replace MFA; retention and access controls are explicit.

### Scenario C — Facial Verification Enrolled for Account Recovery

**Requirement:** A service wants video selfies when users lose all authenticators.

**Analysis:** This is an **identity proofing/recovery flow distinct** from WebAuthn sign-in. Document why video is needed, available alternatives, liveness/spoofing checks, processors, retention caps, and misidentification risks. Never treat a face match as automatic license to **strip all MFA and grant privileged access**.

**Acceptance check:** Risk-tiered recovery workflow exists; photos/videos/templates never leak into logs/support; camera-free users have an approved alternative path.

## 11. Measuring Effectiveness Without Maximizing Collection

Never judge an MFA system by **the number of attributes harvested**. Weigh detection efficacy alongside user impact and privacy.

| Metric to track | Meaning | Privacy note |
|---|---|---|
| **MFA / step-up completion rate** | Can legitimate users finish prompts? | Aggregate stats; never store biometric samples |
| **False rejects and support load** | Are valid users being locked out? | Never publish user identities on rankings |
| **Fallback rate by method** | Do PIN/external-key/recovery paths meet accessibility needs? | Never infer disability from chosen method |
| **Takeover detection rate** | Do risk decisions yield real security value? | Weigh against collection cost; don't optimize raw risk scores alone |
| **Stored sensitive data volume** | Are unneeded photos/templates/fingerprints lingering? | Target shrinking raw data and retention windows |
| **Unauthorized data access counts** | Do RBAC and separation of duties hold? | Audit access without copying sensitive payloads into logs |
| **Deletion/revocation turnaround** | Are data and credential lifecycles enforced? | Verify backups, SDKs, and permitted processors |

A fraud model may catch more anomalies while **increasing false rejections of legitimate users**. Evaluate both sides together, particularly for users relying on assistive tech or atypical hardware setups.

### 11.1. Impact Review Before Expanding Collection

Before adding new photo or biometric collection, conduct a privacy/risk review asking: is the data truly necessary; does a less intrusive cryptographic option exist; whom can it link to; what is the breach impact; who is accountable; and how are falsely rejected users helped? For high-risk processing, evaluate formal **data protection impact assessments** per applicable regulations.

Base reviews on **actual data flows**: what SDKs collect, which hostnames receive it, and whether crash tools, backups, or sub-processors retain copies—not marketing brochures.

## 12. Negative Testing and Experience Verification Matrix

Test strictly in **authorized environments** using synthetic data; never collect real people's biometrics for labs.

| Test case | Simulation | Expected result |
|---|---|---|
| 1. Disable GPS | User denies precise location | Never permanently blocked; compliant auth path works |
| 2. Use VPN | IP shifts from prior login | Not treated as certain fraud; policy-based step-up if needed |
| 3. Enable screen reader | Navigate full MFA via keyboard and screen reader | Labels, focus, and error messages work cleanly |
| 4. Biometrics unavailable | Authenticator supports PIN/key | Approved alternative works for the user |
| 5. Slow typing | User enters OTP slowly | Expiry and safe retry handled cleanly; no unfair lockouts |
| 6. Client sends `trusted_device=true` | Tamper trust flag in browser | Server enforces MFA absent trusted evidence |
| 7. New fingerprint, valid credential | Change browser/legitimate device | Fingerprint change alone does not prove fraud; MFA verified properly |
| 8. SDK collects out-of-scope data | Test telemetry contains contacts or photos | Detected, blocked, vendor/config investigated |
| 9. Photo hits crash report | Simulate error during identity proofing | Sensitive data redacted; access tightly restricted |
| 10. Compromised session token | Simulate stolen session in lab | Revocation/monitoring works; never relies solely on biometrics |
| 11. Purpose creep | Marketing asks to use login fingerprints | Blocked from automatic reuse; separate purpose review required |
| 12. Retention expiry | Risk logs and auxiliary data pass TTL | Purged or coarsened per policy, including secondary stores |

**Pass criteria:** Legitimate users retain accessible auth options, risk signals are never mistaken for MFA factors, raw biometrics do not leak beyond strict scope, and collection/storage/deletion policies are auditable.

## 13. Self-Check Exercises With Answers

### Exercise 1 — Website Requests Fingerprint for Passkeys

**Prompt:** A site stores fingerprint images to "match against FIDO2" on every sign-in.

**Answer:** In standard WebAuthn, RPs **do not need fingerprint templates**. The authenticator verifies locally and returns cryptographic proof. Validate challenge, signature, RP ID/origin, UV/UP, and policy; eliminate unnecessary biometric collection.

### Exercise 2 — Are Hashed Fingerprints Anonymous?

**Prompt:** A system hashes browser attributes and uses the identical hash to track activity across apps, calling the data "anonymized."

**Answer:** Unsubstantiated. Stable hashes still **link sessions and re-identify users**. Evaluate ID assignment, joinability, purpose, and retention; never equate hashing with anonymization.

### Exercise 3 — Unusable Biometrics

**Prompt:** A user cannot scan fingerprints, yet the account requires WebAuthn with user verification.

**Answer:** Check whether the authenticator supports **PIN or another supported UV mechanism**, or supply another policy-compliant authenticator. You do not need to send raw biometrics to the website to meet the authentication goal.

### Exercise 4 — Does an Unfamiliar IP Guarantee Account Takeover?

**Prompt:** A user switches to mobile data or VPN, changing IPs. The system wants to permanently lock the account and demand government ID uploads.

**Answer:** IP is an **uncertain signal**. Weigh broader context, prompt appropriate MFA, defend against real attacks, and offer safe support paths. Never trigger sensitive document collection solely over an IP shift.

### Exercise 5 — Anti-Fraud Vendor Wants Infinite Video Retention

**Prompt:** A face-verification SDK asks to keep videos and templates indefinitely to "improve models."

**Answer:** Separate verification purpose from model training; assess necessity/legal basis, retention, recipient rights, and less intrusive options. Never assume consent to recovery authorizes perpetual secondary training use.

### Exercise 6 — Does UV Mean Fingerprint?

**Prompt:** RP logs show `UV=true` after a WebAuthn login. Analysts conclude the user scanned a fingerprint.

**Answer:** Unsupported conclusion. **UV can come from PIN or biometrics** depending on the authenticator. Logs should record security-relevant proof without inferring unproven biometric traits or personal details.

## 14. Privacy-Respecting MFA Design Review Checklist

- [ ] Distinguished **risk signals**, **device identifiers**, **biometric templates**, and **cryptographic MFA proofs**.
- [ ] Defined concrete purposes and valid processing bases per data type; eliminated "just in case" collection.
- [ ] Selected the **least sensitive data** sufficient for security controls.
- [ ] For WebAuthn, RP verifies **assertions/UV** rather than collecting unneeded biometric photos or templates.
- [ ] Avoided assuming `UV=true` means a fingerprint or any single biometric trait was used.
- [ ] Assessed persistent device fingerprints/IDs for tracking, linkage, and re-identification risks.
- [ ] Documented signal sources, processors, storage locations, TTLs, and deletion flows including logs/backups.
- [ ] Kept passwords, OTPs, private keys, session tokens, and biometric photos/templates out of routine logs and tickets.
- [ ] Used risk signals strictly to **inform step-up decisions**, never replacing MFA factors or authorization.
- [ ] Provided options for users avoiding cameras, fingerprints, personal phones, GPS, or fast interactions.
- [ ] Verified login works with keyboards, screen readers, autofill/paste, and clear error guidance.
- [ ] Mitigated false rejections with support workflows that never silently strip strong MFA.
- [ ] Ensured privacy notices and UI copy **match actual data flows**, never promising "no biometrics stored" if an SDK stores them.
- [ ] Scheduled periodic reviews of SDKs, vendor contracts, and purpose changes.
- [ ] Established containment and response plans if biometrics, fingerprints, or sensitive signals leak.

## 15. References and Summary

- [W3C — Web Authentication (WebAuthn) Level 3](https://www.w3.org/TR/webauthn-3/): public-key credentials, local verification, user presence/user verification, attestation, and privacy considerations.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator properties, biometrics, session management, and assurance levels.
- [W3C — Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/): accessibility principles, Accessible Authentication criteria, and inclusive interactions.
- [NIST — Privacy Framework](https://www.nist.gov/privacy-framework): lifecycle privacy risk management framework.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, login controls, and error messaging.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): limiting sensitive log content, auditing, and information protection.
- [OWASP — Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): data-at-rest protection and key management.

In production deployments, verify **applicable standard versions, data-protection regulations, and vendor commitments**. Examples here illustrate design trade-offs rather than legal conclusions for every jurisdiction or a universal default configuration.

**Conclusion:** Collecting more device signals or biometric data **does not automatically make MFA more secure**. Device signals help evaluate risk when tightly bounded, while biometric verification in passkeys/WebAuthn typically runs **locally** with the RP requiring only cryptographic proof. Good design minimizes data, bounds purpose and retention, protects user rights, avoids excessive tracking, and always provides safe, accessible options for users who cannot use biometrics.
