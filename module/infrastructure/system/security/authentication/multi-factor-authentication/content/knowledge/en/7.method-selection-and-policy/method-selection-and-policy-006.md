# Policy Requiring Phishing-Resistant Methods for High-Risk Groups

**Phishing-resistant authentication** is authentication designed so attackers **cannot simply steal and relay login evidence** from a fake website to the real service. Within the multi-factor authentication (MFA) model, this is a vital property for administrative accounts, financial transaction approvers, personnel authorized to view sensitive data, and actions that alter account security mechanisms.

However, merely requiring "MFA enabled" is insufficient. A user can have TOTP enabled or receive push notifications with number matching and still be tricked into **entering the code** or **approving the attacker's session**. Policies for high-risk groups must specify **which methods are accepted**, **when they are mandatory**, **how evidence is verified**, and **which fallback/recovery paths must not lower protection levels**.

This lesson belongs to the **Method Selection and Policy** chapter of the **multi-factor authentication** module. The content covers general security knowledge, independent of any programming language or identity product. After this lesson, you will be able to design a risk-based phishing-resistant policy, distinguish WebAuthn/FIDO2 from OTP and push, control authenticator enrollment/recovery, evaluate IdP–application federation, and verify policy using a test matrix.

## 1. What Does "Phishing-Resistant" Mean in Authentication?

In this context, **phishing** typically refers to an attacker spoofing a website, application, or support agent to steal credentials or trick the victim into authenticating an unwanted request. A **phishing-resistant** method must have a cryptographic mechanism ensuring **authentication evidence cannot be validly used for a different verifier** or trivially relayed from a fake page to the real page.

Under NIST digital identity guidelines, two key conceptual mechanisms are:

- **Verifier name binding:** the authenticator binds authentication proof to the **authenticated identity of the verifier**, such as the RP ID/domain controlled by WebAuthn. Evidence for one verifier name is invalid for another name.
- **Channel binding:** cryptographic proof is bound to an **authenticated communication channel** between two parties, under a protocol meeting standard requirements.

For web users, **FIDO2/WebAuthn** is the classic example of verifier name binding. When signing into a real service, the authenticator signs a challenge for the exact RP ID; a fake site on another domain cannot simply capture a numeric code or generic signature and log in on the user's behalf at the real domain.

### Phishing-Resistant Does Not Mean Invulnerable

The above mechanisms sharply reduce **credential-relaying phishing**, yet you still must protect:

- **Authenticated sessions**: cookies/tokens can be stolen after the user signs in.
- **Endpoints**: malware, remote control, or deceptive actions remain risks.
- **Enrollment / recovery**: attackers may try to add their own authenticator or exploit the helpdesk.
- **Authorization**: strong authentication does not itself grant permission to perform every action.
- **Transactions**: proving sign-in to the right service does not itself prove the user consented to a specific transaction.

Therefore, a **phishing-resistant policy is one layer of defense-in-depth**, not a guarantee that every form of deception is eliminated.

## 2. Which Methods Meet the Requirement?

| Method | Phishing-Resistant? | Why / Conditions |
| --- | --- | --- |
| **WebAuthn/FIDO2 security key** | **Yes, when properly implemented** | Private key signs challenge bound to RP ID/origin; RP must verify signature, challenge, and UP/UV policy. |
| **Synced passkey** | **Yes, when properly implemented** | Still uses WebAuthn and RP ID binding. Additional risk lies in the sync account / key recovery, not the protocol's phishing resistance. |
| **Device-bound passkey** | **Yes, when properly implemented** | Same WebAuthn properties, plus non-exportable key policy; does not default to AAL3 if other conditions are missing. |
| **Smart card / PIV with properly channel/verifier-bound cryptographic auth** | **Can qualify** | Requires standard-compliant protocol, PKI, certificates, mutual authentication, and key management; a physical card alone is insufficient. |
| **TOTP / HOTP** | **No** | Codes can be typed by the user on a fake site and immediately relayed by the attacker to the real site. |
| **SMS / voice / email OTP** | **No** | Codes can be relayed, alongside channel hijacking risks. |
| **Standard push approval** | **Not inherently** | Users can be tricked into approving an attacker's sign-in transaction. |
| **Push with number matching** | **Not inherently** | Reduces accidental taps / push fatigue, yet matching numbers can still be socially engineered and relayed. |
| **Password + security questions** | **No** | Lacks cryptographic verifier binding and typically lacks two independent factors. |
| **Standalone biometrics** | **Cannot be considered WebAuthn phishing-resistant** | Local biometrics unlocking an authenticator can support MFA; they do not inherently create origin binding. |

**Verification principle:** never certify a method as phishing-resistant just because the UI says "MFA," "passkey," "Face ID," or "security key." You must check the **actual authentication protocol** and the result validated by the verifier.

### Do All Passkeys Reach the Same Assurance Level?

No. **Phishing resistance** and **authentication assurance level (AAL)** are related yet distinct properties:

- **AAL2:** can be met by an eligible multi-factor authenticator; synced passkeys can be used when meeting applicable NIST requirements for syncable authenticators.
- **AAL3:** has stricter requirements, including **non-exportable authentication keys** and appropriate hardware protection. Synced passkeys capable of copying keys **do not meet the non-exportable key requirement** of AAL3.
- **Device-bound passkey:** can be a suitable component for AAL3, yet **does not automatically certify AAL3**. Key protection, authenticator traits, user verification, validation, and session policies must still be evaluated.

For high-risk groups, decide the **genuinely needed assurance level** first. Do not treat "non-synced key" as shorthand for all AAL3 requirements, nor ban synced passkeys from every account just because one special group requires non-exportable keys.

## 3. Identifying "High-Risk Groups" by Assets and Permissions

High-risk groups should not be identified merely by job title labels or personal sensitive data. Base classification on the **consequences of account compromise**, access to resources, and actions users are permitted to take.

| Group or Scope | High-Risk Assets / Actions | Policy Priority Level |
| --- | --- | --- |
| **Identity and systems administration** | Creating accounts, granting roles, managing MFA policies, accessing admin tools. | Very high; mandate phishing-resistant methods and step-up for critical actions. |
| **Security and infrastructure operations** | Managing secrets, monitoring systems, production modification rights. | Very high; control authenticators and sessions at appropriate assurance levels. |
| **Finance / payment approvers** | Changing beneficiaries, approving payments, banking details. | Very high; phishing-resistant sign-in plus data-bound transaction approval. |
| **HR / customer support with bulk data access** | Exporting records, editing sensitive info, or controlling customer accounts. | High; require phishing-resistant per permissions and step-up for risky operations. |
| **Users with special project access** | Internal docs, research data, API keys. | Depends on sensitivity; can be mandated per resource rather than job title. |
| **General users** | Personal services or low-privilege accounts. | Encourage/broadly adopt passkeys; still protect against session hijacking and weak recovery. |

**Assess by actual permissions.** A regular employee permitted to export all data can pose higher risk than someone with a manager title who holds no sensitive privileges. Over-privileged accounts, shared accounts, or temporary accounts can distort classification if you only read group names.

### Classification at Two Levels

1. **Account level:** accounts in admin or high-privilege groups → **every session into that environment** must meet strong requirements.
2. **Action / resource level:** a user may sign into a regular application, yet when **changing payout account numbers, granting admin rights, or viewing highly sensitive data**, they must complete additional authentication (*step-up*) with a phishing-resistant method.

Both levels can combine. **Contextual risk analysis** such as a new device, anomalous behavior, or location shift may prompt stricter policy demands, yet **must never lower the mandatory minimum floor** for a high-risk account or action.

## 4. Policy Model: Who, What, Where, and With What Evidence?

A well-defined rule must specify:

- **Subject:** user, group, role, or privilege tier, verified from an authoritative source.
- **Resource / action:** application, API, admin configuration, or transaction needing protection.
- **Context:** new or stale session, unknown device request, risk tier, authentication freshness.
- **Allowed methods:** WebAuthn/FIDO2, authenticator type, `UV`/managed-device requirement, whether synced passkeys are permitted.
- **Required outcome:** verifier checked evidence against the exact account, RP, and challenge; IdP/RP verified the target assurance level.
- **Exceptions and recovery:** broken devices, offline situations, or authenticator replacement workflows; no uncontrolled policy bypasses.

### Illustrative Policy Matrix Example

| Condition | Authentication Policy | Additional Steps |
| --- | --- | --- |
| Employee logging into standard application | Encourage passkeys; require MFA per organizational risk assessment. | Heighten controls when context is anomalous. |
| Admin group member logging into admin console | **Mandate phishing-resistant MFA**; reject OTP-only paths. | Short sessions and risky-behavior detection. |
| Administrator adding an authenticator for another account | Phishing-resistant **reauthentication** close to action time. | Permission check, audit, and possibly second-person approval. |
| Finance staff changing payout bank account | Phishing-resistant sign-in **and** transaction-specific approval per policy. | Display/verify real transaction data. |
| User has not enrolled an allowed method | Deny access to high-risk groups/operations. | Route to fully verified enrollment or recovery. |
| IdP fails to return assurance-level evidence | **Fail closed** for high-requirement resources. | Clearly display safe support path; do not auto-fallback to OTP-only. |

This table is a **policy example**, not a universal mandate for all organizations. Assurance levels and supplemental controls must rest on business risk, current guidance, and legal/compliance obligations where applicable.

### Decision Diagram

```mermaid
flowchart TD
    A["Access or action request"] --> B["Identify subject / role / resource"]
    B --> C{"High-risk group<br/>or action?"}
    C -->|No| D["Apply baseline auth policy<br/>and risk signals"]
    C -->|Yes| E["Require phishing-resistant<br/>method"]
    E --> F{"Valid WebAuthn / policy-compliant<br/>equivalent evidence?"}
    F -->|No| G["Deny access<br/>Protected enrollment/recovery"]
    F -->|Yes| H{"Sufficient freshness, AAL,<br/>and device conditions?"}
    H -->|No| I["Step-up / reauthenticate<br/>or deny"]
    H -->|Yes| J["Check authorization<br/>and transaction binding"]
    J --> K{"Permitted to execute?"}
    K -->|Yes| L["Allow + write minimal audit"]
    K -->|No| G
    D --> M["Verify baseline policy<br/>and authorization"]
```

**Never use self-asserted client flags** like `mfa_passed=true` or `is_trusted_device=true` for decisions. The conditions in the diagram must be evaluated **by an authoritative system** using trustworthy authentication results.

## 5. How Is Policy Enforced at the IdP and Application?

In systems with an **Identity Provider (IdP)**, authentication may happen at the IdP, yet the **Relying Party (RP)/application** must still determine whether that result meets the resource's requirements.

### Overall Flow

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client / Browser
    participant RP as Protected Application
    participant IDP as Identity Provider
    participant V as MFA Verifier
    participant A as FIDO2 Authenticator
    U->>C: Request sensitive resource
    C->>RP: Request / session
    RP->>RP: Determine policy and required freshness
    RP-->>C: Redirect to valid auth/step-up
    C->>IDP: Auth request + protected context
    IDP->>IDP: Check policy for subject/action
    IDP->>V: Require phishing-resistant method
    V->>A: Challenge via WebAuthn flow
    A->>A: Verify user presence/verification
    A-->>V: Assertion bound to RP ID/challenge
    V->>V: Verify origin, signature, UV, and state
    V-->>IDP: Auth meets policy level
    IDP-->>C: Complete identity federation protocol
    C->>RP: Valid callback
    RP->>RP: Verify token/assertion, auth level, and permissions
    RP-->>C: Access granted per policy
```

This is a conceptual diagram: with WebAuthn, data typically flows between client and RP/IdP via standard APIs; the verifier may reside inside the IdP. **A direct network connection from the verifier to the authenticator is not strictly required.**

### With OpenID Connect (OIDC)

An RP using OIDC must verify standard authentication result attributes per the deployment profile:

- ID token signature and algorithm, **issuer (`iss`)**, **audience (`aud`)**, expiration, `nonce`, and binding to the initiated request.
- `state`, redirect URI, and authorization code / PKCE protection per client type.
- **`acr` (*authentication context class reference*)** if the IdP provides an assurance level by contract; the RP must know exactly what each value means.
- **`amr` (*authentication methods references*)** if present and trustworthy to describe methods; do not infer that a generic `"mfa"` value means phishing-resistant.
- **`auth_time`** if *freshness* checks are required, or use protocol/contract-supported reauthentication parameters.

**Not all IdPs emit `acr`, `amr`, and `auth_time` the same way.** An IdP may enforce strict internal policy yet only send "MFA passed" to the RP. For high-risk resources, the RP needs a **tested trust contract**: what the IdP guarantees, which claim/API path proves it, and what the RP does if it cannot be verified.

### Downgrade Prevention Mechanisms Are Mandatory

The following gaps commonly break policies if overlooked:

- An app endpoint still permits **password + OTP** sign-in even though the main UI asks for FIDO2.
- Legacy protocols, APIs, exception accounts, or backup SSO flows create sessions without enforcing equivalent assurance.
- The IdP falls back to **SMS/TOTP** when FIDO2 is unavailable yet still asserts the same `acr`.
- Sessions created before policy rollout remain usable indefinitely to access newly protected resources.
- The RP relies solely on client-supplied group memberships or stale role data.

Policy must be enforced **at every session-issuance or access-grant point**. Hiding weak login buttons in the UI is insufficient.

## 6. WebAuthn Case: What Must the Verifier Check?

If an organization mandates WebAuthn/FIDO2, having the user click a "Passkey" button is not enough. The RP/IdP must validate **genuine proof** per WebAuthn:

1. **Challenge** generated server-side, sufficiently random, matching the transaction, unexpired, and unconsumed.
2. **Origin** in client data must belong to the allowed origin list.
3. **RP ID hash** must match the verifier's accepted RP ID.
4. **Credential ID** must be linked to the exact account, still active, and permitted by policy.
5. **Signature** over the signed data must validate against the credential's public key.
6. **`UP`/`UV` flags** must meet requirements; if policy expects the passkey to serve as a multi-factor authenticator with local verification, **`UV` must be required and checked**.
7. **`BE`/`BS` (backup eligibility / backup state)**, if used to determine assurance level, must be handled properly under WebAuthn. `BE=0` does not replace attestation or hardware evaluation for AAL3.
8. **Credential status:** revoked credentials cannot re-authenticate; detect anomalies per policy without assuming a signature counter of 0 automatically indicates fraud.
9. **Transaction/session binding:** the result only elevates authentication for the **exact session** being requested.

```text
Policy requirement: phishing-resistant MFA for admin portal

Accepted:
  - Valid WebAuthn assertion for the service's RP ID
  - Active credential belonging to the exact account
  - Unused and unexpired challenge
  - User verification (UV) satisfied
  - Outcome recorded on the exact transaction
  - Other AAL/device attributes compliant with policy

Rejected:
  - Valid OTP lacking phishing-resistant proof
  - Approved push when policy mandates WebAuthn
  - WebAuthn assertion with wrong origin / RP ID / challenge
  - Credential of another account or already revoked
  - UV missing when required by policy
```

This describes **business rules**, not code to copy verbatim. In implementation, use a maintained WebAuthn library/protocol stack and corresponding test suites rather than writing custom signature parsers or skipping origin checks just to "let users log in."

## 7. Authenticator Enrollment: Do Not Let Policy Be Bypassed at the Start

A strong sign-in policy becomes meaningless if someone who knows only the password is allowed to **add their own passkey** to an admin account.

### Enrollment Principles for High-Risk Groups

- **Users must already hold a sufficiently trusted session** or pass a dedicated identity verification workflow before adding an authenticator.
- **Require step-up** with an accepted method, especially when adding credentials to admin accounts.
- **Bind account, challenge, and enrollment session**; the new credential becomes active only after full verifier validation.
- Send **notifications via already registered channels**, audit device add/remove events, and require extra approval when needed.
- Each authenticator gets its own **credential ID**; retain metadata to revoke per device/method.
- For groups needing device-bound/hardware keys, verify **BE/BS, attestation, and provisioning source** policies per the chosen assurance level.
- Prepare a **backup authenticator** right at enrollment to reduce reliance on emergency recovery paths.

**Do not mandate biometrics as the sole condition.** A local PIN or another suitable authenticator type can satisfy user verification while still supporting users with disabilities or those unable to use biometrics.

## 8. Recovery, Fallbacks, and Emergency Accounts

This is often where phishing-resistant policies break. Users can lose phones, damage hardware keys, or lose access to synced passkey vaults. A fallback option like "skip FIDO2, send SMS OTP" reopens the phishing path the organization sought to close.

### Classifying Three Scenarios

| Scenario | Preferred Solution | What to Avoid |
| --- | --- | --- |
| **Lost one authenticator, backup remains** | Use pre-registered backup authenticator meeting the required assurance; revoke lost device. | Allowing revoked devices to keep authenticating. |
| **Lost all authenticators** | Controlled identity recovery workflow with audit trails, risk-based approval/monitoring, then enroll new credentials. | Using email/SMS alone or a single password to immediately restore admin rights. |
| **Widespread outage of IdP/FIDO2 or devices** | Pre-approved emergency plan: break-glass accounts, backup devices, restricted admin paths, and heightened monitoring. | Turning off MFA policy organization-wide for a quick fix. |

### Designing the Recovery Process

1. **Determine risk level** and privileges of the account being recovered.
2. **Prove identity** via commensurate steps; privileged accounts may require a second approver or in-person verification.
3. **Close suspicious sessions/challenges** and revoke credentials reported lost or suspected compromised.
4. **Enroll new authenticator** in a time-bounded, limited-privilege recovery session.
5. **Notify of the change** via previously trusted channels, write audit logs, and monitor post-recovery activity.
6. **Restore high privileges only** after authentication and approval conditions pass.

Recovery is a **high-risk security event**. Never record a helpdesk reset as though it were a normal phishing-resistant login.

### Break-Glass Accounts Are Governed Exceptions, Not Shortcuts

Organizations may need emergency accounts for IdP outages. If used:

- Minimize count and permission scope.
- Use independent, protected authenticators/keys tested periodically on schedule.
- Define activation criteria, approvers, session limits, audit/alerts, and post-incident review.
- Never use emergency accounts for day-to-day work.
- Prevent exceptions from leaking by default to other accounts or business workflows.

The goal is **preserving recoverability without breaking system assurance**.

## 9. Step-Up by Sensitive Action and Authentication Freshness

Even after signing in with a phishing-resistant passkey, a session created hours ago may not suffice to **change payout methods** or **grant admin rights**. Policy must account for *authentication freshness*.

### Action Example

A user in the finance group logged in properly, then opens the function to change beneficiary details:

1. Application identifies a **high-risk action** and checks the current session's authentication level.
2. If sufficient proof is missing or authentication is too stale, the app demands **step-up via a phishing-resistant authenticator**.
3. IdP/verifier issues a new challenge and validates proof for the **exact user and session**.
4. Application checks the step-up result, authorization to perform the action, and the **transaction details** being approved.
5. If transaction data changes after confirmation, the system **does not reuse the old approval**; it re-evaluates and may require fresh confirmation.

**Important note:** WebAuthn authentication for **login** proves the user is interacting with the legitimate RP. It **does not inherently prove the user approved a specific amount or beneficiary**. Sensitive transactions may require a dedicated **transaction authorization** mechanism binding displayed content and signing/verification to the real transaction.

### Defining Freshness by Risk

Policy should specify:

- Which actions require step-up.
- Which methods and assurance levels are required.
- **How long** an authentication result stays valid for that action type.
- When **reauthentication is mandatory** (role change, new session, device switch, signs of compromise).
- How sessions and tokens are revoked or downgraded upon risk events.

Do not use one default time window for all actions if damage levels vary; risk decisions and compliance requirements must align accordingly.

## 10. Technology-Independent Illustrative Policy

Below is pseudocode to clarify **decision logic**. It is not configuration for any specific IdP.

```text
function authorize_request(subject, resource, action, session):
    required_policy = resolve_policy(subject.roles, resource, action)

    if not session.is_valid or session.is_revoked:
        return DENY

    if required_policy.phishing_resistant:
        if not session.has_verified_phishing_resistant_authentication:
            return REQUIRE_STEP_UP

        if not session.method_meets_required_assurance:
            return DENY_OR_REQUIRE_STRONGER_AUTHENTICATOR

        if required_policy.requires_user_verification and not session.uv_verified:
            return REQUIRE_STEP_UP

        if not authentication_is_fresh_enough(session.auth_time, action):
            return REQUIRE_STEP_UP

    if required_policy.device_bound_required:
        if not session.authenticator_meets_approved_device_bound_policy:
            return REQUIRE_APPROVED_AUTHENTICATOR

    if required_policy.transaction_binding_required:
        if not verify_authorization_for_exact_transaction(action):
            return DENY_OR_REQUIRE_TRANSACTION_APPROVAL

    if not permission_allows(subject, resource, action):
        return DENY

    return ALLOW_WITH_AUDIT
```

**Point to verify:** `session` attributes must come from **server-side verified authentication results**, not values set by the browser. Without reliable phishing-resistant evidence, deny or require completing the right method rather than "guessing" from a familiar-device cookie.

### Rule Precedence

- **Minimum policy of high-risk groups** always applies, even when current risk assessment is low.
- **Sensitive resource/action policies** may demand higher levels than the account baseline.
- **Dynamic risk evaluation** may only increase protection or trigger extra verification, never auto-reduce mandatory policy.
- **Exceptions/recovery** must have dedicated mechanisms, explicit scope and duration, and an accountable owner.
- **Authorization** continues to be evaluated after authentication.

For example, an administrator logging into a console with FIDO2 still **cannot** read financial data if their role lacks permission. Conversely, finance staff do not automatically gain admin privileges just by completing step-up.

## 11. Organizing Phased Rollouts to Avoid Disruption

A sound policy rolled out abruptly can lock legitimate users out of systems. Prepare in phases:

### Phase 1 — Inventory and Selection

- Identify privileged accounts, critical resources, APIs, and session-issuance paths.
- Inventory enabled MFA methods, managed devices, IdP sources, and fallback policies.
- Evaluate risk and AAL requirements to decide **whether synced passkeys are acceptable**, or which groups need device-bound/hardware authenticators.
- List users with special accessibility needs and equivalent alternatives.

### Phase 2 — Enrollment and Testing

- Provision/enroll phishing-resistant methods prior to enforcement.
- Provide backup authenticators and policy-compliant self-recovery guides.
- Run a small pilot testing browsers, devices, SSO, mobile environments, lost-key scenarios, and helpdesk.
- Test claims/assurance levels between IdP and RP across **actual login paths**.

### Phase 3 — Enforce and Monitor

- Start with ready resources/groups, prioritized by risk.
- Enable enforcement at both the IdP **and** application access decision points where needed.
- Monitor denied requests, WebAuthn errors, recovery volume, fallback indicators, or non-compliant sessions.
- Limit exception sprawl with explicit owners and expiration dates.

### Phase 4 — Expand and Maintain

- Expand to remaining groups and sensitive actions.
- Retire weak methods on paths formerly used by high-risk groups.
- Periodically test adding/removing authenticators, device swaps, recovery, and emergency accounts.
- Review high-risk group lists whenever permissions change, not only during onboarding.

```mermaid
flowchart LR
    A["Inventory and risk tiering"] --> B["Select methods / assurance"]
    B --> C["Enroll authenticators + backups"]
    C --> D["Pilot & test IdP/RP/recovery"]
    D --> E{"Criteria met?"}
    E -->|No| F["Adjust policy / device support"]
    F --> D
    E -->|Yes| G["Enforce by group / resource"]
    G --> H["Monitor, audit, review exceptions"]
```

**Never lower protection broadly** just to avoid a few device errors. Fix support paths, add devices/methods of appropriate assurance, and tune rollout under control.

## 12. Metrics to Measure

| Metric | Purpose | Careful Interpretation |
| --- | --- | --- |
| **High-risk group coverage** | How many mandatory accounts have compliant authenticators? | Count real accounts, not merely registered key totals. |
| **Enforcement coverage** | How many session-creation paths / sensitive resources actually enforce it? | Enrolling FIDO2 does not mean every endpoint requires it. |
| **Percentage of sessions meeting phishing-resistant policy** | Measures real-world usage outcome. | Needs trustworthy data from IdP, not inferred from UI button names. |
| **Step-up success/failure rate** | Assesses UX and supplemental authentication errors. | Separate device errors, policy blocks, fraud, and timeouts. |
| **Count of weak fallbacks blocked** | Detects downgrade attempts/paths. | May include legitimate misconfigurations needing fixes. |
| **Recovery frequency and false lockouts** | Evaluates recoverability/safety. | Successful recovery does not itself prove full identity verification. |
| **Active exceptions and exception age** | Prevents indefinite exceptions. | Exceptions must have scope, owner, and expiration. |
| **Authenticator add/remove and role-change events** | Detects account takeover or process flaws. | Distinguish legitimate device swaps from abuse using context. |

Logs should record only needed metadata: privacy-governed account/transaction IDs, verified method/assurance, status, failure reason, and IdP source. **Never log private keys, cookies, access/refresh tokens, OTPs, recovery codes, or raw biometric data.**

## 13. Policy Test Matrix

| Test Case | Expectation |
| --- | --- |
| Admin uses password only | **Must not be granted a full admin session**. |
| Admin uses password + TOTP | **Denied** if policy mandates phishing-resistant and no qualifying method is used. |
| Push with number matching succeeds | Does not auto-upgrade to phishing-resistant if the actual protocol does not qualify. |
| WebAuthn assertion with valid origin, RP ID, challenge, signature, UV, and policy | Can satisfy login requirement for the exact subject/transaction. |
| WebAuthn with wrong origin or RP ID | Denied; never disable checks to "fix." |
| Revoked credential | Denied even if signature is valid. |
| Credential failing device-bound policy | Denied access to resources requiring non-exportable keys. |
| Synced passkey in an AAL2-only group | Acceptable if fully meeting policy; do not auto-deny merely for being synced. |
| Synced passkey in an AAL3-required flow | Not treated as satisfying the non-exportable key requirement. |
| RP lacks trustworthy `acr` when policy requires it | Do not assume MFA passed; re-prompt via valid mechanism or deny. |
| IdP sends `amr=mfa` without distinguishing methods | Do not infer phishing-resistant without supplemental contract/verification. |
| Legacy portal issues session via OTP | Controlled/blocked under the same policy, no bypass. |
| Old session created prior to policy date | Not allowed indefinitely to access newly high-requirement resources. |
| Lost FIDO2 device | Supported via sufficiently strong backup authenticator/recovery; revoke old credential. |
| User attempts to enroll new authenticator using only a leaked password | Blocked by step-up/identity verification workflow. |
| Valid admin accesses unauthorized resource | Denied by authorization, regardless of passed MFA. |
| Transaction altered after step-up | Approval not reused for the modified transaction. |
| IdP outage | High-risk resources fail closed; use monitored break-glass flow if designed. |
| Device lacks biometrics yet has PIN + compliant authenticator | Considered per policy and accessibility; do not force raw biometrics. |
| Replayed challenge or proof from another session | Rejected; evidence cannot be reused. |

These cases should be tested in an **authorized test environment** with test accounts and authenticators. Never ask real users for codes or run real phishing against production to test the system.

## 14. Three Policy Decision Scenarios

### Scenario A — Payment Officer with a Synced Passkey

A finance employee uses a synced passkey across phone and laptop. Their role requires accessing the financial system, though the organization does not yet mandate AAL3.

**Assessment:** a synced passkey **can still be phishing-resistant under WebAuthn**. Policy may permit it if the user satisfies UV/MFA requirements, the sync vault and recovery are commensurately protected, and sensitive transactions require dedicated confirmation. There is no basis to auto-reject solely because the passkey is synced.

**What to add:** the beneficiary-change approval step must bind to the **exact transaction contents**, with authorization controls and anomaly monitoring.

### Scenario B — Administrator Has Both TOTP and FIDO2 Security Key

An operations engineer signs into the admin portal using password + TOTP, even though a FIDO2 key is registered on the account.

**Decision:** if policy requires **phishing-resistant MFA for admin sessions**, signing in with TOTP **is insufficient**. A FIDO2 key or policy-compliant equivalent must be used; having a key "registered on the account" does not mean this login session used it.

**What to verify:** IdP logs/assertions must tell the RP the **method actually used**, not merely methods present in the user's profile.

### Scenario C — Lost Hardware Key on a Senior Admin Account

A user loses their registered key with no backup key left. Helpdesk wants to email an OTP so the user can get back to work.

**Decision:** do not use email OTP as an **automatic exception** to immediately restore admin rights. An approved recovery workflow, commensurate identity verification, session/function restrictions, notification, and replacement key enrollment are required. If an emergency mechanism exists, follow the dedicated **break-glass process** with monitoring.

**Lesson:** a system's security level never exceeds the protection of its **weakest recovery path**.

## 15. Common Misconceptions

**"Having MFA means phishing-resistant."** Incorrect. TOTP, SMS OTP, and regular push prompts can be tricked into relaying or mis-approving requests.

**"Number matching turns push into phishing-resistant."** Incorrect in the sense of cryptographic verifier binding. It reduces accidental taps yet can still be socially engineered.

**"Synced passkeys are not phishing-resistant."** Incorrect. WebAuthn still binds RP ID/origin; the difference lies in key exportability and sync management.

**"Every FIDO2 key satisfies AAL3."** Incorrect. Non-exportable keys, hardware protection, UV, validation, and other AAL3 components still apply.

**"If a user has a security key registered, their current session is safe."** Incorrect. You must verify the **actual method used** for that session and timestamp.

**"Admin accounts rarely log in so enforcement isn't needed."** Incorrect. The blast radius of a single compromise can be massive regardless of login frequency.

**"Logging in with WebAuthn means every transaction is approved."** Incorrect. Authorization and potentially transaction-specific approval are needed for sensitive actions.

**"If a key is lost, MFA can be disabled for a few days."** Should not be default procedure. Recovery must be risk-protected without creating open-ended bypasses.

**"Enabling policy on the login page is enough."** Insufficient. APIs, SSO, old sessions, recovery, secondary login channels, and RP authorization points must all be controlled.

## 16. Policy Approval Checklist

- [ ] High-risk groups identified by **permissions and potential damage**, not only job titles.
- [ ] Account-level policy distinguished from **sensitive resource/action** policy.
- [ ] Explicit list of **permitted phishing-resistant methods**, not merely "MFA enabled."
- [ ] Clear understanding that TOTP, SMS OTP, and push number matching **do not inherently** satisfy the requirement.
- [ ] Chosen appropriate AAL and authenticator properties; not inferring AAL3 from the word "device-bound" alone.
- [ ] For WebAuthn, verifier checks challenge, origin, RP ID, signature, account/credential binding, and UV when required.
- [ ] If non-exportable keys are needed, evaluated BE/BS, attestation/hardware, and provisioning sources appropriately.
- [ ] RP verifies identity assertions from IdP per contract; does not trust client flags or vague `amr=mfa`.
- [ ] Tested all session-creation paths: SSO, apps, APIs, legacy logins, and remembered devices.
- [ ] Disallows enrolling new authenticators via weaker verification than required.
- [ ] Secure fallback and recovery exist, including break-glass procedures if needed.
- [ ] Sensitive sessions have lifetimes, revocation mechanisms, and step-up/freshness rules.
- [ ] Sensitive operations are also governed by **authorization and transaction binding**.
- [ ] Accessibility support prepared for users without smartphones or unable to use biometrics.
- [ ] Phased group rollout, device/IdP/RP testing, and false-lockout handling plan ready.
- [ ] Audits/metrics track methods **actually used**, blocked fallbacks, and recoveries.
- [ ] Exceptions have owner, scope, and expiration; never silently lower high-risk group requirements.
- [ ] Tested all cases in the test matrix prior to broad enforcement.

**Conclusion:** A phishing-resistant policy for high-risk groups does not stop at "everyone must turn on MFA." Policy must **identify high-risk groups/resources**, **accept only cryptographically verifier-bound proof**, **require IdP and RP to verify actual authentication levels**, and protect **enrollment, recovery, sessions, and sensitive actions**. WebAuthn/FIDO2 is a common choice for phishing resistance, yet choosing synced vs. device-bound, device protection, AAL tier, and recoverability must rest on specific risks. Only when every access, approval, and recovery path maintains the same protection level can an organization substantially reduce phishing-driven account takeover.

### Standards References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [NIST SP 800-63B-4 — Authenticator Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/)
- [NIST SP 800-63B-4 — Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/)
- [W3C — Web Authentication (WebAuthn) Level 3](https://www.w3.org/TR/webauthn-3/)
- [FIDO Alliance — Passkeys and phishing resistance](https://fidoalliance.org/passkeys/)
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)
- [OpenID Connect Core 1.0 — Authentication Context and Tokens](https://openid.net/specs/openid-connect-core-1_0.html)
