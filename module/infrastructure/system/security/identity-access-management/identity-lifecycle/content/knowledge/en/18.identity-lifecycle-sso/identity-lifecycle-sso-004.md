# Cross-Application SSO in the IAM Identity Lifecycle

## 1. What Is Cross-Application SSO?

**Cross-application Single Sign-On (SSO)** is the capability for a user to **log in to multiple applications based on the same trust relationship with a centralized authentication system**, without having to re-enter credentials at each application under permitted session and policy conditions.

For example: an employee opens **Application A** to manage tasks, then clicks a link to **Application B** to view reports. If both applications trust the same **Identity Provider (IdP)** and the authentication session at the IdP remains valid, B can complete the login protocol through the IdP without prompting the employee to re-enter a password or MFA. B must still **independently verify the authentication result** and establish B's application session.

This is far different from a model where "Application A sends the password to Application B". **Proper SSO does not require two applications to share user passwords**, does not allow Application A to unilaterally grant permissions into B, and does not turn all application sessions into a single session.

In **Joiner–Mover–Leaver (JML)** identity lifecycle management, SSO connects the login experience with IAM responsibilities:

- **Joiner:** verify identity, create IdP account, enroll MFA, grant permissions to approved applications.
- **Mover:** update attributes and roles, revoke old application permissions, control claims or sessions still carrying stale info.
- **Leaver:** block new logins, revoke accounts/permissions, handle sessions and tokens still active at each application.
- **Auditing:** trace the authentication journey through the IdP and permission enforcement outcomes at each application to detect **residual access**.

### 1.1. Prerequisites for SSO to operate

Cross-application SSO typically requires:

1. Applications have a **trust configuration with the IdP**, directly or via a federation broker.
2. The IdP has authenticated the user with an appropriate method, potentially requiring MFA.
3. The browser/client can execute the **redirect flow or protocol exchange** as designed.
4. Each application verifies messages or tokens **issued specifically for itself**.
5. Identity is accurately linked, and accounts and business relationships remain valid.
6. The target resource lies within the **permission scope authorized by the application**.

Therefore, **logging in via SSO does not automatically mean holding every permission in the application**.

## 2. Distinguishing SSO, Authentication, Federation, Provisioning, and Authorization

Related concepts that cannot substitute for one another:

| Concept | Question resolved | Example |
|---|---|---|
| **Identity proofing** | Who is the requester, and is there sufficient basis to link the right identity? | Verifying a new employee before creating an account |
| **Authentication (AuthN)** | Has the user logging in proven control over an authenticator? | Password + MFA or passkey |
| **SSO** | How can trusted authentication results be reused to access multiple applications conveniently? | A and B log in via the same IdP |
| **Federation** | How do administrative domains trust and exchange authentication results with one another? | Partner app trusts corporate IdP |
| **Provisioning** | How are accounts/groups created, updated, or locked at target systems? | SCIM syncs employees to SaaS |
| **Authorization (AuthZ)** | What is the identity permitted to do inside the application? | View only assigned project reports |
| **Account reconciliation** | Does actual account/permission state match policy? | Detecting a Leaver account still active in SaaS |

**OIDC** is an identity authentication layer built on OAuth 2.0; **SAML 2.0** is a federation mechanism commonly used in enterprises. **OAuth 2.0** is primarily a framework for granting delegated access rights, **not inherently a login protocol replacing OIDC**.

### 2.1. SSO does not mean "one token for every application"

An ID token issued for **Application A** must not be forwarded directly by A to B for B to treat as valid login proof. A token has specific **issuer, audience, lifetime, signature, and purpose**. In browser-based SSO, **B initiates its own login transaction with the IdP** to receive a result issued specifically for B.

Similarly, an access token intended for API X **is not automatically permitted** to call API Y. Each recipient must check audience, scope, and appropriate authorization conditions.

## 3. Architecture of SSO Between Two Applications

Suppose a user uses **Application A — Work Hub** and **Application B — Reporting System**, with a centralized IdP.

```mermaid
flowchart TD
    U["User / Browser"] --> A["Application A: Work"]
    U --> B["Application B: Reports"]
    A <-->|"OIDC or SAML specific to A"| I["IdP: authentication + MFA + shared session"]
    B <-->|"OIDC or SAML specific to B"| I
    H["HRIS / Contracts"] -->|"JML, relationship state"| IAM["IAM / IGA"]
    IAM -->|"Accounts, attributes, roles"| I
    IAM -->|"SCIM / API provisioning"| A
    IAM -->|"SCIM / API provisioning"| B
    IAM -->|"RBAC/ABAC, approvals"| P["Policy / Access Governance"]
    A -->|"Separate session and permissions"| PA["Resources of A"]
    B -->|"Separate session and permissions"| PB["Resources of B"]
    I --> L["Audit / Security Monitoring"]
    A --> L
    B --> L
```

There are **three critical state layers**:

| Layer | Who manages it? | State example |
|---|---|---|
| **IdP session** | IdP | User authenticated, timestamp, and MFA method |
| **Application A session** | Application A | Separate cookie/session, A's roles and permissions |
| **Application B session** | Application B | Separate cookie/session, B's roles and permissions |

The IdP can provide an SSO experience when B redirects the browser to the IdP. However, **A's and B's sessions are not automatically the same cookie**. They can differ in domain, lifetime, security policies, and logout mechanisms.

### 3.1. Trust relationships

Each application must configure the IdP per protocol:

- **OIDC:** issuer, client ID, redirect URI, public keys/JWKS, flow, scopes, and token policies.
- **SAML:** entity ID, metadata, endpoints, certificate/signing policy, audience, Recipient/Destination, and matching requirements.
- **Account synchronization:** mapping subject ID and application account ID.
- **Authorization:** roles, groups, ABAC, and approvals specific to target resources.

**Both A and B displaying a "Login with Company" button does not prove secure configuration**; each application must validate the right IdP and messages intended for itself.

## 4. How Does a User Move from Application A to B?

Suppose the employee is already logged in to A and holds an active IdP session.

1. User clicks `https://reports.example.org` from A or opens B directly.
2. B checks **B's own session**. If absent, B initiates a login transaction with the IdP.
3. Browser redirects to the IdP with a request containing client info and transaction context.
4. IdP checks the **IdP session** and B's policy; if satisfied, it may not require re-entering credentials.
5. IdP returns a protocol result intended for **B**, such as an OIDC authorization code or SAML response.
6. B thoroughly validates the evidence and transaction binding, linking to the right application account.
7. B evaluates account state and **access permissions for B**, creating B's own session if permitted.
8. User enters B without repeating unnecessary login steps.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant A as Application A
    participant B as Application B
    participant I as IdP
    participant D as IAM / App Permissions
    U->>A: Already logged into A and opens link to B
    A-->>U: Navigate to B
    U->>B: GET /reports
    B->>B: No session B yet
    B-->>U: Redirect to IdP for client B
    U->>I: Authorization / SSO request for B
    I->>I: Check IdP session, MFA, and B policy
    alt Supplemental auth needed
        I-->>U: Require MFA / reauthentication
        U->>I: Complete challenge
    end
    I-->>U: Redirect result specific to B
    U->>B: Send code or SAML response per protocol
    B->>I: OIDC code exchange if using OIDC
    I-->>B: Tokens intended for B
    B->>B: Verify issuer, audience, nonce/state or SAML conditions
    B->>D: Check B account/role/entitlements
    D-->>B: Allow per policy
    B-->>U: Establish session B and display report
```

Key takeaway: **A does not pass its password or session cookie to B**. A can only navigate the user to B. B creating a session must rest on an **independent login protocol and permission check**.

## 5. OIDC Authorization Code Flow in Cross-Application SSO

**OpenID Connect (OIDC)** is widely used for web applications and modern systems. With Authorization Code flow, Application B (OIDC Relying Party/client) redirects the browser to the Authorization Server/OpenID Provider, receives an **authorization code**, and exchanges the code for tokens over an appropriate channel.

### 5.1. Core steps

1. B creates an OIDC transaction with an unpredictable `state` to bind the response to the right session.
2. B uses `nonce` when required for the OIDC auth flow to bind the ID token to the transaction; ensure verification per flow and policy.
3. For clients using PKCE, B creates a `code_verifier`, sends `code_challenge`, and uses the verifier only during code exchange.
4. Browser is redirected to the authorization endpoint of the **trusted IdP**.
5. If the IdP session meets the authentication level, the user need not enter a password; if insufficient, the IdP prompts for supplemental steps.
6. IdP sends the **authorization code** to B's registered redirect URI.
7. B exchanges the code at the token endpoint using appropriate client authentication and PKCE.
8. B **verifies the ID token** before deciding whether to create an application session.
9. B enforces authorization for resources inside B.

### 5.2. Conceptual message example

The example URL is formatted across lines to illustrate parameters; **do not use these placeholder values in production**.

```text
GET https://idp.example.org/authorize?
    response_type=code&
    client_id=reports-web&
    redirect_uri=https%3A%2F%2Freports.example.org%2Foidc%2Fcallback&
    scope=openid%20profile&
    state=<unpredictable-state>&
    nonce=<unpredictable-nonce>&
    code_challenge=<derived-challenge>&
    code_challenge_method=S256
```

At the code exchange step, B uses `code_verifier` along with parameters required by the provider. **The short-lived authorization code is not an access token and must not be used directly to call business APIs.**

### 5.3. What B must verify

| Check | Purpose |
|---|---|
| `issuer (iss)` | Token comes from the exact configured IdP |
| `audience (aud)` | ID token was issued for client B, not client A |
| Signature and approved algorithms | Prevent forged tokens and algorithm verification flaws |
| `exp`, `iat`, and time conditions | Reject expired or anomalous tokens |
| `nonce` if used | Binds ID token to login transaction |
| `state` | Prevents transaction mix-up/CSRF in authorization response |
| `redirect_uri` and PKCE | Prevents accepting codes for wrong client/redirect or interception |
| Subject bound to issuer | Avoids misbinding to another person's account |
| `acr`, `amr`, `auth_time` when policy requires | Evaluates MFA or achieved assurance level and freshness |

These checks are a **representative set of controls**, not a replacement for OIDC implementation guides and provider-specific configuration. Verification in app B must use vetted protocol libraries rather than writing superficial signature/token checks by hand.

### 5.4. ID tokens and access tokens serve different uses

An **ID token** expresses an authentication event for the OIDC client and should not be treated as a generic bearer token for APIs. An **access token** is for resources/APIs granted access under specific scopes and audiences. This distinction is especially critical when B calls APIs or when A embeds content from B.

## 6. SAML 2.0 When Applications Share an IdP

Many enterprise applications use **SAML 2.0**, where the application is a **Service Provider (SP)** and the IdP issues a **SAML assertion** carrying the authentication outcome.

### 6.1. SP-initiated SSO

A common flow:

1. User accesses **Application B** without a session.
2. B creates an `AuthnRequest` and redirects the browser to the IdP.
3. IdP identifies B and checks the current authentication session.
4. If needed, IdP prompts for login or MFA; otherwise, it leverages the existing session.
5. IdP returns a `SAML Response` containing an assertion per configured binding.
6. B checks signature, issuer, audience, recipient, timestamps, and response-to-request binding.
7. B maps the subject and evaluates permissions, then creates its own session.

### 6.2. What must be verified with SAML

- **Signature** using the right certificate/trust metadata; reject forged assertions or responses violating signing policy.
- **Issuer** and **AudienceRestriction** targeting SP B.
- **Recipient/Destination** and response-receiving endpoint.
- **InResponseTo** for SP-initiated flows, with anti-replay and request ID handling.
- **NotBefore/NotOnOrAfter** and appropriate session constraints.
- **SubjectConfirmation** of the proper type and conditions.
- **NameID or identity attributes** per mapping contract; do not merge accounts based on arbitrary email.
- Defenses against **XML signature wrapping** and parser flaws using a trusted SAML library.

**A SAML assertion intended for B must not be used directly as login evidence into A.** Each SP has its own trust boundary, audience, and session, even with the same IdP.

### 6.3. IdP-initiated SSO

Users can also select Application B's tile from the **IdP portal**. Some systems use IdP-initiated SAML, where B lacks a prior `AuthnRequest` to correlate against. This flow requires careful evaluation of transaction binding and unsolicited-response defenses, or preferring SP-initiated when policy mandates.

Do not assume every application or IdP supports the same level of assurance in both modes.

## 7. Login Sessions: IdP Session Differs from Application Session

An SSO experience easily leads users to think "logged in once means logged in everywhere". Technically, multiple sessions may exist:

| Session / state | Belongs to whom? | Common impact |
|---|---|---|
| **IdP browser session** | IdP | May allow B to log in without re-entering credentials |
| **Application A session** | A | Permits accessing A per A's policy |
| **Application B session** | B | Permits accessing B per B's policy |
| **OIDC refresh token** | Authorization server/issued client | Can mint new access tokens per policy |
| **OIDC access token** | Resource server/API per audience | Permits calling API if still valid and authorized |
| **SAML assertion** | Issued for a specific SP | Proof to establish a session, not a shared cookie |
| **Local API key / PAT** | Specific application | Can operate independently of IdP sessions |

**Do not share a single session cookie across multiple apps on different domains** as a substitute for SSO protocols. Cookies have dedicated scopes and security properties; misusing shared cookies can introduce session hijacking risks or hinder isolation when one app is compromised.

### 7.1. Why might B still ask to log in again?

Legitimate reasons include:

- The IdP session expired or was revoked.
- B requires higher **authentication freshness**.
- B requires stronger MFA than A based on resource risk.
- User switched accounts, tenants, or browser profiles.
- Policy `prompt=login`, `max_age`, or authentication context requires fresh action.
- Browser blocked a silent session-check mechanism relied upon by the app.
- B lacks authorization or B's account has not been provisioned.

Re-login **does not automatically prove SSO is broken**; it can be the intended outcome of policy.

### 7.2. Third-party cookies and silent authentication

Some older solutions attempted to check the IdP session inside an iframe or use third-party cookies for **silent authentication**. Modern browsers restrict cookies/iframes by context, so this is not a durable guarantee.

**Top-level redirects** through the IdP remain the prevalent model for login interactions. Applications must handle session-check failures, timeouts, and browser policies rather than treating iframe failures as proof the user never logged in.

## 8. MFA and Step-Up When Moving from A to B

SSO allows reusing an **IdP-trusted authentication result** within policy limits, yet **the authentication level B requires can exceed A's**.

For example:

- A is an internal news portal allowing standard sessions.
- B is a finance application requiring phishing-resistant MFA and recent authentication.
- Even if the IdP session remains valid, B can request **step-up authentication** from the IdP before creating B's session or permitting sensitive transactions.

### 8.1. Do not infer "MFA happened" from a single flag

A system can provide authentication context via OIDC/SAML, such as `acr`, `amr`, `auth_time`, or Authentication Context. B must verify:

1. The context information comes from a trusted IdP.
2. The authentication level meets **B's policy**, not just an arbitrary label.
3. Authentication is sufficiently **fresh** for the protected transaction.
4. The method used is actually appropriate, e.g., phishing-resistant if required.

**MFA enrollment** (having registered a device) differs from **MFA authentication** actually used in this session. An account having a passkey on file does not prove the current login used the passkey.

### 8.2. Reauthentication and administrative privileges

For administrative systems or payment approvals, B can require reauthentication, PAM, shorter sessions, or business approvals. **Strong MFA does not replace authorization** and does not allow a user into B if the role has not been approved.

## 9. Cross-Application Identity: Which Key to Link By?

Applications A and B may share the same display name or email, yet **email is not an immutable identity key**. Users can change emails, collide on aliases, hold multiple contracts, or hold multiple accounts across tenants.

### 9.1. Identity linking model

An illustrative structure:

| Layer | Assumed value | What is it used for? |
|---|---|---|
| HRIS | `worker_id = W-5210` | Workforce key in authoritative source |
| IAM | `identity_id = I-5210` | Binds one person to business relationships |
| OIDC | `(iss, sub) = (https://idp.example.org, a91f...)` | Subject key scoped to issuer |
| App A | `local_account_id = A-873` | Internal account in A |
| App B | `local_account_id = B-226` | Internal account in B |

The **`(issuer, subject)` pair** is typically the reliable foundation in OIDC, not `sub` alone if the app trusts multiple issuers. For SAML, policies for handling NameID/attributes and the corresponding issuer are required.

### 9.2. Account linking must be controlled

When someone changes email or migrates between IdPs, do not automatically merge into B's account merely because the email address matches an existing record. Verify:

- Does the identity from the trusted issuer match the person granted the local account?
- Is there valid provisioning/SCIM evidence or admin linkage?
- Does App B already hold an account belonging to a different subject using a similar email?
- Did a tenant or legal-entity change alter permissions?

**Account takeover can happen during linking**, even when OIDC/SAML signature validation passes cleanly.

## 10. SSO Does Not Equate to Having an Account or Permissions in B

At the moment a user accesses B, there are at least three independent questions:

1. Did the IdP authenticate the user at a level meeting policy?
2. Does **Account B** exist, or may it be created under an authorized mechanism?
3. Are **B's permissions** approved for this user?

### 10.1. Pre-provisioning via SCIM/API

IAM/IGA can provision users, groups, and attributes to B **before the first login**:

- Joiner creates Account B with appropriate status and effective date.
- Mover updates roles/groups and revokes old permissions.
- Leaver disables/deprovisions Account B, regardless of whether the IdP still holds a session.
- Reconciliation reads back actual accounts/roles to detect drift.

SCIM only supports operations that Application B actually implements; some local roles may sit outside SCIM.

### 10.2. Just-in-Time (JIT) provisioning

Application B can also create a local account **on the user's first SSO**. JIT provisioning requires controls:

- Accept only trusted issuers/tenants.
- Link to the exact subject; never hijack accounts via matching emails.
- Verify the user holds a valid relationship and eligibility to log in to B.
- Never auto-assign admin roles or broad privileges merely upon successful login.
- Ensure a mechanism exists to disable Account B on Leaver, even without logging in again.

**JIT creates accounts just in time, not Just-in-Time privileged access.** Both terms share an acronym yet solve different problems.

### 10.3. Permissions via RBAC/ABAC

A and B can evaluate permissions differently based on:

- **RBAC:** approved roles/groups.
- **ABAC:** department, project, tenant, data classification, time, or employment relationship status.
- **IGA:** approvals, Separation of Duties (SoD), exception expirations.
- **Denies and local policies:** per-application access restrictions.

For example, a user permitted to **view project catalogs in A** does not automatically hold permission to **export customer data from B**.

## 11. OIDC/SAML Claims and Permission Data Must Not Be Used Arbitrarily

The IdP can send certain identity attributes via tokens or assertions, yet **not every attribute is trustworthy for every permission decision**.

### 11.1. Common risks

| Flawed design | Consequence |
|---|---|
| Using `email` as sole account-linking key | Mismerging people or account takeover |
| Trusting `role=admin` from an unverified client | Erroneous privilege grant |
| B accepting an ID token whose `aud` is for A | Accepting out-of-scope token |
| Granting permissions from IdP groups without confirming source/tenant | Trust boundary crossing |
| Using stale group claims from long-lived tokens | Mover/Leaver permissions fail to reflect current reality |
| Stuffing excessive PII or groups into assertions/tokens | Increases data leakage and token bloat |
| Mapping group names by collision-prone display strings | Wrong role or tenant |
| Trusting `amr=mfa` without understanding IdP policy | Fails B's specific MFA requirements |

### 11.2. More reliable approaches

- Use stable identifier keys and check **issuer/audience**.
- Minimize claims to what is necessary; do not emit sensitive HR data unnecessarily.
- Use **mappings by group/role ID and policy version** instead of self-declared names.
- For sensitive permissions, applications should check current validity at decision time if architecture permits.
- Check contract, assignment, approval, and SoD validity.
- Use appropriate TTLs, session/token revocation, and reconciliation to reduce residual access.

## 12. Cross-Application SSO Connection Patterns

There are several ways users move between A and B:

| Pattern | How it works | Notes |
|---|---|---|
| **Opening B directly** | B redirects to IdP, leveraging IdP session | Fundamental and explicit approach |
| **Link from A to B** | A navigates to B's URL; B runs its own SSO | Never send A's tokens to B |
| **IdP application portal** | Select app from IdP list | Verify SP-initiated/IdP-initiated model |
| **Deep link to resource in B** | B saves valid target then completes SSO | Prevent open redirect and `returnUrl` tampering |
| **B embedded inside A** | iframe/embedded app with separate session and cookies | Browser policies, CSP/frame-ancestors, clickjacking, third-party cookies |
| **Mobile app A opens B** | Each app uses appropriate OIDC flow and shared IdP/browser session when present | Avoid arbitrary WebViews or leaking shared tokens between apps |
| **Cross-organization federation** | B trusts partner/broker IdP per agreement | Requires sponsor, tenant boundary, account mapping, and permission limits |

### 12.1. Deep links must preserve intent safely

When B requires login before opening `/reports/project-7`, the app can store the intended path in server-side transaction state. Upon receiving a valid SSO result, B redirects only to a **controlled internal target to which the user has access**.

**Never allow an arbitrary `returnUrl` pointing to external domains** without strict validation, as it can turn the SSO flow into an open redirect or leak codes/tokens.

### 12.2. SSO and login across mobile apps

Native apps typically use the **system browser/authorization agent** per appropriate patterns to leverage protected IdP sessions. Using an embedded WebView for login flows may fail platform/protocol security guidance and expose credentials to the host app.

Each app still needs its own client ID, redirect URI, and PKCE/token storage, avoiding "passing A's access token to B" as a shortcut SSO.

## 13. Is App A Calling B's API Considered SSO?

Do not mix **user SSO login** with **delegated app-to-app API authorization**.

Suppose A wants to call B's API to fetch data on behalf of the user. This is an **OAuth 2.0 delegated authorization** scenario, not merely a browser SSO redirect.

- Access tokens must be issued for the **exact API/resource audience**, scope, and authorized user/application.
- Backend A should not forward an ID token or access token intended for A to B if B is not the audience.
- If the architecture requires delegation, **token exchange or on-behalf-of flows** may be used when supported by the authorization server and APIs, with explicit trust policies and controls.
- API B must validate tokens, permissions, and target resources; never merely trust that A logged the user in.
- For non-human background tasks, use **workload identity/client credentials or appropriate mechanisms**, never borrowing an individual's MFA session.

### 13.1. Quick comparison

| Scenario | Right model |
|---|---|
| User moves from A to open B's UI | B performs its own OIDC/SAML login via IdP |
| A calls B's API on behalf of user | Appropriate delegated OAuth/token exchange, if supported |
| Background worker calls B without a user | Workload identity and machine-to-machine permissions |
| B needs to verify user holds Finance role | Authorization at B/Policy Engine, not inferred from A's UI |
| User departs while A still holds a refresh token | Revoke credentials/tokens and check permissions at API |

## 14. Cross-Application SSO in the Joiner Lifecycle

In **Joiner**, sharing an IdP makes logging in convenient for new hires, yet accounts and entitlements for each application still need preparation.

Example workflow:

1. HRIS confirms contract and start date of employee `W-5210`.
2. IAM checks authoritative source, maps identity ID, and performs **identity proofing** per policy.
3. IdP creates account; new hire enrolls MFA/passkey via secure bootstrap flow.
4. IGA/RBAC/ABAC computes permissions for A and B and identifies required approvals.
5. SCIM/API provisions necessary accounts and groups; or configure B's JIT with strict gating.
6. At effective time, the user logs into A via IdP.
7. When opening B, B leverages the valid IdP session to complete **B's own SSO flow**.
8. B verifies session/token and roles per approved permissions, then permits appropriate resources.
9. IAM reconciles accounts/entitlements at A and B, not just checking that login to A succeeded.

**Having an IdP session does not mean B must create an account for every employee.** If B is solely for finance staff, an employee from another department must be legitimately denied, even when IdP login succeeds.

## 15. Cross-Application SSO in the Mover Lifecycle

When an employee transfers departments, the IdP can still provide smooth SSO between A and B, yet **roles and permissions at each application must change**.

Suppose `W-5210` moves from Sales to Finance:

| Component | Before Mover | After Mover |
|---|---|---|
| IdP identity | Same identity | Maintain identity, update attributes |
| Application A | Sales role | Remove unneeded Sales permissions |
| Application B | No Finance role yet | Grant approved Finance role |
| IdP session | May still be valid | Check policy/session if sensitive change |
| Old token/claims | May contain `department=SALES` | Handle refresh, TTL, or re-auth per risk |
| Direct role in app | May retain old permissions | Read back and revoke if no longer justified |

An HRIS change can trigger:

- **RBAC Mover:** remove old groups, add new groups, check SoD.
- **ABAC Mover:** update department/project attributes and refresh resource policies.
- **Step-up:** require stronger authentication if the new role is sensitive.
- **Session reevaluation:** ensure the user does not retain permissions via stale tokens or session caches.

**SSO does not automatically revoke permissions stored internally by apps.** If B still has a directly assigned `sales-exporter` role, updating `department` at the IdP may not remove that permission.

## 16. Cross-Application SSO in the Leaver Lifecycle

**Leaver** is where SSO carries the sharpest residual access risk. Someone may have their IdP account locked while still holding an **active session in B**, issued access tokens, or an un-disabled local account.

### 16.1. Actions to coordinate

1. Receive authoritative Leaver event, verify identity/account mapping and effective time.
2. Lock or disable the account at the IdP to prevent new authentications.
3. Revoke IdP sessions and refresh tokens per system capabilities.
4. Send logout/revocation to A/B when supported and properly configured.
5. Deprovision or disable accounts at each application via SCIM/API/connector.
6. Remove group memberships, direct grants, and roles tied to the former job.
7. Revoke independent credentials such as PATs, API keys, SSH keys, and PAM privileges if present.
8. Reconcile **actual effective permissions** at applications and related APIs.
9. Record unrevoked access paths, alert, and remediate per SLA.

### 16.2. Does logging out in one place log out everywhere?

**Not automatically.** Distinguish:

| Action | Typical impact | What is not automatically proven |
|---|---|---|
| User logs out of A | Ends A's session | That B and IdP logged out |
| Logout at IdP | Ends part of IdP session state | That all app sessions are destroyed |
| OIDC Front-Channel Logout | Can notify supported RPs via browser | That all RPs received and completed under browser restrictions |
| OIDC Back-Channel Logout | IdP can send server-to-server message to integrated RPs | That unsupported RPs or independent tokens/APIs are invalidated |
| SAML Single Logout | Can coordinate logout between SP/IdP per config | That every SP definitely received and processed it |
| Disable user in B | Blocks access per B's semantics | That all issued access tokens are instantly revoked |

Logout mechanisms **depend on provider, application, and session/token capabilities**. Never assert that "logging out once" equals "no remaining access paths".

### 16.3. Revoking permissions even while tokens are alive

A system using **offline self-verifying JWTs** can continue accepting tokens until expiry without supplemental validity checks. Therefore:

- Design risk-appropriate TTLs.
- Consider introspection, account/permission status checks at APIs, or revocation per architectural capability.
- Control refresh tokens and sessions.
- Set SLAs/compensating controls for sensitive permissions.
- Read back state per target so legacy systems are not missed.

## 17. Cross-Organization Connections and Multiple IdPs

Cross-application SSO also arises when A belongs to the enterprise, B belongs to a partner, or two apps trust different IdPs via an **identity federation broker**.

### 17.1. Trust boundaries

- **Home IdP:** authenticates users belonging to an organization.
- **Broker/Hub:** bridges IdPs or transforms assertions/tokens per configuration.
- **Application B:** accepts only agreed issuers, audiences, and policy conditions.
- **Sponsor/contract:** determines whether external users hold a valid access relationship.
- **IGA:** manages approvals and permission revocation within the resource-hosting organization.

A partner IdP accurately authenticating an account **does not give Application B grounds to treat that account as a full-time employee**, nor allow partner roles to automatically become internal roles.

### 17.2. Account linking through a broker

When multiple issuers exist, systems should retain **identity source, stable subject, tenant, and linkage relationship**. Never merge two subjects simply for matching names/emails. If a broker alters `sub` or NameID formats, the transition must be controlled to prevent local account takeover.

### 17.3. Partner Leaver

When a contractor's agreement expires, B must **revoke local accounts/roles/guest memberships** even if the partner's Home IdP still authenticates that person. Business relationship termination originates from the contract/sponsor source; do not wait for the partner to delete their identity.

## 18. Security of Cross-Application SSO Design

An SSO system linking many applications can create a **risk concentration point**: a compromised IdP, misregistered client, open redirect, or erroneous mapping can have wide blast radius.

### 18.1. IdP-side controls

- Require MFA/phishing-resistant authentication per resource type and risk.
- Govern client/SP registration, redirect/ACS URLs, and trust metadata.
- Protect signing keys, manage rotation, and publish JWKS/metadata safely.
- Bound session lifetimes and authentication freshness per policy.
- Block Leaver accounts and emit session revocation signals when supported.
- Audit logins, clients, MFA methods, outcomes, and anomalies.

### 18.2. Application-side controls

- Use vetted OIDC/SAML libraries; never hand-roll tokens or skip signature validation.
- Verify exact **issuer, audience, signature, timestamps, and transaction**.
- Accept only registered redirect URIs and endpoints; prevent open redirects.
- Use `state`/`nonce`/PKCE and corresponding CSRF defenses.
- Control local sessions, appropriate `Secure`, `HttpOnly`, `SameSite` cookies, and prevent session fixation.
- Enforce **authorization at B**; never infer from the user having entered A.
- Manage tokens by audience, scope, and expiry; avoid leaking tokens in URLs, logs, or insecure browser storage.
- Check app account status, SSO claim mapping, and stale entitlements.
- Maintain procedures for logout, permission revocation, and behavior when the IdP is unreachable.

### 18.3. Phishing, mix-up, and token substitution

When an app trusts multiple issuers or uses multiple authorization servers, include defenses against **authorization server mix-up** and ensure authorization responses match the exact selected provider. Similarly, reject tokens with another app's audience or untrusted algorithms.

Do not redirect users to fake IdP pages based on free-form `idp_url` parameters; issuer/metadata lists must be authoritatively governed.

### 18.4. Privacy and data minimization

Cross-application SSO **does not mean every application needs full HR records**. Claims should be restricted to attributes required for identification and policy. Never transmit sensitive data merely for debugging convenience or populating local profiles.

## 19. Practical Example: Moving from Work App to Reports

Suppose a company has:

- **WorkHub (A):** internal work portal.
- **ReportCenter (B):** reporting system with sensitive data.
- **Corporate IdP:** supports OIDC and MFA.
- **HRIS/IGA:** source of workforce state, roles, and approvals.

Employee **Mai**, ID `W-5210`, in Data Analytics, is authorized to access A and only view summary reports in B.

### 19.1. Step 1 — Logging in to A

Mai logs in to A via Corporate IdP using a passkey per policy. A receives an ID token with audience set to client A, verifies it, and creates session A.

### 19.2. Step 2 — Opening B from A

Mai clicks `View reports`. A navigates the browser to ReportCenter. B lacks a session, so it executes OIDC Authorization Code Flow **with B's client ID**.

The IdP sees Mai's login session is still valid. Because the session's authentication level satisfies the summary-report policy, the IdP returns a code for B without prompting Mai to re-enter secrets.

### 19.3. Step 3 — B verifies and authorizes

B exchanges the code, verifies issuer/audience/nonce, links the subject to local account `B-226`, and checks:

- Account B is not disabled.
- Employment relationship remains active.
- Permission `report_summary_reader` is approved.
- ABAC scope restricts reports by project.
- No new step-up requirement applies at access time.

B creates B's session and allows Mai to read only permitted reports.

### 19.4. Step 4 — Mai transfers departments

When HRIS records Mover, IAM adjusts roles at A/B. An old department claim may linger in an already-issued session/token; the system must bound TTLs, update internal roles, and verify effective permissions. Mai continuing to log in via SSO **does not permit retaining the old department's reports**.

### 19.5. Step 5 — Mai departs

HRIS emits Leaver. IdP disables the account and handles sessions; IAM revokes permissions at A/B. If B still holds a separate session or non-expired access token, the workflow must execute appropriate invalidation mechanisms and reconcile results, never marking Leaver complete solely from IdP disablement succeeding.

## 20. Troubleshooting Common Cross-App Transition Errors

| Symptom | Possible cause | Investigation direction |
|---|---|---|
| Logged into A yet B asks for password | IdP session expired, B's MFA policy stricter, different browser context | Check IdP session and B's authentication requirements |
| B reports "invalid audience" | Token/assertion issued for another client/SP | Check audience/client ID config; never disable validation |
| B reports "invalid issuer" | Trusting wrong IdP or metadata/tenant mismatch | Check issuer and trust configuration |
| OIDC `state mismatch` | Lost transaction session, CSRF, mismatched callback | Check state/session storage and callback; never skip state |
| SAML response expired | Clock skew, delayed response, or replay | Check timestamps, policy, and clock synchronization |
| B authenticates yet reports "user not found" | Missing SCIM provisioning or invalid JIT/linking | Reconcile account ID and identity source |
| B authenticates yet reports "access denied" | Lacks role/approval or blocked by SoD | Check RBAC/ABAC and B's policies; never self-grant role |
| Logged out of A yet B remains accessible | B's session operates independently | Check SLO/front/back channel and session revocation |
| HR changed department yet B permissions unchanged | Sync delay, old token, or local role | Check SCIM, caches, token TTL, and reconciliation |
| Leaver still has API access | PAT/access token or local account not revoked | Inspect relevant credentials and targets |
| SSO works in new tab but fails inside iframe | Browser cookie/iframe policy | Redesign UX with top-level redirect |
| Wrong person after email change | Linking relied on email rather than stable subject | Halt, investigate account linking, check duplicate identities |

**Never fix `issuer`, `audience`, `state`, or signature errors by turning off security checks**. Such errors usually signal misconfiguration or broken trust boundaries.

## 21. Auditing, Observability, and Metrics

Observe **both the IdP and applications**, because the IdP can report login success while B denies permissions, or conversely B may hold an old session after the IdP locked the user.

### 21.1. Suggested audit fields

| Field | Purpose |
|---|---|
| `correlation_id` / `login_transaction_id` | Links requests across Browser, IdP, and B |
| `identity_id` / `target_account_id` | Identifies exact identity and account |
| `issuer`, `client_id` / `sp_entity_id` | Identifies issuer and recipient |
| `protocol` | OIDC or SAML and flow variant used |
| `auth_time`, `acr`, `amr` | Evaluates authentication timing/level when needed |
| `result` / `failure_reason` | Success, denial, config error, or expired session |
| `local_session_id_ref` | Traces app session without logging session secret |
| `entitlement_policy_version` | Why B allowed or denied access |
| `source_event_id` / `source_version` | Connects Joiner, Mover, Leaver |
| `revocation_status` / `verified_at` | Tracks progress of logout/revocation handling |

Log only minimal IDs and metadata; **never log authorization codes, access tokens, full ID tokens, session cookies, private keys, or SAML assertions containing sensitive data**.

### 21.2. Operational metrics

- **Cross-app SSO success rate:** percentage of times B completes IdP login under valid conditions.
- **Unexpected reauthentication rate:** rate of unexpected user prompts, separated from legitimate step-up.
- **Time to access B:** time from navigating to B until establishing a valid session.
- **Provisioning mismatch rate:** rate of users authenticating successfully yet lacking B account/role.
- **Account-linking anomaly count:** conflicting subject/app account bindings.
- **SSO logout propagation coverage:** applications receiving and verifying appropriate logout requests.
- **Leaver residual session age:** duration sessions/credentials remain valid past termination event.
- **Role drift rate:** discrepancy between actual and permitted permissions in A/B.
- **MFA step-up outcome:** completion rate and reasons for reauthentication challenges.
- **Certificate/JWKS rotation incidents:** incidents caused by expired trust keys/certificates or improper rotation.

KPIs should measure **valid access capability and reduction of residual access**, not just the rate at which users get into B while ignoring erroneous grants.

## 22. Essential Test Scenarios

| Scenario | Expected outcome |
|---|---|
| User logged into A, IdP session valid | B completes its own flow and may avoid re-prompting credentials |
| Not logged into A yet, enters B directly | B still logs in via IdP per policy |
| IdP session expired | B requires reauthentication |
| B requires stronger MFA than A | IdP performs step-up before granting B sensitive access |
| OIDC token with `aud` for A sent to B | B rejects |
| OIDC `iss` does not match trusted provider | B rejects |
| Callback missing/wrong `state` or `nonce` when required | B rejects and creates no session |
| Authorization code reused | Prevents creating new session from spent code |
| Redirect URI outside registered list | IdP rejects request |
| SAML Response wrong signature or audience | B rejects |
| SAML unsolicited response when policy forbids | B rejects per procedure |
| Users sharing same email from two different IdPs | Never auto-merge the two subjects |
| B not provisioned and JIT disallowed | Controlled denial; no arbitrary account creation |
| B holds role yet SoD blocks action | Forbidden privilege not granted despite SSO success |
| User changes departments while B session alive | Permissions updated/revoked per policy and session mechanism |
| User Leaver while API tokens remain alive | Verify and enforce practical revocation/bounds |
| Logout A | Does not assume B logged out; verify SLO design |
| Logout IdP while B supports back-channel | B processes notification and verifies appropriate session state |
| Browser blocks third-party cookies | Top-level redirect works or valid fallback UX exists |
| App A embeds B via iframe | Verify CSP, cookies, and session boundaries |
| A backend calls B API with ID token | B rejects wrong-purpose token |
| Contractor SSO from partner IdP, contract expired | B revokes local permissions despite partner still authenticating |
| IdP signing key rotated validly | B updates trust/JWKS and continues verifying safely |
| Protocol logs containing raw tokens or cookies | Detect and strip sensitive data |

## 23. Misconceptions to Avoid

| Misconception | Correct understanding |
|---|---|
| "SSO means apps share one password" | Each app trusts authentication results from IdP; no password sharing needed |
| "Logged into A means B must grant access" | B needs its own valid session, account/role, and policy |
| "A's ID token also logs into B" | Tokens must match exact audience, issuer, and transaction |
| "With SSO, SCIM is unnecessary" | SSO is authentication; provisioning/permissions need separate mechanisms |
| "MFA at A means B never asks again" | B may require step-up or higher freshness |
| "Logging out of A logs out all apps" | App sessions can be independent |
| "Disabling IdP kills B's tokens and cookies immediately" | Revocation mechanisms, TTL, and checks at B are needed |
| "Matching email means the same person" | Must link via verified subject and source |
| "A JWT with valid signature suffices" | Still need issuer, audience, time, purpose, and permissions |
| "IdP-issued group claims are always fresh" | Claims may have been issued before Mover/Leaver |
| "JIT user creation equals granting all roles" | JIT follows policy; roles require approval |
| "OIDC is arbitrary OAuth 2.0" | OIDC defines distinct identity semantics and checks |
| "Cross-app SSO is like A calling B's API" | Browser login and API delegation use different mechanisms |

## 24. Implementation Principles to Remember

**Cross-application SSO lets users move conveniently across multiple systems via a single trusted authentication source, while preserving each application's own security boundary and permissions.** Core principles:

1. **Assign roles accurately:** IdP authenticates, applications create separate sessions, IAM/IGA orchestrates identities and permissions.
2. **Use appropriate standard protocols:** OIDC Authorization Code + PKCE or SAML 2.0 per app capability, avoiding arbitrary password/token forwarding.
3. **Verify trust boundaries at each app:** issuer, audience, signature, state/nonce/PKCE or SAML conditions, anti-replay, and safe account linking.
4. **Never use email as sole key:** link subjects using stable IDs and appropriate issuers.
5. **Do not equate SSO with authorization:** B checks B's own RBAC/ABAC, SoD, approvals, and account status.
6. **Coordinate with provisioning:** controlled SCIM/API or JIT creates and revokes accounts, yet actual state must be reconciled.
7. **Support MFA step-up:** sensitive applications can require fresher or stronger authentication than the current IdP session.
8. **Understand multiple session layers:** IdP sessions, A/B cookies, access/refresh tokens, and independent credentials do not share one uniform lifecycle.
9. **Design Leaver end-to-end:** disable IdP, revoke permissions at apps, and handle sessions/tokens; never promise universal logout without verification.
10. **Support multi-org safely:** clear issuers/tenants, valid sponsors, time-limited guest rights, controlled account linking.
11. **Audit without secrets:** trace logins, permissions, and JML events via correlation IDs; monitor drift and failures.
12. **Test continuously:** test wrong-audience tokens, old sessions, Mover/Leaver, browser cookie policies, and un-provisioned apps.

**Conclusion:** Cross-application SSO is not "one account permitted everywhere", rather a **way to reuse a trusted authentication event** so each application decides its own login and permissions. When combined with **identity proofing, IdP, MFA, SCIM, RBAC/ABAC, reconciliation, and JML**, SSO reduces login friction while helping prevent **residual access** when personnel change roles or leave the organization.
