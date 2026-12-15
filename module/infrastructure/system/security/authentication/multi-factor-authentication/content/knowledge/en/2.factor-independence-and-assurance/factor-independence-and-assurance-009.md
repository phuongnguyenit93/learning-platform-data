# Authentication Assurance Levels (AAL) and Mapping Security Requirements

> **Chapter:** Factor Independence and Assurance  
> **Scope:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — understanding the nature of multi-factor authentication (MFA), factor types, and authentication process assurance. Content covers **general information security**, independent of any specific programming language, platform, or vendor.

## 1. Problem: "MFA Enabled" Is Insufficient to Judge Trustworthiness

An organization faces three scenarios:

- A customer views non-sensitive display preferences in an account.
- An employee views records containing personal data and updates contact details.
- An administrator holds permissions to re-issue accounts, alter policies, and access sensitive data for many people.

All three apps may display "MFA enabled," yet **the consequences when an attacker signs in as the wrong person** differ starkly. Moreover, "MFA" might mean password + SMS OTP, password + TOTP, a personal-device passkey with user verification, or a hardware security key with a non-exportable private key. Those methods do not share the same resistance to phishing, replay attacks, phone-number hijacking, or key theft.

Therefore, ask a sharper question:

> **What assurance level did the completed authentication achieve, does it match the risk of the requested action, and is there any bypass path lowering that assurance?**

NIST terms this **Authenticator Assurance Level (AAL)**. This lesson uses **NIST SP 800-63B-4, final July 2025 edition**, alongside risk management in NIST SP 800-63-4. It is a widely used technical reference framework; mandatory applicability of NIST depends on organization and regulatory regime. An enterprise outside U.S. federal scope may adopt it as a design benchmark without assuming every `SHALL` clause is a statutory obligation.

### Learning Objectives

After this lesson, you will:

1. Explain how AAL evaluates the **quality of the authentication process**, not a method's reputation or UI step count.
2. Distinguish AAL1, AAL2, and AAL3 across factor requirements, cryptography, phishing resistance, replay resistance, and key properties.
3. Identify **two genuinely independent factors** instead of merely counting two input fields.
4. Evaluate TOTP, SMS, push notifications, synced passkeys, and hardware security keys in real-world contexts.
5. Distinguish AAL from IAL (identity proofing assurance) and FAL (federation assurance).
6. Map AAL to account-compromise harm, authorization, and transaction types.
7. Establish acceptance criteria, fallback methods, recovery workflows, and tests to avoid downgrading authentication.
8. Present evidence-backed evaluation conclusions instead of merely attaching an "MFA enabled" label.

## 2. Concepts to Separate Before Selecting an AAL

### 2.1. Authentication, Identity, and Authorization Are Three Separate Questions

| Concept | Question It Answers | Examples |
|---|---|---|
| **Identity proofing (IAL)** | What initial confidence exists that the registrant matches the claimed real-world identity? | Verifying ID documents and records when opening an account |
| **Authentication (AAL)** | During **this access event**, did the requester prove control of the authenticator bound to the account at the required confidence? | Password + TOTP or passkey with user verification |
| **Federation (FAL)** | Can the relying service trust authentication info transferred from an identity provider over a federation link? | App accepts cryptographically protected assertion from IdP |
| **Authorization** | What is the authenticated account allowed to do? | Users may view only their own data; admins may approve operations |

Someone can **authenticate at AAL3** yet still be denied transaction approval by authorization policy. Conversely, a high-privilege admin account logging in with only a password does not gain high AAL simply because its privileges are high.

**AAL does not replace IAL or FAL.** Very strong login does not prove legal identity at registration was genuine; a secure federated assertion does not automatically supply a second authentication factor.

### 2.2. Assurance Attaches to the Authentication Event, Not Permanently to an Account Label

An account may have an AAL3-eligible hardware key registered, yet **the session just created** used only a password. You cannot label that session AAL3 simply because the account "supports a strong key."

When assessing, separate:

- **Registered capabilities:** which authenticators does the account hold?
- **Actual method used:** what evidence did the verifier validate during sign-in?
- **Technical conditions:** is the key protected as required; does the protocol resist phishing, resist replay, and prove authentication intent?
- **Session state:** when did authentication occur, and is re-authentication or step-up needed for a new action?
- **Fallback paths:** does a weaker path allow accessing the same resource?

That is why testing must inspect **authentication events/sessions**, not merely check "MFA = ON" in a profile.

### 2.3. Vocabulary

- **Claimant:** party claiming to be the account owner.
- **Authenticator:** medium/secret used to prove control of an account, e.g., password, OTP generator app, or security key.
- **Verifier:** component validating authentication evidence.
- **Relying Party (RP):** service relying on authentication outcomes to make access decisions.
- **Credential Service Provider (CSP):** entity managing accounts/authenticator registration in the NIST model.
- **Authentication intent:** evidence showing the user actively participated in authentication rather than being triggered silently.
- **Phishing resistance:** protocol preventing an impersonated verifier from capturing secrets or valid outputs usable to log in, without relying solely on users spotting fake sites.

## 3. Factor Independence: Foundational Condition for AAL2

Three common factor categories:

| Category | Meaning | Examples |
|---|---|---|
| **Something you know** | What the user knows | Password, independent PIN used for authentication |
| **Something you have** | What the user possesses/controls | Cryptographic key, OTP authenticator, out-of-band device |
| **Something you are** | Biometric characteristics | Fingerprint, face used to activate a qualifying authenticator |

**Counting two interactions does not equal two factors.** Password and security question are both knowledge; two codes sent to the same mailbox may depend on the same session; two apps on the same device can both fall if that device is compromised.

### 3.1. Easily Confused Configurations

| Configuration | Two Independent Factors? | Explanation |
|---|---|---|
| Password + "First pet's name?" | **No** | Same knowledge category; questions are easily guessed |
| Two different passwords | **No** | Still two knowledge secrets |
| Password + TOTP from properly bound authenticator app | **Can be** | One knowledge and one possession factor; must protect seed and enrollment |
| Password + SMS OTP | **Can be** in compliant configs, yet weaker | PSTN is a restricted authenticator; carries SIM swap and port-out risks |
| Device-unlock PIN + code from app requiring no separate activation | **Cannot conclude from two screens alone** | Must check whether PIN genuinely acts as authenticator activation factor |
| Security key + confirmation touch | **Insufficient to conclude multi-factor** | Touch proves presence/intent, not necessarily a second factor |
| Cryptographic key + PIN/biometric verification to use key | **Can be a multi-factor cryptographic authenticator** | Must verify protocol, user verification, and key properties |

**A single biometric factor alone is not recognized by NIST SP 800-63B-4 as a standalone authenticator.** It is used together with a physical authenticator or as an activation factor for a cryptographic device. This differs from merely seeing a "Face ID" button in the UI.

### 3.2. Category Independence Alone Is Not Enough Against Attacks

A system may use two factor categories yet still have **shared dependencies**:

- Password and TOTP seed stored in the same compromised password manager.
- Both password reset and adding a new MFA device approved solely via email.
- Device receiving push notifications is itself controlled by malware.
- Support desk disables MFA after asking only public personal details.
- Browser session stolen after strong authentication; attacker need not repeat both factors.

Evaluating AAL therefore must combine **protocol requirements** with **device lifecycle, account binding, recovery, sessions, and threat model**.

## 4. AAL1: Basic Assurance

Under NIST SP 800-63B-4, **AAL1** provides basic confidence that the claimant controls an authenticator bound to the account. AAL1 **permits single-factor or multi-factor authentication**. Enabling MFA is encouraged, yet not a minimum condition for AAL1.

Possible AAL1 examples:

- Logging in with a password meeting relevant policy.
- Using a single-factor OTP authenticator under an appropriate protocol.
- Using a single-factor cryptographic authenticator.
- Stronger MFA configurations can also satisfy AAL1 minimums.

Practical conditions also include **secure authentication protocols and protected transport channels**, not merely a login page with a password field.

**AAL1 does not mean "no security needed."** For passwords, online guessing protection, weak/breached password checks, protected storage, and related standard rules still apply. AAL1 only specifies that **two distinct factor categories are not mandated** as in AAL2.

### 4.1. What Risk Levels Fit?

Illustrative reasoning examples **only, not a mandatory NIST mapping table**:

- Viewing non-sensitive data, low-impact personal preferences.
- Demo accounts holding no access to sensitive data.
- Features causing low harm if someone impersonates the account owner.

If that same account also accesses personal data, withdraws funds, or modifies permissions, **assess sensitive functions separately** rather than letting the low risk of an initial screen cover the whole system.

## 5. AAL2: Two Distinct Categories and Trustworthy Verification

**AAL2** requires the claimant to prove possession/control of **two distinct authentication factors** through a secure protocol. Two main deployment approaches:

1. **One multi-factor authenticator:** a cryptographic device requiring PIN or biometrics to activate the key during **that authentication event**.
2. **Combining two single-factor authenticators:** e.g., password + single-factor TOTP, or password + single-factor cryptographic authenticator, when meeting all technical standard requirements.

### 5.1. Commonly Missed Requirements

Beyond factor count, AAL2 requires:

- **Approved cryptography** and an authenticated, protected channel.
- **Replay resistance** for at least one authenticator per specific rules.
- **Must offer at least one phishing-resistant option** to users under NIST SP 800-63B-4; encouraging its use is recommended.
- **Authentication intent** recommended for at least one authenticator.
- Authenticator lifecycle, throttling, recovery, and session management per relevant clauses.

**Critical distinction:** the standard requires **offering a phishing-resistant option at AAL2**, without saying every AAL2 login in all contexts must use a phishing-resistant method. Personnel, contractors, and partners accessing U.S. federal systems face stricter mandates requiring phishing-resistant authentication. Other organizations should establish tailored rules based on risk and obligations.

### 5.2. Password + TOTP Can Qualify for AAL2 Yet Lacks Phishing Resistance

A user enters a password, then a 6-digit TOTP code from an app. If method, seed, verifier, throttling, replay handling, account binding, and channel are sound, that setup **can meet AAL2**.

Yet an impersonated website can immediately prompt the user for the TOTP code and relay it into a genuine login session. **Manually typed OTPs have no cryptographic binding to a specific site/session**, and therefore **are not considered phishing-resistant**.

Thus distinguish:

> **Achieving AAL2** does not equal **phishing resistance**.

### 5.3. SMS and Voice OTP: Restricted Option, Not a Default High Bar

NIST classifies out-of-band over the public switched telephone network (**PSTN**, covering SMS/voice) as a **restricted authenticator**. When accepted, organizations must assess and accept the risk, provide alternatives, and monitor indicators such as SIM swap / number porting.

In compliant deployments, password + SMS OTP **can** serve at AAL2. Still, do not rank it equal to phishing-resistant cryptographic keys in defensive quality.

**Email OTP is not accepted by NIST SP 800-63B-4 as an out-of-band authenticator** for login under this definition. Codes sent to confirm email addresses or recover accounts are distinct functional cases; never cite "email codes" to claim AAL2.

## 6. AAL3: Mandatory Phishing Resistance and Non-Exportable Private Keys

**AAL3** targets very high assurance. Beyond requiring two factors, NIST SP 800-63B-4 mandates a **cryptographic authenticator**:

- Uses public-key cryptography.
- Holds a **non-exportable private key**.
- Protects the key **within an isolated hardware environment** per standard requirements.
- Provides **phishing resistance**, replay resistance, and authentication intent.
- Is activated by a second factor or paired with password/biometric comparison in allowed combinations.

Two primary combination models:

1. **Multi-factor cryptographic authenticator** meeting all conditions above.
2. **Single-factor cryptographic authenticator** meeting corresponding cryptographic requirements **paired with** a password or biometric comparison.

Detailed cryptographic, key, and device validation rules must be verified against NIST and related standards; **never assign AAL3 just because a product is marketed as a "hardware key."**

### 6.1. Why Do Non-Exportable Keys Matter?

If a private key can be copied to a sync service or another device, anyone hijacking the sync/recovery mechanism gains access to the key, changing the device-possession model.

NIST SP 800-63B-4 allows **syncable authenticators** under specific conditions at **AAL2**, yet **forbids them at AAL3** because syncing requires key export/cloning. A passkey using WebAuthn can be phishing-resistant yet **fails AAL3** if its private key can be synced.

### 6.2. Example AAL3 Candidate

A hardware cryptographic key with a non-exportable private key, hardware protection, signing challenges only for the genuine RP, requiring active user confirmation, and featuring protocol-enforced PIN/biometric activation is a **candidate** for AAL3 evaluation.

Formal conclusions still require **evidence** of key properties, validation, binding, sessions, and verifier configuration. "Uses FIDO2" or "has fingerprint" **is insufficient** without verifying how the device and verifier actually behave.

### 6.3. Stricter Session Conditions

Under NIST SP 800-63B-4, AAL3 imposes tighter re-authentication limits than AAL2: **overall timeout at most 12 hours** and **inactivity timeout recommended at most 15 minutes**. When re-authenticating at AAL3, the standard requires maintaining the same assurance level as initial login.

This is a **re-authentication/session policy**, not merely browser token lifetime. Applications must inspect session behavior and how authentication outcomes pass to RPs under SSO.

## 7. Comparing AAL1, AAL2, and AAL3 Side by Side

| Criterion | AAL1 | AAL2 | AAL3 |
|---|---|---|---|
| **Goal** | Basic confidence | High confidence | Very high confidence |
| **Minimum factor categories** | Single permitted | Two distinct categories | Two distinct categories |
| **Method type** | One or more qualifying factors | MFA authenticator or allowed pair of single-factor authenticators | Strong crypto with non-exportable private key and added factor |
| **Phishing resistance** | Not required | Must **offer option**; recommended | **Mandatory** |
| **Replay resistance** | Not required at high-level summary | Mandatory | Mandatory |
| **Authentication intent** | Not required at high-level summary | Recommended | Mandatory |
| **Exportable private key** | May be permitted | May be permitted conditionally | **Prohibited** |
| **Synced passkeys** | Usable if suitable | Can reach AAL2 when conditions met | Fails AAL3 due to non-exportability rule |
| **Examples to evaluate** | Password alone | Password + TOTP; passkey with UV | Qualifying non-exportable hardware authenticator |
| **Reauthentication — overall** | Recommended ≤ 30 days | Recommended ≤ 24 hours | **Mandatory** ≤ 12 hours |
| **Inactivity timeout** | Not separately required at AAL1 | Recommended ≤ 1 hour | Recommended ≤ 15 minutes |

**Note:** summary table; does not replace NIST clauses. A method name alone never confirms compliance with all verifier, authenticator, enrollment/recovery, session, and cryptographic requirements. For U.S. federal systems, also check FIPS 140 validations and agency-specific mandates.

## 8. Common MFA Methods: What to Conclude—and What Not To

| Method | Security Properties | What Must Not Be Auto-Inferred |
|---|---|---|
| Password | Knowledge; not phishing-resistant | "Strong password achieves AAL2" |
| Password + security question | Two knowledge challenges | "Two steps = two factors" |
| Password + SMS OTP | Can be two factor categories; PSTN restricted | "Phishing-resistant" or "always standard for sensitive data" |
| Password + TOTP | Can suit AAL2 when fully controlled | "Impossible to relay via phishing" |
| Password + standard push | Can be two factor categories, depending on OOB design | "Tapping Approve definitively proves intent" |
| Push with number matching / anti-fatigue | Reduces certain accidental approvals | "Automatically meets NIST phishing resistance" |
| Passkey/WebAuthn with valid UV | Public-key crypto, RP-bound, can be multi-factor | "Every passkey achieves AAL3" |
| Passkey/WebAuthn without UV | Can be single-factor cryptographic authenticator | "Presence on device replaces second factor" |
| Syncable passkey with UV | Can reach AAL2 when sync and auth rules are met | "Synced key still satisfies AAL3 non-exportability" |
| Non-exportable hardware key, full UV/activation and validation | Candidate for AAL3 | "Plugging in any USB security key equals AAL3" |

### 8.1. User Presence Differs from User Verification

In WebAuthn/FIDO:

- **User Presence (UP):** action showing the user is present and participating, e.g., touching a key.
- **User Verification (UV):** authenticator checked the user via PIN, biometrics, or another valid on-device mechanism.

**UP is not automatically a "knowledge" or "biometric" factor.** Touching a key with UP but no UV may prove only authenticator possession.

On the verifier side, **verify exact received flags and evidence** instead of assuming a UI PIN dialog implies two factors occurred. For syncable passkeys, NIST Appendix B specifies that without UV, the authenticator must be treated as a single-factor cryptographic authenticator in applicable contexts.

### 8.2. Phishing Resistance Does Not Stop All Attacks

WebAuthn/FIDO2 with proper RP ID/origin and challenge checks prevents using valid secrets/outputs at a spoofed verifier. Yet you must still defend against:

- Post-authentication session token hijacking.
- Endpoint malware controlling the browser.
- Social engineering against recovery and support channels.
- Unauthorized replacement of linked authenticators.
- Abuse of privileges on a legitimately logged-in account.

High AAL mitigates one critical layer; **it does not replace session protection, endpoint defense, and authorization**.

## 9. Mapping AAL to Security Requirements: A Risk-Based Process

NIST SP 800-63-4 sets out **Digital Identity Risk Management (DIRM)**. Organizations using NIST as a reference can apply five steps:

1. **Describe the service:** which users, operations, data, and system dependencies exist.
2. **Assess initial impact:** if an imposter takes over an account, what harm befalls users, the organization, and stakeholders?
3. **Select initial assurance levels:** choose IAL, AAL, FAL suited to risk type and applicable regulations.
4. **Tailor with justification:** weigh residual risk, privacy, accessibility, usability, and compensating controls.
5. **Monitor and improve:** track real fraud, takeovers, login failures, recovery incidents, and shifting threats.

### 9.1. An Illustrative Mapping Matrix

The matrix below is an **organizational design example**, **not** a table dictating AAL for all apps under NIST.

| Resource / Action | Consequence of Impersonation | Starting Point for Evaluation | Additional Controls to Weigh |
|---|---|---|---|
| View public, unlinked content | Low | No login needed or AAL1 if accounts exist | Anti-abuse, session management |
| View personal data and edit profile | Moderate to high | AAL2 is a reasonable candidate | Privacy safeguards, change alerts |
| Change payout info or large withdrawals | High | Consider at least strong AAL2, phishing-resistant step-up; potentially AAL3 by risk | Transaction checks, limits, out-of-band confirmation per policy |
| Access large-scale sensitive data | High to very high | Consider AAL3 or justified equivalent policy | Authorization, monitoring, device management |
| Identity admin and MFA recovery actions | Very high | Consider AAL3 for specially privileged roles | Separation of duties, dual approval, auditing |
| Shared kiosk / public device | Depends on data | Set AAL by feature | Session termination, privacy, and accessibility protections |

**There is no universal rule that "all banking transactions require AAL3."** Sector laws, threat models, user populations, and overall architecture may dictate different policies. Every proposal must be substantiated by risk assessment and real requirements.

### 9.2. Assess Impact by Function, Never Average the Whole Application

A single account may include:

- Function A: reading non-sensitive announcements.
- Function B: viewing private records.
- Function C: transferring admin rights or altering recovery settings.

Averaging risk across the whole app risks setting AAL too low for C. Conversely, forcing AAL3 on every action A creates friction, excludes users, and adds cost with little benefit.

**Design per resource, role, action, and impact level**, while ensuring no alternative access path bypasses checks.

### 9.3. Decision Flow for an Access Request

~~~mermaid
flowchart TD
    A["User requests resource/action"] --> B["Identify role + impact if impersonated"]
    B --> C["Look up target AAL policy"]
    C --> D["Read evidence from actual authentication event"]
    D --> E{"Do current AAL and auth age qualify?"}
    E -->|Yes| F["Proceed to check authorization, device, session risk"]
    E -->|No| G["Require step-up with qualifying method"]
    G --> H{"Step-up succeeded without downgrade?"}
    H -->|Yes| F
    H -->|No| I["Deny or route to safe recovery flow"]
    F --> J["Allow/deny per permissions and transaction policy"]
~~~

This model expresses **policy logic**, not code; it can be implemented across diverse platforms. The key is inspecting **actual session state** and **permissions**, not merely a user flag "MFA enrolled."

## 10. Action-Based Step-Up and Session Management

**Step-up authentication** requires an additional sufficiently strong authentication event when a user moves from low-risk activity to high-risk activity.

Example:

1. User signs in to read announcements at AAL1.
2. When requesting to edit private data, the system requires proving two factors suitable for AAL2.
3. When attempting to replace an admin recovery key, the system enforces AAL3 per approved policy.
4. If the user cancels or fails, **the high-risk action is denied**, never falling back automatically to a weaker path.

**Do not implement step-up by prompting for the exact same password again** and treating it as another factor. Re-entering it may count as re-authentication at the current level, not a new factor category.

### 10.1. Timeouts and Re-Authentication Requirements

Under NIST SP 800-63B-4:

| Level | Overall Timeout | Inactivity Timeout | Notes |
|---|---|---|---|
| AAL1 | **SHOULD** not exceed 30 days | Optional; not separately required at this level | Needs periodic re-authentication mechanism |
| AAL2 | **SHOULD** not exceed 24 hours | **SHOULD** not exceed 1 hour | Some re-auth cases allow one factor with session secret |
| AAL3 | **SHALL** not exceed 12 hours | **SHOULD** not exceed 15 minutes | Re-auth must preserve full AAL3 requirements |

**SHALL** denotes a normative requirement; **SHOULD** denotes a strong recommendation in standard terminology. Internal policies may adopt shorter timeouts based on risk and usability.

A cookie/token that is still alive **does not automatically prove** the last strong authentication remains valid for high-risk actions. Track timestamp, method used, and re-authentication policies.

### 10.2. Authentication Outcomes in SSO/Federation

Under SSO, the RP usually does not observe PINs, biometrics, or private keys directly; it relies on outcomes from the IdP. Therefore verify:

- Which AAL policy the IdP enforced for the **actual** authentication event.
- That outcomes bind to the right user and pass via appropriately protected assertions/tokens.
- That authentication timestamp evidence is fresh enough for the requested action.
- That the RP never accepts stale logins or weaker methods.
- That values like `acr`, `amr`, and `auth_time` (where supported) are **interpreted per the IdP contract**, rather than guessing from a string `"mfa"`.

**FAL remains a separate assurance dimension.** An IdP may authenticate strongly while the RP mishandles assertions; or the federation protocol is tight while the IdP checked only one factor. Both dimensions must be verified.

## 11. Recovery and New Authenticator Enrollment: Where AAL Easily Downgrades

A strong primary login design can be negated by a secondary workflow:

~~~text
Primary login:
  hardware key + PIN + phishing-resistant challenge

Weak bypass:
  "Lost device?" → plain email → strip MFA → set new password

Result:
  The bypass path can dictate actual account protection.
~~~

This is an **anti-pattern**, not a recommended workflow.

### 11.1. Lifecycle Stages to Audit

| Stage | Risk | Audit Question |
|---|---|---|
| **Initial enrollment** | Adversary binds authenticator to victim's account | Who is permitted to bind, and how is control proven? |
| **Adding new device** | Moving account to attacker-controlled device | Is appropriate authentication required before binding? |
| **Lost device** | Support strips MFA too easily | Does recovery meet standards with verification and monitoring? |
| **Changing phone number** | SIM swap / number porting | Is changing numbers treated as replacing an authenticator and risk-assessed? |
| **Using recovery codes** | Leaked, reused, insecurely stored codes | How are codes issued, protected, usage-limited, and revoked? |
| **User support** | Social engineering support staff | Are approvals, logging, and tight RBAC enforced? |
| **Disabling MFA** | User/attacker removes protection layer | Are step-up, alerts, and waiting delays applied? |

You cannot evaluate AAL from the login screen alone. Inspect **both authenticator binding and recovery** against relevant clauses of NIST SP 800-63B-4.

### 11.2. Usability and Fairness Are Also Security Requirements

Requiring only a phone number excludes users lacking cellular reception or personal phones. Supporting only biometrics burdens users with disabilities or unable to perform that action.

Backup options **should not become insecure shortcuts**, yet must offer enough valid choices so real users are not pushed toward risky workarounds. That is why NIST DIRM weighs security, privacy, accessibility, and harms caused by identity mechanisms.

## 12. Case Studies: Selecting AAL Requirements by Harm Level

### 12.1. Case A — Personal Information Portal

**Data:** contact address, internal transaction history; no admin role-assignment rights.

**Risk:** personal data exposure and altering contact details leading to account takeover.

**Initial proposal:** AAL2 for viewing/editing private data; prioritize phishing-resistant WebAuthn/passkey with user verification, alongside a policy-compliant alternative method.

**Acceptance conditions:** when a session holds password only, sensitive sections must be blocked or stepped up; lost-device recovery must not re-issue the account via plain email alone. If TOTP is used, acknowledge it reduces stolen-password risk yet retains phishing-relay risk.

### 12.2. Case B — Internal Identity Administration Tool

**Data and rights:** issue/reset others' authenticators, strip second factors, alter account policies.

**Risk:** an imposter can hijack many accounts and trigger cascading impact.

**Initial proposal:** consider AAL3 for privileged roles; deploy cryptographic devices meeting non-exportability, phishing resistance, authentication intent, and other normative rules. Add separation of duties, dual approval, and audit logging.

**Acceptance conditions:** cannot be downgraded to AAL1/AAL2 through uncontrolled support or recovery functions; granting new privileges still passes through authorization and approvals.

**Note:** this is an **illustrative risk recommendation**, not a claim that NIST mandates AAL3 for every admin account worldwide.

### 12.3. Case C — Users Already Holding Synced Passkeys

**Configuration:** account signs in with passkeys using user verification; private keys can sync across devices.

**Conditional conclusion:** can satisfy AAL2 when aligned with NIST Appendix B and other requirements. Must not be self-labeled AAL3 because keys are exportable for syncing. If the app requires AAL3 for privileged actions, require another qualifying authenticator or block the action.

**Required evidence:** user verification status, RP binding, sync-fabric protections, recovery policy, relevant WebAuthn flags/attributes, and published authenticator properties.

### 12.4. Case D — Customers Who Only Have SMS

**Configuration:** password + SMS OTP, unstable cellular coverage, users struggle to access security keys.

**Assessment:** consider supporting AAL2 with restricted authenticators under permitted conditions and accepted risk assessment; never treat it as phishing-resistant. Must offer an alternative option and build a migration roadmap to stronger methods while preserving accessibility for the user group.

**Mistakes to avoid:** silently dropping MFA for struggling users, or claiming SMS can never meet any level in any context.

## 13. Documenting Requirements Mapping: From Policy to Evidence

An AAL review is never just a box saying "Compliant: Yes." Retain an auditable **control contract**:

| Record Field | Content to Document |
|---|---|
| Resource / action | Example: editing payout information |
| User population | Regular customers, staff, administrators |
| Impersonation harm | Data loss, financial loss, reputation, blast radius |
| Target AAL | Level chosen via risk assessment / regulations |
| Permitted authenticators | Policy-compliant combinations, noting exceptions |
| Authentication evidence | Factor categories actually used, timestamp, phishing resistance, replay resistance |
| Step-up / reauth policy | Which actions require re-authentication and lifetimes |
| Binding and recovery | Who can add/remove devices, recovery codes, and monitoring |
| Federation | IdP, assertions, claim semantics, IdP–RP contract |
| Supporting controls | Rate limiting, session management, device controls, RBAC, alerts |
| Exceptions and risk owner | Rationale, expiration, compensating controls, approver |
| Testing and results | Pass/fail tests, permitted logs, review date, accountable owner |

### 13.1. Natural-Language Policy Example

~~~text
Resource: Account admin-privilege modification operation

Target AAL: AAL3 (selected via internal risk assessment)
Authenticator: cryptographic type with non-exportable private key, phishing-resistant,
               authentication intent, and required additional factor.
Re-authentication: adheres to AAL3 limits.
Fallback path: plain email/SMS substitution prohibited.
Recovery: dedicated workflow with logging and access controls.
Allow condition: session AAL meets target + authorized + transaction approved.
Exceptions: risk must be logged with an owner and expiration date.
~~~

This is a **policy-design template**, not certification that any specific system satisfies NIST.

## 14. Acceptance Testing: Verifying Real Assurance

### 14.1. Positive Tests

| ID | Scenario | Expected Result |
|---|---|---|
| T01 | Resource requires AAL1; session holds a valid authenticator | Access granted if authorization also permits |
| T02 | Resource requires AAL2; login with two qualifying distinct factor categories | Access granted; actual session level recorded |
| T03 | Resource requires AAL2; passkey with UV meeting policy | Does not force typing an extra code just for "two boxes" if event already qualifies |
| T04 | Resource requires AAL3; qualifying non-exportable crypto device and added factor | Access granted when all requirements are satisfied |
| T05 | AAL1 session selects AAL2 action | Succeeds only after step-up completes |
| T06 | Session exceeds policy timeout | Prompts re-authentication at required level |

### 14.2. Negative, Bypass, and Failure Tests

| ID | Scenario | Expected Result |
|---|---|---|
| N01 | Two passwords in place of two factor categories | Not recognized as MFA/AAL2 merely for having two steps |
| N02 | WebAuthn UP present without UV, claimed multi-factor | Evaluated strictly per actual authenticator type and target |
| N03 | Synced passkey used for AAL3-required function | Rejected for AAL3 |
| N04 | TOTP sent to fake site then relayed | Never claim TOTP is phishing-resistant |
| N05 | Adding authenticator via weak email when policy demands high tier | Blocked or routed to compliant recovery workflow |
| N06 | Authentication fails yet stale session gets AAL elevated | Session level must not elevate |
| N07 | Stale AAL2 session accesses new action | Requires appropriate re-authentication |
| N08 | IdP assertion missing/unverified or ambiguous claims | RP refuses to treat claim as target AAL evidence |
| N09 | AAL3 login yet account lacks permission | Authorization still denies |
| N10 | User loses device; support tries unauthorized MFA bypass | Workflow must block, log, and escalate review |

### 14.3. Operational Measurement and Monitoring

Track metrics respecting privacy and data-retention policies:

- Percentage of sessions actually meeting required AAL per action tier.
- Adoption rate of phishing-resistant methods, not merely "MFA enabled" rate.
- Authenticator recovery/replacement rates and denied recovery cases.
- Authentication failure rates, unintended lockouts, and accessibility impacts.
- Suspected account takeovers or MFA fatigue incidents.
- RP/IdP mismatches regarding authentication level performed.
- Policy exceptions, expirations, and remediation status.

**Risk monitoring is not a third authentication factor.** Location, device, or IP signals may trigger step-up, yet by themselves never alter AAL under NIST definitions.

## 15. Common Misconceptions

| Misconception | Accurate Correction |
| --- | --- |
| "Two input prompts equal MFA." | Requires two **distinct factor categories** or a qualifying multi-factor authenticator |
| "MFA enabled automatically means AAL2." | Must verify the actual process and verifier/authenticator technical requirements |
| "TOTP is phishing-resistant." | Manually entered OTPs can be relayed through fake sites |
| "Having a passkey means AAL3." | Syncable keys fail non-exportability; must check UV and key properties |
| "Touching a security key means two factors." | UP/intent differs from UV/activation factor |
| "Face ID alone is a complete authenticator." | Biometrics must be evaluated paired with a physical authenticator per standard |
| "Enrolled in AAL3 means every session is AAL3." | Each authentication and re-authentication event must meet corresponding requirements |
| "SSO claim `mfa` definitely means AAL2." | Must understand claim semantics, evidence, and IdP–RP contract |
| "Strong MFA removes the need to control recovery." | Weak recovery/binding creates an account-takeover bypass path |
| "Higher AAL is always better for everyone." | Select by risk, usability, privacy, accessibility, and real requirements |
| "Achieving AAL3 grants admin privileges." | Authorization is independent of authentication |
| "Unfamiliar IP signal auto-raises to AAL2." | Risk signals can trigger step-up, never replace factors |

## 16. Applied Reasoning Exercises and Discussion

**Context:** A service has three groups: customers, support staff, and security admins. Customers view personal data; support staff can edit contact info; security admins can add/remove others' authenticators. The platform supports passwords, SMS OTP, TOTP, synced passkeys with UV, and non-exportable hardware keys.

### Tasks

1. List resources/actions and consequences if an imposter gains access.
2. Select **recommended target AAL** per action from a risk matrix and note whether it is an internal decision or legal requirement.
3. Classify combinations: two passwords, password + SMS, password + TOTP, passkey with UV, hardware key with UP only, hardware key with UV and non-exportable key.
4. For each combination, note: **number of factor categories**, phishing-resistant or not, replay-resistant or not, and **missing evidence**.
5. Design step-up when a customer shifts from viewing data to changing payout info.
6. Design a lost-phone scenario where legitimate users still recover securely.
7. Establish a test path ensuring support cannot strip privileged MFA via email alone.
8. Identify claims/evidence an RP needs when using SSO with an external IdP.
9. Explain why synced passkeys can suit AAL2 yet not AAL3.
10. Propose alternatives for users without smartphones while maintaining operation assurance.
11. Write a session policy covering overall, inactivity, and re-authentication rules per target AAL.
12. Draft an audit evidence checklist distinguishing "vendor supports FIDO2" from "actual session achieved required AAL."
13. Propose metrics tracking account-takeover rates and unintended accessibility impacts.

### Self-Check Questions

- Where does AAL differ from IAL and FAL?
- Can multiple factors be used at AAL1?
- Why can password + TOTP reach AAL2 without being phishing-resistant?
- At AAL2, how does "must offer a phishing-resistant option" differ from "every login must be phishing-resistant"?
- How does phishing resistance differ from replay resistance?
- Why might a synced passkey fail to satisfy AAL3?
- How do User Presence and User Verification differ?
- Is a hardware key with a non-exportable key sufficient for AAL3 without an additional factor?
- Why must forgot-password or add-device functions be included in audits?
- Does achieving AAL3 guarantee an account may access every system?
- Why aren't risk signals and device lists new MFA factors?
- When choosing AAL, what impacts must be weighed for users unable to access a given authenticator type?

**Completion criteria:** learners accurately distinguish AAL1–AAL3 per standard; never confuse two steps with two factors, TOTP with phishing-resistant, or syncable passkeys with AAL3; select action-level assurance with risk justification; and describe step-up, recovery, federated assertions, and tests blocking bypass paths.

## 17. Summary and Official Sources

**AAL is the assurance level of a specific authentication process.** AAL1 allows single-factor; AAL2 requires two distinct factor categories, cryptographic and replay requirements, plus offering a phishing-resistant option; AAL3 requires phishing-resistant cryptography with non-exportable private keys, hardware protections, and user participation evidence per standard.

Choosing AAL properly does not mean "everyone must use the strongest method," but rather:

1. Assess **imposter consequences** per function and user group.
2. Select starting requirements from applicable frameworks and rules.
3. Verify the **actually used method** meets requirements rather than trusting marketing labels.
4. Preserve assurance across **enrollment, login, sessions, step-up, recovery, and federation**.
5. Test, retain evidence, and iterate based on real risk, privacy, and accessibility.

**Official source documents (verify when applying):**

- [NIST SP 800-63B-4 — Authentication and Authenticator Management (final, 2025)](https://csrc.nist.gov/pubs/sp/800/63/B/4/final): standard specification for AALs and authenticator/verifier rules.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1–AAL3, phishing resistance, re-authentication, and comparison tables.
- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): passwords, OTP, out-of-band, cryptographic authenticators, key protection, and restrictions.
- [NIST SP 800-63B-4 — Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/): synced passkeys, WebAuthn flags, and AAL3 restrictions.
- [NIST SP 800-63-4 — Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/): impact assessment, selecting assurance levels, tailoring, and risk monitoring.
- [W3C Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): public-key authentication protocol, RP ID, challenges, and verification flags.
