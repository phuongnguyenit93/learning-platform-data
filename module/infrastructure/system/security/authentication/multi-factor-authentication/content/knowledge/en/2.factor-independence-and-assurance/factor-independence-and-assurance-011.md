# Selecting Authentication Methods by Assurance, Availability, and Accessibility

## 1. Problem: Strong Method, Yet Users Cannot Log In—Now What?

An organization wants to replace passwords plus SMS codes with a phishing-resistant MFA method. The engineering team proposes allowing login only via USB security keys. However, field staff work on phones lacking compatible USB ports; other users cannot press tiny buttons on the key; some areas lack reliable mobile signal. If the organization handles every exception by letting support agents strip MFA after a phone call, the seemingly strong solution acquires a **weak bypass path**.

Selecting a multi-factor authentication (MFA) method therefore requires balancing three goals simultaneously:

1. **Assurance:** does authentication sufficiently counter threats and meet the required AAL?
2. **Availability:** does the method work when users need access, including during network outages, broken devices, dead batteries, phone replacements, or auxiliary service disruptions?
3. **Accessibility:** can users with differences in vision, hearing, motor control, cognition, age, devices, and economic circumstances complete the workflow?

The three goals **do not substitute for one another**. An easy-to-use method does not automatically achieve AAL2. A phishing-resistant method does not automatically work when a user loses their authenticator. And a method with backups whose recovery is too permissive can degrade actual protection.

This lesson belongs to **general authentication security**, independent of any programming language, framework, or product. Its aim is helping learners **make authentication selection decisions that can be explained, tested, and operated**, rather than merely listing MFA technologies.

### Target Outcomes

After this lesson, learners can set minimum assurance gates; compare passkeys, cryptographic keys, TOTP, hardware OTP, push, and SMS across three axes; design safe backup methods; recognize accessibility barriers; and build decision matrices and validation plans with real users.

## 2. Precisely Defining the Three Evaluation Axes

| Axis | Question to Answer | Evidence to Gather | Example Selection Error |
|---|---|---|---|
| **Assurance (A)** | Who could impersonate a user, and how? Does the mechanism meet target AAL? | Factor types, protocol, phishing/replay resistance, key custody, enrollment, and recovery | Labeling AAL3 just for using a FIDO2-named key |
| **Availability (V)** | Can users log in if one device, network, or provider fails? | Infrastructure dependencies, completion rates, backup capability, outage operations | Using only SMS where signal lacks or roaming is blocked |
| **Accessibility (X)** | Can users complete authentication compatible with their abilities, assistive tools, and circumstances? | Testing with diverse users, WCAG, keyboard/screen-reader support, alternatives | Forcing everyone to read and transcribe tiny codes within seconds |

A system should evaluate choices through **two decision rounds**:

1. **Mandatory gate round:** eliminate methods failing minimum AAL, legal obligations, target-device support, or valid access paths for mandatory user groups.
2. **Optimization round:** among options that **all meet the gate**, compare availability, accessibility, support cost, and usability; multiple equivalent options may be selected to cover users better.

Never add high usability scores to offset a **missing mandatory security requirement**. For example, if policy requires a phishing-resistant authenticator, no degree of SMS convenience can waive that requirement.

```mermaid
flowchart TD
  A[Segment user groups and access rights] --> B[Define mandatory assurance level]
  B --> C[Eliminate methods failing requirements]
  C --> D[Inspect network, device, and common-failure dependencies]
  D --> E[Test accessibility with representative users]
  E --> F[Select qualifying primary and backup methods]
  F --> G[Test device loss, recovery, and service outages]
  G --> H[Measure in production, improve, and review periodically]
```

## 3. Which Assurance Level Serves as the Screening Gate?

NIST SP 800-63B-4 (July 2025) defines three **Authentication Assurance Levels (AAL)**. This is an essential reference framework for digital authentication selection; mandatory compliance for any specific organization still depends on applicable laws, policies, and contracts.

| Level | Core Requirements Relevant to Selection | Impact on Method Choice |
|---|---|---|
| **AAL1** | Single factor permitted with corresponding authentication rules | Simpler methods may be chosen if risk allows; MFA still worth considering |
| **AAL2** | Two distinct factors or one multi-factor authenticator; standards-compliant, replay-resistant | Verifier **must offer at least one phishing-resistant option**; not every AAL2 login is universally forced to pick it under general rules |
| **AAL3** | Stricter rules including phishing-resistant crypto, non-exportable private key, hardware protection, and matching factor/activation conditions | Used method **must** satisfy these rules; cannot infer from product labels or step counts |

**Note:** Password + TOTP, SMS codes, or standard push usually **do not resist phishing in the NIST protocol sense**, because an adversary-in-the-middle can prompt for and relay credentials. Properly implemented WebAuthn/FIDO2 binds authentication to the verifier. A synced passkey can fit AAL2 scenarios under applicable conditions yet **does not satisfy AAL3's non-exportable private-key requirement**. Nor is a hardware security key automatically certified for AAL3 if other prerequisites are missing.

### 3.1. "Two Devices" Is Not an Absolute MFA Condition

MFA requires distinct **factor categories**—knowledge, possession, qualifying biometrics—not necessarily two devices. An on-device cryptographic authenticator activated by a PIN or valid biometric check can be a **multi-factor authenticator**. Conversely, two passwords across two screens remain the same knowledge factor.

Yet when multiple factors share one device, examine whether **one device compromise or recovery flow** can defeat both simultaneously. Independence is a technical and operational property, not just a technology label.

### 3.2. Do Not Confuse Standard Baselines with Organizational Policy

An organization may mandate phishing-resistant methods for privileged staff even where general AAL2 might permit another authenticator in some sessions. That is a **stricter policy** than the minimum baseline, not a contradiction. Record separately: regulatory mandates, threat-model tiers, and internal policy.

## 4. Comparing Methods Across Three Axes

This table offers **qualitative** evaluations for typical deployments, not AAL certification for any product. Configuration, key protection, browsers, OS, and enrollment/recovery workflows can change outcomes.

| Method | Assurance / Phishing Resistance | Availability Dependencies | Accessibility Barriers to Weigh |
|---|---|---|---|
| **Synced WebAuthn passkey with UV** | Can be MFA and phishing-resistant; not automatically AAL3 | Supporting device/OS/browser, sync account, cross-device flow | Cannot use biometrics? Provide PIN alternative; users lacking modern devices? |
| **Hardware FIDO2 key + PIN/UV** | Phishing-resistant; can suit high-assurance environments if fully compliant | Must carry key, compatible USB/NFC/Bluetooth port; backup key needed | Tiny buttons, dexterity, port compatibility, purchase and usage cost |
| **Smart card / certificate with protected key** | Strong when protocol and key policy meet rules | Readers, drivers, PKI, cert expiration, re-issuance workflow | Supported devices, motor tasks, training, compatible readers |
| **Password + TOTP app** | Two factors when app protects secret; **not phishing-resistant** | Registered app/seed, device clock, phone loss | Reading/transcribing codes, countdown pressure, switching across devices |
| **Password + hardware OTP token** | Two factors when token meets standard; OTP remains phishable | Physical token, battery/lifespan, and loss risk | Small digit displays, legibility, keystrokes, procurement |
| **Password + standard push approval** | Can be two factors; **not inherently phishing-resistant** | Internet on phone, push service, battery, blocked notifications | Easy to miss prompts; needs clear context and anti-fatigue controls |
| **Password + SMS/voice OTP** | Two factors where compliant, yet PSTN is **restricted** under NIST; not phishing-resistant | Telecom network, phone number, roaming, carrier, SIM swap | No signal/phone, cannot hear voice calls, typing codes |
| **Email code/link** | Useful for certain verification/recovery flows; **not an out-of-band authenticator under NIST 800-63B-4** | Email provider, inbox access, and email account health | Easy to use for some, yet inboxes can be hijacked or inaccessible |

### 4.1. Three Distinct Questions About Passkeys

- **Is it phishing-resistant?** WebAuthn binds authentication to the genuine verifier and origin/RP ID rather than relaying typed codes.
- **Does it meet target AAL?** Inspect whether the passkey uses user verification, how keys are stored, syncing, key exportability, and other normative clauses. Never infer AAL3 from the word "passkey."
- **Can all users use it?** Check legacy devices, browser support, cross-device flows, PIN fallback for biometrics, and options when switching ecosystems.

### 4.2. SMS/Voice: Usable for Some, Not Secure by Default

Texts/calls may fit feature-phone users better than smartphone apps, yet fail in dead zones, during roaming, when carriers lag, or when numbers are ported unlawfully. Under NIST 2025, **PSTN authentication is restricted**: accepting it requires assessing and accepting the risk, offering a **non-restricted option at the same AAL**, notifying users of risks, and planning migration when feasible.

Do not serve non-smartphone users by **forcing everyone onto SMS alone**. Consider security keys, dedicated tokens, and other sufficiently assured methods per population. **Email is not a NIST-compliant out-of-band MFA replacement simply because it is easier to receive than SMS.**

### 4.3. Push with Number Matching Is Not Automatically Phishing-Resistant

Showing a number or service name helps users spot suspicious prompts and reduces accidental taps. Still, standard push flows can be manipulated in phishing/relay campaigns, especially when users are coached by attackers. Distinguish **reducing one attack vector** from **protocol-level phishing-resistant authentication**.

## 5. Availability: "Offline Code Generation" Does Not Mean "Offline Login"

Availability must cover the **entire login path**, not only the code-generating device:

```mermaid
flowchart TD
  A[User needs service access] --> B[Does user device work?]
  B --> C[Are authenticator and activation factor available?]
  C --> D[Is network to verifier/IdP working?]
  D --> E[Are auxiliary providers working?]
  E --> F[Is challenge verified properly?]
  F --> G[Session and access granted]
  C --> H[Backup path on lost authenticator]
  D --> I[Appropriate service-outage workflow]
```

For example, **a TOTP app can generate codes while a phone has no Internet**, yet a remote web service must still **communicate with the verifier** to validate the code and issue a session. A FIDO2 key can sign a challenge without its own Internet connection, yet the browser and authentication service still need connectivity. Never advertise "offline remote login" merely because the authenticator generates codes offline.

### 5.1. Classifying Failure Points by Method

| Failure Point | Most Affected Methods | What to Verify |
| --- | --- | --- |
| No cellular signal | SMS/voice, push apps on cellular data | Is there a carrier-independent method? |
| No Internet on secondary device | Push, synced or cross-device flows depending on design | Are TOTP or hardware keys suited to these conditions? |
| Dead phone battery | Phone-only TOTP app, push, unsynced passkey | Is there a backup authenticator or second device? |
| Lost / replaced phone | TOTP seed, push enrollment, non-synced passkey | Device-replacement policy and old-factor revocation? |
| Lost physical key | FIDO2 hardware key, smart card, OTP token | Are pre-enrolled backup keys and re-issuance flows ready? |
| Missing compatible USB/NFC port | Hardware key or smart card on another device | Supported connector variants and equal-assurance alternatives? |
| IdP / verifier outage | **All remote logins** relying on that IdP | Resilient architecture, status alerts, and controlled emergency operations? |
| Browser / OS changes | Passkeys, WebAuthn, smart card drivers | Compatibility matrix and post-upgrade testing? |
| Account locked from wrong tries | Any method with retry limits | Clear messages, sensible timeouts, and secure recovery support? |

### 5.2. Three Outage Tiers Requiring Distinct Designs

1. **Single-user incident:** lost phone/key, broken sensor. Typical fix is a pre-bound backup authenticator or controlled recovery workflow.
2. **Provider/channel outage:** SMS gateway, push service, or sync ecosystem fails. Fix is **technology diversity**, avoiding single points of failure and communicating service status.
3. **Central authentication system outage:** IdP/verifier cannot authenticate. Adding an OTP app cannot rescue this if it still validates against the same verifier. You need fault tolerance, controlled redundancy, or policy-governed continuation of existing sessions—never automatically toggling off MFA for all accounts.

### 5.3. Do Not Confuse Availability with Bypassing Security

An "I don't have my device, sign in with email" button yields high login completion while opening the easiest attack path. Genuine availability means **access paths that still satisfy assurance requirements**, not turning error states into unverified exemptions.

If no qualifying method is available momentarily, the safe choice may be **blocking sensitive actions temporarily**, guiding the user to support, or letting already-issued sessions continue low-risk tasks per policy. Avoid promising access at any cost.

## 6. Accessibility: Designing for Diverse Abilities and Circumstances

Someone who cannot read tiny codes, hear phone calls, press tiny key buttons, or memorize complex strings **is not a user "doing it wrong."** It is a signal that the method needs alternatives and better UI design. You do not need to know a user's medical details; support the **capabilities and assistive tools they use**, avoiding unnecessary sensitive data collection.

| Barrier | Problematic Design Example | Improvement Direction |
| --- | --- | --- |
| Vision | Tiny six-digit codes, auto-dismissing prompts, color-only errors | High-contrast text, zoom, screen reader support; allow full-code paste, text explanations |
| Hearing | Delivering codes solely via fast voice calls | Provide audio-independent methods via compatible apps/keys |
| Motor / Dexterity | Pressing tiny token buttons, six separate OTP inputs forcing focus jumps | Keyboard and switch-control support, generous touch targets, seamless paste/entry |
| Cognition / Memory | Forcing complex passwords or cross-device code transcription | Password managers/autofill, paste, WebAuthn, step-by-step non-memory prompts |
| Unable to use biometrics | Mandating fingerprints despite hand injuries or missing sensors | Provide PIN or non-biometric options; never force biometric enrollment |
| No smartphone / modern phone | Requiring apps or passkeys restricted to newest OS versions | Consider compatible keys/tokens, issued devices, methods evaluated at same AAL |
| Limited connectivity | Undelivered push/SMS, failing cross-device QR flows | Methods less dependent on those channels, backups, and proper online/offline support |
| Literacy / Language | Jargon-filled prompts, unclear which MFA prompt is legitimate | Clear plain text, localization, examples, explicit deny and report buttons |

### 6.1. WCAG 2.2: Accessible Authentication Covers the **Entire Journey**

**WCAG 2.2, Success Criterion 3.3.8 — Accessible Authentication (Minimum), Level AA** requires authentication processes not to force users through cognitive function tests unless an allowed alternative or exception applies. For instance, supporting **password managers, autofill, or copy–paste** avoids forcing users to memorize and transcribe data from memory.

**Success Criterion 3.3.9 — Accessible Authentication (Enhanced), Level AAA** is stricter: it removes exceptions for object recognition or personal content permitted at Minimum, emphasizing alternative methods or authentication-assistance mechanisms. Neither criterion **bans all passwords or OTPs**, yet designs forcing users to recall/transcribe codes without assistance or suitable alternatives risk accessibility failure.

Never claim **WCAG 2.2 AA compliance** merely because an OTP input permits pasting. Audit the entire user journey, all other WCAG criteria, browsers, assistive technologies, error messages, and recovery steps.

### 6.2. UI Details That Clearly Impact Accessibility

- **Never block paste or autofill** on passwords/OTPs claiming it is "more secure." Blocking paste forces manual transcription and breaks password managers.
- If using segmented OTP boxes, support **pasting the entire code**, keyboard navigation, sensible focus, and screen-reader announcements; avoid multi-box splits when a single input works better.
- Error messages must explain **what happened and next steps** without leaking secrets—never rely solely on red borders or audio chimes.
- **Never rely exclusively on audio** or a single touch gesture to confirm; test with keyboards, switch controls, and screen readers.
- When codes or sessions expire, **notify clearly and support clean retries**; overly short windows create hardship, while overly long windows raise risk. Balance against chosen mechanism lifetimes.
- For biometrics, always provide a **non-biometric alternative** meeting the required assurance level; someone unable to use a sensor must never lose all access.
- Provide a clear **"I can't use this method"** link leading to appropriately secure options, never silently dropping verification.

### 6.3. Evaluate with Real Users Rather Than Guessing About Populations

Invite users with diverse accessibility needs to test **enrollment, everyday login, device switching, and recovery**, because major blockers often hide in rarely used flows. Obtain consent, respect personal data, and never require disclosing biometric/disability status as a prerequisite for support.

## 7. Configuring Primary, Backup, and Recovery Methods

These are three distinct concepts:

| Category | Purpose | Examples | Risk to Avoid |
| --- | --- | --- | --- |
| **Primary** | Used for the majority of logins | Passkey with user verification; org-issued FIDO2 key | Single device only or excluding a user group |
| **Backup authenticator** | **Pre-bound to the account**, usable when primary is unavailable | Second FIDO2 key, another registered authenticator meeting required AAL | Weaker backup lets attackers deliberately choose it |
| **Recovery** | Restoring control when no qualifying authenticator remains | Recovery codes, approved verification/re-issuance workflow, controlled support | Overly easy helpdesk/email reset re-issues authenticators to imposters |

**Recovery codes do not automatically replace MFA at the same AAL.** How they are generated, stored, usage-limited, combined with other proof, and used to re-bind authenticators must be evaluated per the applicable recovery rules. Never keep recovery codes inside the very device/account that could be lost if independent backup is the goal; nor force users to write them down in unsafe places.

### 7.1. Journey When a Device Is Lost

```mermaid
flowchart TD
  A[User reports lost authenticator] --> B{Has pre-enrolled backup at sufficient assurance?}
  B -->|Yes| C[Authenticate with valid backup]
  C --> D[Revoke lost authenticator and bind new method]
  B -->|No| E[Controlled, verified recovery workflow]
  E --> F{Evidence meets policy?}
  F -->|No| G[Deny sensitive privileges; guide support]
  F -->|Yes| D
  D --> H[Notify, log audit, and monitor anomalies]
```

If a provider offers enrolling **two passkeys on two separate devices**, explain clearly that keys may sync via the same cloud account; two physical devices are not automatically **two independent recovery sources**. To avoid a single shared point of failure, consider a cross-ecosystem backup such as a separately managed hardware key, provided it meets assurance rules.

### 7.2. Re-Issuing Factors Must Never Be Easier Than Taking Over the Account

Removing an authenticator, changing a phone number, adding a passkey, or issuing a new key are **sensitive actions**. Require commensurate re-authentication, limit support-agent privileges, monitor abnormal requests, and notify the account owner via sufficiently trusted channels.

For privileged accounts, if a user loses all authenticators, the flow may require **enhanced verification and multi-party approval**. Never offer an instant "waive MFA" button just for business deadlines. Every exception needs scope, expiration, an accountable owner, auditing, and risk assessment.

## 8. Repeatable, Verifiable Selection Methodology

Sound decision-making avoids gut opinions like "hardware keys are safest for everyone" or "SMS is easiest." Follow a six-step process:

### Step 1 — Segment User Groups and Workflows

Identify who uses the service, on which devices, from where, login frequency, emergency urgency, offline/roaming needs, and assistive tools used. You do not need to ask or store medical details to spot product barriers needing fixes.

### Step 2 — Set Mandatory Assurance Gates

From impact levels and obligations, define required AAL or mandatory traits—e.g., **phishing-resistant**, **user verification**, non-exportable keys, and validation mandates where applicable. Specify *which users/transactions* each gate covers rather than slapping one label onto the whole service.

### Step 3 — Shortlist Qualifying Methods

Eliminate methods failing requirements. Inspect actual protocols/configurations, not marketing names. For FIDO2/WebAuthn, verify user verification; for hardware keys, inspect private-key protection and protocols; for OTP apps, evaluate relay, seed, and operational risks.

### Step 4 — Stress-Test Availability and Accessibility with Concrete Scenarios

Run every shortlisted method through: dead zones, dead batteries, no smartphone, incompatible USB ports, device replacement, unusable biometrics, screen readers, IdP outages, and total authenticator loss. **If a required user group has no valid path, that method cannot be the sole option.**

### Step 5 — Choose a Complementary Set Instead of a Single Method

Typically pair **a low-friction primary method** with at least one **backup holding equal or sufficient assurance for the accessed privileges**. Diversifying technologies reduces shared failure points without opening downgrade paths.

### Step 6 — Validate with Data and Document Decisions

Pilot with representative users, measure outcomes, review risks, and update over time. Publish supported choices and clear troubleshooting guides in plain language; avoid forcing users to call IT every time they switch phones.

## 9. Scoring Matrix **After** Passing the Assurance Gate

When multiple methods satisfy **minimum requirements**, organizations may use a scoring rubric to compare operational fit. Scores below **are purely illustrative**, not NIST or WCAG benchmarks or measured user data.

Suppose a team chooses MFA for office and field staff, requiring at least AAL2 and prioritizing phishing resistance. Every method entering the scoring round **already passed the role's assurance gate**. Score 1–5 (higher is better) across three operational criteria:

| Criterion (Among Qualifying Methods) | Illustrative Weight | Meaning of Score 5 |
| --- | ---: | --- |
| Availability across target devices and networks | 40% | Works reliably across verified usage scenarios |
| Accessibility and assistive-tool compatibility | 40% | Diverse users complete workflows smoothly |
| Provisioning, support, and recovery cost | 20% | Low lifecycle operational overhead |

Illustrative scores for **two options already verified to meet target AAL**:

| Gate-Passing Option | Availability (40%) | Accessibility (40%) | Operations (20%) | Illustrative Total |
| --- | ---: | ---: | ---: | ---: |
| Option A | 4 | 3 | 4 | **3.6/5** |
| Option B | 3 | 5 | 3 | **3.8/5** |

Example calculation for B: `3 × 0.4 + 5 × 0.4 + 3 × 0.2 = 3.8`. Scores are meaningful only when criteria are well-defined, real users are tested, and **AAL evidence was verified beforehand**. A 0.2 difference can fall within evaluation noise; never assume B is universally better for all organizations.

**Scoring trap:** a method lacking required phishing resistance **must never enter the scoring table just for scoring high on accessibility**. If a group cannot use any option in the qualifying set, the task is **redesigning the option set**, not lowering requirements without approval.

## 10. Four Typical Selection Scenarios

### 10.1. Large Consumer Service, Highly Diverse Devices

**Context:** users connect from desktops, new or old smartphones; some cannot use biometrics and some own no smartphone. Account features carry moderate impact, targeting AAL2 as reference.

**Selection direction:** offer phishing-resistant WebAuthn/passkeys with user verification, supporting PIN or non-biometric paths where needed. Evaluate compliant options for users without compatible devices (e.g., supported physical keys or other policy-compliant methods); consider subsidizing hardware for underserved groups. Avoid relying solely on one proprietary biometric method.

**Validation:** enrollment rates across device tiers, keyboard/screen-reader sign-in, phone replacement, support load, and cost. Other AAL-compliant methods remain usable even if built on different technology than passkeys; be explicit if phishing resistance is mandatory for all logins in a specific subgroup.

### 10.2. Administrators with Broad-Impact Privileges

**Context:** staff can grant special roles, alter security settings, or access bulk data. Organization rates impact as high.

**Selection direction:** use AAL3 as the **starting point for assessment** under NIST where applicable; strictly verify phishing-resistant cryptographic keys, non-exportability, hardware protection, user verification, and related prerequisites. Issue **two policy-compliant authenticators** and an approved recovery plan; pair with managed admin workstations, monitoring, and least privilege.

**Must not miss:** USB keys on laptops lacking matching ports, or staff with motor barriers or unable to use sensors need **equivalent-assurance alternatives**, never a plain email OTP "just to get in."

### 10.3. Field Staff in Low-Connectivity Environments

**Context:** users move between good coverage and cellular dead zones. Devices operate outdoors, with gloves or limited battery.

**Selection direction:** never rely exclusively on SMS or push. Evaluate TOTP apps that work without network **at code-generation time**, or compatible FIDO/physical tokens meeting assurance rules. Still verify connectivity to the primary service because **an offline authenticator cannot help a verifier verify login without network reachability**.

**Validation:** test on real hardware, flaky networks, operation speed, bright sunlight, gloves, lost devices, and support reachability. If work **must continue wholly offline**, design a separate bounded offline access/authorization model with controlled sync—never label it "online MFA working offline."

### 10.4. Users with Diverse Accessibility Needs

**Context:** some users rely on screen readers; others cannot use fingerprints, struggle to transcribe codes, or cannot hear voice calls.

**Selection direction:** prioritize flows avoiding memorizing/transcribing OTPs, offering PIN/user-verification choices suited to user needs; support password managers, autofill, copy–paste, keyboard navigation, plain-text guidance, and equal-assurance alternatives. Invite these users to **test enrollment and recovery directly**.

**Must not miss:** there is no "single best method for every disability." Providing multiple valid choices beats guessing users' health conditions.

## 11. When Primary Methods Fail: Operational Scenarios Must Be Pre-Designed

| Incident | Appropriate Action | What Not to Do |
| --- | --- | --- |
| Dead battery / lost phone | Use pre-enrolled backup, risk-appropriate recovery, revoke old factor | Switch immediately to an unvetted email code |
| Lost security key | Revoke lost key, use backup key, log audit and notify | Let helpdesk strip all MFA over a phone call |
| Carrier fails to deliver SMS | Use PSTN-independent registered method meeting target level | Disable MFA for all users or flood unlimited codes |
| Browser lacks passkey support | Guide to compatible OS/browser, offer equal-assurance alternative | Fall back automatically to password alone for privileged actions |
| Biometric sensor unusable | Use PIN/activation secret or suitable non-biometric authenticator | Force user to supply biometrics elsewhere |
| IdP outage | Activate tested service-recovery/availability plan, restrict high-risk ops | Create an unprotected admin account for ongoing use |
| User unsure how to proceed | Provide plain guidance, accessible support, proper verification | Ask users to read OTPs or passwords to support staff |

### 11.1. Emergency Break-Glass Accounts Are Not Legalized Backdoors

Some administrative environments need emergency access if primary authentication fails. Such accounts require appropriate least privilege, strongly protected credentials, strict custody rules, monitoring, alerts, audit logs, and periodic testing. They are **no excuse** to leave a weak password or permanently MFA-exempt path open.

### 11.2. Fallbacks Used for the Same Resources Must Match Assurance

If a service mandates AAL3 yet losing a key lets users reach the same privileges via password + SMS, attackers will pick the **easier route**. To preserve assurance, evaluate the **entire set of methods usable in practice**, not just the default option on the login screen.

If recovery cannot prove the required AAL immediately at re-issuance, design a **distinct workflow with restricted privileges/actions** until a valid authenticator is bound. Label it *controlled recovery*, never claiming it was a high-AAL login when requirements were unmet.

## 12. User Journey: Evaluate Beyond a Single Login Screen

A method must be audited across its **entire lifecycle**:

1. **Invitation and enrollment:** do users understand why MFA is required, what device is needed, and who bears costs? Can they enroll using assistive tools?
2. **Everyday login:** are steps clear, sensible, and free of sharing secrets with others?
3. **New-device login:** is the cross-device flow clear and protected against confusing requester and approver? Are compatible options ready?
4. **Short outages:** no signal, sensor glitch, delayed prompt; can users retry without causing spam or MFA fatigue?
5. **Long outages:** lost/replaced device, key re-issuance—can access and registered data be restored securely?
6. **Offboarding:** revoke authenticators on employee departure or device loss, end sessions, retain audits per retention rules, and protect privacy.

Weakness in step (5) can undermine a very strong method in step (2). Before rollout, draft concise guides for every path and test them with customer support teams.

## 13. Measuring Post-Deployment Quality, Not Just MFA Enrollment Counts

| Metric | What It Reveals | Misinterpretations to Avoid |
| --- | --- | --- |
| **Enrollment completion rate** by device group | Who can successfully adopt the method | High enrollment does not prove phishing resistance |
| **Login completion rate** | Is daily sign-in reliably available? | Never automatically blame users for failures |
| **Completion latency p50 / p95** | Convenience and slow edge cases | Never measure average alone, as tail latency can be severe |
| **Fallback / recovery rate** | Where the primary method struggles | High fallback rates can signal downgrade risk |
| **Support tickets, resets, and lost devices** | Lifecycle burden | Never cut tickets merely by loosening verification |
| **Account-takeover & MFA-fatigue incidents** | Real-world attack reduction | Needs context and data; never assume from simple correlation |
| **Completion via assistive technologies** | Accessibility of authentication flows | Automated checks alone miss issues; test with real users |
| **Vendor dependencies & outage hours** | Infrastructure resilience | Do not lump IdP outages into "OTP errors" |

Measure with **minimal necessary data**, restricted access, and defined retention. When analyzing disparities across user experiences, prefer voluntary/consented testing rather than collecting sensitive traits or inferring health status per account.

### 13.1. Pre-Approval Practical Test Suite for a Method

- **Assurance:** verify user intent, non-exportable keys where required, relay/phishing resistance per policy, hijack-proof enrollment, and no weak fallbacks.
- **Availability:** test two different networks, dead zones, dead batteries, lost devices, older browsers, IdP downtime, remote support, and error recovery.
- **Accessibility:** test keyboard-only, screen readers, zoom, non-audio and non-biometric paths, OTP entry/pasting, plain-text guides, and dexterity-limited devices.
- **Operations:** measure key/token provisioning, support cost, personnel changes, authenticator revocation, and anomaly monitoring.

Consider a user path **qualified** only after testing end-to-end from enrollment through login, recovery, and revocation. A clean architecture diagram never proves real users can actually log in.

## 14. Rollout Process and Change Management

**Phase 1 — Discovery.** Identify assurance needs, role groups, active devices/software, connectivity, and constraints. Conduct user research including groups easily excluded.

**Phase 2 — Pilot.** Provision primary and qualifying backup methods; test enrollment, logins, device loss, carrier errors, compatibility, and accessibility. Never evaluate solely with engineers on brand-new hardware.

**Phase 3 — Guided Expansion.** Provide concise docs, support channels, secure enrollment guides, and transition deadlines; track users unable to enroll without forcing incompatible methods.

**Phase 4 — Retire Legacy Paths.** Disable or restrict older login flows/APIs not enforcing MFA properly, harden self-service resets, and monitor fallback usage. For restricted PSTN, log risk acceptance and migration plans per policy.

**Phase 5 — Re-Evaluate.** When target AAL, technologies, devices, or user contexts shift, re-assess methods, recovery policies, and docs. Real-world experience drives improvements—never an excuse to weaken secret protections.

## 15. Misconceptions Leading to Wrong Decisions

| Misconception | Accurate Understanding |
| --- | --- |
| "More steps mean more security" | Must inspect distinct factors, protocols, phishing resistance, and bypasses |
| "Having a passkey equals AAL3" | Inspect key type, user verification, exportability, hardware, and standard rules |
| "Same phone means not MFA" | A multi-factor authenticator can hold two factors; assess common-mode risk |
| "Offline TOTP token means offline login" | Remote service verifier/IdP still must validate and create sessions |
| "SMS is easy so it fits everyone" | Signal, roaming, SIM swap, hearing, device, and restricted risks vary by group |
| "Allowing email reset boosts availability with no security cost" | Weak recovery can become the attacker's favorite takeover path |
| "Blocking OTP paste is safer" | Creates cognitive barriers and breaks password managers/assistive flows |
| "Biometrics are mandatory with passkeys" | PIN or other user-verification options can work; never force biometrics |
| "One best method fits all users" | Devices, abilities, and contexts vary; offer a qualifying set of options |
| "High AAL removes the need for accessibility testing" | Assurance and accessibility are separate axes; both require evidence |

## 16. Applied Exercises

### Exercise 1 — Separating the Three Axes

A user fails to receive SMS during international travel. Password and phone are intact, yet roaming is disabled. Classify whether the failure involves assurance, availability, or accessibility; propose a **carrier-independent** backup and list conditions needed to keep the required assurance level.

**Guidance answer:** primarily **availability** due to PSTN/roaming dependency; consider TOTP or suitable WebAuthn/hardware keys while checking AAL and phishing risk per policy. Never simply turn off MFA.

### Exercise 2 — When Biometrics Cannot Be Used

A service allows passkey activation only via fingerprint. Users with motor impairments or unreadable sensors are stuck. What design change improves accessibility without automatically lowering assurance?

**Guidance answer:** support **non-biometric PIN/activation secrets** on suitable authenticators or alternative qualifying methods; test keyboards, screen readers, touch-target sizes, and recovery flows. Never force biometric capture.

### Exercise 3 — Backup Weakens the Primary Method

Admin staff use PIN-protected security keys, yet can ask helpdesk via email to remove MFA. Identify the account-takeover path, revise policy, and describe needed auditing/approvals.

**Guidance answer:** attacker compromises/spoofs email → tricks helpdesk → enrolls new authenticator. Enforce enhanced verification, restrict helpdesk powers, use pre-enrolled backups or strict recovery with extra controls, alerts, and revocation.

### Exercise 4 — Scoring After the Assurance Gate

Two methods are verified to meet requirements for a user group. Method A scores Availability 4, Accessibility 3, Operations 4; Method B scores 3, 5, 3. Using weights **40%–40%–20%**, compute totals and explain why this score cannot justify a non-phishing-resistant method when policy mandates phishing resistance.

**Answer:** A = 3.6; B = 3.8. Operational scoring applies only **after** mandatory assurance gates; high usability scores cannot fix non-compliance.

### Exercise 5 — Accessibility Testing from Enrollment to Recovery

Design a test suite for screen-reader users and users struggling to transcribe OTPs. Cover enrollment, login, code expiration, device switching, and reporting lost devices; propose metrics and state which info **should not** be collected.

**Guidance answer:** test keyboard/screen reader, autofill and paste, clear error text, equal-AAL alternatives, secure support paths; track completions/failures/time/support requests; never collect medical conditions or unnecessary biometrics without proper basis.

### Exercise 6 — Decision-Making for a Field Workforce

A unit has 60 staff in weak-signal areas; half use older phones and regularly access moderate-impact data. Propose a **set** of primary/backup methods, AAL2 evidence to verify, offline scenarios, and support for non-smartphone users.

**Hint:** avoid SMS/push as the sole path; evaluate cryptographic methods or tokens/OTP fitting devices and field conditions, provide a phishing-resistant option per NIST, ensure verifier network reachability when needed, and design controlled recovery. Weigh provisioning budget and real accessibility.

## 17. Pre-Approval Checklist for MFA Selection

- [ ] Identified user groups, protected transactions, and impact of authentication errors.
- [ ] Defined mandatory assurance/AAL gate and documented how methods meet it.
- [ ] Distinguished interaction count, device count, factor families, and practical independence.
- [ ] Under NIST AAL2, verifier offers a phishing-resistant option and meets technical rules; AAL3 meets stricter prerequisites.
- [ ] Evaluated risks of phishing, SIM swap, device compromise, session theft, and weak recovery.
- [ ] Analyzed dead zones/offline states, dead batteries, lost devices, legacy browsers, ports, vendor failures, and IdP outages.
- [ ] Provided a non-restricted method whenever restricted PSTN is offered under applicable rules.
- [ ] Users have non-biometric options and flows compatible with screen readers, keyboards, paste/autofill, language, and diverse needs.
- [ ] Enrollment, backup authenticators, device switching, recovery, and revocation are tested with no weak bypasses.
- [ ] Selection/scoring tables compare only methods **that already passed the assurance gate**.
- [ ] Tested with representative users, including groups easily excluded by default designs.
- [ ] Maintain support plans, outage tracking, completion metrics, and periodic reviews.
- [ ] Decisions/exceptions have an accountable owner, rationale, expiration date, and residual risk review.

## Official and Practical References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): AAL requirements, authenticators, recovery, PSTN usage, and availability notes.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1/AAL2/AAL3 rules, phishing resistance, and key exportability.
- [NIST SP 800-63B-4 — Customer Experience Considerations](https://pages.nist.gov/800-63-4/sp800-63b/customer/): using alternatives and reducing friction across the authenticator lifecycle.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): biometric methods, restricted SMS/voice, out-of-band, and replay resistance.
- [W3C — WCAG 2.2, 3.3.8/3.3.9](https://www.w3.org/TR/WCAG22/): Accessible Authentication requirements at AA and AAA.
- [W3C WAI — Understanding Accessible Authentication (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html): examples involving password managers, copy–paste, OTP, and WebAuthn.
- [W3C WAI — Understanding Accessible Authentication (Enhanced)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-enhanced.html): reducing cognitive burden in authentication.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA selection, avoiding downgrades, protecting recovery, and handling threats.
