# Fallback Methods and the Risk of Lowering the Required Assurance Level

## 1. Scenario: Strong Primary Login, Weak Fallback Path

An organization requires administrators to log in with a FIDO2/WebAuthn security key with user verification. This approach provides phishing resistance by binding authentication proof to the exact service. On the login screen, however, there is a **"Try another way"** button that allows switching to **password + SMS code**. Someone controlling the phone number or able to trick the user into handing over the code can take the weaker branch instead of attacking the FIDO2 key.

The issue is not that the system supports multiple methods. The issue is that **an alternative authentication branch can grant the exact same access while lacking the security properties the resource requires**.

The same happens when a user loses their phone: if support only needs a date of birth or a few pieces of public information to remove MFA, the entire strong login design can be neutralized through the **recovery workflow**.

This lesson belongs to the **Method Selection and Policy** chapter of general multi-factor authentication (MFA) security. It is independent of any specific application, vendor, or programming language.

**After this lesson, you will be able to:**

- Distinguish **backup authenticators**, **alternative login paths**, **account recovery**, and **emergency exceptions**.
- Explain *MFA downgrade* risks when a weaker branch is permitted to substitute for a strong mechanism.
- Distinguish **Authentication Assurance Level (AAL)** from properties such as **phishing resistance**, **managed devices**, and **authentication freshness**.
- Design method selection policies by **resource, operation, and risk**, rather than only by the strongest method a user ever enrolled.
- Build fallback plans for lost devices or MFA provider outages without automatically waiving security requirements.
- Test commonly overlooked bypass paths: user support, phone number changes, legacy apps, SSO, existing sessions, and emergency accounts.

> **Core principle:** a fallback method may grant equivalent permissions only when **the actual evidence of that authentication event** satisfies policy for those permissions. Having a very strong method in an account's profile does not make all other login paths equally strong.

## 2. Four Concepts That Must Be Separated

| Concept | Purpose | Example | Risk if Conflated |
| --- | --- | --- | --- |
| **Backup authenticator** | Give the user another registered method when the primary one is lost or broken. | Second FIDO2 key provisioned, registered, and stored separately. | Thinking two keys alone mean every login verifies two factors. |
| **Alternative login method** | Let the user choose among supported ways to authenticate. | WebAuthn or password + TOTP. | Less protective option grants the same privileges as the phishing-resistant one. |
| **Account recovery** | Restore control when lacking enough authenticators to authenticate at the target level. | Recovery codes, identity verification flow, recovery contacts per policy. | Turning reset operations into an easier login path. |
| **Exception / break-glass** | Maintain response capability in rare situations, with governed scope. | Approved, monitored, and drilled emergency identity. | Standby account becomes an unmonitored long-term backdoor. |

**Backup does not have to be weaker.** Two separate FIDO2 keys, both requiring user verification and accepted under the same policy, can increase availability without reducing phishing resistance.

**Recovery is also not routine login.** Under NIST SP 800-63B-4, account recovery is a dedicated workflow with methods and requirements tied to prior assurance/identity proofing. Successful recovery permits **binding a new authenticator per policy**; a simple confirmation email should never automatically count as highest-level authentication proof.

## 3. Why the Weakest Path Can Dictate Account Takeover Risk

Think of every branch that can let a requester into the same account as an entryway:

```mermaid
flowchart TD
    A["Access to sensitive account"] --> B{"Choose auth path"}
    B -->|"Primary login"| C["FIDO2 / WebAuthn with user verification"]
    B -->|"Other method"| D["Password + phishable OTP"]
    B -->|"Lost all authenticators"| E["Account recovery / helpdesk"]
    B -->|"Legacy app"| F["Protocol / token lacking same policy"]
    C --> G{"Does evidence meet resource requirements?"}
    D --> G
    E --> H["Re-bind authenticator per policy"]
    F --> G
    G -->|Yes| I["Grant requested session/privileges"]
    G -->|No| J["Deny or require stronger method"]
    H --> G
```

Attackers do not have to choose the path designers expect users to take. They may look for:

1. The **"Try another way"** button on the login screen.
2. An old login session on an unrevoked device.
3. Legacy applications or protocols failing to enforce MFA properly.
4. Workflows for **changing phone numbers, adding new keys, or removing factors**.
5. Support accounts or emergency accounts with overly broad rights.
6. Recovery flows relying on easily discoverable personal details or compromised email.

For a resource with **multiple independent paths able to grant the same privileges**, security against a given attack class is often dominated by **the easiest accepted path to exploit**. This is threat analysis, not a formula picking the lowest AAL number and assuming the entire system sits there: you must examine reachable paths, supplemental conditions, and post-auth authorization.

### Example: Distinguishing "Strongly Enrolled" from "Just Strongly Authenticated"

A user's account has both a passkey and SMS OTP. If they just logged in using password + SMS, the service **must not** mark that session as "phishing-resistant authenticated" merely because the account also has a passkey.

To grant permissions requiring phishing resistance, the service must inspect **the actual method used during authentication** or require reauthentication with a policy-compliant method.

## 4. AAL and Supplemental Properties: Never Replace All Requirements with One Number

NIST SP 800-63B defines **Authentication Assurance Levels (AAL)** with requirements for authenticators, verifiers, replay resistance, channel protection, and lifecycle.

At a high level:

| Level | Meaning for This Lesson | What Must Not Be Concluded |
| --- | --- | --- |
| **AAL1** | Accepts methods suitable for baseline assurance, which may be single-factor. | An AAL1 session may enter all resources because the account also holds AAL2/AAL3 authenticators. |
| **AAL2** | Demands evidence from two factor categories or a qualifying multi-factor authenticator, plus matching technical requirements. | Every two-step method is phishing-resistant or automatically AAL2-compliant. |
| **AAL3** | Demands stronger cryptographic methods, phishing resistance, hardware/key-protection rules, authentication intent, and standard operations. | Any hardware key or passkey automatically satisfies AAL3. |

Under **NIST SP 800-63B-4**, an AAL2 verifier must **offer at least one phishing-resistant option**; AAL3 **requires phishing resistance**. However, offering a phishing-resistant option at AAL2 does not mean **every AAL2 session** is phishing-resistant. [NIST SP 800-63B-4, AAL2/AAL3](https://pages.nist.gov/800-63-4/sp800-63b/aal/)

Hence, a resource policy can require **simultaneously**:

- Appropriate minimum **AAL**.
- **Phishing resistance**: must use a method bound to the exact service, rejecting relayable OTPs.
- **Authenticator/device policy**: hardware type, key exportability/sync rules, or managed devices if risk impact demands.
- **Authentication freshness**: the authentication/reauthentication event must be recent enough for the protected operation.
- **Account and session state**: permissions remain valid, and the session is neither stolen nor revoked.

**Password + TOTP** can be MFA without providing WebAuthn's phishing resistance. A **passkey with user verification** can provide cryptographic MFA and phishing resistance, yet exact AAL still depends on authenticator design and remaining requirements.

### "Required Assurance Level" Is a Resource Policy, Not a Static Trait of Every Session

For instance, an employee may be permitted to **read internal announcements** after a low-risk-appropriate authentication event, yet when **changing security settings or approving payments**, they must present stronger proof. Moving from low-risk actions to privileged actions typically calls for **step-up authentication**, rather than escalating rights on a weak prior session.

## 5. Matrix of Fallback Methods and Protection-Lowering Risks

The table below distinguishes mechanism traits and risks. It **does not certify AAL** for any specific service.

| Fallback Method or Path | Operational Benefit | Protection-Lowering Risk | Handling Approach |
| --- | --- | --- | --- |
| **Second FIDO2 key with UV**, separately registered | Backup on primary key loss, retains website binding. | Weak issuance/revocation, stored together, non-compliant key policy. | Suitable fallback for phishing-resistant policies if verified compliant. |
| **Another passkey with UV** on an allowed device | Convenient, recoverable across devices. | Sync/recovery ecosystem and device type mismatching policy. | Check credential type, UV, RP binding, and device rules. |
| **Smart card + PIN via mTLS** | Cryptographic auth, can be phishing-resistant with proper protocol. | PKI infrastructure, cert revocation, readers, client/SSO integration. | Accept if evidence and assurance meet policy, not by the "card" label. |
| **Password + TOTP** | Easy to deploy and works offline to generate codes. | OTP can be phished/relayed; seed may leak alongside password. | Can fit resources requiring MFA **without** mandatory phishing resistance. |
| **Password + SMS/voice OTP** | Accessible in certain circumstances. | SIM swap, number hijacking, OTP relay, carrier outages. | Treat as restricted method, apply risk policy; do not default as substitute for phishing resistance. |
| **Push confirmation** | Convenient, avoids typing codes. | MFA fatigue, accidental approval; number matching vs. plain differs. | Evaluate actual protocol, challenge binding, and rate limits; never call it phishing-resistant. |
| **Single-use recovery codes** | Prevents lockouts when devices are lost. | Codes lost/stolen, reused, stored next to passwords. | Use inside policy-governed **recovery flows**, never record as phishing-resistant login. |
| **Email link or code** | Easy reachability, aids certain workflows. | Mailbox compromised, shares recovery channel, lacks reliable independence. | Do not recognize by default as an out-of-band MFA authenticator per NIST. |
| **Helpdesk MFA reset** | Covers loss of all authenticators. | Impersonation over phone/chat, abused support rights. | Require proper identity verification, authorization, approvals, and audit trails. |
| **Break-glass account** | Preserves handling of rare outages. | Becomes backdoor, long-lived unmonitored credentials. | Manage separately, restrict scope/use, and enforce dedicated monitoring. |

**Note:** a weaker method may be valid for a low-risk feature yet **invalid** to grant privileges for an operation demanding phishing resistance. Avoid blanket rules like "if the primary method breaks, let SMS access everything."

## 6. Designing Policy by Resource and Action

Instead of toggling one **"MFA required"** switch across everything, define policies based on compromise impact.

Illustrative example for an organization:

| Resource / Action | Illustrative Requirement | Allowed Fallback Methods | Must Never Grant Access Via |
| --- | --- | --- | --- |
| Reading low-sensitivity internal notices | Low-risk authentication, session management. | Alternative methods approved for this tier. | Revoked sessions or invalid identities. |
| Viewing HR profiles | Org-policy-compliant MFA; valid session. | Backup authenticator with equal required assurance. | Password-only or unverified email links. |
| Administering identity, API keys, and MFA configs | **Phishing-resistant** MFA and recent step-up. | Another key/passkey/cryptographic card meeting the same requirement. | Password + relayable OTP, SMS-only, or helpdesk bypass. |
| Approving critical financial transactions | Strong auth and transaction context/checks per policy. | Compliant fallback method, possibly plus extra approval. | Stale session from another task or transaction-unbound code. |
| Recovering when all authenticators are lost | Dedicated **account recovery workflow** per assurance/proofing status. | Defined, audited recovery methods. | Auto-granting full admin session after one confirmation email. |

**This is a sample policy table**, not a mandatory NIST prescription for every app category. Organizations must derive AAL and supplemental attributes from risk analysis, laws, privacy, and operational continuity.

### 6.1. Policy Floor – Minimum Threshold That Cannot Be Bypassed

Each resource or action needs a **minimum authentication floor**. Users proceed only if their actual method meets that floor, or they complete an additional authentication event satisfying it.

A simple policy might state:

```text
Reading public pages:
  No authentication required.

Viewing employee profile data:
  Require authentication at evaluated assurance level.
  May use one of the methods approved for that level.

Rotating administrative access keys:
  Mandate phishing-resistant MFA.
  Require sufficiently fresh reauthentication.
  Reject SMS or email branches for granting this privilege.

Lost all authenticators:
  Do not automatically lower admin threshold.
  Route to a dedicated, approved recovery process.
```

This allows **supporting multiple methods** without necessarily **lowering assurance**: users pick a path commensurate with the privileges they request.

### 6.2. Invariant Rule to Uphold

A policy engine can enforce:

\[
\text{Allow access}
\iff
\text{Actual evidence satisfies all resource requirements}
\]

Here "all requirements" can include AAL, phishing resistance, device conditions, authentication timestamp, and account status. **Never infer** that because a user was once issued a strong authenticator, the current login counts as strong.

## 7. Decision Model When a User Clicks "Use Another Method"

A safe method-selection flow must decide **before issuing sessions/privileges**, not patch assurance labels afterward.

```mermaid
flowchart TD
    A["User requests resource / operation"] --> B["Determine AAL and supplemental requirements"]
    B --> C["List registered authenticators"]
    C --> D{"Permitted method meets requirement?"}
    D -->|Yes| E["Let user pick qualifying method"]
    E --> F["Verify proof and check policy"]
    F --> G{"Meets requirement right now?"}
    G -->|Yes| H["Grant access and record actual auth attributes"]
    G -->|No| I["Deny or require step-up"]
    D -->|No| J{"Valid low-level session for low-sensitivity rights?"}
    J -->|Yes| K["Grant low-level rights only; block target resource"]
    J -->|No| L["Controlled account recovery / re-enrollment"]
    K --> L
    I --> L
```

Key branches:

- **Policy-compliant fallback:** allows corresponding login/approval; this is backup, **not a downgrade**.
- **Fallback below policy yet valid for lower rights:** grant **lower rights only**, never label the session as meeting high requirements.
- **No compliant authenticator remains:** route to **controlled recovery or re-issuance**, instead of adding a weak login choice mid-session.
- **Verification service outage:** never default "unable to check" into "authenticated."

### Distinguishing Alternative Login from Recovery

The **"Use backup key"** branch—pre-registered and policy-compliant—can be a normal login. The **"I lost all authenticators"** branch lacks sufficient proof and typically must enter **recovery** under a separate rule set.

Never merge both branches into one generic form saying "enter email address, click link, skip MFA" for all access.

## 8. Enroll Right from the Start: Prevent Fallback Risk Before Devices Are Lost

NIST SP 800-63B-4 recommends maintaining **at least two distinct ways to authenticate** to reduce recovery needs, while requiring CSPs to allow binding multiple authenticators and retain records of bound methods. [NIST SP 800-63B-4 – Authenticator Binding](https://pages.nist.gov/800-63-4/sp800-63b.html)

A good enrollment plan:

1. Select a **primary method** per target assurance level.
2. Prepare a **backup method before incidents**, not waiting until a user loses their key.
3. Enroll new methods via a **properly authenticated workflow**, verifying the device/method actually works.
4. Record attributes: method type, phishing resistance, user verification requirement, binding date, and status.
5. Send an **independent notification** to the account owner when adding or replacing authenticators.
6. Guide storage so all methods are not lost simultaneously—e.g., do not carry primary and backup keys in the exact same bag.
7. Run a brief backup-usage test on authorized devices where feasible.

For administrators, two properly managed independent FIDO2 keys increase availability while retaining phishing resistance. For general users, devices and accessibility vary; allow risk-appropriate methods without forcing everyone to buy a personal smartphone.

### 8.1. Adding an Authenticator Is a Major Security Change

An attacker who hijacked a login session can try to add their own authenticator, then use it for persistent access. Hence, **never rely solely on an old active session** to allow adding or removing authenticators.

You need:

- Reauthentication or step-up before the change per policy.
- Recording **who, when, and in what context** requested binding.
- Notification to known channels with a way to report unauthorized edits.
- Rate limits, unusual device/location monitoring, and extra approval for privileged accounts.
- Revoking suspicious sessions after detecting unauthorized bindings.

NIST has specific rules for **assurance levels when binding new authenticators**, depending on existing account auth capabilities and the new authenticator's intended level. Never turn those conditions into a simplistic "logged in = can add a key" rule.

## 9. Lost Authenticators: Handling Three Distinct Scenarios

### 9.1. Lost Primary Authenticator, Strong Backup Remains

This is the ideal case. The user uses their **registered backup authenticator** through normal login if compliant, then:

- Reports loss and **revokes the primary authenticator**.
- Checks for anomalous sessions/devices.
- Enrolls a replacement authenticator under the binding workflow.
- Confirms the new method works and notifications were sent.

No weaker recovery flow is needed while commensurate authentication remains available.

### 9.2. One Factor Remains, Insufficient for the Target Resource

For instance, the user still has a password, yet the admin account requires a phishing-resistant method. **Having a working password** does not grant permission to alter MFA or administer systems.

They may be allowed into a **restricted-function support area**, yet issuing new authenticators or unlocking high privileges still requires proper verification. Support areas must never automatically mint admin sessions.

### 9.3. Lost All Authenticators

This is **account recovery**: the requester must be verified via a pre-defined workflow relying on verified info/accounts, secure recovery methods, or repeated identity proofing when appropriate.

Per **NIST SP 800-63B-4**, recognized recovery method categories include *saved recovery codes*, *issued recovery codes*, *recovery contacts*, and *repeated identity proofing*. Exact combination rules vary by **the account's maximum AAL and identity proofing status (IAL)**; never claim "any single recovery code always suffices to recover an AAL2/AAL3 account." [NIST SP 800-63B-4 – Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html)

Post-recovery actions:

1. Bind an approved new authenticator.
2. Revoke lost/suspected-compromised authenticators.
3. Review at-risk sessions/tokens and privileges.
4. Notify of recovery via managed channels.
5. Log the event and monitor for anomalies afterward.

**Recovery is not a "zero-check shortcut."** A rigorous recovery flow intentionally takes more steps than normal login when no required authenticators remain.

## 10. Recovery Codes: Useful Backup, Never Automatically High-Level Login

A *recovery code* handles access-loss emergencies. It is usually issued **before an incident** or via a defined recovery workflow.

A proper policy must:

- Use **random codes with sufficient entropy per applicable standards**, unpredictable and unrelated to personal info.
- Limit attempts, apply expiration where appropriate, and enforce **single-use**.
- Store codes/secrets securely; never send over chat or keep public screenshots.
- Validate codes in the **exact account and recovery-operation context**.
- Notify when a code is used; track revocation or re-issuance.
- Never log plaintext codes in logs, tickets, or dashboards.
- When backup codes are lost, use a verified re-issuance workflow; never let support read secret codes aloud to callers.

**Distinction in nature:** a **recovery code** can serve inside a standard-compliant recovery flow with supplemental requirements. Calling a code "one-time" does not make it **phishing-resistant**, nor usable in place of a FIDO2 key to jump straight into an admin portal.

### Two Common Mistakes

1. Storing recovery codes in the same unprotected file as passwords, creating a **common point of failure**.
2. Allowing a recovery code to be reused indefinitely or permitting unlimited reset attempts, giving attackers wide brute-force opportunities.

## 11. Factor-Change Mechanisms and Support Incidents

Attackers often skip breaking cryptography; instead, they ask to:

- **Change the OTP phone number** to one they control.
- **Remove a registered security key** or add a new device.
- **Change the recovery email** right before requesting a reset.
- Request **"emergency login"** claiming a lost phone, travel, or lockout.
- Pressure support staff to **bypass waiting periods**, attempt limits, or approvals.

Controls:

| Operation | Conditions to Enforce |
| --- | --- |
| Add new authenticator | Appropriate reauthentication, verify new authenticator works, independent notification. |
| Remove last authenticator meeting required level | Block direct action if it strips mandatory auth capability; route to approved workflow. |
| Change recovery phone/email | Verify ownership/change authority per policy; consider alerting old channel and protective delays if needed. |
| Helpdesk reset | Identity verification via suitable evidence, limited support staff permissions, approval, and logging. |
| Reset amid attack indicators | Increase monitoring, halt or escalate to security team; never waive steps because the user is "in a rush." |
| Revoke lost authenticator | Invalidate exact credential, review issued sessions, and check remaining methods. |

**Change notifications** are vital for spotting unauthorized edits, yet **are not authentication proof**. An alert email goes out after a change; it does not replace verifying the person truly requesting the change.

OWASP emphasizes that changing factors or resetting MFA is a high-risk operation requiring reauthentication, alerts, and sensitivity-aligned controls. [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)

## 12. SSO, Legacy Apps, and Sessions: Three Easily Missed Paths

### 12.1. SSO Does Not Automatically Propagate the Right Assurance Level

With **Single Sign-On (SSO)**, an *Identity Provider (IdP)* authenticates the user and returns an authentication result/token to the application (*Relying Party – RP*).

Suppose an admin app requires **phishing-resistant** authentication, yet the IdP lets the user pick password + TOTP. If the app checks only that the token says "login succeeded" without **examining the actual method used**, it can over-grant privileges.

A proper integration must:

1. Define the exact authentication attributes the RP requires.
2. Request the IdP to enforce the appropriate method for the action/resource.
3. Validate the assertion/token and context: issuer, audience, signature, expiration, session state, and **authentication level/method info** if supported by the protocol.
4. Trust assurance-level claims only under a **semantic contract** between IdP and RP.
5. Demand **step-up** if the current result is insufficient or stale.

In OIDC, `acr` (*Authentication Context Class Reference*), `amr` (*Authentication Methods References*), and `auth_time` can convey authentication context when properly implemented. However, **value names and meanings are not uniform across all vendors**; an arbitrary `acr` string is not automatic proof of AAL or phishing resistance. SAML similarly requires verifying agreed assertion contents and authentication profiles.

### 12.2. Legacy Authentication and Long-Lived Tokens

An organization might mandate MFA on modern web apps while still leaving other doors open:

- Legacy client protocols lacking support for equivalent MFA policies.
- Application passwords created before MFA was enabled.
- Long-lived API/refresh tokens skipping device or step-up checks.
- Internal services trusting only network location or an identity header.
- Pre-authenticated browser sessions not re-checked when hitting privileged operations.

These paths require **independent inspection**. The fix is not "popping up an OTP screen on every automated task," but picking the right model: legacy protocols should be restricted/disabled if non-compliant; **machine-to-machine accounts** use workload identities, keys/certificates, lifecycles, and least privilege rather than human interactive MFA.

### 12.3. Authenticated Sessions Have Attributes and Age

A session started with a strong method may still require **reauthentication** before sensitive actions or after a timeout. Conversely, a session opened via a weak fallback must not be "upgraded in label" until fresh proof arrives.

Policy should track:

| Attribute | Verification Question |
| --- | --- |
| **Method used** | FIDO2/cryptographic key, TOTP, SMS, or something else? |
| **Verified factors** | Are required factor categories and authenticator properties satisfied? |
| **Phishing resistance** | Is proof bound to the exact verifier/origin/channel? |
| **Timestamp** | Is authentication/reauthentication fresh enough for the operation? |
| **Device / context** | Does it satisfy managed-device or risk policies? |
| **Session status** | Is the session/token revoked, anomalously altered, or expired? |

Never use the fact that a user **authenticated strongly last week** to satisfy a current step-up requirement.

## 13. Emergency Exceptions and MFA Provider Outages

A **break-glass** path can be necessary for operational continuity, especially when an identity provider or MFA service breaks. However, **emergency does not mean zero controls**.

A safer design requires:

- **Pre-governed and pre-approved** emergency identities, never improvised mid-outage.
- Explicit purpose, permission scope, credential holders, activation triggers, and duration.
- Protected emergency methods—such as credentials/devices stored and released under multi-person controls where appropriate.
- Monitoring every use, immediate alerts, retained event evidence, and post-incident review.
- Periodic testing to ensure **usability when truly needed**, without creating permanent daily-use exceptions.
- Rotating/revoking credentials if exposed or after emergency operations per policy.

**Never use break-glass to self-label a session as high MFA/AAL** without matching evidence. If management authorizes special access, that is an **approved risk exception** with its own privileges and accountability, not a normal session passing technical requirements.

### When Must Operations Be Denied or Delayed?

Suppose a user wants to change the owner of an admin key, yet their primary key is lost, no backup key remains, and the recovery provider is also down. If policy-compliant identity verification or authorization conditions cannot be met, the safe option may be **denying or delaying the operation** and routing to controlled manual handling.

**Fail closed** means not granting access on substandard proof. It does not mean abandoning users: organizations should prepare sufficiently strong recovery paths and accessibility support before outages strike.

## 14. Availability and Accessibility Without Lowering Security

A policy permitting only one phone type or one key form factor can lock out legitimate users upon device loss. Notably, not everyone owns a personal smartphone, has reliable connectivity, or can use biometrics.

Practical measures:

- Provide **assurance-equivalent options**, such as org-issued security keys instead of requiring personal phones.
- Allow enrolling **multiple independent authenticators** where workflows permit.
- Teach users how to safeguard backup keys and use alternative methods before incidents happen.
- Support assistive devices and accessible solutions for users with disabilities.
- Avoid forcing users to **share** keys/PINs or borrow colleagues' devices to pass checks.
- Track users with only one authenticator and resolve backup gaps before enforcing stricter policies.
- Evaluate synced passkeys: availability rises, yet sync-account protection and key exportability can affect privileged-account eligibility.

The right goal is not "more steps means safer," but **one or more strong, usable, and recoverable login methods**, paired with an appropriate recovery workflow for rare cases.

## 15. Anti-MFA-Downgrade Test Suite

You cannot conclude a policy succeeds merely because the **main screen** prompts for a FIDO2 key. Test every access-granting path in an authorized environment.

| Scenario | Test Action | Required Outcome |
| --- | --- | --- |
| **Primary path** | Authenticate with valid phishing-resistant method. | Grant exact permission scope and record accurate auth attributes. |
| **Equivalent fallback** | Use pre-registered same-level backup key. | Permitted per policy, clearly logged. |
| **Weak fallback for strong action** | Pick SMS/TOTP when requesting a phishing-resistant-mandatory task. | High privilege denied; require qualifying method or reject. |
| **Low-level session → privileged task** | Log in via low-assurance method, then open admin screen. | Blocked and step-up required. |
| **Lost primary key** | Use registered backup key. | Continue without security reset; lost key revoked. |
| **Lost all authenticators** | Walk through simulated recovery workflow. | Full admin session never granted before recovery satisfies policy. |
| **Adding authenticator with old session** | From a long-lived session, request adding a new key. | Reauthentication at needed level, notification, and audit. |
| **Changing phone number** | Request moving OTP to a new number. | Change verified; full privileges never granted solely from new number. |
| **Recovery code used twice** | Reuse an already consumed code. | Denied, rate-limited, safely logged. |
| **Helpdesk pressured** | Simulate "urgent MFA removal" without evidence. | Denied reset without verification/approval. |
| **Legacy client** | Test old login/token path in lab. | Cannot bypass mandatory level or is properly restricted. |
| **SSO assertion missing context** | RP receives valid token lacking proof of required method. | Never infers phishing resistance / high AAL from generic token. |
| **Stale session** | Access action requiring reauthentication. | Forces reauthentication rather than trusting historical login method. |
| **MFA provider outage** | Simulate MFA provider unavailable. | Does not auto-fail-over to full-privilege single-factor access. |
| **Break-glass account** | Drill per approved workflow. | Restricted rights, logged, alerted, and exception closed on schedule. |
| **Revoked key** | Retry with lost/deleted authenticator. | Proof no longer accepted. |

**Never test social-engineering staff outside authorized scope.** Use test participants and lab environments; never send real phishing emails/SMS or reset other people's accounts to test.

## 16. Runbook When a Non-Compliant Fallback Is Discovered

Suppose security discovers an admin account used an SMS branch to enter an app requiring phishing-resistant MFA.

1. **Document scope:** app, actual method, timestamps, identity, and granted rights; keep OTPs/secrets out of logs.
2. **Check for exploitation:** inspect sessions/tokens, login events, authenticator changes, privileged actions, and SIM-swap/phishing indicators as available.
3. **Immediately restrict the weak path:** stop granting high privileges via that fallback or constrain rights per policy; avoid disabling valid logins unnecessarily.
4. **Revoke risky sessions/tokens:** especially sessions minted with wrong assurance labels.
5. **Re-verify identity and re-secure account** if compromise signs appear; revoke rogue authenticators, re-enroll compliant methods.
6. **Fix policy at IdP/RP, legacy clients, helpdesk, and recovery** at the root cause, not merely editing UI text.
7. **Re-test the entire matrix** before restoring full privileges, including token/SSO flows.
8. **Record evidence and add monitoring** to catch high-privilege sessions lacking matching authentication methods in the future.

If the flaw stems from an SSO configuration shared across apps, assess every app relying on the same authentication claims. One logic bug **at the identity provider** can cascade across many services.

## 17. Operational Metrics to Monitor

A solid policy measures both **assurance** and **recoverability**:

| Metric | Question Answered |
| --- | --- |
| **Percentage of privileged accounts with strong backups** | Does losing one key force weak recovery or operational outage? |
| **Count of sub-floor fallback paths still able to grant rights** | Have all protection-lowering branches been closed? |
| **Percentage of privileged actions with compliant phishing-resistant auth and reauth** | Is action-time evidence meeting policy? |
| **Authenticator add/remove/replace event count** | Are there spikes or anomalies by account/group? |
| **Time to revoke lost authenticators** | How long does the exposure window last after loss is reported? |
| **Account recovery frequency and outcomes** | Is recovery too easily abused or locking out legitimate users? |
| **Break-glass uses and exception closure times** | Are exceptions turning into routine access paths? |
| **Errors from SSO/legacy clients** | Are sessions over-privileged when method info is missing? |

Avoid a misleading metric: **"100% of accounts have MFA enabled."** It fails to show which methods accounts actually log in with, whether recovery is weak, which sessions are over-privileged, or whether legacy paths are blocked.

## 18. Exercises and Self-Assessment Questions

### Scenario A – Primary FIDO2 Key Lost

An admin has a registered second FIDO2 key requiring user verification and meeting organizational policy.

**Analysis:** should the second key be allowed without lowering protection? What revocation/notification steps are needed after successful use? If the backup key is also lost, how does that differ?

**Hint:** equivalent backup sustains policy; losing all methods shifts to account recovery.

### Scenario B – "Try Another Way" via SMS

A portal offers WebAuthn and password + SMS. A user needs to view internal notices and then approve an admin permission change.

**Analysis:** should SMS access both actions? How can a low-assurance method serve low-risk features without granting high privileges? How should the step-up event be logged?

**Hint:** assurance is an attribute of the **authentication event/session and requested privilege**, not a blanket account label.

### Scenario C – Helpdesk Permits Removing MFA

A caller supplies date of birth, manager's name, and current phone number, demanding an authenticator reset due to an "expiring transaction deadline."

**Analysis:** why might those details be insufficient? Which workflow verifies true identity? What auditing and notifications are needed? Why must time pressure never justify skipping steps?

### Scenario D – SSO App Misinterprets Authentication Level

The IdP returns a login-success token, yet the app fails to distinguish FIDO2 from password + TOTP. Both receive permission to rotate secrets.

**Analysis:** pinpoint the flaw in the IdP–RP contract. If trustworthy context is unavailable, how should the app behave? Which paths need new tests?

### Policy-Design Exercise

For a hypothetical system with three roles—**general user, sensitive-records handler, administrator**—create a table for each role specifying:

- Primary method and pre-registered backup method.
- Required AAL and supplemental attributes per action tier.
- Handling when only a weaker method remains.
- Workflow when all authenticators are lost.
- Reauthentication requirements before changing MFA.
- One test proving **weak paths cannot grant strong privileges**.

Do not use real account data, OTP codes, private keys, or real recovery codes in your exercise.

### Review Questions

1. How do backup authenticators, alternative login paths, and account recovery differ?
2. Why can two properly provisioned FIDO2 keys boost availability without creating a downgrade?
3. Why does "account has a passkey" fail to prove a recent SMS login was phishing-resistant?
4. How can AAL and phishing-resistance requirements vary by task?
5. When must step-up occur instead of adding permissions to an existing session?
6. Is a single-use recovery code inherently a phishing-resistant authenticator?
7. Why is changing the recovery email/phone a sensitive operation?
8. When the IdP reports "login succeeded," what else must the RP know before granting privileges?
9. Why can a legacy protocol or long-lived token break a new MFA policy?
10. Can MFA provider outages be handled without dropping all checks?
11. What risks arise when break-glass becomes a daily-use account?
12. What criteria are needed to assert a policy **forbids lowering assurance levels**?

## 19. References and Conclusion

Reference documents for real-world policy:

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): AAL levels, authenticator types, binding, loss/revocation, notifications, and account recovery.
- [NIST SP 800-63B-4 – Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1–AAL3 requirements, phishing resistance, and verification rules.
- [NIST SP 800-63B-4 – Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): authenticator verification, secret protection, rate limiting, and replay defense.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): downgrades, fallbacks, MFA resets, recovery, and real-world attack patterns.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, session policy, credential edits, and error handling.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): passkey mechanisms, website binding, and choosing phishing-resistant backups.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): authentication context claims `acr`, `amr`, `auth_time`, and authentication request parameters.
- [IETF RFC 9700 – OAuth 2.0 Security Best Current Practice](https://datatracker.ietf.org/doc/html/rfc9700): OAuth protocol security requirements; does not replace AAL/MFA policies yet relates to protecting access flows/tokens.

**Conclusion:** fallback methods are essential to prevent users from locking themselves out when losing devices, yet **must never quietly become bypasses around mandatory assurance levels**. Alternative logins, adding authenticators, account recovery, and emergency access are **distinct operations** with different conditions and security consequences.

A mature policy asks: **"Does the actual evidence of the branch being used suffice for this resource/action, and if the user loses all authenticators, how do we restore legitimate access without opening the door to impersonators?"**
