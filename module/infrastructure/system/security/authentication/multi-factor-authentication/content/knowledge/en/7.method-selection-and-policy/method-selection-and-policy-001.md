# Comparing Methods by Attack Resistance and Cost of Use

An organization looking to deploy multi-factor authentication (MFA) often asks: **Should we choose SMS, an authenticator app, push notifications, passkeys, or security keys?** It is impossible to answer accurately just by counting login steps or comparing device prices. A method that is cheap to deploy can cause high support and fraud costs; a method with strong phishing resistance may not be suitable if users lack compatible devices or a secure recovery path.

This lesson belongs to the **Method Selection and Policy** chapter in the module on the nature of MFA and related factors. We will compare **resistance to real-world threats, cost of ownership, user experience, accessibility, and lifecycle risks** to select methods by user group and resource sensitivity. The content covers general security and is **independent of any specific programming language, operating system, or vendor**.

After this lesson, you will be able to:

1. Identify which threats each MFA method can mitigate and what it **does not** solve.
2. Compare SMS/voice, TOTP, push, passkeys, and FIDO2 keys in terms of phishing resistance, device dependency, recovery, privacy, and cost.
3. Distinguish **initial purchase price** from **total cost of ownership (TCO)**.
4. Design a risk-based policy for general users, employees, and privileged accounts.
5. Select fallback methods, roll out in phases, and measure effectiveness without weakening the primary policy.

## 1. Decision Principle: There Is No Single Optimal Method for Everything

At least five objectives must be balanced:

| Objective | Question to Answer |
| --- | --- |
| **Attack resistance** | Which attack types does the method reduce, especially phishing, channel hijacking, session hijacking, and user impersonation? |
| **Assurance level** | Is there appropriate evidence that the user controls the authenticator and performed user verification when required? |
| **Usability** | How many steps and how much time does the user need, and does it work offline or when switching devices? |
| **Accessibility** | Do users without smartphones, users with disabilities, users on shared devices, and users in low-connectivity areas have a suitable option? |
| **Lifecycle cost** | What are the costs for devices, licenses, messaging, training, support, replacement, recovery, operations, and risk losses? |

One option may be **convenient for the majority** yet fail to meet requirements for administrators of critical systems. Conversely, forcing all customers to buy physical security keys can create a major accessibility barrier where the added benefit is disproportionate for every account type.

**The starting point should be the risk level of the account and action**, and only then should you select methods that satisfy the policy at an appropriate cost.

## 2. Before Comparing: What Actually Counts as MFA?

Three categories of authentication factors are commonly used:

- **Something the user knows:** password, PIN.
- **Something the user has or controls:** cryptographic device/key, registered OTP generator app.
- **Biometric characteristic:** fingerprint, face verified through a properly designed mechanism.

**Two steps do not automatically constitute two independent factors.** A password plus another PIN are still primarily two pieces of evidence in the "knowledge" category. An email with a verification code also does not automatically become a strong factor if the email resides within the same compromised session.

### Distinguishing Authentication Method from Unlock Condition

In a passkey/FIDO2 system:

- The authenticator holds or can use a **private key** to generate a cryptographic signature.
- The user may have to unlock the authenticator with a **local PIN or biometric**.
- The service verifies the signature and protocol attributes, and typically **does not receive fingerprint images**.

When an authenticator is both controlled as a possession factor and requires appropriate **user verification (UV)**, a single sign-in action can satisfy a multi-factor policy **without needing two separate screens**. However, not every use of a security key or passkey provides the same level of assurance: you must check whether there is UV or only **user presence (UP)**, key protection properties, and the enrollment/recovery lifecycle.

**MFA does not equal authorization.** A user who passes strong authentication is still not permitted to read or modify resources beyond their granted permissions.

## 3. Threat Model Used as the Basis for Comparison

Before scoring methods, examine who might attack:

| Threat | Description | Evaluation Question |
| --- | --- | --- |
| **Password exposure / credential stuffing** | Adversary has the password from a data breach or reuse | Is knowing only the password enough to complete sign-in? |
| **Real-time phishing (AiTM)** | Fake intermediary page captures and relays the password, OTP, or confirmation action | Is the evidence **bound to the exact service/origin**? |
| **Communication channel hijacking** | SIM swap, call forwarding, email compromise | Can the adversary obtain valid codes by controlling the channel? |
| **Push fatigue / social engineering** | Sending repeated requests and tricking the user into approving | Are blind approvals prevented, and are push limits and context present? |
| **Lost or stolen device** | Someone else has the phone or physical key | Does the key require UV/PIN and can it be revoked? |
| **Malware or compromised device** | UI tampering, data/session theft, or exploiting the device | Can secrets be copied or sessions stolen? |
| **Post-authentication session hijacking** | Adversary steals cookies/tokens after the account owner completes MFA | Are sessions protected and is step-up enforced for sensitive actions? |
| **Enrollment/recovery abuse** | Adding an unauthorized authenticator, changing factors via weak helpdesk processes | Does the recovery path undermine the strongest policy? |

Every method has **limits**: no MFA method automatically fixes authorization flaws, overly privileged service accounts, fully compromised endpoints, or post-login session/token theft.

This is also why a chart asking "which method is the most secure?" **without stating threats and assumptions** is easily misleading.

## 4. Quick Comparison Table of Common Options

This table provides a **conditional qualitative assessment**, not a certification score. "High" means the method has better properties against the corresponding attack type **when properly implemented and verified**; it does not mean immunity.

| Method | Resists Password-Only Exposure | Resists Code-Relaying Phishing | Specific Risks | Typical Cost of Use |
| --- | --- | --- | --- | --- |
| **SMS OTP + password** | Yes, if OTP is mandatory | **Low** | SIM swap, number porting, delayed messages, phishing | Messaging fees, retries, toll fraud, support |
| **Voice call + password** | Yes | **Low** | Call/voicemail forwarding, social engineering, cost | Call charges, operations, support |
| **TOTP + password** | Yes | **Low** against real-time phishing | Entering codes on fake sites, lost device/seed | App enrollment, support on device change |
| **Simple approval push** | Yes in a proper design | **Low to medium**, depending on mechanism | Blind approval, push fatigue | App, notification service, support |
| **Push with number matching / context** | Yes | **Still does not inherently resist phishing via origin binding** | Users can still be tricked into reading/selecting the number | App deployment, training, device handling |
| **WebAuthn passkey with UV** | Yes, often supports passwordless sign-in | **High** due to binding to RP/origin | Synced device/account compromise, recovery | Platform support, credential management, helpdesk |
| **FIDO2 security key + UV** | Yes | **High** due to binding to RP/origin | Lost key, backup key management and provisioning | Key purchase/provisioning/replacement, lifecycle management |
| **Smart card / certificate authentication** | Can be strong depending on mechanism | **Depends on protocol and configuration** | PKI, readers, keys, and certificates | Certificate infrastructure, hardware, issuance/revocation |

To avoid misunderstandings:

- **Email OTP/link** can be useful for verifying an email address or for recovery, but **should not be assumed by default to be an independent out-of-band authenticator meeting MFA standards**. It must not be placed on equal footing with FIDO2 for phishing-resistance requirements.
- **Backup codes** used for account recovery are not an everyday MFA option; they must be treated as a **re-access path** with its own risk model.
- **Biometrics** are typically a local verification method used to activate an authenticator; do not assume the service receives biometric data or that biometrics alone always satisfy MFA.
- **A security key requiring only touch (UP)** can serve as a possession factor; to conclude it constitutes a multi-factor method, you must also check for UV/PIN/biometrics or another factor in the flow.

## 5. SMS and Voice Calls: Broad Coverage, Clear Security Limits

### 5.1. Strengths

- A phone number is a familiar communication channel for many people.
- Users with feature phones can receive SMS or voice calls without installing an authenticator app.
- Suitable as a transitional option when part of the user base cannot yet use stronger methods, **if risk policy permits**.

### 5.2. Weaknesses

- **SIM swap / number forwarding:** adversaries can receive messages/calls without controlling the original phone.
- **Phishing:** OTP codes can be tricked into being entered on a fake site and immediately relayed to the real service.
- **Carrier dependency:** delayed or failed messages, no-signal areas, roaming, or recycled numbers.
- **Variable cost:** every send and resend can incur charges, including SMS pumping attacks.
- **Phone-number-based recovery:** if changing the number is too easy, the recovery path can break the primary MFA.

### 5.3. When to Consider?

Use when coverage and accessibility are major requirements, risk is within acceptable bounds, and controls are in place such as TTL, single-use codes, attempt/send rate limits, number-change protection, and anomaly monitoring.

For critical system administrators or high-risk financial operations, **SMS should not be relied on as a primary method** if an appropriate phishing-resistant method can be deployed.

**Note:** a valid SMS code only proves someone obtained the code sent to the registered channel in a specific context. It **does not prove with certainty that the phone number is still controlled by the legitimate account owner**.

## 6. TOTP: Low Delivery Cost, Still Vulnerable to Phishing

**TOTP (Time-Based One-Time Password)** is a code generated from a shared secret and a time step. An authenticator app on a device can usually operate **without network connectivity**, provided it has been registered and the clock is within the allowed skew window.

### Strengths

- No per-login code delivery fee.
- Does not depend on delayed message delivery like SMS.
- Supported across many device/app types, suitable for an employee workforce.
- Combined with a password, creates a barrier against an attacker who only has the password.

### Weaknesses

- **Codes can still be phished/relayed in real time.** TOTP is not cryptographically bound to the domain like WebAuthn.
- **Provisioning secret** (seed) must be protected; a QR code containing the seed is not a public image.
- Losing or changing phones can generate significant support volume if there is no backup credential.
- When secrets are stored or synced insecurely, the possession factor benefit can be degraded.
- Requires clock skew handling, attempt rate limiting, and replay protection within an accepted time step.

**A TOTP app unlocked by fingerprint does not automatically make TOTP phishing-resistant.** The fingerprint may only protect the app UI on the device; the TOTP code remains a string that a user can be tricked into typing into a fake website.

TOTP is often a **viable upgrade path from SMS** when aiming to reduce carrier dependency and messaging costs. However, for real-time phishing resistance, you should move to a cryptographic method bound to the service.

## 7. Push: Convenient but Must Prevent Blind Approval

Push authentication sends a request to a registered app. The user can approve or deny without typing a code.

### Simple Push

If the screen only has **Approve/Deny**, an adversary can trigger a flood of requests (push bombing/fatigue) or impersonate IT support to pressure the user into tapping approve.

### Push with Number Matching

The user must match a number shown on the sign-in device with a number in the authenticator app. This mechanism reduces **accidental approvals when not looking at the primary login session**. Displaying the app name, action, device details, and approximate location can also help users spot anomalies.

However, **number matching does not turn push into a cryptographically phishing-resistant method like WebAuthn**: a fake site can still trick the user into performing the action or supply the matching number. Do not treat matching numbers as proof that the website being used is the legitimate domain.

### Essential Operational Conditions

- Bind the request to the exact account, session, device, and action.
- Ensure the push response is authenticated, rather than trusting a self-asserted `approved=true` flag from the client.
- Enforce TTL, send rate limits, and anti-spam controls.
- Display clear context and encourage denying requests not initiated by the user.
- Protect the workflow for adding new devices and recovering from a lost phone.

Push can deliver a **good user experience**, but app development, notification infrastructure, lost-device handling, and user support costs must be included in TCO.

## 8. Passkeys and FIDO2/WebAuthn: Advantage Against Real-Time Phishing

FIDO2/WebAuthn uses **public-key cryptography**. The service stores credential/public-key information; the authenticator uses the private key to sign the appropriate challenge. The protocol binds the proof to the relying party/origin and context, reducing the ability of a fake site to capture a code and use it on the real website.

### Key Benefits

- **Phishing resistance:** a fake website generally cannot obtain a valid assertion for the real relying party simply by asking the user to type a code.
- No **OTP-style shared secret** that the user must read and type into a page.
- Can reduce password entry and forgotten-password incidents when deployed with an appropriate passwordless experience.
- Supports local user verification via PIN or biometrics; biometrics typically do not need to be sent to the server.
- Platforms increasingly offer credential registration and cross-device syncing, though policies vary by ecosystem.

### Two Lifecycle Models to Distinguish

| Aspect | Synced Passkey (*synced*) | Device-Bound Key/Credential (*device-bound*) |
| --- | --- | --- |
| Device-replacement experience | Can be easier if supported by the sync ecosystem | Requires registering another key or recovery |
| Scope of key copies | Depends on sync mechanism and sync account protection | Restricted by authenticator properties |
| Risk of adding new devices | Must evaluate security of the sync account and recovery channel | Must evaluate enrollment and backup devices |
| Asset management | May suit general consumers | Often useful where strict device control is needed |
| WebAuthn phishing resistance | Yes, if protocol is properly used and verified | Yes, if protocol is properly used and verified |

Do not conclude that **all synced passkeys are weak** or that **all device-bound keys meet the highest assurance level**. Auditing/certification requirements, user verification, key protection, and issuance/revocation processes determine the policy conclusion.

### Why Accounts and Devices Must Still Be Protected

A phishing-resistant method does not automatically eliminate:

- Malware or remote control of the user's device.
- Post-login session/token hijacking.
- Social engineering that leads the user to add an attacker's authenticator.
- Weak recovery processes or compromise of the sync account.
- Misconfigured application access permissions.

Therefore, passkey deployment must concurrently design **enrollment, revocation, backup methods, step-up, and anomaly detection**.

## 9. Physical FIDO2 Keys and Smart Cards: Hardware Cost Traded for Control

**FIDO2 security keys** are often advantageous for administrators, high-privilege users, or environments that do not want to rely on personal sync accounts.

Costs to consider:

- Purchasing primary and backup keys.
- Distributing to employees across multiple locations.
- Supporting connectors/device compatibility (USB, NFC, or permitted transports).
- Enrollment, replacement, and revocation upon loss.
- Training when users use keys for the first time.
- Workflows for remote workers and users with specific accessibility needs.

**UP vs. UV:** a key that only requires a touch to confirm presence does not by itself provide the same assurance as a key requiring a PIN or user verification. Policy may use **password + FIDO2 key** as two factors, or require the authenticator to have UV for passwordless sign-in.

Smart cards and digital certificates can fit enterprise environments that already have PKI. However, assuming that "having a certificate" automatically prevents all phishing is wrong: anti-spoofing properties depend on **the protocol, endpoint verification, and key protection processes**. Certificate, reader, and revocation management costs can also be substantial.

## 10. A Method Can Be Strong Against One Attack Yet Weak Against Another

The following matrix focuses on **different capabilities**, assuming the system enforces mandatory MFA and has no critical implementation bugs. This is a relative assessment, not a measured success rate.

| Threat Scenario | SMS OTP | TOTP | Push + Number Matching | WebAuthn/Passkey with UV |
| --- | --- | --- | --- | --- |
| **Password exposure alone** | Significant barrier | Significant barrier | Significant barrier | Significant barrier or removes password dependency entirely |
| **Real-time relay phishing** | Vulnerable to code abuse | Vulnerable to code abuse | Can still be tricked into confirming | Has phishing-resistant properties via service binding |
| **SIM swap** | Directly affected | Not directly dependent on receiving number | Usually independent of SMS for approval, depends on recovery | Does not rely on SMS when using credential, though recovery might |
| **Push fatigue** | Not a push attack vector | Not a push attack vector | Can occur; requires rate limits and context | No equivalent approval-spam model in normal WebAuthn flows |
| **Lost phone** | Depends on number control and recovery | Requires managing seed/backup device | Requires registering a replacement app | Depends on synced/device-bound model and backup credentials |
| **Authenticated session hijacking** | Does not solve on its own | Does not solve on its own | Does not solve on its own | Does not solve on its own |
| **Weak recovery** | Can be bypassed | Can be bypassed | Can be bypassed | Can be bypassed |

A method should not be evaluated solely on **successful login**. If a user can call the helpdesk to clear all MFA using easily discoverable information, attackers will take the weaker recovery path instead of breaking FIDO2.

### When One Device Holds Multiple Factors

If a user both stores a password in a password manager and generates TOTP on the same device, the two may still belong to different factor categories in theory. However, **common-point-of-failure risk** increases when the same malware or an attacker with device control can extract both.

Method selection must consider **correlated compromise**; do not merely check a "two factors present" box on a form.

## 11. Cost of Use: Look at the Full Lifecycle, Not Just Purchase Price

A total cost of ownership (TCO) model can be written as:

\[
\text{TCO} =
\text{Deployment}
+\text{Devices}
+\text{Licensing}
+\text{Message Delivery}
+\text{Support}
+\text{Operations}
+\text{Recovery}
+\text{Risk Cost}
\]

This is an **analytical** formula; it does not mean every organization can always quantify every component precisely. Risk losses must be estimated conservatively, without treating a feeling of security as a guaranteed monetary value.

### 11.1. Direct and Indirect Costs

| Category | Practical Examples |
| --- | --- |
| **Deployment & integration** | Connecting IdP/apps, updating login flows, policies, and testing |
| **Devices / infrastructure** | Security keys, card readers, managed devices, key inventory |
| **Variable costs** | Per-message SMS/voice fees, carrier fees, roaming, retries |
| **Licensing / services** | Per-user fees, enterprise features, administration, and monitoring |
| **Training** | Guides for enrollment, usage, phishing awareness, accessibility |
| **Support** | Forgotten PINs, lost devices, out-of-sync OTP apps, damaged keys |
| **User time** | Sign-in steps, waiting for codes, workflow interruptions, enrollment failures |
| **Recovery** | Helpdesk, identity verification, replacing authenticators, handling account lockouts |
| **Monitoring & response** | Logs, anomalous login detection, incident investigation |
| **Residual risk** | Account takeover, fraud, data loss, service downtime |

### 11.2. Typical Cost Structure by Method

| Method | Initial Cost | Notable Recurring Costs |
| --- | --- | --- |
| SMS/voice | Gateway integration, number verification | Delivery charges, resends, anti-fraud, number-change support |
| TOTP | App onboarding, seed and device support | Phone replacement, recovery, wrong-code assistance |
| Push | App/IdP with push, device management | Notification operations, re-enrollment, fatigue handling |
| Synced passkey | Platform/registration flow support, UX design | Helpdesk when sync account access is lost, credential management |
| Physical FIDO2 key | Key purchase/provisioning, training | Replacing lost/broken keys, backup management and shipping |
| Smart card/PKI | PKI, card issuance, readers/software | Certificate renewal/revocation, card and hardware support |

**Cheap per-message fees do not mean cheap overall.** TOTP has no message delivery fee but can generate many tickets when employees change phones. Physical keys have an upfront cost but can reduce phishing incidents and response costs. Passkeys can cut code-entry time yet still require support for difficult recovery cases.

### Code Delivery Cost Calculation Example (Not a Price Quote)

Suppose there are **1,000 accounts** using SMS OTP, with an average of **2 messages sent per month per account**:

```text
1,000 accounts × 2 sends/month × 12 months
= 24,000 sends/year

If 10% additional sends occur due to retries/resends:
24,000 × 1.10 = 26,400 sends/year
```

Delivery cost equals **26,400 multiplied by the actual unit rate per destination/channel**, plus integration, support, and fraud-control costs. The example does not dictate a universal SMS price or usage level for all markets.

For TOTP, **code delivery cost is near zero**, but device-replacement tickets can become a significant expense. For FIDO2 keys, you must amortize **purchase price and logistics costs over the useful lifetime**; users may need at least one backup option.

When budgeting, compare over the **same time horizon** (e.g., three years), the same user count, and explicitly documented assumptions, rather than comparing a one-time key purchase against a single month of SMS fees.

## 12. Experience Cost: More Than Just Login Seconds

Convenience affects real-world MFA adoption. A secure method that fails repeatedly can drive users to find workarounds or force support to grant poorly controlled exceptions.

Criteria to evaluate:

- **Enrollment completion rate:** how many users successfully self-enroll?
- **Sign-in success rate:** how many users complete MFA without needing support?
- **Completion time:** median and slow-tail times, not just the mean.
- **Resend/retry count:** especially with SMS or push.
- **Device/network dependency:** no signal, no Internet, older devices.
- **Accessibility:** users with visual, motor, hearing/speech impairments, or unable to use biometrics.
- **Authentication prompt frequency:** do session and step-up policies cause undue disruption?
- **Recovery burden:** must users call support, and are accounts locked for long periods?
- **Context comprehension:** do users know which **login or transaction** they are confirming?

For example, a user without a smartphone should have a path using a **physical key or other valid method** if policy allows. Someone unable to use fingerprints needs a PIN or other appropriate verification method. Avoid default policies that make it impossible for these groups to work.

**Fallback methods must meet commensurate risk requirements.** Do not mandate phishing-resistant FIDO2 keys as the primary step and then allow anyone to call support to switch to SMS without strong verification.

## 13. Risk-Based Method Selection Process

A practical decision-making process:

```mermaid
flowchart TD
    A["Identify accounts, assets, and actions"] --> B["Analyze primary threats"]
    B --> C["Define assurance / phishing-resistance requirements"]
    C --> D["Filter methods meeting security requirements"]
    D --> E["Check device coverage and accessibility"]
    E --> F["Calculate TCO and recovery burden"]
    F --> G["Design fallback / exception mechanisms"]
    G --> H["Pilot with representative user groups"]
    H --> I["Publish policy, measure, and iterate"]
```

**Do not pick the cheapest method first and lower security requirements to match.** Define the mandatory minimum criteria first, then compare cost and experience **among the remaining qualifying methods**.

### Step 1 — Risk Tiering

A service may have:

- Readers of public content.
- Standard personal account users.
- Employees with access to internal data.
- Personnel handling sensitive data or approving transactions.
- Infrastructure administrators and authentication system managers.

These groups differ in the **consequences of account compromise**. Actions like changing MFA methods or creating large transactions may also require higher controls than reading an ordinary page.

### Step 2 — Select Minimum Requirements

Examples:

- Require MFA before accessing internal data.
- Require **phishing-resistant** methods for privileged roles.
- Require reauthentication before adding or removing authenticators.
- Require pre-registered backup credentials for groups with high lockout risk.
- Require an accessible method for groups without smartphones.

### Step 3 — Check Bypass Paths

If a group mandates FIDO2, verify whether they can still:

- Log in with password + SMS as an optional choice.
- Disable MFA using email alone.
- Add a new key using an old session.
- Use recovery codes or helpdesk to bypass all verification.

**A strong method will not maintain the desired assurance if users or adversaries can choose a weaker sign-in or recovery path.**

## 14. Illustrative Policy Matrix by User Group

The table below is only a **discussion template**. Do not treat it as a mandatory rule or standard for every organization.

| Group / Action | Preferred Methods to Consider | Fallback Options to Design | Additional Controls |
| --- | --- | --- | --- |
| **General account, moderate risk** | Passkey with UV when supported; TOTP as another option depending on risk | Device- and accessibility-appropriate option, protected recovery | Attempt rate limiting, monitoring, and session protection |
| **Enterprise employee** | Passkey/WebAuthn or MFA method per threat model | Backup key / second device, controlled helpdesk | Workforce lifecycle management, access revocation |
| **High-privilege administrator** | FIDO2 security key with UV or organization-approved phishing-resistant method | Strictly managed backup key, audited break-glass | Managed devices, step-up, separation of duties |
| **Changing password or adding MFA** | Recent reauthentication with sufficiently strong method | Separate recovery if authenticators are lost | Alert on old channel, audit, abuse limits |
| **Approving sensitive transactions** | Phishing-resistant method with action-specific confirmation by design | Alternative approval commensurate with risk | Transaction data binding, limits, fraud detection |
| **Users without smartphones** | Physical key or policy-compliant compatible option | Accessibility support and verified recovery | Do not create uncontrolled MFA-exemption paths |

**Step-up** only raises authentication confidence; it does not grant additional business permissions. Someone unauthorized to approve a transaction must still be denied even after strong reauthentication.

### When to Use Risk-Based Adaptive Policies?

Some systems apply adaptive policies based on signals such as a new device, anomalous activity, high-value actions, or session age.

This approach helps **reduce unnecessary MFA prompts**, but you must avoid inferring that a "familiar" IP or "trusted" device is sufficient proof for sensitive operations. Trusted devices can still be compromised; location can change due to VPNs, travel, or mobile networks.

For **mandatory phishing-resistant** requirements, adaptive policies must not downgrade to a phishable method simply because a temporary risk score is low.

## 15. Fallbacks and Recovery Determine Practical Strength

Users can lose devices, switch phones, be unable to use biometrics, or hit connectivity failures. Policy must help them recover **without opening an account takeover path**.

### Common Fallback Paths

| Fallback Option | Benefit | What Must Be Controlled |
| --- | --- | --- |
| **Second security key** | Fast recovery while keeping a strong method | Store separately, enroll and revoke when lost |
| **Passkey on another device** | Convenient when the primary device breaks | Device linking flow and sync account protection |
| **Pre-registered second TOTP** | Independent of SMS, fits some environments | Per-method secret/counter, seed and device protection |
| **Recovery codes** | Used when primary methods are unavailable | Unpredictable codes, single-use, secure storage, attempt limits |
| **Helpdesk recovery** | Serves cases where self-service recovery is impossible | Proper identity verification, staff authorization, approval, and audit |
| **SMS/Email for recovery** | Can be convenient for certain users | Do not use as the default weak path for accounts requiring phishing resistance |

**A recovery code does not automatically become two-factor MFA** simply because it is another secret string. It must be treated as a special recovery mechanism with proper attempt budgets, notifications, and controls.

### Lifecycle Management Rules

1. Users should be **encouraged or required to register backups** according to risk before losing a device.
2. **Adding a new method** must verify control of the method and require reauthentication per policy.
3. **Removing an old factor** must not cause unexpected loss of access or open a weak non-compliant path.
4. **Revoking a lost credential** must take effect in the verification service, not just disappear from the UI.
5. After recovery, evaluate **active sessions, special privileges, and notifications**.
6. Manual support channels must be defended against social engineering and abused administrative rights.

A method that is "cheap to use" yet requires days of support downtime for every lost phone may no longer be cheap when factoring in TCO and productivity impact.

## 16. Three Practical Selection Scenarios

### Scenario A — Customer Platform with Hundreds of Thousands of Users

**Challenge:** users have highly diverse devices; groups without smartphones still need access.

**Approach:** prioritize passkey login where platforms support it and the experience fits; maintain other policy-compliant options based on risk, with a plan to reduce SMS dependency if cost and fraud are high. Invest in clear onboarding and protected recovery workflows.

**Do not overlook:** customers on shared devices, users without passkeys yet, accessibility needs, and the possibility of sync account compromise.

### Scenario B — Internal Systems Administration Team

**Challenge:** accounts can change infrastructure configuration or access critical data; phishing has severe impact.

**Approach:** make phishing resistance a mandatory criterion, select FIDO2 keys with UV or an evaluated equivalent; issue backup keys and manage devices. Separate routine administrative privileges from emergency privileges.

**Do not overlook:** break-glass access must have protection, time limits, monitoring, approval, and post-use review. Do not use unverified email or SMS as a reset path.

### Scenario C — Financial Service Confirming Transactions

**Challenge:** an attacker may not need persistent login, only to trick the user into confirming a fraudulent transaction.

**Approach:** beyond account authentication, **bind the confirmation request to the exact transaction details** and authorization/limit policies; use a method strong enough against phishing and deception. Reduce prompts prone to blind approval.

**Do not overlook:** a single passkey login does not itself prove the user understood or agreed to the **recipient and amount** of a transaction. This requires combining authentication, intent confirmation, and business controls.

## 17. Phased Rollout Instead of All-at-Once Enforcement

A viable MFA program typically includes these phases:

**Phase 1 — Discovery.** Classify accounts, inventory current methods, detect accounts without MFA, and catalog phishing risks, devices, and support incidents.

**Phase 2 — Pilot.** Use a representative group including technical users, non-technical staff, remote workers, legacy-device users, and users needing accessibility support. Test enrollment, authentication, device loss, and recovery.

**Phase 3 — Finalize Policy.** Define qualifying methods per group, disallow arbitrary downgrades, and build exception/break-glass workflows.

**Phase 4 — Expand.** Provision authenticators and guidance, assist unenrolled users, and monitor errors. Do not automatically lock out troubled accounts before a valid support path exists.

**Phase 5 — Measure and Improve.** Compare enrollment/login completion rates, times, support costs, incidents, and residual risk.

### Metrics to Track

| Metric | Helps Answer |
| --- | --- |
| Percentage of accounts with policy-compliant methods | What is the actual security coverage? |
| Percentage of logins using phishing-resistant methods | Are we migrating away from code-relayable mechanisms? |
| Enrollment and login completion rates | Can users actually use it? |
| Median and p95 login time | Who is taking too long or hitting issues? |
| Resend and failed-authentication counts | Is the channel/method reliable? |
| Lost-device, phone-change, and recovery tickets | Where is support TCO rising? |
| SMS/voice delivery costs and blocked send counts | Is there abuse or abnormal spending? |
| Phishing/account takeover incidents and remediation time | Are security benefits materializing? |
| Usage rate of weak fallback options | Are there downgrade paths to fix? |

Do not record **active OTPs, private keys, recovery codes, or biometric data** in reports. Measurement data must also have restricted access and retention limits.

## 18. Common Mistakes When Comparing Methods

| Misconception | Correction |
| --- | --- |
| "Two screens means it is definitely MFA" | Check **factor categories** and actual independence |
| "Authenticator apps have no per-message fee so they are free" | Include support, devices, lockouts, and recovery |
| "SMS is cheap and convenient so it fits all accounts" | Consider SIM swap, phishing, delivery fees, and privileged role risks |
| "Number matching makes push as phishing-resistant as FIDO2" | Number matching reduces blind approval; **it does not inherently bind the origin** |
| "Using a fingerprint means the server verified the fingerprint template" | It may only be local UV to unlock a key |
| "All passkeys have the same assurance level" | Distinguish UV/UP, synced/device-bound, key protection, and recovery |
| "Physical keys are expensive so they definitely have the highest TCO" | Compare multi-year costs and losses from phishing/support |
| "Changing the password is enough when an authenticator is lost" | Must manage related **credentials and sessions** |
| "Once using FIDO2, malware/session hijacking defenses aren't needed" | Still need endpoint protection, session security, authorization, and lifecycle management |
| "Email recovery lets everyone recover safely" | Evaluate email compromise and identity verification policies |
| "The most popular method is definitely the best" | Must fit the threat model, devices, and assurance criteria |
| "We need a single method for everyone" | Segment by risk, accessibility, systems, and roles |

## 19. Practice Exercises and Discussion

**Exercise 1 — Build an Evaluation Matrix.** Pick four methods: SMS, TOTP, push with number matching, and passkeys. Score them on phishing resistance, channel dependency, device-loss risk, accessibility, and support. State assumptions explicitly instead of giving absolute rankings.

**Exercise 2 — Calculate TCO.** With 1,000 users needing two SMS messages per month, use the calculation in Section 11. Add assumptions for message unit rate, resend rate, and support tickets. Compare against a TOTP option with zero delivery fees but device-change support costs; what items must not be omitted?

**Exercise 3 — AiTM Analysis.** A fake page captures a password and TOTP OTP and relays them to the real service. Explain why a valid OTP can still be abused and why WebAuthn has different defensive properties.

**Exercise 4 — Reviewing Push Notifications.** A user receives 20 login push prompts while taking no action. Propose rate limits, displayed context, number matching, and an anomaly reporting flow.

**Exercise 5 — Administrator Policy.** Design acceptable methods for high-privilege users, UV/step-up requirements, backup keys, break-glass paths, and lost-key procedures. Explain why SMS must not be left as an arbitrary fallback.

**Exercise 6 — Users Without Smartphones.** Propose at least two suitable options for users unable to install authenticator apps; evaluate provisioning costs and recoverability.

**Exercise 7 — Account Recovery.** A person loses the phone holding their passkey but still has a backup device. Design the login flow, revocation of the lost authenticator, and registration of a new one. Evaluate the case where no devices remain.

**Exercise 8 — Transaction-Level Design.** Compare logging into an account with approving a financial transaction. List fields that must be bound into the confirmation and why strong authentication alone does not prove user intent.

**Exercise 9 — Common-Point-of-Failure Analysis.** A user stores both passwords and TOTP seeds on the same phone. Identify which attack types can compromise both and what device policies help reduce risk.

**Exercise 10 — Migration Roadmap.** An organization currently relying mainly on SMS wants to improve phishing resistance over two years. Propose three rollout phases, success metrics, priority groups, and handling for users not yet ready.

### Self-Assessment Questions

1. Why is there no single optimal MFA method for every account?
2. How does defending against password exposure differ from defending against real-time phishing?
3. Why is TOTP not directly vulnerable to SIM swap like SMS yet still vulnerable to phishing?
4. Which push weakness does number matching address, and what are its limits?
5. Which protocol property does WebAuthn use to reduce code-relaying risks via fake sites?
6. Why might a security key with UP not satisfy a UV requirement?
7. How do synced passkeys and device-bound credentials primarily differ in lifecycle risk?
8. What costs should be included when comparing TOTP, SMS, and physical keys over three years?
9. Why do biometrics usually not need to be sent to the server for passkey sign-in?
10. Is a strongly authenticated user who lacks permission to delete a document allowed to delete it?
11. How can unprotected email recovery weaken FIDO2?
12. What factors should be considered when choosing a method for users without smartphones?
13. When can step-up be required, and does it automatically grant business permissions?
14. Why should p95 login time be measured alongside median time?
15. Should a policy mandating phishing-resistant methods allow downgrading to SMS just because the IP is familiar?

## 20. Policy Selection and Rollout Checklist

- [ ] Accounts, assets, and actions have been classified by risk level.
- [ ] Priority attack types identified: phishing, channel hijacking, malware, session hijacking, and recovery.
- [ ] Minimum criteria defined for MFA, phishing resistance, and UV where needed.
- [ ] Distinguished **resisting password exposure** from **resisting real-time relay phishing**.
- [ ] Evaluated accessibility, incompatible devices, and users without smartphones.
- [ ] Calculated **multi-year TCO**, including devices, delivery, support, recovery, and residual risk.
- [ ] Backup and recovery methods are commensurately protected, creating no easy downgrade path.
- [ ] Adding/removing authenticators includes reauthentication, notification, revocation, and audit.
- [ ] Policies exist for privileged accounts, step-up, and break-glass access.
- [ ] Pilot, training, and phased rollout plans are in place.
- [ ] Tracking strong-method adoption rates, failures, support costs, and actual incidents.
- [ ] Policy review process exists as threats, platforms, and user needs evolve.

## 21. Key Takeaways

- **Choosing MFA is a risk and lifecycle-cost problem**, not just comparing login step counts or device purchase prices.
- **SMS/voice, TOTP, and push** can each improve protection against password-only exposure, but do not inherently stop real-time relay phishing.
- **WebAuthn/passkeys and FIDO2 keys** have a phishing-resistance advantage via cryptographic proof bound to the service; assurance still depends on UV, key protection, and recovery.
- **Cost of use includes time, accessibility, devices, support, incidents, and recovery.** A method with zero per-use fees still has costs.
- **Policies must be tiered by risk**: a method suitable for general consumers is not necessarily sufficient for administrators or sensitive transactions.
- **Fallback methods are part of the security system.** A weak reset path can negate the benefits of strong MFA.
- **MFA does not replace session protection, authorization, or transaction intent confirmation**; effectiveness must be measured and improved post-deployment.
