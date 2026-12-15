# Selecting Authentication Assurance Levels by Threat Model

## 1. Why Can't MFA Be Chosen Simply by Counting Steps?

A system may require a user to enter a password, an SMS code, and then an email confirmation, yet still suffer account takeover if an attacker controls the same phone number or mailbox used to recover all three steps. Conversely, a **passkey with on-device user verification** can perform multi-factor authentication in a single interaction: the user possesses the device holding the cryptographic key and must activate the key with a PIN or biometrics. The number of screens a user sees does not accurately reflect the number of factors or the level of security.

To choose appropriate controls, the key question is: **If an unauthorized party successfully signs in, how severe are the consequences, via which attack paths could it happen, and which authentication mechanisms genuinely block those paths?**

For example:

- An account storing only a public list of preferences may have a lower impact level than an account managing balances and payment details.
- An admin portal authorized to modify thousands of user accounts must account for how a single compromise can propagate across multiple systems.
- Users frequently targeted by sophisticated phishing need a mechanism that prevents **stealing and relaying authentication codes**, not just adding another one-time code.
- A method that is very strong at login can still be rendered ineffective if **device replacement, account recovery, or MFA removal** relies solely on a compromised email address.

This lesson falls under **general authentication security**, applying to online services, organizations, people, devices, and operational workflows; it is not tied to any specific programming language or platform.

After this lesson, learners can identify independent authentication factors, build a threat model, select an Authentication Assurance Level (**AAL**), compare MFA methods, spot weak bypass paths, and document decisions so they can be audited and verified.

## 2. From Authentication Factors to Assurance Levels

### 2.1. The Three Main Factor Families

| Factor Family | Verification Question | Examples | Typical Risks |
|---|---|---|---|
| **Something you know** (*knowledge*) | What secret do you know? | Password, PIN used as an independent secret | Phishing, password reuse, shoulder surfing, data leaks |
| **Something you have** (*possession*) | What object/key do you control? | Security key, OTP-generating device, smart card, protected private key | Device loss, key copying or export, phone number hijacking |
| **Something you are** (*inherence*) | Which biometric characteristic is verified? | Fingerprint, facial recognition with appropriate verification mechanisms | Spoofing, matching errors, biometric template exposure, inadequate anti-spoofing |

**Two passwords do not make MFA** because both are *knowledge* factors. A password plus a security question or a password plus a memorized PIN also does not automatically become two distinct factor types. IP address, geolocation, access time, and device reputation scores are **risk signals**, not additional authentication factors.

Biometrics must be understood carefully: under NIST SP 800-63B-4, a biometric characteristic **is not a complete authenticator on its own**. It must be bound to a **physical authenticator** or an authenticator activation process that meets requirements. A user unlocking their phone with a fingerprint does not automatically prove a remote service verified a valid biometric factor; you must inspect the underlying protocol and key-protection mechanism.

### 2.2. Distinguishing Factor, Authenticator, Channel, and UI Step

A **factor** is the category of evidence (know/have/are). An **authenticator** is the object or mechanism proving control of evidence, such as a device holding a private key. A **channel** is the path over which messages are exchanged, such as a browser, mobile app, or telecom network. A **UI step** is simply an interaction visible to the user.

Therefore:

- Password + PIN on the same screen: **two input steps**, same *knowledge* factor; not MFA.
- Password + TOTP from a registered app: can be two factors (*knowledge* and *possession*), yet still requires evaluating phishing and device dependency.
- FIDO2/WebAuthn key activated by PIN/biometrics: can be **one multi-factor cryptographic authenticator** in a single authentication event; two physically separate devices are not required to qualify as multi-factor.
- Password + email OTP: can add an extra check, but independence is weak if that email can be recovered with the same password or same compromised account; should not automatically be labeled AAL2.

### 2.3. Assurance Level Is More Than Factor Count

**AAL** reflects the degree of confidence that the party authenticating genuinely controls the authenticator bound to the account. It encompasses factor types, protocol, replay resistance, phishing resistance, hardware key protection, activation method, authenticator management, and other requirements.

A two-factor method vulnerable to phishing is not automatically stronger than a method using a cryptographic key bound to the service name and requiring user verification. **Achieving an AAL** also does not mean an account cannot be compromised via session cookies, malware, customer support, or recovery flows.

## 3. Independence: Ask "How Many Factors Does a Single Incident Defeat?"

MFA works when an attacker **cannot easily defeat all factors through a single event**. This is a question about *dependency paths and common failure modes*, not merely whether two screens use two different technologies.

```mermaid
flowchart TD
  A[Attacker gains a single point of compromise] --> B{What does that point control?}
  B --> C[Password or session data]
  B --> D[Device, email, SMS, OTP app]
  B --> E[Authenticator change/recovery workflow]
  C --> F{Is an independent factor still required?}
  D --> F
  E --> F
  F -->|Yes| G[Likelihood of account takeover is reduced]
  F -->|No| H[MFA is neutralized by a single common failure]
```

| Combination | Two Factor Types? | Common Dependency Risk | Remarks |
|---|---|---|---|
| Password + security question | No, both are knowledge | Leaked personal data, shared phishing | Not called MFA |
| Password + SMS OTP | Can be knowledge + possession | SIM swap, carrier social engineering, compromised phone, OTP relay phishing | More valuable than password alone in some scenarios, but not phishing-resistant |
| Password + TOTP | Can be knowledge + possession | Device malware, copied OTP seed, real-time phishing | Better protection than password alone, though OTP can still be relayed |
| Password + email OTP | Uncertain practical independence | Email shares login credentials or recovery path | Should not by default be treated as strong MFA |
| Password + push approval | Usually knowledge + possession when properly implemented | MFA fatigue, push bombing, session theft, compromised device | Needs number matching/context and prompt throttling; not yet phishing-resistant |
| Passkey with user verification | Can combine possession + knowledge/inherence in one authenticator | Endpoint compromise, account recovery, synced keys | Typically phishing-resistant when WebAuthn is properly implemented; evaluate AAL by key type and actual requirements |
| Hardware security key + local PIN or biometrics | Possession + knowledge/inherence | Lost key, device flaw, weak recovery | Can fit high requirements; **not automatically certified as AAL3** |

**One device does not mean only one factor.** NIST permits a *multi-factor authenticator* to satisfy two factors within one authentication event, such as an on-device cryptographic key activated by biometrics. However, if both the password and the TOTP seed reside under the same OS session compromised by malware, operational independence will be weaker than expected.

### 3.1. Check Four Types of Dependency

1. **Shared secret:** two steps reuse a password, the PIN is derived from the password, or both share recovery data.
2. **Shared device/OS:** keys, OTPs, email, and sessions can all be read or controlled after a single device compromise.
3. **Shared administrative authority:** an admin or helpdesk agent can remove both factors without sufficiently strong verification.
4. **Shared recovery flow:** a lost device only requires controlling an inbox to enroll a new authenticator or strip old MFA.

Independence is not a property derived solely from labels like "SMS" or "app OTP." You must evaluate **initial enrollment, key storage, activation method, recovery, administrative permissions, and the authentication protocol**.

## 4. NIST SP 800-63-4: Three AALs and Selection Implications

The primary reference for this lesson is **NIST SP 800-63B-4**, finalized in **July 2025**, part of the **NIST SP 800-63-4** suite. This is a digital identity guideline for applicable contexts, particularly U.S. federal systems; other organizations may reference it according to their risks and obligations. **Do not claim every enterprise in every country is legally required to comply with all of NIST.**

| Level | Meaning | Core Factors / Protocol | Phishing Resistance under SP 800-63B-4 |
|---|---|---|---|
| **AAL1** | Basic confidence in control of the authenticator | Single factor permitted; MFA encouraged | Not required |
| **AAL2** | Higher confidence via **two distinct factors** | Two factors or one multi-factor authenticator; approved cryptography, replay resistance required | **Must offer at least one phishing-resistant option**; usage encouraged, except for groups with specific mandates |
| **AAL3** | Very high confidence in the bound authenticator | Phishing-resistant public-key authentication, **non-exportable private key**, hardware protection, and second factor in a valid configuration | **Mandatory** use of a phishing-resistant mechanism in the authentication event achieving AAL3 |

An easily misunderstood point: the AAL2 requirement **to offer a phishing-resistant option** does not mean **every AAL2 login must use that method** under general NIST rules. Certain agencies or populations face stricter mandates; organizations may also enforce FIDO/WebAuthn by policy for high-risk user groups.

### 4.1. AAL1 Does Not Mean "No Protection Needed"

AAL1 permits single-factor sign-in but still requires an authenticated and protected transport channel, standards-compliant authentication mechanisms, and proper session management. If a service has no accounts or requires no authentication, an organization may decide **no login workflow is needed** for that function rather than formally slapping an AAL1 label onto it.

A low-risk application can still **voluntarily deploy MFA** because phishing is widespread and post-takeover support costs can be high. AAL1 is a minimum baseline requirement from an initial assessment, not a ceiling on what may be deployed.

### 4.2. AAL2: Two Factors Are Necessary, Not Sufficient for Phishing Resistance

NIST allows AAL2 using one multi-factor authenticator or an appropriate combination of two single-factor authenticators. For instance, **password + TOTP** can satisfy part of the two-factor structure at AAL2, yet the system must also satisfy technical requirements for authenticators, verifiers, protocols, replay resistance, lifecycle management, and **offering a phishing-resistant option**.

If a vendor offers only password + SMS OTP with no phishing-resistant option, **you cannot see two screens and claim the whole solution complies with SP 800-63B-4 at AAL2**. You must check all normative requirements and the specific regulatory context.

### 4.3. AAL3: Not "AAL2 Plus an SMS"

AAL3 requires a **cryptographic authenticator** protecting a non-exportable private key, phishing resistance, public-key cryptography, and compliance with requirements for hardware protection, replay resistance, authentication intent, and relevant validations. A **syncable passkey** whose key is synced across a device ecosystem typically supports key export/recovery, and therefore **cannot be used to satisfy AAL3** under NIST 2025, even though it can remain an excellent phishing-resistant option for appropriate AAL2 use cases.

**Not every security key automatically meets AAL3.** You must examine the authenticator type, second-factor activation configuration, key exportability, intent verification, required validation evidence, and enrollment/recovery lifecycle. Picking a product solely by a "FIDO2" or "hardware key" label is insufficient to claim AAL3 compliance.

### 4.4. AAL Differs from IAL and FAL

| Assurance Dimension | Question It Answers | Must Not Be Inferred |
|---|---|---|
| **IAL — Identity Assurance Level** | To what degree was the subscriber's real-world identity verified at registration? | AAL3 does not prove the user underwent IAL3 |
| **AAL — Authentication Assurance Level** | How trustworthy is the current authentication session regarding control of the authenticator? | Does not prove original real-world identity or correct business authorization |
| **FAL — Federation Assurance Level** | How trustworthy is the assertion/federation link between the IdP and the relying service? | Successful SSO login does not automatically transfer strong AAL to every RP |

An account created by an attacker using a fake identity can still use a very strong authenticator. Conversely, an identity verified with strict government documents can still be hijacked if a password is phished. **IAL, AAL, and FAL must be selected separately according to their respective risks**; these are complementary axes, not interchangeable names.

## 5. From Threat Model to Initial AAL

NIST SP 800-63-4 describes the **Digital Identity Risk Management (DIRM)** process in five steps: define the service, assess initial impact, select initial assurance levels, tailor and document the decision, and monitor for improvement. Practical workflow:

```mermaid
flowchart TD
  A[1. Identify service, user groups, and transactions] --> B[2. Assess consequences of impersonation]
  B --> C[3. Select initial AAL based on impact level]
  C --> D[4. Threat model and inspect MFA limits]
  D --> E[Select authenticators, recovery, and supporting controls]
  E --> F[5. Monitor fraud, usability friction, and shifting threats]
  F -->|Needs re-evaluation| B
```

### Step 1 — Identify Exact Privileges and Populations

For a service, list the actual **role groups** and **transactions**: content viewers, account owners, support staff, administrators, partners, and automation accounts. A single application may require different AALs for a reader versus a user authorized to bulk-export data.

Ask: what can the user **read, modify, delete, transfer funds on, export, assign permissions to, or enroll authenticators for**? A seemingly minor permission like changing a recovery email address can open the door to complete account takeover.

### Step 2 — Assess Impact If an Imposter Authenticates Successfully

Consequences must be evaluated for **the account owner, affected individuals, and the organization**:

| Impact Category | Assessment Question | Examples |
|---|---|---|
| Financial | Could funds be stolen, liabilities created, or major losses caused? | Funds transfers or changing payout details |
| Privacy | Could personal or sensitive data be read/disclosed? | Customer records, health data, contact info |
| Safety / Human Harm | Could compromise cause a system to pose physical danger? | Altering physical-process control configurations |
| Operational | Could service disruption, data destruction, or widespread impact occur? | Administrators disabling accounts |
| Legal / Reputational | Could obligations be breached, or trust and contracts harmed? | Large-scale data breach |
| User Autonomy | Could legitimate access be denied or disproportionate hardship caused to vulnerable groups? | Account lockout with no relief mechanism |

Consider the **highest reasonably substantiated severity** rather than averaging small impacts to mask a severe consequence. At the same time, do not deduce "has personal data = AAL3" for every system; perform a specific assessment and apply relevant legal obligations.

### Step 3 — Select Initial AAL from Impact Level

Under the NIST 800-63-4 process for initial assessment:

| Impact Level on Authentication Error | Initial AAL in DIRM |
|---|---|
| **Low** | **AAL1** |
| **Moderate** | **AAL2** |
| **High** | **AAL3** |

This is a **starting-point mapping** in the NIST methodology, **not a final conclusion** or a universal mandate for all organizations. Subsequent steps must examine deployability, accessibility, privacy, current threats, and compensating controls. If adjusting a level or choosing an option that does not meet the baseline standard, you must **document the rationale, residual risk, and risk-acceptance decision**; never attach an AAL3 label to a system lacking AAL3 prerequisites.

### Step 4 — Build a Realistic Threat Model

For each access path, identify **threat actors, target assets, entry points, capabilities, attack paths, and existing controls**. Add attacks plausible in your own context instead of merely copying a generic list.

| Threat Model Element | Example Entries |
|---|---|
| Assets | User accounts, data, admin privileges, secrets, and sessions |
| Threat actors | Phishing-as-a-service, attacker with leaked password, insider, SIM hijacker |
| Entry points | Login form, SSO, API sessions, password reset, customer support |
| Attack paths | Phishing → steal OTP → sign in; malware → steal session; helpdesk → reset MFA |
| Controls | WebAuthn, device policy, login monitoring, recovery protection |
| Consequences and residual risk | Unauthorized use of privileges, blast radius, detection/recovery capability |

An often-overlooked attack path is **authentication success → stolen session token → dangerous action**. Login-time MFA does not inherently protect an already hijacked session cookie; session protection, step-up authentication, and transaction monitoring are also required.

### Step 5 — Monitor Reality and Re-Evaluate

After deployment, track account takeovers, suspicious MFA prompts, lost device locks, MFA reset counts, enrollment failures, user support tickets, adoption rates of phishing-resistant keys, and accessibility metrics for users with special needs. An AAL policy appropriate at launch can become outdated as recovery workflows change or attack techniques evolve.

## 6. Threat Matrix and Suitable Authentication Mechanisms

| Threat | Typical Attack Method | Risk-Reduction Option | Limitations to Remember |
|---|---|---|---|
| Leaked passwords / credential stuffing | Reusing passwords leaked from other services | Truly independent MFA; non-reused passwords; brute-force throttling | MFA cannot block resets via a weak channel |
| Real-time phishing | Fake site captures password and OTP and relays immediately | **Phishing-resistant WebAuthn/FIDO2**, verifier-bound protocol | Standard OTP/SMS/push approvals do not stop relay |
| SIM swap / number porting | Attacker hijacks the number receiving SMS OTP | Cryptographic key or appropriate authenticator app; telecom/recovery protection | Device compromise or SMS fallback risks still remain |
| MFA fatigue / push bombing | Flood approval prompts until user taps approve | Rate limiting, number matching/context, anomaly detection; prefer phishing-resistant | Number matching reduces errors but does not turn push into WebAuthn |
| Device malware | Reads OTP seeds, manipulates sessions, or steals cookies | Protected private key, intent verification, device hardening, session protection | A compromised device can act after sign-in |
| Lost / stolen authenticator | Adversary holds phone or security key | Activation via PIN/biometrics, revocation, retry limits, backup authenticator | If PIN is exposed alongside device, independence drops |
| Helpdesk social engineering | Change phone number, strip MFA, re-issue access | Strong reset workflow, multiple independent verification signals, restricted staff rights | This is a bypass path not solved by login-screen AAL |
| Session hijacking | Stealing cookies after user has authenticated | Secure cookies, XSS prevention, session bounds, reauth/step-up for sensitive actions | Asking for an extra OTP daily does not necessarily block cookie theft |
| Compromised IdP / vendor | Bypassing assertion issuance or enrollment layer | Privileged access controls on IdP, monitoring, strong admin auth, suitable FAL | Centralized dependencies carry residual risk |

**The threat model sets the priority order.** For users targeted by phishing campaigns, a manually entered token may be unsuitable even when it involves two factors. For high-privilege administrators, beyond high AAL you also need separation of duties, trusted devices, and change-approval workflows.

## 7. Comparing Common Methods by Protection Goal

| Method | Primary Evidence | Phishing-Resistant? | Strengths | Key Limitations |
|---|---|---|---|---|
| Password alone | Knowledge | No | Easy to deploy, ubiquitous | Easily leaked, reused, guessed, or phished |
| Password + SMS OTP | Knowledge + code-receiving channel/device | **No** | Broadly deployable where alternatives lack | SIM swap, interception, relay, and weak fallback |
| Password + TOTP app | Knowledge + seed-holding authenticator | **No** | Independent of telecom messaging; easy adoption | Manually typed code can be phished/relayed; seed can be copied |
| Password + push approval | Knowledge + approval device | **No**, if standard push only | Convenient for users | Fatigue, context spoofing, accidental taps |
| Synced passkey with user verification | Private key + PIN/biometric activation, implementation-dependent | **Can be**, with proper WebAuthn | Avoids typed OTPs, convenient login | Must evaluate sync/recovery; does not meet AAL3 due to exportable keys |
| Hardware FIDO2 key with user verification | Protected private key + activation factor | **Yes**, if protocol is implemented properly | Strong phishing resistance, key typically stays on device | Key loss, cost, enrollment, certification/AAL requires verification |
| Smart card / cryptographic cert with PIN | Certificate key + knowledge | **Depends on protocol and implementation** | Fits strict administrative environments | PKI management, card issuance/revocation, verifier binding |

This is a **qualitative evaluation table**, not an AAL certification for any product. Methods sharing a name can differ greatly in configuration, firmware, key storage, protocol, and recovery workflow. Verify on the actual system and against the applicable standard.

### 7.1. Valid OTP, Compromised Login Session

Short-lived, single-use OTPs mitigate some replay styles, yet an attacker can place a fake site in front of the real service, capture the OTP **the moment the user types it**, and submit it before expiration. This is **adversary-in-the-middle (AiTM)** or real-time relay.

Accordingly, **OTP is not a phishing-resistant authenticator under NIST SP 800-63B-4**. Adding more OTP digits or moving from SMS to TOTP does not create protocol binding between the response and the exact site/service the user intended to reach.

### 7.2. Where Does FIDO2/WebAuthn Make the Difference?

WebAuthn/FIDO uses a **challenge signed by a private key**. The verification protocol binds to the service name (*verifier-name binding*, typically via RP ID/origin), so a phishing page on a different domain cannot simply capture and reuse a valid authentication response for the real service name.

This phishing resistance **does not come from a nicer-looking confirm button**, but from the cryptographic protocol and binding to the genuine verifier. Still, WebAuthn does not automatically stop endpoint malware, misconfigured permissions, social engineering in recovery, or an attacker controlling a post-login session.

### 7.3. Same Phone: Can Be MFA, Yet Risk Is Concentrated

A common scenario is signing in on a phone and receiving TOTP or push on that same phone. **You cannot automatically conclude "not MFA" merely because it is the same device**; if the authenticator and activation factor meet standards, two factors can still exist.

Under a threat model, however, **OS compromise, key access, malicious apps, and sync accounts** represent common failure paths. For high-risk populations, prefer hardware-protected cryptographic keys or separate devices, verify user intent, and enforce protections when replacing authenticators.

## 8. Account Recovery and Factor Changes: Weaknesses That Can Downgrade the Whole System

A strong login authentication method will not deliver corresponding overall assurance if a user or attacker can **bypass** it via weak recovery.

```mermaid
flowchart TD
  A[Primary login with phishing-resistant key] --> B{No authenticator available?}
  B -->|No| C[Strong authenticated session]
  B -->|Yes| D[Recovery workflow]
  D --> E{Needs only compromised email/SMS?}
  E -->|Yes| F[Bypass path weakens account protection]
  E -->|No| G[Risk-appropriate verification and approval]
  G --> H[Revoke old device and enroll new one securely]
```

Mandatory checks in MFA design:

1. **Initial enrollment:** who verifies the enrollee owns the authenticator and binds it to the right account? Can someone holding a hijacked session add their own authenticator?
2. **Enrolling a second device:** must use an already-enrolled factor or sufficiently strong step-up; alert the account owner via an appropriate independent channel.
3. **Lost or broken device:** prepare secure backup authenticators/recovery methods, avoiding turning customer support into a way to strip all factors.
4. **Changing phone number/email:** treat as a sensitive action because it can alter recovery paths, not merely edit a profile.
5. **Revocation:** authorized users/staff must be able to remove lost authenticators, terminate suspicious sessions, and monitor newly added devices.
6. **Exception recovery:** high-value accounts need evidence-backed workflows, monitoring, appropriate approvals, and appeal/dispute paths; records must respect privacy.

**Decision rule:** recovery paths should never be easier to exploit than the login they replace. If fallback is password + SMS while primary login uses a phishing-resistant key, attackers can **deliberately choose the weaker path**. Treat fallback options as part of **actual assurance**, not a minor convenience feature.

## 9. Selecting AAL per User Group and Transaction

Not every screen in the same system carries the same consequence. A user reading a free article, a user viewing invoices, a support agent, and a global administrator hold vastly different privileges.

| Hypothetical Group / Transaction | Impact on Impersonation | Reference Starting AAL | Practical Considerations |
|---|---|---|---|
| Guest reading public content | Low or no login needed | May need **no authentication**; if low-risk account exists, consider AAL1 | Avoid unnecessary data collection; offer MFA if accounts exist |
| User viewing personal profile / invoices | Moderate depending on data and obligations | Often consider AAL2 | Appropriate two-factor method, **with phishing-resistant option**, protect recovery |
| User changing payout method | Can be financially high | May need higher AAL or step-up + transaction controls | Phishing-resistant, reauth, beneficiary-change controls |
| Support agent replacing another user's authenticator | High because it can enable account takeover | Consider AAL3 per impact assessment or corresponding high-risk policy | Least privilege, audit, limit overrides, approvals, and monitoring |
| System administrator with broad impact | High | AAL3 as starting point under NIST high-impact mapping | Qualified authenticators, well-protected admin devices, least privilege |
| Service with machine-to-machine API tokens only | Not a human-entered MFA problem | Human user AAL does not map mechanically to every workload identity | Dedicated workload authentication design, key, identity, and authorization management |

The options in the table are **risk-analysis illustrations**, not a statement that all support accounts are legally required to use AAL3. Formal baselines still depend on sector, regulations, contractual obligations, and approved impact assessments.

### 9.1. Separate Login from Sensitive Actions

A user may sign in at AAL2 for everyday tasks, yet when **changing recovery email, adding a new key, bulk-exporting data, or granting admin roles**, require a stronger check called **step-up authentication**.

Example:

```text
Sign in for routine information viewing
   → Session holds appropriate assurance level
   → User requests changing payout account
   → Check context, session age, and current assurance level
   → If insufficient: perform additional authentication step meeting requirements
   → Verify permissions/approvals and transaction details
   → Only then approve the change
```

**Merely prompting another OTP code does not raise a session to AAL3.** Step-up increases assurance only when **the entire supplemental method and resulting session** satisfy the higher level's requirements. AAL3 is not formed from password + TOTP + SMS if non-exportable keys and mandatory phishing resistance are absent.

## 10. Transactions, Sessions, and Re-Authentication Timing

A session may remain active for hours after a strong login. Meanwhile, session hijacking, shared devices, cookie theft, or privilege changes can make the initial authentication decision insufficient.

Under NIST SP 800-63B-4, re-authentication lifetimes are guided by AAL, with details subject to the normative document:

| Level | Notable Re-Authentication Limits / Timing |
|---|---|
| AAL1 | Must have an overall session timeout; **recommended** max ~30 days; inactivity timeout may not be required |
| AAL2 | **Recommended** overall max 24 hours, inactivity max 1 hour; rules specify re-auth methods when only inactivity expires |
| AAL3 | **Mandatory** overall max 12 hours; **recommended** inactivity max 15 minutes; re-auth must meet corresponding AAL3 requirements |

These are not values to copy blindly into every product. High-risk services may set shorter limits; balance security, accessibility, and operational feasibility. Signals like a new IP, unfamiliar device, long-lived session, or high-value action may trigger re-checks, yet **risk signals do not replace authentication factors** and do not automatically raise AAL.

A high-value transaction may also require **transaction authorization**: the user explicitly knows the exact action being approved, such as amount and recipient. Successful identity authentication alone does not prove the user approved the **exact details** of a transaction if malware altered the payload after sign-in.

## 11. High-Value Accounts: A Worked Threat Model Example

Suppose an organization operates an admin portal used to grant privileges to others and view customer data. The analysis team defines:

| Item | Illustrative Value |
|---|---|
| Assets | Account admin privileges and customer data |
| Actors | Internal admins, attackers with leaked passwords, sophisticated phishers |
| Primary attack paths | Phishing/AiTM, device compromise, tricking helpdesk to reset factor, session theft |
| Assumed consequences | Unauthorized privilege grants and widespread data access |
| Impact level | **High** per assessed internal process |
| Starting AAL | **AAL3** per NIST DIRM high-impact mapping |

### 11.1. Proposed Controls

To genuinely achieve AAL3, verify a cryptographic authenticator **with non-exportable private keys**, hardware protection, phishing resistance, appropriate activation/independent factors, and other technical/normative requirements. Evaluate vendor evidence and operational feasibility. Simultaneously:

- Use controlled, patched, and monitored admin workstations; do not assume a security key is immune to post-login malware.
- Scope admin privileges by need, require approvals for broad-impact changes, and record audit logs.
- Block SMS fallback or overly easy recovery paths for admins.
- Enroll backup methods at commensurate assurance; verify identity and authorization during key revocation/replacement.
- Design session limits and re-authentication steps for sensitive actions.

### 11.2. Why Not Choose Password + TOTP + SMS?

Three elements appearing in the UI do not satisfy AAL3 requirements. Manually entered OTPs are vulnerable to phishing/relay; SMS and TOTP can both be affected by a compromised phone/device; and this method fails to provide **non-exportable cryptographic keys** required for AAL3. Adding a weakly independent factor increases user friction without blocking the primary attack vector.

### 11.3. When the Organization Cannot Yet Deploy AAL3

Do not claim "AAL3 compliant" merely by using an unvetted FIDO key. If budgets, provisioning, or accessibility create barriers, **document the gap**, select an interim option backed by authorized risk assessment, compensating controls, and an upgrade roadmap. Time-bound accepted risk **does not turn a lower-tier method into an AAL3-compliant one**.

## 12. General Consumer Users: Balancing Assurance, Cost, and Accessibility

Suppose a service provides user accounts holding transaction histories and contact details. Some users lack smartphones, some use shared devices, and some experience difficulty with biometrics or hardware keys.

An initial assessment for a user group with **moderate impact** leads to AAL2 under the NIST process. In practical rollout, policy should:

1. **Provide a phishing-resistant option** such as appropriate WebAuthn/passkeys, explain benefits, and support simple enrollment.
2. Consider other AAL2-eligible options per the applicable framework, recognizing phishing limits and options for users with varying constraints.
3. Have a pre-designed **secure backup method**; avoid opening an easily hijacked email reset path as the only alternative.
4. Avoid forcing users to submit biometric data to servers unnecessarily; prefer **local** activation checks when appropriate.
5. Monitor enrollment rates, lockouts, and fraud; check whether specific user groups are disproportionately impacted.

**Strong MFA that blocks legitimate users from accessing their accounts** also creates risk impact. The goal is not uncontrolled lowering of AAL, but designing **multiple sufficiently assured methods**, backup devices, support workflows, and transparent user experiences.

### 12.1. Privacy and Accessibility

Some login risk engines collect location, device attributes, or behavior. Such data can be sensitive, biased, or discriminatory across groups. You need a **processing basis, defined purpose, retention limit, and recourse when signals misread**. Users have a right to dispute/recover from erroneous denials.

Do not treat users without smartphones or unable to use fingerprint sensors as insecure. While maintaining the required AAL, consider **PIN-protected security keys**, accessible authenticators, or vetted alternative workflows.

## 13. Repeatable Risk-Based Decision Workflow

```mermaid
flowchart TD
  A[Is authentication needed?] -->|No| B[Allow unauthenticated access if appropriate]
  A -->|Yes| C[Segment roles and transactions]
  C --> D[Assess impact of impersonation]
  D --> E{Initial impact?}
  E -->|Low| F[Starting AAL1]
  E -->|Moderate| G[Starting AAL2]
  E -->|High| H[Starting AAL3]
  F --> I[Threat model: phishing, malware, session, recovery]
  G --> I
  H --> I
  I --> J[Select compliant methods and verify independent factors]
  J --> K[Design enrollment, recovery, step-up, sessions]
  K --> L[Verify technical controls, usability, privacy, audit]
  L --> M{Residual risk acceptable?}
  M -->|No| N[Strengthen controls or change design]
  N --> I
  M -->|Yes| O[Document decision, roll out, and monitor]
```

To apply the diagram, use a short checklist of questions:

- Which privilege group does the user belong to? What could an errant authentication do?
- Is the likeliest attack vector phishing, credential reuse, SIM swap, malware, helpdesk, or session theft?
- Are two factors **genuinely distinct in category**? Do they share single points of failure across device, seed, email, phone number, or recovery?
- Is the protocol bound to the genuine verifier / phishing-resistant? Does it resist replay and prove user intent when needed?
- Do users have sufficiently assured backups? Who can remove/change MFA?
- Can an old session execute a dangerous action without reauth?
- Which legal/contractual obligations apply and what standards-compliance evidence exists?

Quantifying risk—if an organization needs to—can use **likelihood × consequence** scores, though this is an **organization-defined triage model**, not a NIST formula for self-certifying AAL. Low impact does not make phishing vanish; high impact demands checking AAL3 requirements and accompanying controls.

## 14. Template for Documenting Assurance Decisions

A sound decision requires evidence and an owner, rather than the phrase "MFA enabled." A template for security governance documentation:

| Field to Record | Illustrative Entry |
|---|---|
| Service and scope | Customer account administration portal |
| User population | Staff authorized to assign roles |
| Highest-risk transaction | Granting new admin roles, exporting data |
| Impact level | High, with documented assessment |
| Priority threats | Phishing/AiTM, authenticator swap, session theft |
| Initial AAL | AAL3 per high-impact mapping |
| Planned method | Cryptographic authenticator with non-exportable keys, phishing-resistant, suitable activation factor |
| Evidence | Standards-conformance review of solution, test records, and vendor documentation |
| Recovery / backup | Backup keys and controlled factor-replacement workflow |
| Supporting controls | Managed admin workstations, least privilege, monitoring, step-up, and approvals |
| Residual risk | Session hijacking and support-process errors remain managed risks |
| Owner, review cadence | Responsible owner and re-evaluation date |

For other services, rows must be **analyzed separately**; do not copy an AAL3 decision merely because a template selected it. Documentation should also state exceptions or accessibility limits and remediation plans if full rollout is incomplete.

## 15. Common Erroneous Decisions

| Inaccurate Statement | Why It Is Wrong | Better Phrasing / Design |
|---|---|---|
| "Two input screens equal MFA" | Both screens may belong to a single factor | Identify genuinely independent factors |
| "Password + security question = AAL2" | Both are knowledge | Do not call it MFA; use an appropriate possession/cryptographic authenticator |
| "30-second OTP is phishing-resistant" | AiTM can relay it within seconds | Select a phishing-resistant protocol bound to the verifier |
| "Any passkey is AAL3" | Syncable keys are exportable; AAL3 requirements are stricter | Check key origin, user verification, hardware, and normative requirements |
| "Hardware keys mean recovery needs no protection" | Weak helpdesk resets create a bypass path | Assess recovery at commensurate risk |
| "Phone fingerprint automatically equals two factors" | Biometrics alone are not a complete authenticator | Check physical authenticator and key activation mechanism |
| "Same phone means not MFA" | A multi-factor authenticator can hold two factors in one device | Distinguish factors from common failure points; check threat model |
| "Logged in with MFA so cookies cannot be hijacked" | Session tokens are a separate target | Protect sessions, reauth, and monitor anomalies |
| "AAL2 requires WebAuthn on every login for all users" | NIST 2025 requires **offering** a phishing-resistant option; specific mandates apply to certain groups | Cite exact normative requirement and organizational policy |
| "Higher AAL always suits everyone" | Cost, usability, accessibility, and recovery flows can introduce new risks | Choose by threat model, minimum assurance, and residual risk review |

## 16. Practical Exercises and Self-Assessment Questions

### Exercise 1 — Identifying Factor Categories

A login portal asks for a password, the question "elementary school name," and then a user-chosen PIN. The system claims three factors. Determine the true number of **factor families** and propose a distinct authenticator type to improve it.

**Guidance answer:** all three steps are **knowledge**; they do not constitute MFA. Consider a possession-based cryptographic authenticator, such as WebAuthn with an appropriate activation mechanism, plus enrollment/recovery protection.

### Exercise 2 — Phishing Defeats OTP

A user has password + TOTP. A phishing site captures the password, asks for the TOTP code, and immediately relays it to the real site. Explain why a one-time code can still be exploited, and which property of WebAuthn prevents a site with a different service name from obtaining a valid response for the real site.

**Guidance answer:** OTP binds to time/secret rather than the **genuine verifier/session**. WebAuthn uses a challenge and verifies service name/origin/RP ID, preventing a phishing site on another domain from simply relaying authenticator output like an OTP.

### Exercise 3 — One Phone or Two Devices?

A user signs in and approves MFA via an app on the same phone. A colleague concludes "that is definitely not two factors." Distinguish **device count** from **two factors**, then identify shared failure modes the threat model should inspect.

**Answer:** you cannot conclude solely from device count. Examine user verification, keys/OTPs, and authenticators; shared OS, malware, cloud backups, recovery, and device loss can reduce independence.

### Exercise 4 — Selecting AAL for Three Roles

A service has three roles: public content reader, customer viewing personal contact details, and administrator able to delete and export everyone's data. Define consequences, impact levels, and **starting AAL** per role; propose at least two supporting controls for the admin role.

**Guidance answer:** public content may require no authentication; customer accounts with personal data warrant moderate-impact/AAL2 assessment depending on context; broad admin privileges can carry high impact / starting AAL3. Add least privilege, managed admin devices, strong recovery, step-up/approvals, session protection, and auditing.

### Exercise 5 — Weak Recovery Undermines Assurance

A primary account uses a hardware FIDO2 key, yet helpdesk can remove the key upon receiving a plain email. Describe the attack path, solutions for verifying authenticator replacement requests, and user notification measures.

**Answer:** attacker compromises or spoofs email → asks helpdesk to reset → enrolls attacker's own key. Require independent verification, restrict helpdesk powers, enforce approvals/audit logging for high-value accounts, notify via appropriate channels, and provide dispute/revocation mechanisms.

### Exercise 6 — Distinguishing AAL2 and AAL3

An app offers password + TOTP and a passkey option synced across multiple devices. It advertises "AAL3 because passkeys." Which properties must be checked before accepting that claim?

**Answer:** AAL3 requires non-exportable private keys, hardware/isolated environment protection, phishing resistance, two valid factors, authentication intent, and other normative requirements. Syncable passkeys have exportable keys and are **not eligible for AAL3** under NIST 2025. Offering passkeys does not automatically certify an entire service's AAL.

### Exercise 7 — Session Risk and Step-Up

A user signs in with a strong key in the morning; in the afternoon, their session cookie is stolen. The attacker requests changing the recovery email. Explain why login-time MFA is not enough and propose checks for the email-change action.

**Answer:** a hijacked cookie can be abused after authentication. Protect sessions, require independent reauth/step-up when changing email, verify intent, and notify of changes; do not trust an unexpired session alone.

## 17. Pre-Deployment MFA Decision Checklist

- [ ] Identified the service, user roles, assets, and privileges of each group.
- [ ] Assessed impact if an imposter logs in successfully; did not average impacts to hide severe consequences.
- [ ] Selected a **starting** AAL and documented the rationale and applicable legal/policy obligations.
- [ ] Threat model covers phishing/AiTM, credential stuffing, malware, SIM swap, helpdesk, recovery, and session theft.
- [ ] Authentication factors span distinct **factor families**; analyzed shared dependencies across device, seed, accounts, admin rights, and recovery.
- [ ] If selecting AAL2 under NIST 2025, the verifier **offers a phishing-resistant option** and meets all other AAL2 requirements.
- [ ] If selecting AAL3, the actual authenticator enforces non-exportable private keys, hardware protection, phishing resistance, and necessary normative conditions.
- [ ] Did not conflate IAL, AAL, and FAL; reviewed full privileges and login sessions.
- [ ] Enrollment, backup, recovery, and factor replacement/revocation flows are protected commensurately with risk.
- [ ] Session lifetimes, reauthentication, step-up, and transaction authorization match the protected data/actions.
- [ ] Assessed accessibility, privacy, and impact on users without smartphones or unable to use biometrics.
- [ ] Have detection, response, and alerting workflows when an authenticator/device/session is compromised.
- [ ] Decisions and exceptions are documented with an owner and a review schedule aligned with live threats.

## 18. Core Knowledge Summary

**Do not choose MFA by counting buttons users press.** Assess the consequences of account takeover, the nature of each factor, whether a single incident defeats multiple factors, phishing resistance, and all bypass paths through enrollment, recovery, and sessions. NIST SP 800-63-4 provides a method to select an **initial AAL by impact**: low → AAL1, moderate → AAL2, high → AAL3; the final decision requires risk assessment, adherence to relevant technical requirements, and documented supporting controls.

The goal is not "always the most factors," but **sufficient assurance for real-world threats and consequences**, using methods with appropriate independence, lifecycle protection for authenticators, and sustainable usability.

## References

- [NIST SP 800-63-4 — Digital Identity Guidelines (July 2025 final)](https://pages.nist.gov/800-63-4/sp800-63.html): Digital Identity Risk Management process, determining impact, selecting initial IAL/AAL/FAL, and tailoring decisions.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authentication, authenticator, lifecycle management, and session requirements across AALs.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1/AAL2/AAL3 requirements, phishing resistance, replay resistance, authentication intent, and key exportability.
- [NIST SP 800-63-4 — Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/): five-step process to evaluate and document assurance levels.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): biometric limits, authenticator categories, non-exportable keys, and technical requirements.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): factor classification, preventing MFA bypass, recovery, enrollment, and authenticator replacement.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): public-key credential protocol, RP ID/origin, and basis for phishing resistance.
- [CISA — Phishing-Resistant MFA](https://www.cisa.gov/resources-tools/resources/implementing-phishing-resistant-mfa): guidance on deploying phishing-resistant authentication and managing account risk.
