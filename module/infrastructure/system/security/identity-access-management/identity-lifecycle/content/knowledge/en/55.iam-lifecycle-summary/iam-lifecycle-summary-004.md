# Authentication Checklist in the IAM Lifecycle

> **Chapter:** IAM Lifecycle Summary  
> **Topic:** Operational and verification checklist for **authentication** across human and machine identities in the **Joiner–Mover–Leaver (JML)** model. Content connects subject verification, IdP, SSO, MFA, credential lifecycle, sessions/tokens, RBAC/ABAC, SCIM, auditing, and reducing residual access.

## 1. What Does the Authentication Checklist Solve?

Authentication answers the question **"Is the subject attempting access truly the identity that the system trusts?"**. It is a critical stage in the IAM lifecycle, though it does not cover all access governance functions.

| Concept | Question | Control Example |
| --- | --- | --- |
| **Identity proofing** | Is this record accurately tied to a real individual/subject? | HR or sponsor verifies identity and contract |
| **Identification** | Which account does the subject claim to be? | Immutable employee or workload ID |
| **Authentication** | How does the subject prove control of credentials? | Passkey, security key, MFA, certificate |
| **Authorization** | What is the authenticated subject allowed to do? | Role, scope, ACL, RBAC/ABAC |
| **Provisioning** | In which systems do accounts and permissions exist? | SCIM, API, application administration |
| **Session management** | After login, how do sessions operate and end? | Session cookie, refresh token, timeout, logout |
| **Audit** | Who did what, when, and what were the decision and outcome? | Authentication event logs, session revocations, alerts |

A user may **authenticate successfully** yet have no permission to view data; conversely, an account may hold roles yet be unable to log in if credentials were revoked. Therefore, the checklist must cover both **authentication capability** and how authentication connects to **effective permissions**, while keeping the outcomes of the two stages separate.

### Learning Outcomes

Learners completing this lesson can:

1. Verify identity trustworthiness before issuing authentication methods.
2. Review IdP/SSO/MFA and credential configurations before opening access for a Joiner.
3. Recognize when a Mover requires re-evaluating authentication policies, devices, privileged access, and active sessions.
4. Verify a Leaver is blocked across the IdP, applications, SSO sessions, standalone tokens, and local accounts.
5. Apply an equivalent checklist to service accounts, CI/CD, and workload identities.
6. Record evidence and test failure cases to avoid declaring completion prematurely.

## 2. Verification Diagram: Source of Truth → Login → Resources

~~~mermaid
flowchart TD
    HR["HRIS / contractor management / workload source"] --> GOV["Identity lifecycle: Joiner–Mover–Leaver"]
    GOV --> IDP["IdP: identity, credential, MFA, groups, status"]
    GOV --> PROV["SCIM / API / app administration"]
    IDP --> SSO["SSO: SAML or OIDC"]
    SSO --> APP["Application / Service Provider"]
    PROV --> APP
    APP --> AUTHZ["Authorization: RBAC / ABAC / ACL / scope"]
    IDP --> AUDIT["Logs and reconciliation"]
    APP --> AUDIT
    PROV --> AUDIT
    AUDIT --> GOV
~~~

Read the diagram along **two independent paths**:

- **Authentication path:** the IdP checks credentials, MFA, and sign-in conditions, then passes the authentication result via a trusted protocol to the application; the application may manage its own separate session.
- **Provisioning/permission path:** the lifecycle system and connectors create or disable accounts, groups, and roles; the application decides whether to permit specific actions. Some applications maintain local accounts or API keys outside SSO.

This explains why **locking the IdP on Leaver is insufficient to guarantee all access paths are blocked**, and why **SCIM account updates do not automatically invalidate all issued tokens/sessions**.

## 3. Prerequisite Checklist: System Inventory and Trust Boundaries

Before auditing an application, establish a minimal authentication profile:

| To Identify | Questions to Answer | Evidence Examples |
| --- | --- | --- |
| Owner | Who decides configuration and who acts when a user is locked? | App owner, on-call, operational docs |
| Identity source | Where do name, status, and effective dates come from? | HRIS/sponsor, stable ID, and source events |
| Login methods | SAML/OIDC SSO, local password, LDAP, VPN, or API token? | Flow diagram, app and IdP configuration |
| MFA methods | Which factors are accepted for which user/risk groups? | IdP policy, factor enrollment config |
| Provisioning | Are users created/updated/disabled via SCIM, API, or manually? | Integration, ID mapping, execution logs |
| Sessions | Who manages cookies, refresh tokens, app sessions, and timeouts? | Timeout config, revoke/logout, tests |
| Special accounts | Are there local admins, break-glass, service accounts, or bots? | Inventory and owners |
| Permissions | Are there direct roles/ACLs or independently scoped tokens? | Entitlement inventory, policy |
| Recovery | If a factor is lost/forgotten, who verifies and allows re-enrollment? | Recovery runbook and logs |
| Monitoring | Where are login logs, MFA failures, tokens, and sessions sent? | Event records, alerts, and retention |

### 3.1. Pre-Onboarding Inventory Checklist

- [ ] Every application has an **owner** and a data sensitivity classification.
- [ ] Full inventory of **login paths** (including local accounts and APIs) and separate grant paths.
- [ ] Mapping table linking **immutable subjectId → IdP user ID → application user ID**.
- [ ] Known enforcement points for authentication policies (IdP, application, gateway, VPN, device).
- [ ] Verified how the application receives and handles **disable, logout, and token revoke** events.
- [ ] Fallback procedure exists when SSO/SCIM is unavailable, with assigned personnel.
- [ ] Clear understanding of what evidence proves a login path is blocked on Leaver.
- [ ] Special accounts and workload identities have owners, purposes, and review cycles.

If it is unknown whether an application still allows local login, a Leaver flow cannot be confirmed to cover all access paths. Any "not applicable" checkbox needs a **reason and confirmer**, avoiding treating unknown information as passed.

## 4. Joiner Checklist: Verify First, Then Permit Login

**Objective:** A new person gets the right identity created, enrolls authentication factors securely, and can access valid resources starting from the permitted time.

### 4.1. Identity Verification and Account Creation

- [ ] Joiner event comes from **authorized HR or sponsor**, specifying stable ID, start date, and manager.
- [ ] Risk-appropriate identity proofing step exists; verification does not rely solely on a self-reported email address.
- [ ] Duplicate checks run for name changes, rehires, or people sharing the same name.
- [ ] IdP account binds to the exact `subjectId` and target accounts; no sharing personal accounts across people.
- [ ] **Pre-hire** rules exist: accounts can be prepared early, yet login and data access open only per effective date.
- [ ] Only valid roles from RBAC/ABAC are granted; privileged access has separate approval and expiration.
- [ ] Initial credentials and activation channels are delivered securely; no shared passwords sent in chat/email.
- [ ] Any failed account creation or ownerless account goes into an exception handling queue.

**Example:** HR confirms a new hire starts on December 1. IT prepares the CRM account on November 28, yet the identity remains in a state not permitted to access real data until the effective date. If the Joiner event is cancelled, the workflow must disable the prepared account and any test-enrolled credentials.

### 4.2. Credential and MFA Enrollment

- [ ] Each employee has **personal credentials**, never borrowed or reused from others.
- [ ] Risk-based MFA policy applies to SSO, VPN, administration, sensitive data, and account recovery.
- [ ] Prefer **phishing-resistant authentication** such as FIDO2/WebAuthn/passkeys or hardware security keys where supported, especially for privileged accounts.
- [ ] When weaker factors like OTP or push are supported, recognize limitations and phishing/push fatigue risks; apply supplemental controls per policy.
- [ ] Establish at least one **valid recovery method** without opening an account takeover gap.
- [ ] Adding, removing, or changing factors requires re-authentication or strong verification; logged and alerted where appropriate.
- [ ] Verify devices used for login meet corporate posture/trust policies if required.
- [ ] Users are trained to recognize fake login pages, anomalous MFA prompts, and reporting channels.

**Note:** Factor count alone does not determine overall strength. SMS, OTP, and standard push notifications have different risk profiles than phishing-resistant security keys. Requirements should be based on risk and deployment feasibility, not assuming all MFA mechanisms offer equal protection.

### 4.3. Pre-Handover Checks for Users

| Check | Expectation |
| --- | --- |
| Login with valid account after effective time | Authenticated per policy, context-appropriate MFA required |
| Login before permitted time | Blocked or limited to valid pre-hire access |
| Login with wrong credentials | Rejected, logged, with controls against bulk password guessing |
| Missing mandatory MFA | Policy cannot be bypassed via another login path |
| App access via SSO | Valid assertion/token verified by app; account mapped to right person |
| Resource permissions | Only approved access; account does not auto-acquire admin |
| Audit records | Trail of factor enrollment, logins, and verification results |

## 5. Active Authentication Policy Checklist

The checklist below applies continuously, not only at Joiner.

### 5.1. Login Method Controls

- [ ] Clear policies exist for passwords, passkeys, hardware keys, MFA, federated accounts, and local logins.
- [ ] Where passwords are used, systems enforce appropriate password policies, check breached passwords if capable, and **never store/log plaintext passwords**.
- [ ] Protections against credential stuffing, password spraying, and brute force via rate limits, monitoring, and risk-based blocking; avoid indiscriminate lockouts causing DoS.
- [ ] MFA is mandatory for high-risk flows; no legacy endpoints or API logins bypass MFA outside approved exceptions.
- [ ] Re-authentication or **step-up authentication** for sensitive actions, credential changes, adding factors, or changing security policies based on risk.
- [ ] Configure session timeouts, idle timeouts, and re-authentication prompts matching sensitivity levels.
- [ ] If checking device posture, define who grants/revokes device trust and how to respond when a device is lost.
- [ ] Process exists for anomalous logins, impossible travel, or unknown clients; tune thresholds to real usage characteristics.

### 5.2. Separating Authentication from Authorization

- [ ] Successful login never automatically grants admin roles; provisioning follows RBAC/ABAC and approvals.
- [ ] Applications check **permissions at action execution time**, rather than relying solely on the user being logged in.
- [ ] Attributes used in ABAC (employment status, department, project) have an authoritative source and controlled freshness.
- [ ] Mechanism exists to inspect direct grants, nested groups, and token scopes outside IdP group sets.
- [ ] When roles change, apps have mechanisms to update/manage claims, permission caches, or issued sessions.
- [ ] Changing a user's attributes does not create another user unless governed by an explicit identity rule.

For example, a person can authenticate into CRM via SSO, yet the app must verify they still hold **tickets:update** before updating a ticket. If Mover revoked that permission while the app only checks roles in an old session, define how claims/caches are refreshed or sessions invalidated per risk level.

## 6. IdP, SSO, SAML/OIDC, and Cross-System Trust Checklist

An **IdP (Identity Provider)** is the centralized authentication source for multiple applications; the receiving app is typically a **Service Provider (SP)** in SAML or a **Relying Party/Client** in OIDC. SSO reduces repeated credential entry yet creates critical dependencies on federation configuration and session lifecycles.

### 6.1. General SSO Integration Checks

- [ ] List of applications allowed to trust the IdP is managed; new apps require an owner, approval, and integration docs.
- [ ] Applications accept login results only from configured trusted IdPs/issuers; never arbitrarily trust client-supplied domains or metadata.
- [ ] Identity mapping uses a stable ID, avoiding binding accounts by mutable or colliding emails.
- [ ] Transport uses appropriate TLS, and keys/certificates have rotation, expiration, and revocation procedures.
- [ ] Tokens or assertions are validated for **signature, issuer, audience, validity timestamps, and applicable conditions**.
- [ ] Callback/redirect URIs are bound to registered clients, preventing arbitrary redirects.
- [ ] Mechanism confirms app account status and actual permissions after first SSO login.
- [ ] Apps do not rely on permissions from assertions/tokens older than policy allows without a refresh mechanism.
- [ ] Clear understanding of differences between SSO logout, IdP session logout, and **local app logout**; tested in practice.

### 6.2. SAML-Specific Verification Points

| To Verify | Why |
| --- | --- |
| Response/assertion signatures and certificates verified per integration profile | Prevent trusting forged assertions |
| Issuer, recipient, destination, audience match the SP | Prevent assertions issued for another system from being misused |
| Time conditions checked with reasonable clock skew | Reject expired or not-yet-valid assertions |
| InResponseTo/replay protections enforced when required by flow | Reduce assertion replay or session mix-ups |
| NameID/attributes map to the exact subject account | Prevent account takeover upon email/name changes |
| Single Logout tested if deployed, with alternatives when unsupported | Logging out at the IdP does not automatically end SP sessions |

This is a conceptual checklist; exact verification methods and settings must match the SAML protocol version and profile actually supported by the application.

### 6.3. OIDC/OAuth 2.0-Specific Verification Points

- [ ] Select login flow suited to client type; for modern apps, use **Authorization Code Flow** with **PKCE** where applicable, avoiding outdated unsuitable flows.
- [ ] Bind **state** against CSRF/session mix-ups, and use **nonce** in OIDC cases needing replay protection and binding ID tokens to sessions.
- [ ] Client validates ID token: signature, issuer, audience/client ID, expiration, and required claims per flow.
- [ ] APIs use **access tokens** with proper audience and scopes; never treat an **ID token** as an API authorization token.
- [ ] Redirect URI matches registered configuration exactly; client secrets, signing keys, and refresh tokens are protected per client type.
- [ ] Tokens have appropriate lifetimes; refresh tokens use rotation/revocation per IdP capability and risk requirements.
- [ ] Tokens are not logged in URLs/logs/analytics exposing secrets; client-side storage matches an appropriate threat model.
- [ ] Model exists to revoke/evaluate access tokens when users are disabled, roles change, or credentials are compromised.

**Example:** A signed self-contained JWT access token can still pass signature and expiration checks at a resource server after the IdP user is disabled, if the resource server does not query fresh state or lack a revocation mechanism. Hence appropriate TTLs, status checks, or emergency blocking paths are needed; "disable SSO" cannot be equated with "every API token is dead".

## 7. Session, Token, and Credential Lifecycle Checklist

Authentication typically initiates **an ongoing session**, so login-time authentication and post-login session controls must be evaluated together.

### 7.1. Session Lifecycle

- [ ] Session cookies carry appropriate protection flags (Secure, HttpOnly, SameSite per app scenario) and are never sent over unencrypted HTTP.
- [ ] Session IDs are sufficiently unpredictable and regenerated upon login or privilege elevation to mitigate session fixation.
- [ ] Idle timeouts, absolute timeouts, and forced re-authentication intervals match risk levels.
- [ ] Logout invalidates the session on the session-managing side; a UI logout button merely clearing client state does not prove the server blocked the token.
- [ ] Mechanisms exist to revoke sessions on lost devices, credential resets, account locks, and Leavers.
- [ ] Sessions after role or sensitive attribute changes have permissions refreshed or require re-authentication/re-evaluation by design.
- [ ] Never treat unauthenticated sessions/cookies as proof of a verified identity.
- [ ] Understand concurrent sessions across devices and whether individual sessions can be listed/revoked.

### 7.2. Token Lifecycle

| Token/Credential | Checks at Issuance | Checks at Revocation |
| --- | --- | --- |
| **Access token** | Audience, scope, TTL, storage/rotation method | Revoke/introspection/deny-list or controlled expiration, depending on system |
| **Refresh token** | Rotation, binding, or leak protection if supported | Revoke refresh token, verify new access tokens cannot be minted |
| **API key / PAT** | Bound owner, purpose, minimal scope, expiry | Revoke/rotate, scan active keys, replace credentials in automation |
| **Session cookie** | Secure, HttpOnly, SameSite, TTL | Invalidate server-side, handle open sessions |
| **SSH key / certificate** | Issuer, resource type, validity period, private key storage | Remove trust/authorized key, revoke certificate if supported, test connectivity |
| **Recovery code** | Issued via secure channel, protected like credentials | Invalidate old codes upon reset/recovery per policy |

Where tokens can be revoked instantaneously in one system but not another, document **expected maximum latency and interim blocking measures**. Never apply one blanket TTL across all credential types while ignoring risk and app capabilities.

### 7.3. Diagram of Sessions Persisting After SSO

~~~mermaid
sequenceDiagram
    participant U as User
    participant APP as Application
    participant IDP as IdP
    participant API as API / Resource Server
    U->>APP: Request login
    APP->>IDP: Redirect to SSO
    IDP->>U: Authenticate + MFA when required
    IDP-->>APP: Valid federation result
    APP-->>U: Session cookie or app token
    U->>API: Access with issued token
    Note over IDP: IdP may disable user later
    Note over APP,API: App sessions/tokens may have separate TTL and revocation
~~~

The diagram highlights checking **who issues tokens**, **who validates them**, **who can revoke them**, and **how long tokens may still be accepted**.

## 8. Mover Checklist: Changing Roles, Devices, or Trust Levels

**Mover** is a change in position, project, organization, employment relationship, or responsibilities. It primarily impacts **authorization**, yet can require **authentication policy** updates.

### 8.1. Questions to Verify

- [ ] Received Mover event with subject ID, version, and effective time from an authoritative source?
- [ ] IdP and app accounts still map to the exact `subjectId` even if email, department, or display name changed?
- [ ] Does the new role require stronger MFA, step-up authentication, managed devices, or different network locations?
- [ ] Has a person moving into an admin group received risk-appropriate extra verification before receiving privileges?
- [ ] If changing devices, does the prior device holder still have sessions, security keys, certificates, or recovery methods to revoke?
- [ ] Are there old permissions to revoke in apps while those permissions may be cached in current tokens/sessions?
- [ ] Are there direct grants or standalone app accounts still providing invalid access paths?
- [ ] Do temporary handover permissions have an owner, expiration, and automated or monitored revocation?
- [ ] Are changes read back and verified across relevant target systems?

**Example:** An employee moves from Support to Finance. Changing their passkey may not be necessary since the identity is still the same person, yet old roles must be removed, Finance-appropriate MFA/step-up policies applied, CRM sessions carrying old claims handled if needed, and checks ensured that Finance cannot both create and self-approve payments.

### 8.2. Authentication Completion Criteria for Mover

Do not treat every role change as mandatory grounds to reset all credentials if no risk indicator exists. However, when administrative access, devices, or trust domains change, the workflow must decide whether to **force re-authentication, add phishing-resistant factors, terminate old sessions, revoke old device credentials, or rotate secrets**. Outcomes must align with the new role's policy.

## 9. Leaver Checklist: Blocking Authentication Across All Paths

**Objective:** At the effective termination time, the subject no longer has the ability to use invalid login paths or credentials. Resource permissions, sessions, and digital assets are handled in sync with the identity lifecycle.

### 9.1. Before the Termination Time

- [ ] Authoritative Leaver event with timezone-aware effective time; distinguish planned departure from urgent termination.
- [ ] Inventory of IdP accounts, SaaS, VPN, local accounts, cloud identities, repos, tokens, SSH keys, and device credentials linked to the subject.
- [ ] Authorized approvers exist for urgent operations per procedure.
- [ ] Identified owners for data, workflows, dashboards, integrations, and automations needing handover.
- [ ] Classified non-SSO permissions; do not rely on a single IdP disable action to cover everything.
- [ ] If an app lacks API/SCIM, manual tasks and assignees are prepared.

### 9.2. At the Termination Time

- [ ] Disable IdP identity and block new federated authentications within available mechanisms.
- [ ] Revoke IdP-managed sessions and refresh tokens where supported, logging anything not immediately revocable.
- [ ] Disable/deprovision application accounts via SCIM/API or evidenced manual action.
- [ ] Block local logins and revoke access across VPN, admin systems, cloud, and non-SSO applications.
- [ ] Revoke personal API keys/PATs/SSH keys/certificates/credentials in scope; rotate shared secrets if at risk.
- [ ] Handle app sessions/access tokens and control TTL/deny-list/introspection per target capability.
- [ ] Remove recovery methods, factors, or linked devices no longer permitted by offboarding policy.
- [ ] Transfer ownership of workflows, digital assets, scheduled jobs, and continuously needed data.
- [ ] Retain logs, records, and needed data per policy; never keep an account active just to retrieve data.

### 9.3. Post-Revocation Reconciliation

| Check | Expected Observation |
| --- | --- |
| Attempt new login via IdP | Rejected per inactive status |
| Access app via new SSO | No new session created when identity is invalid |
| Access via old app session | Blocked or terminated within defined control bounds |
| Local account / VPN | No login path remains under old relationship |
| API key / PAT / SSH key | Credentials no longer accepted or appropriate blocks applied |
| App entitlements | Invalid permissions revoked at target system |
| Automations | No reliance on Leaver's personal tokens; valid workload owner exists |
| Failed systems | Status PARTIAL/FAILED, with owner, risk mitigation, and deadline |

**Never conclude a Leaver is complete simply because an API returned HTTP 200 or the SSO portal denied login.** Evidence is needed at each target system and independent credential path. If app-issued tokens cannot be verified yet, state the limitation and keep tracking; never assume they are dead.

### 9.4. Sample Leaver Flow

~~~mermaid
flowchart TD
    HR["Valid Leaver from HR/sponsor"] --> TIME{"Effective time reached?"}
    TIME -->|No| PLAN["Prepare mappings, owners, handover"]
    PLAN --> TIME
    TIME -->|Yes| BLOCK["Disable IdP and block new logins"]
    BLOCK --> SESSION["Handle sessions / refresh tokens / API keys"]
    SESSION --> APP["Disable apps, local accounts, VPN, ACLs"]
    APP --> VERIFY["Read back state and test access"]
    VERIFY --> RESULT{"Any valid access path left?"}
    RESULT -->|No| DONE["Store evidence, hand over, close event"]
    RESULT -->|Yes or unknown| EX["Alert, interim block, owner remediation"]
    EX --> VERIFY
~~~

In urgent cases, multiple blocking actions can run in parallel per runbook, yet per-target state must be tracked and stale grant jobs prevented from re-running.

## 10. Machine Identity, Service Account, and Workload Authentication Checklist

Machine identities do not go through the HRIS like employees. Lifecycle triggers typically come from **workload provisioning, mission changes, ownership transfers, or service retirement**. Left unchecked, service accounts can retain credentials for years with broad access.

### 10.1. When Creating and Issuing Credentials for Workloads

- [ ] Every workload/service principal has a clear owner, environment, source system, and purpose.
- [ ] Avoid using personal accounts or employee PATs as long-term credentials for automation.
- [ ] Prefer **workload federation, managed identities, or short-lived credentials** where platforms support them.
- [ ] If API keys/secrets must be used, store them in a proper secret manager, restrict read access, and rotate periodically.
- [ ] Roles, scopes, audiences, and trust policies are scoped to exact resources/environments; avoid one credential administering both dev and prod.
- [ ] Never place secrets in source code, container images, build logs, or publicly visible environment variables.
- [ ] Provide a way to revoke credentials without deleting all data or causing uncontrolled outages.
- [ ] Workload authentication logs distinguish individual identities rather than logging all jobs under one untraceable shared account.

### 10.2. When Workloads Change or Retire

- [ ] Workload Mover: recalculate permissions and trust relationships; remove old environment/project access.
- [ ] When a custodian leaves/switches teams, transfer ownership and review workload credentials, tokens, and secrets.
- [ ] Check for embedded personal user tokens/PATs in automations and migrate to workload identities.
- [ ] Workload Leaver: revoke unused keys, roles, federation trusts, accounts, and secrets; verify no valid requests succeed.
- [ ] Check dependencies before cutting credentials so service continuity plans match risk; if credentials are compromised, prioritize appropriate blocking.
- [ ] Periodically reconcile active workloads against the inventory of service principals, owners, and effective permissions.

**Example:** A CI/CD pipeline uses an employee's personal PAT to deploy an app. The employee leaves, the IdP is disabled, yet the pipeline keeps running via the PAT. Remediation is creating an owned workload identity with minimal deploy scope, migrating the pipeline, revoking the PAT, verifying jobs, and storing evidence. Leaving the old PAT active indefinitely creates residual access outside SSO control.

## 11. Account Recovery and Emergency Access Checklist

Strong login controls can be defeated by **weak recovery**: an attacker does not need to bypass MFA if they can trick support staff into resetting MFA and enrolling a new device.

### 11.1. Account Recovery

- [ ] Recovery processes exist for lost phones, lost security keys, locked accounts, or unusable passkeys.
- [ ] Helpdesk verifies identity using approved procedures rather than relying solely on easily researched details or caller claims.
- [ ] Changing factors, resetting credentials, and unlocking privileged accounts include risk-appropriate verification/authorization steps.
- [ ] Never treat a single hijackable email or SMS as "sufficient proof" for every scenario.
- [ ] Factor changes are logged and alerted to the user and/or owner via trusted channels when needed.
- [ ] Upon suspected compromise, capability exists to revoke sessions, lock accounts, remove suspicious factors, and require re-verification.
- [ ] After recovery, verify no anomalous roles/grants were added; preserve investigative events per procedure.
- [ ] Recovery for privileged accounts is stricter when risk requires it.

### 11.2. Break-Glass and IdP Outages

- [ ] Limited number of break-glass accounts, with defined owners and specific purposes.
- [ ] Credentials protected in dedicated storage per runbook; usage triggers alerts and logging.
- [ ] Mandatory approval or post-use audit per policy whenever emergency accounts are used.
- [ ] Break-glass accounts are tested in a controlled manner to ensure recovery capabilities remain accessible during IdP outages.
- [ ] Break-glass permissions are scoped as tightly as possible and never turned into daily-use accounts.
- [ ] Procedures exist to rotate/revoke credentials after each use and upon owner changes.
- [ ] Reconcile break-glass accounts into the IAM inventory; prevent them from becoming residual access paths for Leavers.

### 11.3. Authentication Availability

Protection policies must account for outages: users cannot authenticate if the IdP, DNS, network, MFA service, or federation signing keys fail. Systems must have accountable owners, recovery plans, and business-aligned priorities.

- [ ] Know which IdP, MFA, DNS, PKI, and application components are critical dependencies.
- [ ] Monitor mass login failures, certificate expirations, and SAML/OIDC federation errors.
- [ ] Manage signing key/certificate changes ahead of expiration; test rotation and rollback.
- [ ] Have procedures for MFA service unavailability that preserve approvals, logging, and risk limits.
- [ ] Have incident management, status verification, and post-incident recovery channels.
- [ ] Never leave weak login bypasses open indefinitely after resolving a temporary outage.

## 12. Authentication Auditing and Completion Evidence

**More logs are not automatically better.** Logs must answer the right questions, be protected from unauthorized tampering, and avoid containing secrets.

### 12.1. Events Worth Tracing

| Event | Evidence to Store | Why |
| --- | --- | --- |
| Identity created/activated | subjectId, eventId, source, timestamp, status | Prove Joiner matched subject and timing |
| Credential/factor enrolled, changed | User, actor, method, outcome, timestamp | Detect account takeover via enrollment/recovery |
| Authentication success/failure | Subject/app, method, outcome, appropriate risk context | Detect attacks and analyze incidents |
| MFA challenge/step-up | Requirement, method, outcome | Verify policy enforcement |
| Session created/revoked | Issuing system, safe session reference, timestamps | Assess session lifetimes |
| Token/API key issued/revoked | Owner, scope, target system, status, timestamp | Track independent credentials |
| Account/role change | eventId, policyVersion, approver, target account, outcome | Connect authentication to authorization |
| Leaver disable/deprovision | Required lock time, target system, readback, exceptions | Prove offboarding |
| Break-glass/recovery | Requester, handler, reason, post-use audit | Monitor high-risk flows |

Do not log passwords, private keys, raw session cookies, or access/refresh tokens. For personal data in logs, apply data minimization, access control, and retention periods per policies and applicable obligations.

### 12.2. Sample Evidence for One Check

~~~yaml
checkId: AUTH-LEAVER-007
subjectId: EMP-2104
eventId: HR-2026-0312
phase: LEAVER
targetSystem: crm-production
control: "Disable app account and revoke local sessions"
expected: "No valid app login or local session"
effectiveAt: "2026-11-30T17:00:00+07:00"
owner: "CRM Application Owner"
operationResult: "SUCCESS"
verifiedAt: "2026-11-30T17:02:13+07:00"
verificationResult: "PASS"
evidenceReference: "audit://case/HR-2026-0312/crm"
exception: null
~~~

Values are **hypothetical examples**; the evidence link is an illustrative identifier, not a real storage location. Store references rather than embedding sensitive data in check sheets. If verification cannot be performed, record **UNKNOWN/PENDING** and the accountable party rather than filling in PASS.

### 12.3. Operational Metrics

| Metric | Meaning |
| --- | --- |
| **MFA coverage** | Percentage of in-scope accounts enrolled in and enforcing MFA per policy |
| **Phishing-resistant MFA coverage** | Percentage of high-risk groups using phishing-resistant factors |
| **Recovery exception rate** | Number of exceptional or manually handled factor recovery cases |
| **Authentication failure anomalies** | Anomalous login failures by user/app/source, analyzed alongside false positives |
| **Session revocation latency** | Delay from revocation request until related sessions are no longer valid |
| **Leaver authentication closure** | Percentage of Leavers with all inventoried authentication paths verified |
| **Orphan credential count** | Keys/tokens/credentials not tied to a valid subject/workload/owner |
| **Unmanaged local login coverage** | Apps still holding out-of-policy local logins or lacking controls |
| **Certificate/key expiry incidents** | Login outages caused by expired certificates/keys or failed rotation |

Every metric must state its **denominator, scope, measurement time, and PASS criteria**. For instance, "100% MFA enrollment" does not mean every login flow enforces MFA; "IdP disabled in two minutes" does not prove app sessions were also revoked in two minutes.

## 13. Scenario-Based Checklist Testing

Tests must include both **success paths** and **denied paths**, using authorized test accounts, appropriate environments, and oversight. Avoid testing on other people's accounts or disrupting production outside procedures.

| ID | Scenario | Verification Expectation |
| --- | --- | --- |
| A01 | Joiner before start date | No data access outside pre-hire scope |
| A02 | Valid Joiner with MFA enrolled | SSO enforces right factor, app maps account accurately |
| A03 | Wrong credential or anomalous login | Rejected or challenged with step-up/block per policy; logged |
| A04 | User tries legacy endpoint without MFA | Mandatory policy cannot be bypassed |
| A05 | Mover from standard role to sensitive role | Approval, step-up/strong MFA per policy |
| A06 | Mover had old role removed yet session remains open | Verify old access is blocked per app enforcement |
| A07 | Leaver disabled in IdP | New SSO logins rejected |
| A08 | Leaver has local account | Local login blocked, with evidence at app |
| A09 | Leaver has PAT/API key | Token revoked or access path blocked via verified mechanism |
| A10 | Factor changed via recovery | Re-verification, logs, and notifications per policy |
| A11 | IdP/SSO certificate rotated | Valid sessions post-rotation work, invalid signatures rejected |
| A12 | Old Mover job retries after Leaver | Account, factors, or roles are not re-granted |
| A13 | Workload owner leaves | Workload does not use personal PAT, has valid owner and credentials |
| A14 | Deprovisioning connector fails | Workflow stays PARTIAL/FAILED, with owner/escalation |

### 13.1. Exercise: Analyzing 3 Deceptively Small Mistakes

**Scenario 1 — "MFA is enabled" yet admins still log in via API with passwords.**  
Check whether the API flow sits outside policy, what scopes credentials hold, whether the client is a privileged account, and options to migrate to safer mechanisms. Document authentication results separately for SSO and the API.

**Scenario 2 — "Employee was locked" yet the reporting page stays open.**  
Investigate issued app sessions, resource server tokens, local accounts, and how the app handles logout/revocation. Verify via actual state rather than only viewing IdP status.

**Scenario 3 — "Changed departments" yet user is blocked from the new app.**  
Distinguish missing SCIM account provisioning, unapproved new role, unsynced attributes, MFA/device failing policy, and SSO protocol errors. Fix at the right layer; do not arbitrarily lower security just to let the user log in.

## 14. Handover Checklist Template for One System

This template can be used during access reviews, app onboarding, or periodic IAM audits:

| Control Group | PASS/FAIL Question | Accountable Party | Evidence to Store |
| --- | --- | --- | --- |
| **Identity** | Is there an authoritative source and immutable ID? | HR/sponsor + IAM | Mapping and events |
| **Login** | Are all login paths inventoried? | App owner | Auth flows, configuration |
| **MFA** | Does policy apply to the right risk groups? | IAM/Security | Policy and test cases |
| **Federation** | Do SAML/OIDC verify issuer/audience/signature/time? | IAM + App owner | Config, test results |
| **Credentials** | Do keys/secrets/factors have secure lifecycles and recovery? | IAM + Security | Enrollment/rotation logs |
| **Sessions** | Are timeouts, logout, and revocation appropriate? | App owner | Session/token tests |
| **JML** | Do Joiner/Mover/Leaver update state accurately? | IAM + HR | Events and readback |
| **SCIM/API** | Are provisioning and actual deactivation supported? | IAM + App owner | Request IDs and target state |
| **Permissions** | Do roles/ABAC/ACLs match policy? | Data owner | Entitlement inventory |
| **Service accounts** | Are there owners, scopes, expiry, and revocation? | Platform owner | Workload inventory |
| **Recovery** | Are factor resets controlled and audited? | Helpdesk/Security | Runbook and logs |
| **Audit** | Are logs, alerts, readback, and exceptions in place? | Security/Audit | Dashboards, reports |

**Scoring results:** mark **PASS** when verifiable evidence exists; **FAIL** when unmet; **PENDING/UNKNOWN** when information is insufficient; **N/A** only with justification and confirmer. Include risk level, assignee, remediation deadline, and re-test date. Never mark PASS merely because a tool has a feature that is not yet configured or tested.

## 15. Summary

The authentication checklist must follow the entire **Joiner–Mover–Leaver** lifecycle: verify the right subject and enroll credentials securely; apply IdP/SSO/MFA, sessions, and tokens according to risk; re-evaluate authentication conditions when roles or devices change; and revoke all invalid login paths and credentials on Leaver. For service accounts, triggers come from workload and ownership lifecycles rather than standard HR events.

Keep the verification chain intact: **Authoritative identity source → Credentials and MFA → Federation/SSO → Sessions/tokens → Application permissions → Revocation and readback → Audit evidence**. Secure authentication only becomes reliable lifecycle control when you can prove **which access paths were opened, which were blocked, when, and how the outcome was verified**.
