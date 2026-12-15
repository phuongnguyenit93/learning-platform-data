# SSO and MFA: Combining Single Sign-On with Multi-Factor Authentication in the IAM Identity Lifecycle

## 1. Why Must SSO and MFA Be Learned Together?

**Single Sign-On (SSO)** allows users to authenticate through a trusted identity provider and then use the authentication outcome to access multiple applications without re-entering credentials at each application. **Multi-Factor Authentication (MFA)** requires authentication evidence from at least two factors designed to be independent, reducing the chance of someone logging in solely by knowing a single secret such as a password.

The two concepts are **complementary yet not equivalent**:

- **SSO** answers: *Which applications may trust authentication results from where, and how is the login session reused?*
- **MFA** answers: *With which factors and at what assurance level must the subject prove control of the identity?*
- **Authorization** answers: *After authentication, which actions may the subject perform on which resources?*

For example, Ha logs in to the corporate portal via the Identity Provider (**IdP**) using a passkey. After authenticating, Ha can enter email and the work management platform through SSO. However, when opening money transfer or secret key management features, the application may require **step-up authentication** per policy, even though Ha already holds a valid SSO session.

An SSO setup using only passwords does not automatically become MFA. Conversely, an application not integrated with SSO can still implement MFA on its own, yet the organization will struggle to govern and reconcile it centrally. In the **Joiner–Mover–Leaver (JML)** identity lifecycle module, both must tie into workforce data, account provisioning, access reviews, session invalidation, and preventing residual access.

**Lesson objective:** understand SSO–MFA architecture, related protocols, where policies apply, verification conditions for authentication assurance, step-up, failure scenarios, authenticator lifecycles, and how to verify revocation effectiveness when users change or end working relationships.

## 2. Components to Distinguish

| Component | Role | Must not be confused with |
| --- | --- | --- |
| **Human/workload identity** | Subject governed by the organization | Individual per-application accounts |
| **Identity Provider (IdP)** | Verifies identity, manages authentication methods, and issues login outcomes per config | The authority deciding every local permission in an app |
| **Relying Party (RP)/Service Provider (SP)** | Application relying on authentication results from the IdP | A component allowed to blindly trust every client-supplied claim |
| **Authenticator** | Means of proving identity control: password, OTP, passkey, security key… | Access token or application session |
| **Authentication session** | Authentication state maintained at the IdP or application | Permanent access rights themselves |
| **Assertion/ID token** | Authentication evidence sent by the IdP to an application per protocol | OAuth access token used for APIs |
| **Access token** | Credential to request an API/resource server to process access | Proof that MFA was performed at the current moment |
| **IAM/IGA** | Manages lifecycle, identity linking, policies, and permission approvals | SSO authentication protocol |
| **SCIM/provisioning** | Syncs users/groups and account status to supporting applications | Protocol that auto-enrolls MFA or kills all sessions/tokens |

A person can hold a valid session at the IdP, a separate session at Application A, an access token calling API B, and permissions inside Application C. These objects **do not automatically expire together** when one layer changes state.

## 3. Core Architecture: SSO Uses IdP Authentication, MFA Protects the Authentication Moment

~~~mermaid
flowchart TD
    HR["HRIS / authoritative source<br/>Employment relationship and effective date"] --> IAM["IAM/IGA<br/>Identity linking and JML policy"]
    IAM --> IDP["IdP<br/>Accounts, MFA policy, SSO session"]
    IAM --> GOV["Role and entitlement approvals"]
    IDP --> AUTH["Authenticator<br/>Passkey, security key, OTP…"]
    IDP -->|"OIDC / SAML"| A["Application A: RP/SP"]
    IDP -->|"OIDC / SAML"| B["Application B: RP/SP"]
    IAM -->|"SCIM / API if supported"| A
    IAM -->|"SCIM / API if supported"| B
    GOV --> POL["RBAC / ABAC and policy engine"]
    A --> POL
    B --> POL
    POL --> RES["API / resources<br/>Effective permission checks"]
    A --> REC["Account / session / entitlement reconciliation"]
    B --> REC
    REC --> IAM
~~~

For example, a user completed MFA at the IdP when accessing Application A. When moving to B, the IdP can recognize the active SSO session and issue a fresh authentication outcome **if B's requirements are already satisfied**. If B demands a higher assurance level or the session is too old, the IdP must execute the necessary authentication step before accepting.

**SSO does not guarantee all applications are protected by MFA in the same way.** That depends on federated trust configuration, IdP policy, application requirements, achieved authentication level, authentication timestamp, and any remaining alternative login paths.

## 4. OIDC Flow: Application Relies on IdP Authentication Outcomes

**OpenID Connect (OIDC)** is an identity layer on top of OAuth 2.0, commonly used by applications (RPs) to authenticate users via an IdP/OpenID Provider. For web apps, **Authorization Code Flow combined with PKCE** is a common choice depending on client type and platform guidance.

~~~mermaid
sequenceDiagram
    actor U as User
    participant RP as Application / RP
    participant OP as OpenID Provider / IdP
    participant MFA as Authenticator
    U->>RP: Open application
    RP->>OP: Authentication request, scopes, and protection parameters
    OP->>OP: Check SSO session and policy for RP
    alt Supplemental auth/MFA needed
        OP->>MFA: Create challenge per policy
        MFA-->>OP: Valid proof
    else Current session meets requirements
        OP->>OP: Reuse appropriate authentication state
    end
    OP-->>RP: Authorization code via redirect
    RP->>OP: Exchange code at token endpoint with client/PKCE controls
    OP-->>RP: ID token and other tokens per grant
    RP->>RP: Verify issuer, audience, signature, nonce/claims, and session
    RP-->>U: Create application session
    U->>RP: Request resource
    RP->>RP: Check actual access permissions
~~~

The application must verify messages and tokens per protocol requirements: **issuer, audience, signature, expiry, nonce when applicable, state/anti-CSRF, and response-to-request binding**. Never trust role, username, or organization values self-modified by the browser in a request.

An **ID token** represents the user authentication result for the RP. An **access token** is used to call a resource server per audience/scope and API policy; an ID token should not be used as an access token. Receiving a valid ID token is also insufficient to conclude the user is authorized to view all application data.

## 5. SAML Flow: IdP and Service Provider

In **Security Assertion Markup Language (SAML)**, the application acts as a **Service Provider (SP)**, and the IdP issues a **SAML assertion/response** carrying authentication info under a configured trust linkage. A typical SP-initiated flow:

1. User accesses SP; SP redirects authentication request to IdP.
2. IdP checks session and enforces authentication/MFA policy.
3. IdP issues a SAML Response containing an assertion per linkage configuration.
4. SP verifies signature per configuration, issuer, audience, recipient/destination, validity window, `InResponseTo` when applicable, and anti-replay conditions.
5. SP creates a local session and **independently enforces authorization** on resources.

SAML can express **Authentication Context** via `AuthnContextClassRef` or related mechanisms, yet **the meaning of assurance levels must be mutually agreed upon**. An `AuthnContext` string alone cannot prove MFA was performed to desired criteria if the IdP/SP lack an agreed configuration and validation contract.

Do not equate **SAML Single Logout**, IdP logout, and revoking all application sessions: enforcement capability and session termination scope depend on each SP and implementation.

## 6. What Does MFA Actually Prove?

Authentication factors are commonly classified into:

| Factor | Example | Points to verify |
| --- | --- | --- |
| **Something the user knows** | Password, passphrase | Whether secret is leaked, reused, phished, or brute-forced |
| **Something the user has** | Security key, key-holding device, OTP device | Correct identity binding, lost/revoked status |
| **Something the user is** | Fingerprint, face used in an appropriate mechanism | Anti-spoofing and how the verifier validates the result |

**MFA requires appropriate and independent factors**. Two security questions do not become MFA simply by appearing on two screens. Two apps generating OTPs from two different seeds likewise do not inherently represent two distinct factor types.

Common methods:

- **Password + TOTP:** widespread, yet OTPs can be phished and relayed in real time.
- **Password + SMS/voice OTP:** more accessible in some environments, yet exposed to number porting, SIM swap, and phishing risks.
- **Password + push approval:** vulnerable to MFA fatigue/push bombing; number matching reduces accidental taps but does not by itself confer phishing resistance.
- **FIDO2/WebAuthn and passkeys:** use asymmetric keys bound to RP/origin; can provide phishing resistance when the verifier checks the full protocol.
- **Smart card/certificate:** suitable for cases requiring key and device control, depending on PKI configuration and policy.

**MFA does not equal phishing-resistant MFA.** If administrative accounts require phishing resistance, having only password + OTP is insufficient grounds to declare compliance.

## 7. Phishing-Resistant Authentication: WebAuthn and Passkeys

With **WebAuthn**, the authenticator holds the private key; the RP stores the public key associated with the credential. During login, the authenticator signs a challenge and contextual data, while the RP verifies **challenge, RP ID, origin, signature, credential ID, and relevant state**. A phishing site on another origin cannot obtain valid proof for the genuine RP when conditions are properly checked.

A **passkey** is a user-friendly implementation of WebAuthn credentials, which may be **device-bound** or **synced** depending on authenticator/platform. Sync capabilities, device management, user verification, and recovery must be evaluated under organizational policy.

Two flags to distinguish:

- **User presence (UP):** signal that a user interacted with the authenticator.
- **User verification (UV):** authenticator locally verified the user, e.g., via PIN or biometrics.

UP **does not automatically equal** UV. A WebAuthn ceremony using key possession without requiring UV should not be labeled by default as having performed multi-factor MFA. Evaluate authenticator type, UV conditions, and verifier checks.

WebAuthn reduces phishing risk, yet **does not automatically revoke sessions/tokens when an employee departs**, nor replace RBAC/ABAC controls or secure recovery procedures.

## 8. How Does an Application Know the Authentication Level from SSO?

An application must distinguish **"Who did the IdP authenticate?"** from **"By what method, when did the IdP authenticate, and is the assurance level sufficient for this action?"**.

With OIDC, depending on the IdP and integration contract, signals may include:

| Signal | What it typically conveys | Caution required |
| --- | --- | --- |
| **sub** | Subject identifier at issuer | Must include issuer; not synonymous with email |
| **iss / aud** | Token issuer and intended recipient | Must match exactly; never accept another RP's token |
| **auth_time** | Time user authenticated, per protocol definition | Does not mean the latest MFA event occurred at that exact moment in all implementations |
| **amr** | Info on authentication methods used | Values, granularity, and availability vary by IdP |
| **acr** | Authentication context/assurance class per agreement | Values are meaningful only when RP and IdP agree on policy |
| **exp / iat** | Token expiry and issuance time | A newly issued token does not inherently mean the user just re-performed MFA |

The RP **must not assume** a token carrying an MFA claim means every RP requirement is met. An **assurance contract** is needed: which profile the IdP configures, what the RP demands, and which values correspond to verified methods and assurance levels.

With SAML, the SP can use **AuthnContext** alongside agreed attributes. Verify signatures and assertion conditions rather than simply reading an unverified class reference string.

### Limitations of relying on stale claims

A token issued before a user transferred roles may carry old groups or attributes. An MFA claim also does not prove **current permission** on a resource. When applications need freshness checks, mechanisms to require reauthentication and update authorization at the right time are essential.

## 9. Step-Up Authentication and Freshness-Based Reauthentication

**Step-up authentication** requires supplemental authentication or reaching a higher assurance level when a user performs a higher-risk action. **Reauthentication** may demand re-proving control to ensure the session is fresh enough, even if a suitable method was used earlier.

Examples:

| Action | Illustrative requirement | Reason |
| --- | --- | --- |
| Reading internal bulletin | Valid SSO session per policy | Routine resource |
| Reading sensitive financial report | Appropriate MFA and sufficiently fresh session | Sensitive resource |
| Modifying another person's permissions | Phishing-resistant auth and approval | IAM privilege |
| Bulk customer data export | Step-up, role and context checks | Limit abuse risk |
| Adding new authenticator | Subject verification and secure step-up/recovery | Prevent takeover via enrollment |
| Editing recovery info | Risk-based reauthentication, audited | Protect recovery path |

With OIDC, an RP can request reauthentication freshness via parameters like **`max_age`**, and request assurance levels via **`acr_values`** if supported and clearly defined by the IdP. Not every IdP implements an `acr` value identically; the RP must **verify the result** and deny if policy is unmet.

**`prompt=login`** can instruct the IdP to require user re-login per provider support, yet **does not inherently guarantee MFA or phishing resistance**. Re-logging in with only a password does not satisfy a multi-factor requirement.

### Pseudocode for evaluating step-up

~~~text
authorizeSensitiveAction(session, resource, action):
    requireValidSessionAndIdentity(session)
    requireCurrentEmploymentOrSponsorship(session.identity)

    permission = evaluateRBACandABAC(
        identity=session.identity,
        resource=resource,
        action=action,
        time=now()
    )
    if not permission.allowed:
        return DENY

    requiredAssurance = policy.requiredAssurance(resource, action)
    verifiedAssurance = trustedIdPAssurance(session)
    if not assuranceMeetsPolicy(verifiedAssurance, requiredAssurance):
        return STEP_UP_REQUIRED

    if not authenticationFreshEnough(session, policy):
        return REAUTHENTICATION_REQUIRED

    return ALLOW
~~~

The pseudocode only illustrates responsibilities; a claim's presence alone does not justify permitting access. Real systems must bind sessions to the right subject, prevent replay and session fixation, and enforce authorization rules on the backend.

## 10. SSO Sessions and Application Sessions Are Two Distinct Layers

A person logging in first via the IdP can maintain an **IdP session**. Each RP/SP typically also maintains its **own application session**. Lifetimes, renewal rules, and logout behaviors do not necessarily align.

| Artifact | Controlled by whom? | Lifecycle risk |
|---|---|---|
| IdP SSO session | IdP | A locked account may still have a session awaiting revocation depending on implementation |
| App cookie/session | RP/SP | Does not automatically invalidate merely from IdP logout |
| Refresh token | Authorization server and client per grant | Can mint new access tokens unless revoked |
| JWT access token | Verified by Resource server | May remain accepted until `exp` if only signature and `exp` are checked |
| App PAT/API key | Target application | Can operate independently of MFA/SSO |
| SAML assertion | Issued by IdP, consumed by SP per conditions | Must not be replayed or used for wrong audience |

**Single Logout (SLO)** or OIDC logout mechanisms can help terminate sessions at participating parties when properly configured, yet **one should not assume every app supports them or that all access tokens immediately lose validity**.

Organizations must understand: normal logout, account locking, refresh token revocation, session termination, permission revocation, and blocking JWTs at APIs are **distinct operations**, even when all appear in Leaver or incident response.

## 11. Centralized MFA Policy at IdP and Application Exceptions

One benefit of SSO is centralized **authentication policy** management. For example, policies based on personnel type, risk group, application, privilege level, or device status can be evaluated by the IdP before issuing an authentication result.

However, **application inventory** and practical checks are required:

1. Does the application force authentication through the IdP?
2. Are there **local login paths**, legacy passwords, or separate admin accounts bypassing the IdP?
3. Can the application verify the MFA level declared by the IdP?
4. Are there API, mobile, desktop, or legacy protocol flows **bypassing centralized policy**?
5. When denied for insufficient assurance, does the app execute safe step-up or allow skipping?
6. Is there tracking and expiration for **MFA exceptions** with owners and approvals?

### Mistake: "MFA is enabled on the IdP, so every account has MFA"

An application account may predate SSO integration and still log in directly with a password. A break-glass or bot account may have its own mechanism. **Enabling an IdP policy does not block access paths that bypass the IdP**; those paths must be disabled, equivalently protected, or governed as explicit exceptions.

## 12. MFA Fatigue, OTP Phishing, and Remaining Risks

**MFA fatigue** occurs when a user receives repeated push prompts and is manipulated or worn down into mistakenly approving. **OTP phishing** occurs when one-time codes are tricked out of users or relayed in real time.

| Control | Value | Limitation |
| --- | --- | --- |
| Push **number matching** | Reduces reflexive Approve taps | Does not stop phishing if the user is socially engineered |
| Request throttling / cooldown | Reduces push bombing, controls retries | Must avoid erroneously locking users in a denial-of-service manner |
| Context display | Helps spot unexpected transactions | IP/location can be inaccurate; app name must be trustworthy |
| Deny/Report button | Early detection and response | Requires SOC/IAM to act on signals |
| Phishing-resistant WebAuthn | Cryptographically binds authentication to RP/origin | Must still protect recovery, binding, and sessions |
| Login risk evaluation | Identifies anomalous behavior | Does not replace baseline policy or API permissions |

Users should approve MFA only when **they themselves initiated** the login and the context matches. When unexpected push prompts appear, deny and report via known channels; never read number-matching digits to callers claiming to be support staff.

## 13. Joiner: Provisioning Identity, Enrolling MFA, and Confirming SSO Readiness

**Joiner** starts from an authoritative source such as **HRIS** or a partner sponsorship system. The actual workflow must verify identity, create accounts, and bind authenticators to the right subject:

1. HRIS confirms **`workerId`/`employmentId`, status, start date, organization, and manager**; partners may use dedicated sponsorship sources.
2. IAM links person–identity–account by **stable ID**, not solely email or name.
3. IdP creates/prepares login account; avoid activating too early before the effective date.
4. Select authenticator type per policy: passkey/security key, TOTP, or another approved method.
5. **Authenticator enrollment/binding** must prove control and verify the exact account.
6. Establish secure recovery options and backup authenticators when policy requires; avoid leaking OTP seeds, recovery codes, or private keys.
7. Set up SSO trust to appropriate applications; provision users/groups via SCIM/API if supported.
8. Verify **MFA policy applied**, assurance/freshness level when apps require it, and effective target permissions.
9. Distinguish **technical readiness**, user-activated MFA, and **business sign-off** when closing Joiner.

For example, an account is provisioned in the IdP while the employee has not yet enrolled the mandatory authenticator: it may be partially ready technically, yet **must not be treated as eligible for MFA login**. Store clear pending states and disallow sensitive access violating policy.

### First-time bootstrap can be a weak point

Never distribute a shared password to all employees. Never allow adding an authenticator solely via unverified email. Enrollment invitations, activation links, and recovery channels must expire, match the exact subject, and be audited. If accounts are created before the start date, temporary access should serve only approved onboarding needs.

## 14. Mover: Role Changes Can Change Required MFA Levels

During **Mover**, employees change departments, organizations, projects, or privilege levels. The workflow must not merely update groups and ignore the **authentication level required by the new role**.

| Change | Impact on SSO/MFA | Appropriate action |
| --- | --- | --- |
| Standard employee becomes cloud admin | Requires higher assurance | Enroll phishing-resistant authenticator; verify before granting admin permissions |
| Transfers into finance | Sensitive apps/transactions involved | Verify IdP policy and step-up at RP |
| Transfers organization/tenant | May change policies and app scope | Sync accounts/groups; verify tenant boundaries |
| Hands off old project to new one | Old tokens/claims and entitlements may linger | Revoke old permissions; refresh session state when needed |
| Leaves privileged role | Privileges no longer justified | Revoke admin roles, related sessions/tokens, and review separate accounts |

Do not assume last month's OTP-based MFA suffices for today's admin action. Consider **method, assurance, freshness, and policy**. Conversely, avoid forcing MFA on every button click when disproportionate to risk, which increases MFA fatigue.

## 15. Leaver: Locking Login Is Insufficient to Erase Residual Access

**Leaver** typically arrives from HR/sponsorship sources signaling termination of a working relationship or an emergency decision. IAM must pinpoint the exact person, employment, identity, accounts, and effective milestone, then revoke access per policy:

1. Block new authentication at the IdP and related accounts per approved timestamp.
2. Revoke or disable appropriate authenticators/bindings, including recovery methods that could re-open a login path.
3. Revoke **IdP sessions and refresh tokens/grants** per capability.
4. Notify/terminate **RP/SP-specific sessions** via logout or supported APIs.
5. For **already-issued JWT access tokens**, determine how resource servers block them early: introspection, denylist, security epoch, policy recheck, or accepted TTL bound.
6. Deactivate accounts and update groups/roles via **SCIM/API**; review local logins, PATs, API keys, ACLs, and direct grants.
7. Reconcile at target apps: **the departed person holds no remaining effective permissions**, barring another valid relationship or approved exception.
8. Retain per-system evidence and assign unverified items for remediation.

**SCIM deactivation is not token revocation**, and **IdP logout does not prove apps closed their sessions**. Marking Leaver complete based solely on IdP user state leaves organizations exposed to residual access.

### Multiple working relationships and rehire

If someone holds two valid contracts and only Contract A ends, **recompute permissions tied to each relationship** before locking a shared identity. Upon rehire, do not automatically restore all prior roles, refresh tokens, or sessions; the new Joiner must be verified and re-granted under current policy.

## 16. Recovery and Changing Authenticators: The Flip Side of Centralized SSO

When many apps rely on one IdP, **account recovery** becomes acutely sensitive. If an attacker adds their own authenticator to the IdP, they can unlock multiple applications via SSO.

A secure workflow requires:

- Risk-based identity verification, never relying solely on full name, email, phone number, or easily exposed HR fields.
- Requiring step-up or approved identity proofing when adding, removing, or replacing authenticators.
- Having suitable backup authenticator mechanisms; avoid a fallback path vastly weaker than required MFA.
- Restricting helpdesk privileges and requiring separate approval for privileged accounts when needed.
- Sending independent notifications when credentials or recovery methods change.
- Evaluating sessions/tokens and anomalous behavior on suspected takeover; changing the password alone is insufficient.
- Recording actor, source, decision, timestamp, and outcome without logging OTP seeds, recovery codes, or private keys.

**SSO centralizes control, yet also centralizes risk**. Therefore, protect recovery workflows, credentials, and IdP administrator privileges at a level commensurate with all the resources the IdP unlocks.

## 17. RBAC/ABAC: Successful Authentication Is Not a Passkey to Everywhere

After the IdP issues an assertion or token, the application still needs **authorization**:

- **Role-Based Access Control (RBAC):** evaluates roles granted and approved for the subject.
- **Attribute-Based Access Control (ABAC):** evaluates subject, resource, action, context attributes, and effective timestamps.
- **Tenant/organization isolation:** ensures access stays within the exact organization and resource scope.
- **Least privilege:** avoid using SSO groups as an automatic pass for admin rights across all apps.

Illustrative pseudocode:

~~~text
ALLOW identity READ financialReport IF:
    identity.currentEmployment == ACTIVE
    AND authenticatedByTrustedIdP(identity.session)
    AND sessionAssuranceMeetsPolicy(identity.session, financialReport)
    AND hasRole(identity, "FinancialAnalyst", financialReport.organizationId)
    AND resourceInApprovedScope(financialReport, identity)
    AND noHigherPriorityDeny(identity, financialReport)
ELSE DENY
~~~

MFA strength does not substitute for a **valid role**. Someone logging in with a security key still cannot read another organization's reports without entitlements; conversely, someone with entitlements must be denied when failing to satisfy the resource's authentication level.

**Enforcement must run at the backend/API/resource server**, not merely hiding UI buttons. Tokens carrying stale role claims may also fail to reflect Mover/Leaver changes; re-evaluate permissions at required freshness.

## 18. Should Service Accounts and Workload Identities Use SSO/MFA?

**SSO and push/passkey MFA primarily solve interactive human authentication.** A CI/CD bot or background service should not depend on an employee tapping Approve on every API call.

For workloads, use appropriate methods such as:

| Method | Context | Required controls |
| --- | --- | --- |
| **Workload identity federation** | Job/app receives credentials via trusted execution environment identity | Verify issuer, audience, subject, permissions, and TTL |
| **Client credentials / private key** | Service-to-service access | Owner, scope, secure key storage, rotation, and revocation |
| **Certificate/mTLS** | Workload or transport channel authentication | PKI governance, expiry, revocation, private key protection |
| **Managed identity** | Workload running on supporting cloud platform | Least privilege and environment/app isolation |

The owner of a service account **must not use a personal PAT instead of machine credentials** for long-running bots. When that person transfers or leaves, transfer ownership, revoke personal credentials, and review workload roles/secrets. Never blindly delete valid production workloads solely because the human owner left.

This difference also explains why "100% of accounts have push MFA enabled" is the wrong target for machine identities. Instead, prove that **every subject category uses authentication mechanisms appropriate to its risk and lifecycle**.

## 19. Configuration and Audit Evidence for SSO–MFA

To know a transaction truly met MFA and permission requirements, correlate these event layers:

| Evidence group | Contents |
| --- | --- |
| Identity source | person/worker/employment ID, status, effective date, authoritative source |
| IdP session | Subject, client, authentication time, verified method/assurance level |
| RP/SP | Assertion validation outcome, app session, audience/issuer, transaction ID |
| MFA authenticator | Type, binding, status, challenge result, UV when applicable |
| Authorization | Role/entitlement, ABAC decision, and resource scope |
| Provisioning | SCIM/API outcomes, actual account and group status |
| JML | Activation/revocation milestones, owner, approvals, and exception state |
| Reconciliation | Effective permission and session/token inspection outcomes at target |

**Illustrative** metadata record example, not a standard OIDC or SAML schema:

~~~json
{
  "eventId": "sso-mfa-event-2026-144",
  "identityRef": "iam-id-482",
  "idpAccountRef": "idp-user-482",
  "relyingParty": "finance-portal",
  "authenticationTransactionRef": "auth-txn-991",
  "authenticatorType": "webauthn",
  "userVerification": "verified",
  "assurancePolicy": "phishing-resistant-required",
  "authenticationVerifiedAt": "2026-11-23T09:30:00+07:00",
  "relyingPartySessionCreated": true,
  "authorizationDecision": "ALLOW_READ_REPORT",
  "resourceScope": "org-a-finance-report",
  "auditStatus": "RECORDED"
}
~~~

The example omits ID tokens, access tokens, cookies, recovery codes, passwords, OTP seeds, or private keys. Assurance fields must reflect **trusted evidence and policy contracts**, never self-assigned based on method name alone.

For privileged actions, logs should link **step-up challenge, completion proof, and authorization decision**. One RP creating a session does not prove other systems simultaneously updated or revoked sessions.

## 20. Monitoring, KPIs, and Testing in Operations

Practical metrics:

| Metric | Meaning |
| --- | --- |
| **SSO coverage** | Percentage of mandatory apps/accounts integrated with SSO per policy |
| **MFA policy coverage** | Percentage of in-scope subjects governed and enforced across login paths |
| **Phishing-resistant coverage** | Percentage of high-risk accounts/sessions actually using phishing-resistant methods |
| **Authenticator binding failures** | Count of failed enrollments/changes or missing proof |
| **Step-up success / policy bypass** | Sensitive transactions meeting required assurance, erroneous bypasses |
| **Unexpected MFA challenges** | Denied/suspicious push prompts, MFA fatigue signals |
| **Local-login bypass count** | Authentication paths bypassing centralized IdP/MFA |
| **Stale sessions after Leaver** | App sessions still active past required revocation point |
| **Time to effective deprovisioning** | Latency from HR event until targets actually deny permissions |
| **Unverified applications** | Apps unable to prove correct account/session/permission state |

Testing should cover both **allow and deny scenarios**:

1. Valid user logs in and app receives exact identity and MFA level.
2. Sensitive app denies password-only SSO session when stronger MFA is required.
3. RP receiving assertion/token with wrong issuer, audience, signature, nonce, or expiry must deny.
4. Local login must not bypass central policy without an approved exception.
5. After Mover, account loses old project permissions even if prior tokens/claims were cached.
6. After Leaver, IdP issues no new auth; target apps deny in-scope revoked access paths.
7. Lost or replaced authenticators cannot log in using revoked bindings.
8. Recovery flows are controlled and cannot become an unrestricted privilege-granting route.

No single session threshold, latency, or MFA frequency fits every system. Organizations must define **risk levels, SLAs, and UX requirements** based on data sensitivity and job roles.

## 21. Practical Scenario: Valid SSO Yet Insufficient MFA

**Context:** Minh works in customer support and logs in to the corporate IdP with password and TOTP. Starting December 1, Minh transfers to infrastructure operations. The cloud admin console integrates OIDC SSO and requires **phishing-resistant methods, sufficiently fresh sessions, and approved `cloud-admin` permissions**.

On day one after Mover, Minh opens the cloud app. Thanks to the still-valid SSO session, the IdP may not prompt for a password again. Yet the application **must not blindly see SSO success and grant access**.

### Step-by-step analysis

1. **HRIS/IGA:** confirms Minh's role change, effective date, approved `cloud-admin` role, and old permissions to revoke.
2. **Application/RP:** determines policy requires phishing-resistant MFA and fresh authentication for admin actions.
3. **IdP:** current session only proves password + TOTP per assurance contract. When new conditions are unmet, it must demand **step-up** with an appropriate authenticator.
4. **Minh:** completes WebAuthn with a security key/passkey bound to the right identity and meeting UV if policy mandates.
5. **RP:** verifies OIDC result, contractual assurance, and freshness before granting sensitive session/actions.
6. **Cloud app:** continues checking roles, organization, actions, and resources per RBAC/ABAC; strong MFA does not create admin roles.
7. **Audit:** logs method, policy, authentication timestamps, permission grants/revocations, and target check outcomes without storing real tokens.

### Scenario variants

**Case A – Minh has not enrolled a security key:** keep admin privileges unusable and guide verified enrollment. Do not lower policy for all staff just to let Minh in immediately.

**Case B – Minh still has local password login in the app:** treat as a bypass path; disable or enforce equivalent protection per policy.

**Case C – Minh leaves the admin group two months later:** revoke role and sessions/tokens holding old privileges, and reconcile in the cloud. Do not merely remove Minh from a group in the IdP.

**Case D – Minh departs:** execute Leaver across accounts, authenticators, IdP sessions, RP/SP sessions, tokens, local accounts, and API permissions; close only with evidence or explicitly documented exceptions.

### Self-check questions

**Question 1:** Once a user completes MFA at the IdP, do all SSO apps automatically meet MFA?

**Answer:** No. Applications must inspect assurance level and freshness per policy; step-up may be required.

**Question 2:** Does number matching equal phishing-resistant MFA?

**Answer:** No. It reduces accidental push approvals, yet does not replace WebAuthn's cryptographic binding to RP/origin.

**Question 3:** Can an `acr` claim be self-interpreted as "used a passkey"?

**Answer:** Not if IdP and RP have not agreed on values/verification. A claim string is meaningful only within a defined assurance contract.

**Question 4:** Does SCIM setting an account inactive delete all application sessions?

**Answer:** Not automatically. Dedicated session/token revocation capabilities must be checked at the target.

**Question 5:** Should workloads require an employee to tap MFA push before each API call?

**Answer:** No. Workloads need machine credentials, identities, and scoped permissions rather than depending on interactive human auth.

## 22. SSO Combined with MFA Design Checklist

| Question | Required evidence |
| --- | --- |
| Have IdP/RP/SP defined trust relationships? | Issuer, audience, signing keys, redirect/ACS, and approved configs |
| Are OIDC/SAML protocols properly verified? | Signature, issuer, audience, state, nonce/InResponseTo, validity, and contextual anti-replay |
| Are SSO and MFA distinguished? | Factor, authenticator, and assurance policies for each layer |
| Which login paths enforce MFA policies? | Web, mobile, desktop, local/fallback, admin |
| Do sensitive apps verify assurance levels? | `amr`/`acr`/`auth_time` or `AuthnContext` per integration contract |
| Are step-up and session freshness enforced? | Sensitive transactions denied when only low assurance exists |
| Is phishing-resistant MFA used when needed? | WebAuthn verifying RP/origin/challenge, UV per policy |
| Are binding/recovery sufficiently protected? | Identity proofing, approvals, audit, and lost-device handling |
| Did Joiner enroll the right authenticator? | HR source, account mapping, enrollment evidence, and activation state |
| Did Mover update auth/permission policies? | Re-evaluate assurance, old roles, tokens, and entitlements |
| Did Leaver block both target sessions and permissions? | IdP, RP/SP, refresh/access tokens, SCIM, local ACLs, and readback |
| Are machine identities governed separately? | Workload owner, client credential/federation, TTL, and scope |
| Are MFA fatigue/phishing detected? | Push anomalies, number matching if applied, SOC workflows |
| Are RBAC/ABAC enforced at backend? | Permissions matching subject, action, resource, and tenant |
| Are audit and reconciliation evidence captured? | Per-target, timestamps, actual permission state, and exceptions |

## 23. Summary

**SSO and MFA** solve **two distinct yet collaborative problems**: SSO allows apps to consume authentication outcomes from an IdP, while MFA raises certainty that the subject truly controls the identity. A valid SSO session does not prove MFA or **phishing resistance** requirements are met for every app; clear policies, verified assurance signals, and **step-up** for sensitive actions are essential.

In the **Joiner–Mover–Leaver** lifecycle, **HRIS/sponsorship sources** provide workforce relationship grounds; **IAM/IGA** manages identities, approvals, and permissions; **IdP/SSO** orchestrates authentication; **SCIM** helps sync users/groups; **RBAC/ABAC and resource servers** enforce actual permissions; and **service/workload identities** use separately governed machine credentials. Verifying accounts, authenticators, sessions, tokens, and entitlements at each target system is the decisive step to reduce **residual access** while maintaining a convenient, controlled login experience.
