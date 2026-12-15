# Exception Policies, Fallback Methods, and Downgrade Risks

An organization requires administrators to log in with a phishing-resistant FIDO2 security key. When a key is lost, the administrator calls support and is granted login access using only an SMS code. Attackers do not need to defeat FIDO2: they only need to impersonate someone who lost a key, hijack the phone number, or exploit the support process. **A weaker fallback path can become the primary attack vector**, even when normal login is strongly protected.

On the other hand, a policy allowing no fallback whatsoever also creates problems: users who lose devices, people unable to use biometrics, or staff responding to infrastructure incidents can be locked out of the system. A good policy must solve **availability, accessibility, and authentication assurance** together, rather than simply forcing everyone onto one method.

This lesson belongs to the **Method Selection and Policy** chapter in module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, aiming to understand the nature of multi-factor authentication and related factors. The content covers general security and is **independent of any specific programming language, software, or vendor**.

After this lesson, you will be able to:

- Distinguish **fallback**, **exception**, **account recovery**, **step-up authentication**, and **emergency (break-glass) access**.
- Detect protection-downgrade paths from FIDO2/passkeys to OTP, email, SMS, or insufficiently strict support actions.
- Select alternative methods based on account risk, access privileges, assurance level, and accessibility.
- Build an exception workflow with verification, approval, restricted scope, expiration, logging, and revocation.
- Design device-loss and emergency-access procedures without creating permanent backdoors.
- Test login paths, MFA re-enrollment, existing sessions, and operations during identity provider outages.

## 1. The Problem to Solve: There Is Never Just One Login Path

An account typically has multiple paths leading to access:

```mermaid
flowchart TD
    A["Account access request"] --> B{"Which path is used?"}
    B --> C["Primary login: FIDO2/passkey"]
    B --> D["Registered fallback method"]
    B --> E["Forgot/lost all authenticators"]
    B --> F["Exception or emergency access"]
    C --> G["Check policy conditions"]
    D --> G
    E --> G
    F --> G
    G --> H{"Assurance, permissions, and risk appropriate?"}
    H -->|Yes| I["Grant exact access scope"]
    H -->|No| J["Deny or allow limited recovery workflow only"]
```

Evaluating security solely on the primary login branch is insufficient. An attacker usually picks **the easiest branch to bypass that still achieves their goal**. If passkey login requires a trusted device, yet the "I lost my passkey" flow only asks for date of birth, the defensive value of passkeys is severely degraded.

This does not mean systems must forbid all weaker methods in every circumstance. It means **each branch must have its own permission policy, verification, and limits**, rather than automatically inheriting all privileges of the strongest branch.

## 2. Five Concepts That Must Not Be Conflated

| Concept | When Does It Occur? | Goal | Control Question |
| --- | --- | --- | --- |
| **Fallback method (*fallback*)** | User cannot or prefers not to use the primary method | Authenticate using another accepted authenticator | Does that method provide enough assurance for the requested action? |
| **Policy exception (*exception*)** | Case permitted to temporarily deviate from standard policy | Maintain work within approved limits | Who approved it, what scope, for how long, and who monitors it? |
| **Account recovery (*account recovery*)** | User loses control of required authenticators | Re-establish account control and enroll new factors | How is it verified that the requester truly has recovery authority? |
| **Step-up authentication (*step-up*)** | Current session is not strong enough or fresh enough for a sensitive operation | Require stronger evidence or reauthentication | Which factors were verified, when, and for what action? |
| **Emergency access (*break-glass*)** | Severe incident makes normal flows unavailable | Recover essential services under controlled conditions | Does the emergency mechanism operate independently and get audited? |

**Fallback does not equal exception.** A pre-registered backup security key meeting the same phishing-resistance requirements can be a normal method without relaxing policy. Conversely, temporarily accepting SMS instead of a FIDO2 requirement is a **change in protection level** and must be a risk decision, not silently treated as equivalent.

**Recovery does not mean immediately granting a full session.** The system may only allow performing **authenticator re-enrollment**, and then require logging in again at the required assurance level before accessing resources.

## 3. Identifying Protection Downgrade Risks

In this lesson, *authentication downgrade* refers to a situation where a request that should meet strong authentication conditions is accepted via **a weaker path**, such as through fallback, exception, inconsistent configuration, or recovery procedures.

A downgrade can be a controlled operational decision in special situations; risk arises when the system **fails to recognize, restrict, or monitor** the reduction in protection level.

### Three Common Types of Downgrade

**1. Method downgrade.** A service requires phishing-resistant FIDO2/WebAuthn authentication, yet permits substituting email or SMS codes while granting equivalent privileges. OTP codes can be phished or intercepted via inbox/SIM compromise.

**2. Process downgrade.** The primary login flow is well protected, but the helpdesk can clear MFA after checking name, date of birth, or easily discoverable profile info. Attackers do not need control of any registered authenticator.

**3. Scope downgrade.** An exception is granted to restore access during a support session, yet disables MFA for the whole account, all devices, or an entire user group—sometimes without an expiration date.

Another variant is **channel downgrade**: the website enforces MFA, while a legacy protocol, mobile app, API, or admin portal still permits password-only login. Policy must evaluate **every channel entering the same resource**.

### Weakest-Link Model

```mermaid
flowchart LR
    ATT["Attacker wants to take over account"] --> STRONG["Primary login has FIDO2"]
    ATT --> SUPPORT["Impersonate user to request MFA reset"]
    ATT --> EMAIL["Compromise recovery mailbox"]
    ATT --> LEGACY["Find legacy login channel"]
    STRONG --> GOOD["Resistant to typical phishing"]
    SUPPORT --> BYPASS["If support lacks controls"]
    EMAIL --> BYPASS
    LEGACY --> BYPASS
    BYPASS --> RISK["Can bypass strong policy"]
```

This is an **attack-path model**, not a probability formula. Actual assurance also depends on identity verification at enrollment, permissions of issued sessions, token protection, and subsequent detection/revocation capabilities.

## 4. Assurance Levels of Fallback Methods

Different methods do not share the same resistance to phishing, cloning, and device loss.

| Method | Value as a Fallback | Limitations to Document in Policy |
| --- | --- | --- |
| **Second registered FIDO2 security key** | Can maintain phishing-resistant authentication when the primary key is lost | Must be pre-registered, stored safely, and revoked when lost |
| **Passkey on another trusted device** | Allows continued login without falling back to a weaker method | Evaluate user verification, device protection, sync, and recovery flows |
| **TOTP from a registered app** | Useful when no FIDO2 key is available and a second factor is still needed | Codes can be relayed in phishing; not equivalent to phishing-resistant MFA |
| **Push via a registered app** | Easy to use, can add number matching/context | Risk of MFA fatigue, accidental approval, or device theft |
| **SMS OTP** | May fit certain user groups when no better option exists | SIM swap, phishing, number porting, dead zones; does not meet phishing-resistant policy |
| **Email code/link** | Helpful in some confirmation or recovery flows | Mailbox may be compromised or rely on the same password/session; not an independent factor by itself |
| **Single-use recovery codes** | Rescues account when devices are lost | Sensitive proof, can be copied; protect and limit as a recovery path |
| **Support verification** | Handles cases where no self-service method remains | Vulnerable to social engineering; requires dedicated verification, approval, and audit |

**A recovery code is not automatically MFA.** It can serve as a tool to open a restricted recovery flow, but does not necessarily substitute for two independent factor categories or a phishing-resistant authenticator. Its usage must be explicitly governed by policy.

### Evaluating "Strong Enough" Is More Than Counting Factors

A decision should evaluate simultaneously:

- **Factor categories:** knowledge, possession/control, biometric; are they genuinely independent by design?
- **Phishing resistance:** is proof bound to the legitimate service, such as properly implemented WebAuthn/FIDO2, or can codes be relayed?
- **Authenticator state:** was it pre-registered, is it still trusted, are there signs of loss or duplication?
- **Recovery trustworthiness:** what evidence proves the requester is authorized, and does it depend on the same suspected-compromised account?
- **Permissions and resources:** accessing ordinary data, financial actions, or administrative privileges?
- **Authentication freshness:** did the user just authenticate, or are they relying on an old session?

NIST or industry assurance levels must be applied per the **exact standard version and compliance profile**. You cannot label an entire account "AAL2" or "AAL3" simply because a vendor toggled an MFA option on.

## 5. Start Policy with Data and Risk

Rather than deciding "everyone gets SMS when they lose a key," build a **policy table by account tier and action**.

| Risk Tier | Example | Routine Login | When Primary Method Is Lost |
| --- | --- | --- | --- |
| **Standard** | User reading low-sensitivity information | Service-policy-compliant MFA | May use another registered method or controlled recovery |
| **Sensitive** | Personal records, finance, customer data | Strong MFA, prefer phishing-resistant if risk warrants | Evaluated fallback; restrict sensitive actions until assured recovery |
| **Privileged** | IAM, system, and critical data administration | Phishing-resistant auth and matching session controls | Prefer backup authenticator at same level; otherwise dedicated emergency/recovery flow, do not auto-downgrade to SMS |

This table is an **evaluation framework**, not a mandatory classification from any single standard. Systems with legal regulations, customer mandates, or industry standards must use their specific criteria.

### Keep "Verified" Separate from "Authorized"

In an exception flow, a user might be verified as the account owner, yet **still lack sufficient authentication assurance** to access all resources.

Example:

```text
Request: security key lost, need to re-enroll a key.
Current evidence: passed approved recovery workflow.
Temporary permission: authenticator management page only.
Not temporarily granted: sensitive data export, API key creation, altering others' roles.
After enrolling new key: require reauthentication under primary policy.
```

This restores **access capability** without turning recovery evidence into a full administrative session.

## 6. Designing an Auditable Exception Process

An exception is a **time-bounded risk decision**, not an MFA on/off switch available to any support agent on demand.

### 6.1. Required Fields in a Request

| Field | Purpose |
| --- | --- |
| Person/account needing exception | Identify exact target, avoid applying to broad groups |
| Reason | Lost device, technical failure, accessibility limitation, system outage |
| Unavailable primary method | Distinguish temporary glitch from lost/stolen authenticator |
| Resources and actions needed | Constrain actual privilege scope |
| Evidence verifying requester authority | Never trust self-reported requester claims alone |
| Proposed alternative method | Assess downgrade risk and factor independence |
| Approver and implementer | Segregation of duties if risk level demands |
| Start time, expiration, revocation triggers | Prevent indefinite exceptions |
| Standard recovery plan | Define when MFA must be re-enrolled and the exception closed |
| Logs, alerts, and monitor owner | Provide operational evidence and incident response capability |

Never record **OTP codes, recovery codes, seeds, private keys, or passwords** in tickets as "proof." Tickets should hold event IDs, verification outcomes, and protected references, never the authentication secrets themselves.

### 6.2. Decision Workflow

```mermaid
flowchart TD
    A["User requests exception"] --> B["Identify identity/account and cause"]
    B --> C{"Registered backup method strong enough?"}
    C -->|Yes| D["Use normal fallback, no exception created"]
    C -->|No| E["Assess account and resource risk"]
    E --> F{"Safe recovery possible via standard process?"}
    F -->|Yes| G["Recovery with restricted permissions"]
    F -->|No| H["Propose exception with scope, expiry, owner"]
    H --> I{"Approved by authorized party?"}
    I -->|No| X["Deny / escalate to incident handling"]
    I -->|Yes| J["Grant minimal temporary access, log audit and alert"]
    J --> K["Re-enroll strong method and verify"]
    K --> L["Revoke exception and temp sessions, close record"]
    G --> K
```

Verification and approval steps must be **independent of any channel that may be under attack**. For instance, do not rely solely on an "I lost my phone" email sent from a potentially compromised mailbox and then reset OTP via that same email.

### 6.3. Least-Scope Principles

- **Per individual:** issue to a specific account, not exempting a whole group when one person hits an issue.
- **Per purpose:** only actions needed to resolve the issue or enroll a new authenticator.
- **Per time:** exceptions have an explicit expiration date/time or termination condition; never auto-renew by default.
- **Per scope:** if only one app is needed, do not open the entire SSO system or all APIs.
- **Per monitoring:** log activity, alert responsible parties, and maintain an immediate kill switch.

Duration thresholds have no universal value for all organizations. A window of a few minutes may make sense for re-issuing a factor; a broad outage may need another mechanism. **Choose duration based on verified risk and need**, rather than copying a number from an example.

### 6.4. Exception Expiration Must Actually Take Effect

Clearing an `exempt_from_mfa` flag upon expiration is **insufficient** if the user still holds a cookie or access token issued while the exception was active.

Explicitly define:

1. Upon expiration, **no new sessions may be issued** under the exception.
2. Sessions/tokens issued with downgraded authentication must be **expired, revoked, or restricted** per policy.
3. Before privileged actions, the system must check **authentication level and freshness**, not merely logged-in status.
4. Record proof that the exception was closed and the user returned to standard policy.

This is especially important when SSO-linked applications maintain separate session lifecycles from the identity provider.

## 7. Protecting Lost-Device and Account Recovery Flows

Attackers frequently target this area because legitimate users genuinely need assistance.

### 7.1. When the User Still Has a Backup Authenticator

The flow should prioritize:

1. User signs in with their **registered second FIDO2 key or passkey on another trusted device**.
2. Service checks authentication policy and requester permissions.
3. User removes/revokes the lost authenticator if needed; registers a new replacement method.
4. Service notifies on security changes and reviews existing sessions if the device was stolen.

If the fallback has the same assurance level, an exception is not strictly required. Still, verify **whether the backup device remains safe and belongs to the right person**, especially if the same sync ecosystem is suspected compromised.

### 7.2. When All Authenticators Are Lost

This is **account recovery**, carrying higher risk than routine login. The system must verify account ownership commensurately with risk, rather than just asking profile questions.

Combinable measures:

- Using pre-issued, protected recovery codes with attempt limits and single-use enforcement per policy.
- Checking **pre-established** factors or communication channels not suspected of compromise.
- Verifying via controlled organizational processes (e.g., in-person verification at the workplace), respecting privacy and identity requirements.
- Applying independent approval, waiting periods, and notifications to existing channels for high-risk changes.
- Granting **restricted recovery permissions** solely to enroll a new strong authenticator, rather than full access.

No single measure is always sufficient. A manager confirming identity over chat, a photo of an ID document, or personal knowledge questions **does not inherently** satisfy the assurance level required by policy.

### 7.3. If the Device Was Stolen Rather Than Just Lost

Beyond re-enrollment, assess:

- Can someone else unlock the device or use registered authenticators?
- Are logged-in application sessions on that device still active?
- Are there signs of another authenticator added, email changed, or API keys created?
- Should sessions, refresh tokens, and old credentials be revoked and an incident reported?

**Revoking a passkey or OTP seed does not automatically terminate previously issued sessions.** Session lifecycle management is part of the response plan.

## 8. Emergency Exceptions (*Break-Glass*) Differ from Daily Support

Emergency access exists to handle severe events such as centralized authentication outages, MFA provider unavailability, or an incident requiring restoration of essential operational access.

**Do not use break-glass as a convenient fallback every time a user misplaces a phone.** It requires its own workflow and level of oversight.

### Designing a Controlled Emergency Path

| Aspect | Questions and Principles |
| --- | --- |
| **Infrastructure independence** | If the primary IdP/MFA fails, does the emergency path depend entirely on the failing system? |
| **Permission scope** | Grant only permissions needed to recover; do not turn it into a shared daily account |
| **Secret storage** | How are emergency credentials protected, inventoried, and accessed under approved procedures? |
| **Activation criteria** | What incident qualifies; who confirms and who approves? |
| **Monitoring and alerts** | Is every use alerted, audited, and reviewed post-event? |
| **Post-use recovery** | Are credentials rotated/revoked, sessions terminated, changes reviewed, and the incident closed? |
| **Drills** | Is the path safely tested periodically without exposing credentials? |

In some architectures, emergency accounts may avoid the same MFA factor or provider as regular accounts to avoid **common-mode dependencies**. However, that **does not mean dropping all protections**: strong alternative controls aligned with the threat model are required, such as independent authentication, secure storage, approval, and monitoring.

### Risk of Emergency Accounts Becoming Backdoors

An unmonitored break-glass account can be abused long-term. Detect warning signs:

- Logins when no valid incident exists.
- Usage outside approved windows.
- Creation of additional accounts, credentials, or permanent privileges.
- Failure to revoke sessions/keys after recovery completes.
- Break-glass account used for daily tasks to skip MFA.

After every use, review **actions performed, impact, remaining sessions, and restored security posture**.

## 9. Alternative Methods for Accessibility

Not everyone can use biometrics, receive SMS, carry a smartphone, or tap a particular security key form factor. Mandating one single method can lock out legitimate users or push them toward account sharing.

**Accessibility must be designed in from the start**, rather than treated as an indefinite "security exception" simply because a user has device or physical constraints.

Example options:

- FIDO2 authenticators with a **PIN** instead of fingerprint where appropriate.
- Security keys with form factors and interaction modes matching the user's abilities.
- Passkeys on another registered device with proper user and device protection.
- Organization-evaluated fallback methods meeting work requirements, paired with compensating controls if needed.

A well-designed system provides **multiple sufficiently assured paths** rather than one strong path and one weak "backdoor." Users should not be forced to disclose health conditions or sensitive traits to multiple parties just to request an already policy-approved equivalent method.

## 10. Policy as a Decision Contract

A security team can describe requirements conceptually, independent of product:

```yaml
# Illustrative policy example, NOT a default IdP configuration
policy: privileged-operations
protected_actions:
  - manage_identity_providers
  - change_mfa_settings
  - create_privileged_api_keys
normal_authentication:
  phishing_resistant: true
  user_verification: required
  freshness: organization_defined
accepted_fallback:
  - second_registered_phishing_resistant_authenticator
recovery:
  mode: restricted_reenrollment_only
  independent_review: required
exception:
  default: deny
  require_approval: true
  require_expiration: true
  scope: single_account_and_approved_actions
  revoke_exception_sessions_on_expiration: true
audit:
  record_request_approval_use_and_closure: true
  never_record_otp_or_recovery_secrets: true
```

The above example is **policy documentation**, not syntax to paste verbatim into any IAM product. Terms like `organization_defined` require the organization to specify concrete conditions before enforcement.

### Human-Readable Decision Rules

```text
If current method satisfies the action's assurance requirement:
    Allow if the account also holds the proper authorization.
Else if a registered fallback satisfies the same requirement:
    Require authentication with that fallback.
Else if the user needs recovery:
    Allow only a verified, restricted-scope recovery flow.
Else if an approved, unexpired exception exists:
    Grant only the exact scope/duration of the exception.
Else:
    Deny and provide the official support channel.
```

An implementation must ensure **this decision is enforced where the resource is protected**, not merely by hiding buttons in the UI. If the UI blocks an action while the API still permits the privileged operation, the policy is not enforced.

### Distinguishing Reauthentication from Switching Methods

When a sensitive operation requires **fresher authentication**, rely on authentication timestamps and methods genuinely verified by the IdP/RP. A session opened yesterday does not become "fresh" just by refreshing the page.

With SSO/OIDC, fields like `auth_time`, `acr`, and `amr` may be available depending on protocol and bilateral agreements. **Never trust self-asserted client values**, and do not assume a claim name's presence proves policy compliance without checking issuer, audience, and agreed semantics.

## 11. Testing to Catch Unintended Downgrades

Exception testing does not just verify whether legitimate users can regain access; it must verify that **unqualified actors do not receive higher privileges**. Use test accounts and authorized environments; never impersonate real support requests for other people.

| Test Case | Required Outcome |
| --- | --- |
| User has a registered backup key | Can use eligible fallback without disabling account MFA requirements |
| User lost all factors, has not passed recovery | Full session not issued solely via an email code or self-assertion |
| User completes restricted recovery | Can only re-enroll an authenticator; cannot use privileged functions lacking primary auth |
| Support agent lacks approval authority | Cannot unilaterally create exceptions or clear MFA |
| Exception scoped to one app | Other APIs/apps do not automatically accept the exception |
| Expired exception | No new sessions issued under exception; old temp sessions handled per policy |
| Less phishing-resistant method used | Fails mandatory phishing-resistant gate for privileged actions |
| Primary method lost with signs of device theft | Affected credentials/sessions checked along with suspicious security changes |
| Primary IdP or MFA outage | Emergency process operates as designed with audit, without opening a default gate for all accounts |
| UI blocks, yet API called directly | API enforces the exact same policy, no bypass granted |
| User uses assistive technology | Safe usable method available, not forced into a weak backdoor |

### Evidence to Retain

Keep request ID, minimized account/scope info, reason, authority verification result, approver, timestamps, granted operations, usage events, closure timestamp, and revocation results. Do not store OTP codes, provisioning QR codes, recovery codes, or session tokens in reports.

Also track **active exceptions, overdue exceptions, recovery frequency, fallback methods used, privileged sessions spawned by exceptions, and helpdesk-related incident rates**. Metrics must be interpreted carefully so legitimate support needs are not treated automatically as fraud indicators.

## 12. Real-World Scenario: Lost FIDO2 Key While On-Call

### Context

An administrator responsible for resolving a service outage loses their primary security key. The account can alter system configuration and policy requires phishing-resistant authentication.

### Option A — Has a Backup Key

The administrator uses a pre-registered backup key meeting policy; the system permits normal login, then revokes the lost key and enrolls a new key with proper reauthentication.

**Assessment:** this is a well-designed fallback requiring no downgrade of phishing resistance.

### Option B — No Equivalent Method Remains

Operations considers:

1. Verifying the incident and requester's authority via an **independent process**, not just email or profile-question answers.
2. Checking whether a **separately prepared and controlled** emergency account can be used to restore service.
3. If an exception is unavoidable, defining exact **resources, operations, duration, and approver**; never turning the entire account into "MFA not required."
4. Monitoring every action during the exception window; avoiding creating permanent credentials/privileges unless strictly needed.
5. Restoring strong authenticators, revoking the exception and related sessions, and reviewing actions post-incident.

**Assessment:** this is an emergency risk decision, not a routine login path. If policy or regulation **prohibits lowering authentication level** for that resource, an emergency path meeting equivalent controls must be used, or access denied until a valid method is available.

### Option C — Helpdesk Sends SMS to "Replace FIDO2"

If SMS is accepted as the sole condition to regain admin privileges, an attacker can target number hijacking or impersonation. Do not treat this as an equivalent solution merely because SMS is also a type of OTP. **Phishing resistance and binding to a registered authenticator are distinct properties.**

## 13. Common Design Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| "Having MFA on the main flow is enough" | Recovery or legacy APIs still let attackers in | Inventory all access paths and assurance levels |
| Allowing SMS/email to replace FIDO2 for all accounts | Loses policy's phishing-resistant property | Prefer same-level fallback or restricted recovery |
| Using security questions/DOB to clear MFA | Easily impersonated via public info | Verify recovery authority via independent workflow |
| Treating a recovery code as a full admin session | Backup proof unnecessarily elevated | Restrict recovery permissions and require reauthentication |
| Exceptions without expiration dates | Becomes a permanent bypass | Expiration, owner, and automated checks |
| Disabling MFA for a group to help one individual | Expands risk blast radius | Scope exceptions to exact account and action |
| Changing only a policy flag, ignoring temp sessions | Downgraded tokens can keep working | Revoke/restrict related sessions and tokens |
| Enrolling a new key without verification | Session hijacker can bind their own key | Step-up, change controls, and notifications |
| Break-glass used daily | Loses oversight, easily abused | Dedicated mechanism, incident-only, post-use audit |
| Emergency path depends completely on failing IdP | Inaccessible during an outage | Design and drill against outage scenarios |
| Only hiding buttons in the UI | API can still be called directly | Enforce policy at the authorization decision point |
| Mandating biometrics with no equivalent option | Excludes users, drives account sharing | Provide sufficiently assured, accessible alternatives |

## 14. Scenario Exercises

**Q1.** An organization requires FIDO2 keys for admins but permits SMS codes when clicking "I forgot my key." Why is this a downgrade risk?

**Answer hint:** SMS lacks the same phishing resistance and carries SIM-swap risk. If full admin privileges are still granted, attackers can bypass FIDO2 via the weaker path.

**Q2.** A user loses their primary key yet has a registered backup FIDO2 key. Is creating a policy exception strictly necessary?

**Answer hint:** No. If the backup key meets authentication requirements and remains trusted, that is a normal fallback requiring no reduction in protection.

**Q3.** A user supplies a valid recovery code. Can the system grant full administrative privileges by default?

**Answer hint:** No. Granted permissions depend on policy; a recovery code may only allow re-enrolling a strong factor and require reauthentication before privileged actions.

**Q4.** An MFA exception expired, yet an access token issued during the exception is still accepted by an API. Has the policy truly taken effect?

**Answer hint:** Not fully. Issued sessions/tokens must be handled and assurance levels enforced at the API or protected resource.

**Q5.** A support agent receives an email from an account suspected of compromise, requesting immediate MFA removal. Is the email sufficient proof?

**Answer hint:** No. The channel may be compromised; an authority verification process independent of that channel and risk-based approval controls are needed.

**Q6.** An organization has a single break-glass account, but it depends entirely on the currently failing MFA provider. What is the issue?

**Answer hint:** Common-mode dependency prevents the emergency path from doing its job. An independent, properly protected, monitored, and drilled mechanism is required.

**Q7.** Someone cannot use fingerprints due to workplace conditions. Must they request a permanent exemption from MFA?

**Answer hint:** No. Provide a suitable method such as a PIN-based authenticator or alternative security key meeting the same assurance requirements where feasible.

**Q8.** The UI requires step-up before creating an API key, yet calling the API directly with an old session still succeeds. What flaw is this?

**Answer hint:** The policy exists only in the UI; the API enforcement point fails to check authentication level/freshness and operation permissions.

**Q9.** An exception was approved only for user A, app X, during an incident window. User B can log into app Y without MFA. What should be investigated?

**Answer hint:** Check exception scoping and enforcement mechanisms; it may have been granted too broadly to a group or system-wide.

**Q10.** After helping a user enroll a new key, the system only closes the ticket without revoking temporary privileges/sessions. What is missing from the workflow?

**Answer hint:** Revoke the exception and related sessions, verify the standard method works, notify of the change, and write audit logs before closing the record.

## 15. Policy Review Checklist

| Item | Passing Criteria |
| --- | --- |
| **Access paths** | Inventoried primary login, fallback, recovery, SSO, API, legacy channels, and break-glass |
| **Assurance levels** | Each account/action has explicit requirements, including phishing resistance where needed |
| **Fallback** | Pre-registered methods at sufficient protection level or with clearly restricted privileges |
| **Recovery** | Independent ownership verification, not relying solely on discoverable info or suspect channels |
| **Exceptions** | Has owner, reason, scope, approval, expiration, and termination plan |
| **Temporary access** | Minimum necessary; does not auto-allow all sensitive operations |
| **Sessions/tokens** | Revoked or restricted upon exception expiry, factor change, or suspected device compromise |
| **Emergency** | Suitably independent break-glass path, protected, monitored, and drilled |
| **Accessibility** | Safe options exist for users unable to use the primary method |
| **Enforcement** | Same policy checked at backend/API, not only UI |
| **Logging** | Evidence of approval/use/revocation, containing no OTPs or secrets |
| **Testing** | Tested expiry, scope boundaries, downgrade blocking, and post-incident recovery |

## 16. Key Takeaways

1. **An MFA policy is only as strong as its alternative paths.** Weak recovery can erase the gains of phishing-resistant login.
2. **Fallback, exception, recovery, and break-glass are not the same.** Each has different conditions, privileges, and oversight.
3. **Do not equate MFA methods.** FIDO2/WebAuthn, TOTP, push, SMS, and email differ in independence and phishing resistance.
4. **Prefer pre-registered fallback methods at the same assurance level.** When recovering via a weaker path is unavoidable, restrict privileges and require returning to the standard method.
5. **Exceptions require reason, approver, scope, expiration, and revocation.** Never turn temporary glitches into permanent MFA exemptions.
6. **Exception expiration must affect issued sessions/tokens.** Do not merely uncheck a policy box.
7. **Emergency paths must genuinely work when the primary system fails**, while remaining tightly protected and monitored.
8. **Accessibility is a design requirement**, not a default excuse to downgrade authentication.
9. **Enforce at the authorization decision point**, check all UIs/APIs, and protect new enrollment, factor changes, and account recovery alike.

### References

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticators, assurance levels, account recovery, and session management.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA factors, changing factors, recovery, and fallback policy.
- [CISA — Multifactor Authentication](https://www.cisa.gov/mfa): benefits of MFA and moving toward phishing-resistant methods.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): passkeys, authenticator models, and protecting access.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, credential-change workflows, and abuse prevention.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle and revocation, especially when authentication levels change.

The policy examples in this lesson **are not ready-to-use standard configurations**. During implementation, cross-reference your identity system, resource risks, accessibility requirements, and the currently applicable version of standards/regulations.
