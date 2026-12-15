# Single Sign-On (SSO) in IAM Identity Lifecycle Management

## 1. What Is Single Sign-On?

**Single Sign-On (SSO)** is a mechanism that allows a user to **authenticate through a single trusted point** and then access multiple applications that have a corresponding trust relationship without **having to re-enter separate credentials for each application every time they switch applications**. SSO is typically implemented with an **Identity Provider (IdP)** and applications that receive authentication results through identity *federation* protocols.

For example, employee Lan logs in to the corporate identity portal with a password and a FIDO2 security key. Lan then opens the time-tracking system, the task management application, and the reporting portal. If the applications are configured with valid SSO, they can receive authentication information from the IdP instead of requiring Lan to remember three separate passwords.

**SSO does not mean a user never has to authenticate again.** The session at the IdP can expire, an application can require stronger authentication for sensitive operations, or the organization can revoke the session when risk is detected.

This lesson belongs to the **SSO** chapter in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The learning scope is **Joiner–Mover–Leaver (JML)** identity lifecycle management, from verification and enrollment to provisioning, review, role changes, and access revocation; it also connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and the reduction of residual access.

### Distinguishing authentication, single sign-on, and access rights

| Concept | Question answered | What it does not automatically guarantee |
|---|---|---|
| **Identity proofing** | To what extent is the registrant actually bound to the claimed identity? | That the person has permissions in the application |
| **Authentication** | Which authenticator has the current session proven control over? | That the identity was proofed at a high level |
| **SSO/Federation** | How does the application trust the authentication result from the IdP? | That the application has been assigned the right groups/roles |
| **Provisioning** | Have the account and entitlements been created/updated/revoked at the target? | That the user has authenticated successfully |
| **Authorization** | What operations is the user allowed to perform on this resource? | That the IdP session or account remains valid forever |
| **Session management** | Is the login session still valid, and when must it be revoked? | That every session across every application will close simultaneously on its own |

**SSO is one layer in IAM; it does not replace identity proofing, MFA, RBAC/ABAC, SCIM, or Leaver deprovisioning.**

## 2. Core Components of an SSO Architecture

### 2.1. Identity Provider (IdP)

The **IdP** is the system that authenticates a subject and provides authentication evidence/assertions to applications with a trust relationship. It can manage login methods such as password, passkey, FIDO2 security key, and **Multi-Factor Authentication (MFA)** policies.

The IdP typically maintains a **central login session**: when the user has logged in and the session still satisfies policy, switching to another application may not require re-entering a password.

### 2.2. Service Provider (SP) or Relying Party (RP)

- In **SAML**, the application that receives and verifies a SAML assertion is commonly called a **Service Provider (SP)**.
- In **OpenID Connect (OIDC)**, the application that uses the login result is commonly called a **Relying Party (RP)** or **OIDC client**.
- In OAuth architecture, there are also **Authorization Server** and **Resource Server** roles; an access token used to call an API must not be confused with login authentication evidence.

The application must **independently verify trusted messages** and **independently enforce business permissions** according to the integration contract. Seeing that a user came from an IdP URL is not sufficient to conclude that the session has been validly authenticated.

### 2.3. Identity store, HRIS, and IGA

The **HRIS** or authoritative source generates Joiner/Mover/Leaver events and workforce relationship data. **IAM/IGA** orchestrates accounts, groups, approvals, permissions, expiration, and reconciliation. The **Directory** stores account and group records as required by systems. These sources may integrate with the IdP, but not all of them are IdPs.

### 2.4. Browser, session, and target application

The browser redirects between the application and the IdP; the IdP session and the application session are typically **two separate sessions**. An application can retain its own session cookie after completing a federation flow once. Therefore, locking the IdP does not automatically delete every old cookie or token in applications.

### High-level architecture

~~~mermaid
flowchart TD
    HR[HRIS / identity source] --> IAM[IAM / IGA: JML and policy]
    IAM --> IDP[IdP: authentication and MFA]
    IAM --> PROV[SCIM / API provisioning]
    U[User / Browser] <-->|Login session and federation| IDP
    U --> CRM[CRM: SP / RP]
    U --> ERP[ERP: SP / RP]
    U --> PORTAL[Portal: SP / RP]
    IDP <-->|SAML / OIDC| CRM
    IDP <-->|SAML / OIDC| ERP
    IDP <-->|SAML / OIDC| PORTAL
    PROV --> CRM
    PROV --> ERP
    PROV --> PORTAL
    CRM --> AUTH[RBAC / ABAC at application]
    ERP --> AUTH
    PORTAL --> AUTH
    IAM --> AUDIT[Audit and reconciliation]
    IDP --> AUDIT
~~~

**Two distinct integration paths:** SAML/OIDC transmits **authentication results**; SCIM/API typically synchronizes **managed accounts and permissions**. Both paths can coexist, but they have different responsibilities.

## 3. How Does SSO Work?

Suppose Lan opens the reporting application without an application session yet, while already logged in to the IdP.

1. **The application determines there is no valid session.** It creates an authentication request according to the configured protocol.
2. **The browser is redirected to the IdP.** The IdP determines whether Lan already has a central session that satisfies policy.
3. **The IdP authenticates when needed.** If there is no session or policy requires it, Lan logs in and completes MFA or step-up.
4. **The IdP issues authentication evidence.** With SAML, this is an assertion/response; with OIDC, there is typically a flow that receives an **ID token**.
5. **The application verifies the evidence.** It checks the signature, issuer, audience/client, validity period, matching session/request, and protocol conditions.
6. **The application links the right account.** It must not mistakenly create a user based solely on display name or self-asserted email.
7. **The application enforces permissions.** RBAC/ABAC, account status, contract, organizational policies, and access rights are evaluated.
8. **The application creates its own session.** Lan uses the application until the session expires, is revoked, or no longer meets policy.

### General flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Application / SP-RP
    participant I as IdP
    participant P as IAM / app permissions
    U->>A: Open application
    A-->>U: Redirect to authentication request at IdP
    U->>I: Access IdP
    I->>I: Check session, MFA, policy
    I-->>U: Authentication result per protocol
    U->>A: Return result per appropriate flow
    A->>A: Verify evidence and link account
    A->>P: Check lifecycle and current permissions
    P-->>A: Policy result
    A-->>U: Application session if allowed
~~~

Some steps are performed **directly between the application server and the IdP**; not every token passes through the browser. The diagram above only illustrates communication roles; the exact exchange depends on SAML or OIDC.

## 4. SAML 2.0: SSO Based on XML Assertions

**Security Assertion Markup Language 2.0 (SAML 2.0)** is a widely used federation standard in enterprise applications, especially long-established SaaS software.

### Key components

- **IdP:** authenticates the user and issues the SAML assertion.
- **SP:** the application that receives and validates the assertion and allows session creation.
- **Metadata:** configuration information such as entity ID, endpoints, certificates, and trust parameters.
- **AuthnRequest:** the authentication request created by the SP in the SP-initiated flow.
- **SAML Response/Assertion:** the XML message carrying the authentication result and permitted attributes.
- **Audience, Recipient, Destination, InResponseTo:** critical fields for scoping the assertion to the right SP, endpoint, and request.
- **Conditions and SubjectConfirmationData:** constraints on time, target audience, and how the assertion may be used.

### SP-initiated SSO

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant SP as SAML Service Provider
    participant IDP as SAML Identity Provider
    B->>SP: Open application
    SP-->>B: AuthnRequest / Redirect to IdP
    B->>IDP: Forward AuthnRequest
    IDP->>IDP: Session or login + MFA
    IDP-->>B: SAMLResponse per configured binding
    B->>SP: POST response to Assertion Consumer Service
    SP->>SP: Verify signature, audience, time, and correlation
    SP-->>B: Application session if allowed
~~~

### Checks that cannot be skipped

The SP must verify a **valid signature over the exact content being used**, trusted issuer/metadata, audience, recipient/destination, validity window, SubjectConfirmation, and match with the AuthnRequest. When **InResponseTo** is present, it must match the corresponding request. Replay and **XML signature wrapping** vulnerabilities must be prevented using a trusted SAML library and secure configuration.

**Do not merely decode the XML and trust NameID/email.** NameID or attributes also need to be linked to the right identity according to approved account mapping rules.

### IdP-initiated SSO

In **IdP-initiated SSO**, the user starts from the IdP portal and opens the application, potentially without an SP AuthnRequest to correlate against. This reduces certain guarantees regarding binding the response to an initial request. Organizations need to evaluate risk, anti-replay requirements, session state, and integration constraints; **prefer SP-initiated when appropriate** for the application and desired assurance level.

## 5. OpenID Connect (OIDC): Authentication on Top of OAuth 2.0

**OpenID Connect** is an identity layer built on OAuth 2.0, popular in web and mobile applications. OIDC provides an **ID token** and verification rules so the client knows **which user has been authenticated at the OpenID Provider (OP)**.

In OIDC, the OP is typically the IdP; the application is the RP/client.

### Authorization Code Flow with PKCE

This is a preferred implementation pattern in many modern applications. Summary steps:

1. The RP creates an authorization request with **client_id, redirect_uri, appropriate scope (including openid), state**, along with **nonce when applicable** and PKCE parameters.
2. The browser goes to the OP's authorization endpoint. The OP authenticates the user and enforces MFA/step-up if needed.
3. The OP redirects back to the registered redirect_uri with a short-lived **authorization code**.
4. The RP exchanges the code at the token endpoint using required conditions; **PKCE** proves the client possesses the code_verifier matching the initial code_challenge.
5. The RP receives and verifies the **ID token** per OIDC, checking issuer, audience, expiration, nonce if used, and applicable conditions.
6. The RP maps the OP's subject to the application account, checks permissions, and creates its own session.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant RP as OIDC Relying Party
    participant OP as OpenID Provider
    B->>RP: Open application
    RP-->>B: Redirect to authorization endpoint
    B->>OP: Request + state + PKCE challenge
    OP->>OP: Verify session and MFA when needed
    OP-->>B: Redirect to RP with authorization code + state
    B->>RP: Forward authorization code
    RP->>OP: Token request + code verifier
    OP-->>RP: ID token and other tokens if applicable
    RP->>RP: Validate ID token, account mapping, and permissions
    RP-->>B: Application session
~~~

### Meaning of key fields

| Field/control | Purpose | Common mistake |
|---|---|---|
| **state** | Binds the callback to the client transaction, helping prevent login CSRF | Not checking or reusing arbitrarily |
| **nonce** | Binds the ID token to the request and helps prevent replay in applicable flows | Not verifying after issuing a nonce |
| **PKCE** | Protects the authorization code from being used by a party without code_verifier | Thinking PKCE completely replaces state, redirect URI, or client authentication |
| **issuer (iss)** | Identifies the trusted OP | Trusting an issuer from attacker-chosen data |
| **audience (aud)** | Ensures the ID token is intended for the right RP | Accepting a token issued for another client |
| **expiry (exp)** | Limits token lifetime | Accepting an expired token |
| **subject (sub)** | Identifies the user scoped to the issuer | Using email as an immutable identifier |
| **redirect_uri** | Registered and controlled return endpoint | Allowing arbitrary redirects causing code leakage |

**Do not build your own JWT/OIDC verifier by merely decoding the payload.** Algorithm/signature must be verified against trusted configuration, key rotation, issuer, audience, nonce/state, and standard conditions using a tested library.

## 6. How Do OIDC ID Tokens, OAuth Access Tokens, and SAML Assertions Differ?

SSO commonly suffers from confusion between **OIDC** and **OAuth 2.0**.

- **OAuth 2.0** is an **authorization** framework for a client to access resources under granted scopes and conditions; OAuth itself does not define a user identity login protocol.
- **OIDC** adds the **authentication/identity** layer and ID token for the RP.
- **SAML** uses XML assertions to convey authentication information across a trust relationship between IdP and SP.

| Type | Consumer | Primary purpose | Security notes |
|---|---|---|---|
| **SAML assertion** | SAML SP | Receives authentication result and attributes | Verify signature, audience, recipient, time, request/replay |
| **OIDC ID token** | RP/client | Confirms the authentication event and subject at the OP | Check issuer, audience, signature, exp, nonce, and relevant claims |
| **OAuth access token** | Resource server/API | Permits resource access per scope/permissions | Do not use an arbitrary access token as an ID token; format may be opaque or JWT |
| **OAuth refresh token** | Client issued per policy | Requests a new access token without requiring user re-login each time | Protect, restrict, rotate/revoke per capability and policy |
| **Session cookie** | Browser – application | Maintains session in the application | Protect cookie, CSRF, expiration, and revocation |

An **illustrative claim** example in a verified ID token, not a real token and not a sufficient template for self-authentication:

~~~json
{
  "iss": "https://id.example.org",
  "sub": "user-4bc7",
  "aud": "reporting-web",
  "iat": 1795402800,
  "exp": 1795403100,
  "auth_time": 1795402750,
  "acr": "organization-defined-assurance",
  "amr": ["pwd", "hwk"]
}
~~~

Claims such as **acr/amr** must be interpreted according to the **trust contract with the IdP** and organizational policy; a string self-declared by an application does not prove MFA was performed. **Do not arbitrarily embed secrets, passwords, unnecessary PII, or sensitive permission details into tokens.**

## 7. How Many Sessions Does SSO Actually Have?

In an SSO system there are typically at least two session layers:

1. **IdP session:** lets the IdP know the user has authenticated and can perform SSO to other applications without requiring re-login.
2. **Application session (SP/RP):** lets the user continue using each application after the federation result has been verified.

Additionally, there may be **access/refresh tokens**, API tokens, or proxy/gateway sessions.

### An easily misunderstood scenario

Lan logs in to the IdP at 09:00 and opens the CRM application. CRM creates a session cookie with a lifetime defined by its own policy. At 11:00, an administrator locks Lan's account at the IdP. **This may block new SSO logins, but it does not guarantee the CRM cookie was immediately revoked.** If the application does not receive logout events, does not check user status, or does not manage sessions appropriately, that cookie may remain usable until it expires or is invalidated by another mechanism.

### Session protection layers

- Cookies should have appropriate protection settings such as **Secure, HttpOnly, SameSite** depending on architecture and requirements.
- Enforce **idle timeout** and **absolute session lifetime** limits based on risk.
- Defend against session fixation, CSRF, and session hijacking via XSS or misconfiguration.
- Evaluate **step-up authentication** for sensitive operations rather than treating an early-morning login as sufficient for every transaction.
- Apply revocation/status-checking mechanisms in the application on Leaver events, high risk, or permission changes.
- For refresh tokens, evaluate rotation, reuse detection, and platform-supported revocation.

**SSO reduces how often users log in; it does not turn all application sessions into a single session that can be deleted with one universal command.**

## 8. Logout, Single Logout, and Access Revocation

### Logging out of an application differs from logging out of the IdP

When a user clicks "Log out of CRM", CRM may delete its own session while the **IdP session remains**. Opening CRM again may result in an almost immediate SSO login because the IdP still recognizes Lan. Conversely, logging out of the IdP does not necessarily log out every application that already created a session.

### Single Logout (SLO)

Some federation solutions support **Single Logout** or **logout notification** mechanisms, but scope and reliability depend on the protocol, binding, application, and implementation design. For example:

- **SAML Single Logout** has its own protocol mechanism; support across different SPs may be uneven.
- **OIDC logout** has ecosystem mechanisms such as RP-initiated, front-channel, or back-channel logout when parties support and configure them properly.
- **Front-channel** is browser-based and may be constrained by cookies, browser behavior, or inactive sessions.
- **Back-channel** may suit some server-to-server contexts better, but still requires the application to verify the message and actively terminate the session.

One should not claim **"having SSO = having perfect single logout"**.

### Revocation on Leaver

For a departing user, it is necessary to coordinate **disabling the identity at the IdP, revoking sessions/tokens, deprovisioning target accounts/groups, blocking local accounts or separate credentials, and reconciling results**. The goal is to verify **actual access state**, not merely that a logout event was sent.

## 9. MFA and Assurance in SSO

SSO helps centralize the authentication workflow at the IdP, so policies for **MFA, passkeys, FIDO2/WebAuthn, device conditions, and session risk** can be applied consistently across multiple applications.

However, it is necessary to distinguish:

- **IAL – Identity Assurance Level:** assurance level from the registrant's identity proofing process.
- **AAL – Authenticator Assurance Level:** assurance level of the authentication/session process.
- **FAL – Federation Assurance Level:** protection level of federated authentication between parties.

These three layers are independent in purpose; **SSO does not by itself prove high IAL**, a session with MFA does not automatically grant business permissions, and using SAML/OIDC does not automatically guarantee a specific FAL.

### Step-up authentication

Suppose Lan is reading routine reports via SSO. When Lan wants to change the payroll bank account or approve a high-value transaction, the application can require **re-authentication or a stronger method** before permitting the operation.

The application should not simply display an "Authentication succeeded" button without checking **authentication timestamp, method performed, issuer, trusted claims, and policy conditions**. In OIDC, appropriate authentication request mechanisms and parameters must be configured with the IdP; in SAML, the corresponding authentication context and trust contract must be used.

### Phishing-resistant authentication

Properly deployed **FIDO2/WebAuthn security keys** or passkeys can support phishing-resistant authentication at the IdP. This is valuable because **the IdP is the central login point for many applications**. Even so, login protection does not replace defenses against **session theft, malware, misconfigured permissions, and actions within an already logged-in application**.

## 10. SSO and Linking the Right Identity to an Application Account

After the SP/RP verifies the IdP result, it needs to determine **which application account** corresponds to the subject of the assertion/token.

### Do not rely solely on email

Email, username, and display name can change or be reused. If two employees reuse an email address over time, linking accounts by email can cause the new employee to mistakenly access the former employee's data.

Use an **identifier stable within the issuer's context** and verified **account mapping**:

| Record | Example | Meaning |
|---|---|---|
| Authoritative person ID | person-2046 | Source subject |
| IAM identity ID | iam-4bc7 | Identity in the orchestration system |
| IdP issuer | https://id.example.org | Identifier namespace of the OP/IdP |
| OIDC subject | user-4bc7 | Identifier provided by the OP to the RP |
| SAML persistent identifier | Value agreed upon by IdP and SP | Subject linkage via SAML when configured |
| Target account ID | crm-user-739 | Actual account in the application |
| Relationship ID | employment-2026-2046 | Relationship currently providing the basis for access |

**OIDC `sub` is meaningful within the issuer's context.** Some implementations use **pairwise subject identifiers** unique per client/sector, so do not assume the same `sub` string across all applications. Account mapping must follow the **identity contract** of each integration.

### Just-in-Time (JIT) provisioning

Some applications automatically create a local user **on first SSO login** if the assertion/token is valid. This is **JIT provisioning**.

Advantage: reduces the need to pre-create accounts for some applications. However:

- JIT only occurs **when a login happens**, so the account and permissions might not be ready before the start date.
- Controls are needed over **who is allowed to have an account created**, tenant, default groups, and lifecycle state.
- If claims are wrong or mapping fails, JIT can create **duplicate accounts or unintended permissions**.
- JIT does not guarantee **account deletion/revocation on Leaver**, because the departing user does not log in to trigger any action.

Therefore, JIT should be combined with **IGA/SCIM/API reconciliation** or an equivalent lifecycle management mechanism when organizational requirements demand it.

## 11. SSO and SCIM: Two Complementary Functions, Not Substitutes

**SCIM (System for Cross-domain Identity Management)** typically manages user/group objects between an orchestration system and a target application. **SSO/federation** conveys authentication results when a user logs in.

| Scenario | What SSO handles | What SCIM/Provisioning handles |
|---|---|---|
| Joiner starts work | Application can authenticate via IdP | Creates account, groups, attributes before use |
| Mover changes department | Can log in with the same identity | Updates groups, roles, and revokes old permissions |
| Leaver departs | Blocks new SSO at IdP when disabled | Deactivates target account and removes entitlements |
| Account locked at IdP | Prevents some new login flows | Needs to handle target local accounts/sessions/tokens |
| User needs MFA | IdP enforces and passes trust signal | Not SCIM's group-management function |
| Detecting excess accounts | Does not see all local accounts | Inventory and reconciliation must scan the target |

### Synchronization error example

IAM has granted the **FINANCE_READER** group via SCIM, but the IdP does not yet allow login because the employee has not completed MFA. Thus **provisioning can succeed while authentication has not yet passed**.

Conversely, the user logs in via SSO successfully, but the FINANCE_READER group has not yet synced to the SaaS. Here **authentication succeeds, but authorization in the application is insufficient**. State each layer's status accurately and do not grant broader permissions to "fix an SSO error".

## 12. RBAC/ABAC in an SSO Ecosystem

**SSO answers "how and for whom was this session authenticated?"**; **authorization answers "what permissions does this person have?"**.

Applications need to enforce **Role-Based Access Control (RBAC)** and/or **Attribute-Based Access Control (ABAC)**, evaluating subject status, roles, resources, actions, and context:

~~~text
function authorize(request, identity, session, resource):
    if identity.lifecycleState != ACTIVE:
        return DENY

    if not session.valid or not session.federationVerified:
        return REQUIRE_AUTHENTICATION

    if request.requiresStepUp and not session.assuranceSatisfied:
        return REQUIRE_STRONGER_AUTHENTICATION

    if not policyAllows(identity.roles, identity.attributes,
                        request.action, resource, request.context):
        return DENY

    return ALLOW
~~~

This is **pseudocode** and cannot be used directly as a complete security middleware. Authorization checks must use **trusted state** and must handle permission changes while a session remains active.

### Are claims eternal truth?

A SAML assertion or ID token may contain group/role information at a point in time. If Lan transfers departments after the token is issued, stale data may remain in the session/token. Sensitive applications should have mechanisms to **refresh or re-check entitlements**, appropriate cache lifetimes, and revocation capabilities to limit residual access.

**Do not use a self-asserted claim, one without a trusted source, or one without signature/audience verification to make authorization decisions.** Even verified claims must adhere to the **data source contract** and defined authorization policies.

## 13. SSO in Joiner–Mover–Leaver

### 13.1. Joiner: creating the right identity and login conditions

A Joiner workflow typically includes:

1. HRIS sends a hire event with **person ID, relationship ID, and effectiveAt**.
2. IAM/IGA checks for duplicate identities, relationship status, and organization-accepted proofing results.
3. IdP creates/prepares the account per policy; access may remain disabled before the effective date.
4. User completes **identity enrollment**: authentication methods, MFA/passkey, security key, or remaining verification steps.
5. IAM provisions accounts and groups to applications via **SCIM/API**, or JIT per approved integration.
6. User performs SSO; SP/RP verifies assertion/token and links the right account.
7. IAM verifies actual permission state and notifies readiness **only when required conditions are met**.

**A new hire having logged in to the IdP does not prove the application account has sufficient permissions; an application account having been created does not prove the person has completed MFA.**

### 13.2. Mover: syncing new permissions and removing old permissions

When transferring from Sales to Finance, Lan can continue using the **same IdP account and security key**, but groups and permissions must change:

- Remove Sales permissions that no longer apply, including **direct grants, groups, and related tokens** if in scope.
- Grant Finance permissions per approval, RBAC/ABAC, expiration, and SoD.
- Evaluate **step-up** or stronger MFA requirements if the new role is sensitive.
- Update mapping, SCIM/API, and check sessions/caches in applications that might retain old permissions.
- Reconcile to detect **privilege accumulation** or residual entitlements.

**SSO provides a consistent login experience, but it does not automatically remove permissions from the old role.**

### 13.3. Leaver: blocking both SSO and independent access paths

When a relationship ends per an authoritative source:

1. Determine **effectiveAt** and termination type (scheduled or emergency).
2. Disable the IdP account or block login policies within scope.
3. Revoke sessions/refresh tokens/access tokens when supported by the platform; do not assume all tokens vanish immediately.
4. Deactivate users/groups in target systems via SCIM/API and handle related **local accounts, sessions, PATs, API keys, SSH keys, VPNs, cloud roles, and certificates**.
5. Check SPs/RPs that have **directly registered WebAuthn credentials**, not just the IdP.
6. Reconcile actual state and handle per-connector failures with tickets that have an owner, deadline, and compensating controls.
7. Retain audit logs and valid business records without letting record retention leave a login path open.

**Leaver is not complete if any application still allows access via a session or credential outside SSO.**

### 13.4. Rejoiner: do not automatically reopen old permissions

A rejoining person may reuse the original identity ID to preserve history, but must have a new relationship and be re-evaluated on proofing, authenticators, account mapping, and permissions. Do not automatically allow old tokens/cookies, roles, and groups back simply because the IdP sees the same email.

## 14. SSO Security: Risks to Control

SSO reduces the number of passwords to manage, but at the same time **concentrates a portion of risk at the IdP**. When the IdP or a federation trust is compromised, many applications can be affected.

| Risk | Example | Control |
|---|---|---|
| **Phishing/IdP account takeover** | Attacker logs into IdP to enter multiple applications | Phishing-resistant MFA, endpoint protection, session monitoring |
| **Token/assertion replay** | Message reused outside valid context | Challenge/correlation, nonce, time bounds, anti-replay |
| **Wrong issuer/audience** | Application accepts token from another tenant or client | Validate issuer, audience, and trusted metadata |
| **Wrong redirect URI** | Authorization code sent to an invalid domain | Strictly registered redirect URIs, PKCE, state |
| **Login CSRF / account mix-up** | Session linked to an unintended account | State, appropriate issuer/nonce checks, session binding |
| **SAML signature wrapping** | Application reads a different assertion part than what was signed | Standard library, verify signature on exact node |
| **Federation misconfiguration** | Trusting wrong IdP, wrong certificate, or test config in production | Metadata management, environment isolation, and change control |
| **Session theft** | Application cookie stolen after authentication | Cookie security, XSS/CSRF controls, session revoke |
| **Overprivileged claims** | Old roles, broad groups, or untrusted claims | Independent authorization, least privilege, reconciliation |
| **JIT account sprawl** | Auto-created accounts without full lifecycle | JIT gating, identity mapping, inventory, and deprovisioning |
| **Incomplete logout** | IdP disabled while RP session remains usable | Coordinate logout/revoke and reconcile at applications |
| **IdP outage** | Users cannot log in to new applications | Resilience, DR, controlled break-glass |

### Environment and tenant isolation

Each application must configure the exact IdP, client/entity ID, endpoints, certificates/keys, and audience for **permitted environments and tenants**. Test environments should never be able to issue assertions/tokens accepted by production environments.

### Do not use SSO as an excuse to skip application checks

Even when the IdP has performed strong authentication, the application must still verify **data and resource permissions on every critical operation**. An unauthorized document URL does not become valid just because the user has an SSO session.

## 15. Managing Trust Relationships, Certificates, and Signing Keys

SSO relies on **trust configuration**: the relying party must know which IdP/OP is permitted to issue messages, which keys/certificates are valid, and which rules must be verified.

### Trust material lifecycle

- **Registration:** administrator establishes approved issuer/entity ID, endpoints, metadata, and keys.
- **Verification:** application uses trusted metadata/JWKS sources and checks signature/audience/issuer.
- **Rotation:** update keys/certificates during a transition window, with testing and a rollback plan.
- **Revocation:** remove untrusted IdP relationships, invalidate old configurations, and ensure caches and applications are updated.
- **Auditing:** record metadata changes, integration owner, approver, timestamp, and impact scope.

### SAML metadata and OIDC discovery

**SAML** typically uses metadata to exchange entity IDs, endpoints, and certificates. **OIDC** has discovery and **JWKS** mechanisms for clients to locate configuration and public keys. However, clients must not trust an arbitrary JWKS URL placed in a token by an attacker; the source must be bound to the pre-configured trusted issuer.

**Do not disable signature verification or accept all certificates to fix an SSO error.** When rotation fails, fix metadata, key history, and configuration within approved scope without lowering protocol security.

## 16. Employee SSO and Machine-to-Machine Authentication Are Different

**Browser-based SSO** is typically for humans. **Service accounts, bots, devices, and workload identities** may use other authentication models; forcing a bot to "log in like an employee" is inappropriate.

| Subject | Typically appropriate approach | Lifecycle controls |
|---|---|---|
| Employee | IdP/SSO with MFA or passkey | JML, enrollment, access review, session revoke |
| Contractor/partner | Federation to approved IdP or guest identity | Sponsorship relationship and expiration date |
| API service | OAuth client credentials or other machine identity when appropriate | Client owner, scope, secret/cert lifecycle |
| Cloud workload | Workload identity federation/managed identity | Workload binding, policy, short-lived tokens |
| Managed device | Device identity, PKI, or attestation when supported | Enroll, compliant state, certificate revoke |
| Break-glass human account | Controlled emergency authentication procedure | Owner, credential protection, monitoring, and testing |

Do not share an employee's SSO password so a bot can call an API. When the owning employee departs, **transfer ownership and review the service account's permissions/secrets**, rather than blindly deleting a workload that is still authorized to operate.

**OAuth client credentials are not user SSO.** They serve client/workload permissions within granted scopes and do not inherently represent an authenticated employee.

## 17. Availability, Fallback, and IdP Incident Operations

Centralizing authentication with SSO simplifies administration, but also makes many applications dependent on **IdP availability**, DNS/TLS configuration, and federation metadata.

### Operational design

- Evaluate authentication SLA/SLO, HA, disaster recovery, and support channels when the IdP is unavailable.
- Manage application sessions with explicit lifetimes and policies to balance availability with risk.
- Maintain backup keys/certificates and test rotation under control.
- Monitor callback errors, issuer/audience mismatches, endpoint timeouts, certificate expiry, and login failure rates.
- Control **local fallback accounts** or break-glass accounts: assign an owner, least privilege, vaulting, monitoring, and review; do not turn fallback into a permanent MFA bypass.
- For mission-critical applications, decide **fail closed/fail safe** mode based on risk; do not automatically expand permissions during an IdP outage.

### When a user reports "SSO is not working"

Do not immediately reset passwords or disable MFA. First determine whether the failure occurred **before authentication, in the federation protocol, during account linking, or during permission checks**. Each layer has different evidence and different owners.

## 18. Methodical SSO Troubleshooting

A runbook should record **correlation ID, client/entity ID, issuer, timestamp, environment, protocol type, and step-by-step results**, avoiding collecting raw tokens or assertions in general tickets.

| Symptom | Possible cause | Appropriate check |
|---|---|---|
| Cannot open IdP page | DNS, TLS, network, IdP outage | Endpoint and network health |
| IdP denies authentication | Account disabled, MFA/policy not met | Lifecycle state and authentication events |
| OIDC callback reports invalid state | Lost session, mismatched callback, integration bug | State binding, cookies, and redirect URI |
| OIDC invalid issuer/audience | Wrong client, tenant, or trust config | Configured issuer/client ID/JWKS |
| OIDC code exchange fails | Code expired/reused, wrong PKCE, token endpoint error | Secure logs and flow configuration |
| SAML invalid signature | Key/certificate rotation or malformed XML | Metadata, signature validation, and active keys |
| SAML response expired | Clock skew or expired assertion | Time synchronization and validity conditions |
| SAML invalid recipient/audience | Wrong SP endpoint/entity ID | ACS/Destination/Audience and metadata |
| SSO succeeds but lacks permissions | SCIM/group not synced or policy denied | Desired vs observed entitlements |
| Logs out, reopens, and still gets in | IdP session remains, local session remains, or ineffective SLO | Sessions at each party and logout policy |
| Leaver can still access application | Local account, token, or cookie not revoked | Deprovisioning, session revoke, and target reconciliation |

### Troubleshooting steps

1. Identify the exact account and application using trusted IDs, not just names/emails.
2. Check HRIS/JML status, IdP status, and access policy.
3. Inspect the protocol flow (SAML/OIDC), trust configuration, and authentication events.
4. Check mapping from the issuer's subject to the target account.
5. Distinguish **authentication** errors from **authorization** errors via application permission readback.
6. Remediate through approved changes without disabling signature checks or self-granting broad permissions.
7. Retry under control and record evidence of results, session/logout, and actual permissions.
8. For Leaver, prioritize **blocking access paths** and open an incident/ticket if immediate revocation is not yet possible.

## 19. SSO Auditing and Metrics to Track

### Events to log

- IdP login: outcome, timestamp, identity ID, verified method, and assurance level.
- Federation request: client/entity ID, issuer, protocol, correlation ID, timestamp, validation outcome.
- Trust registration/revocation: metadata, cert/key rotation, approver.
- Application session issuance and termination, step-up challenges, logout/revoke.
- Provisioning failures, SCIM/API results, and permission discrepancies.
- JML: effectiveAt, account disable, local session/token revoke, deprovisioning status at the application.
- Anomalies: repeated failed logins, account mix-up, invalid claims, or untrusted issuers.

**Do not log plaintext passwords, refresh tokens, access tokens, SAML assertions containing PII, or session cookies in standard logs/tickets.** Record only required metadata and references, protected by policy. When collecting samples for investigation is necessary, handle them in an appropriate environment with restricted access.

### Operational metrics

| Metric | Interpretation |
|---|---|
| **SSO adoption/coverage** | Percentage of in-scope applications/users managed through appropriate SSO |
| **Successful authentication rate** | Rate of successful authentications, broken down by client/flow |
| **Federation validation errors** | Issuer, audience, signature, callback, and time validation failures |
| **MFA/phishing-resistant coverage** | Level of MFA/phishing-resistant policy enforcement for high-risk groups |
| **Session revocation latency** | Delay from revocation request until the application confirms closing access |
| **Deprovisioning residual access** | Accounts/credentials/sessions remaining active past Leaver effectiveAt |
| **Access mismatch count** | Users whose SSO succeeded but target permissions are incorrect |
| **Trust/certificate expiry risk** | Configurations or certificates nearing expiry without a remediation plan |
| **Fallback exception aging** | Local login/break-glass exceptions remaining active past due |
| **App reconciliation coverage** | Percentage of applications/permissions/sessions that can actually be verified |

The metric **"users successfully logging in via SSO"** does not fully reflect security posture if old permissions remain or application tokens are not revoked after Leaver.

## 20. End-to-End Example: From New Hire to Departure

Suppose **Minh** joins the organization on **2026-12-01**, works in Finance, later transfers to Analytics, and then departs. The organization has an IdP supporting OIDC/SAML, a Finance application via SAML, an Analytics portal via OIDC, and a SaaS provisioned via SCIM.

### Phase A — Joiner

HRIS creates Minh's record with a durable identifier, effective date, and identity proofing result per policy. IAM/IGA creates the IdP account, guides Minh through registering strong authentication methods, and sets policy per the Finance role. The SCIM connector creates the SaaS account and baseline groups. Before the start date, the account may remain blocked from access according to policy.

### Phase B — Logging in via SSO

Minh logs in to the IdP using a passkey/security key as required; then opens Finance (SAML SP) and Analytics (OIDC RP). Each application validates the federation message, maps the subject to the right target account, and enforces RBAC/ABAC. Although re-entering a password each time is unnecessary, **each application still maintains its own session and permissions**.

### Phase C — Mover

Minh transfers to Analytics. HRIS emits a new Mover event; IAM revokes Finance permissions that are no longer valid, grants Analytics permissions per approval, and raises MFA requirements for sensitive access when needed. Minh continues using the same IdP account. If old Finance cookies still exist, the application must verify updated permissions/revoke sessions per policy so Finance access is not retained merely because an earlier SSO session remains valid.

### Phase D — Leaver

When HRIS emits an effective Leaver event, IAM locks IdP login, revokes sessions/tokens, and orchestrates SCIM/API to disable application accounts. A legacy Finance application has local credentials outside SSO. Therefore IAM must separately revoke the local account, sessions, and tokens, then reconcile. If a connector fails, the workflow remains **PARTIAL/OPEN**, with an owner and deadline; completion is not declared while an access path remains.

### Phase E — Rejoiner

Minh rejoins in a different role. IAM evaluates the new relationship, appropriate proofing/enrollment, recalculates permissions, and binds the subject/target account accurately. **Do not automatically restore Finance groups, old credentials, or revoked sessions.**

The example highlights: **SSO centralizes the authentication experience**, while **identity and access lifecycle governance requires independent yet coordinated provisioning, authorization, session management, and target reconciliation**.

## 21. Implementation Checklist for Single Sign-On in IAM Lifecycle

1. **Architecture:** Have the IdP/OP, SAML SP, OIDC RP, issuer/entity IDs, tenants, and per-integration owners been identified?
2. **Protocols:** Have SAML assertions, OIDC ID tokens, and OAuth access/refresh tokens been clearly distinguished?
3. **Trust:** Do applications verify signatures, issuers, audiences, validity windows, endpoints, and request correlation per protocol?
4. **OIDC:** Are authorization code flow, PKCE where needed, state, flow-appropriate nonce, and controlled redirect URIs in place?
5. **SAML:** Are AuthnRequest/InResponseTo, Destination/Recipient, Conditions, audience, and anti-replay/anti-wrapping checks verified?
6. **Identity mapping:** Is an issuer-scoped stable subject with trusted mapping used instead of email/name alone?
7. **MFA:** Does the IdP enforce risk-appropriate authentication policies; do applications require trusted step-up for sensitive actions?
8. **Provisioning:** Is SSO separated from SCIM/JIT/API; are target accounts/groups/roles reconciled?
9. **Authorization:** Does each application still enforce RBAC/ABAC, tenant isolation, SoD, and least privilege?
10. **Joiner:** Are account, enrollment, MFA, effective date, and baseline permissions checked individually?
11. **Mover:** Are old roles revoked, claims/caches/sessions handled, and new permissions approved?
12. **Leaver:** Is IdP disablement paired with session/token revocation, local accounts, separate credentials, and target verification?
13. **Logout:** Are IdP logout, app logout, SAML/OIDC SLO, and session revocation limits distinguished?
14. **Non-human:** Do bots/workloads avoid sharing human SSO passwords and instead have owners, machine identities, and dedicated credential lifecycles?
15. **Resilience:** Are IdP outages, key rotation, DR, and policy-governed break-glass/fallback prepared?
16. **Monitoring:** Are correlation IDs, metrics, reconciliation coverage, and alerts in place for trust, token, or residual access errors?
17. **Data protection:** Are tokens, assertions, passwords, session cookies, and PII kept out of logs, analytics, and tickets?
18. **Lifecycle closure:** Is completion marked only when the correct access state across all in-scope systems has been verified?

### Key takeaways

**Single Sign-On allows users to access multiple applications through a centralized authentication relationship, but it does not mean every application shares a single session or automatically synchronizes permissions.** SAML and OIDC require thorough verification of issuer, signature, audience, validity window, and security conditions; OAuth access tokens must not be confused with ID tokens. Within the **Joiner–Mover–Leaver** lifecycle, SSO must coordinate with **identity proofing, MFA, SCIM provisioning, RBAC/ABAC, session management, and target system reconciliation**. When users change roles or depart, disabling IdP login alone is insufficient if **residual sessions, tokens, local accounts, and entitlements** still permit access.
