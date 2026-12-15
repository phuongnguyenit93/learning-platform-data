# OIDC Federation in IAM Identity Lifecycle Management

## Learning Objectives

After this lesson, learners can:

- Explain what **OpenID Connect (OIDC) federation** is and how it differs from local login, OAuth 2.0 authorization, SSO, and account provisioning.
- Identify the roles of **OpenID Provider (OP/IdP)**, **Relying Party (RP/OIDC client)**, users, applications, and API resources; describe the trust relationships among them.
- Outline the **Authorization Code Flow with PKCE**, configuration discovery, login redirects, code exchange, and ID token validation steps.
- Distinguish **ID token, access token, refresh token, RP session, and IdP session**; identify what must be checked before an application trusts a federated identity.
- Design secure **issuer + subject mapping, account linking, claims, groups/roles, and RBAC/ABAC** when using one or multiple IdPs.
- Connect OIDC federation with **Joiner–Mover–Leaver (JML), SCIM, IdP, SSO, identity verification, service/workload identity, reconciliation, and auditing** to avoid retaining residual access.
- Recognize common risks: wrong issuer/audience, intercepted authorization codes, login CSRF, account confusion, token replay, incomplete logout, and trusting claims from non-authoritative sources.

## 1. What Is OIDC Federation?

**OIDC federation** is how an application or system **relies on a trusted identity provider** to authenticate users via **OpenID Connect**, rather than managing the entire login flow and credentials itself. Authentication results can be delivered to the application in an **ID token**, alongside details required to establish an application session.

In an enterprise environment, employees can sign in to reporting portals, developer tools, and SaaS applications via the same **Identity Provider (IdP)**. Each application only needs to know which IdPs it has a valid trust relationship with, how to validate results, and how to map the authenticated subject to application accounts and permissions.

The term **federation** emphasizes a **trust relationship crossing identity management boundaries**: one party authenticates and asserts information about the user, while the other party verifies that information and decides whether to establish a session or permit access. This relationship can exist between an enterprise and a SaaS app, between two organizations, or between one app and multiple IdPs.

**OIDC is an identity authentication layer built on top of OAuth 2.0 mechanisms.** OAuth 2.0 focuses on delegating access to resources; OIDC adds elements such as the **ID token** so an RP can verify user authentication outcomes.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, OIDC federation connects **identity verification and activation in Joiner**, attribute/permission updates in **Mover**, and access blocking or revocation in **Leaver**. However, OIDC **does not automatically manage account lifecycles at target apps**; mechanisms like **SCIM/APIs, RBAC/ABAC, access reviews, and reconciliation** must still be designed separately.

### 1.1. A Brief Example

A company uses a corporate IdP, and an employee accesses an invoice management app:

1. The app detects no valid login session exists.
2. The app redirects the browser to the IdP via an appropriate OIDC flow.
3. The IdP authenticates the employee per policy, potentially requiring MFA.
4. The app receives an authorization code at its registered redirect URI and exchanges the code for tokens over a protected channel.
5. The app validates the **ID token**, resolves the exact subject, and creates its own session.
6. When the user opens an invoice, the app checks **roles, attributes, and effective permissions**.

**Step 5 only confirms a reliably authenticated identity under the federation contract.** It does not prove the user is authorized to read all invoices in Step 6.

## 2. Distinguishing Federation, SSO, Authentication, and Provisioning

| Concept | Core Question | Relation to OIDC |
| --- | --- | --- |
| **Authentication** | Did the user prove control over a registered authentication method? | Performed by the IdP, which publishes the authentication outcome |
| **Federation** | How can an application trust authentication results from another identity domain? | RP validates tokens/data from an OP with established trust |
| **Single Sign-On (SSO)** | Does one IdP sign-in let the user enter multiple applications? | Achievable when multiple RPs rely on the same IdP session |
| **OAuth 2.0 authorization** | Within what scope is a client permitted to call an API? | Access tokens and scopes serve authorization at resource servers |
| **OIDC authentication** | How does an RP know who authenticated via the IdP? | ID token plus requests and validations per OIDC |
| **Identity proofing** | Was the identity on file verified with sufficient trust? | Step establishing identity prior to or outside login time |
| **Provisioning** | How are accounts/groups/rights created, changed, and deactivated at apps? | SCIM/APIs or other workflows; not handled natively by OIDC |
| **Authorization** | After authentication, what resources can the user operate on? | RBAC/ABAC and policies at the application/API |
| **Reconciliation** | Do actual accounts and rights match allowed state? | Independent check separate from prior successful login |

**OIDC federation can create an SSO experience, yet the two concepts are not identical.** One app can use OIDC with a dedicated IdP without cross-app SSO; another SSO environment might use a non-OIDC federation protocol.

**OIDC authentication does not equate to provisioning.** An app may create an account on first login (*Just-in-Time provisioning*) if configured, but this capability is **application behavior**, not an automatic obligation of every OIDC deployment.

## 3. Roles and Trust Boundaries

| Role | Responsibility | What Should Not Be Assumed |
| --- | --- | --- |
| **End User / Subject** | Person needing to sign in | Having an IdP account does not prove an active work relationship |
| **OpenID Provider (OP/IdP)** | Authenticates and issues ID tokens to RPs | Not necessarily authoritative for all business permissions |
| **Relying Party (RP/OIDC client)** | Requests login, validates results, creates sessions | Must never trust tokens merely because they look like JWTs |
| **Authorization Server** | Provides authorization and token endpoints | Not every access token is a JWT |
| **Resource Server / API** | Enforces access based on access tokens and policies | Must not accept ID tokens as access tokens |
| **HRIS / contract source** | Manages personnel data, status, effective dates | Does not inherently prove a current SSO session is valid |
| **IGA/Identity Registry** | Links identities, governs lifecycle and approvals | Cannot assume every app has revoked accounts |
| **Target application** | Accounts, sessions, roles, and entitlements on its resources | IdP groups do not equate to effective rights here |

**OP** and **RP** are the two sides of an OIDC relationship. An enterprise may operate an internal OP, use a managed IdP service, or trust a partner IdP under technical and policy contracts.

### 3.1. Boundaries to Protect

- **Browser ↔ RP:** app sessions, cookies, redirects, CSRF and session fixation defenses.
- **RP ↔ OP:** client registration, issuer, metadata, token endpoint, client authentication, and trust configuration.
- **OP ↔ User:** authentication methods, MFA, recovery, and IdP session protection.
- **RP ↔ API:** access tokens with exact audience/scope, actual authorization, and resource controls.
- **HRIS/IGA ↔ OP/apps:** identity data, lifecycle state, and provisioning; this is not inherently an OIDC exchange path.

Neither party should exceed its trust scope: the OP can assert **the user was authenticated**, yet only the app/resource decides **which actions are permitted** under current policies.

## 4. Enterprise OIDC Federation Architecture

~~~mermaid
flowchart LR
    HR["HRIS / contract source"] --> IGA["Identity registry / IGA"]
    IGA -->|"Provision / update / revoke"| IdP["OpenID Provider / IdP"]
    IGA -->|"SCIM/API and entitlements"| App["Relying Party / SaaS"]
    User["User"] -->|"Open app"| App
    App -->|"Authorization request"| IdP
    IdP -->|"Authenticate, MFA"| User
    IdP -->|"Code / token response via trusted flow"| App
    App -->|"Access token with proper scope"| API["Resource Server / API"]
    IGA -->|"RBAC/ABAC policy, approval"| App
    App --> OBS["Audit and observed access"]
    IdP --> OBS
    API --> OBS
    OBS --> REC["Reconciliation"]
    REC --> IGA
~~~

The diagram illustrates **logical paths**; the authorization code may pass through the browser, while code exchange at the token endpoint normally occurs over a suitable client's back channel. Tokens and user data must be protected according to each deployment environment.

**Two critical independent paths:**

1. **Federation/authentication path:** RP ↔ OP determines who is signing in per protocol.
2. **Lifecycle/provisioning path:** HRIS/IGA ↔ IdP/apps controls who should hold which accounts and permissions.

Building only the federation path while neglecting the lifecycle path leaves departed users holding local accounts or sessions in applications.

## 5. Establishing an OIDC Trust Relationship

Before an RP permits sign-in, its relationship with the OP must be configured and governed.

### 5.1. Configuration Components

| Configuration | Meaning | Control |
| --- | --- | --- |
| **Issuer URL (iss)** | Exact identifier of the OP | Match issuer in metadata and ID token per OIDC rules |
| **Client ID** | RP identifier at the OP | Register per exact client/tenant |
| **Client secret or client auth method** | How confidential clients authenticate to token endpoint | Protect secrets/keys; public clients must not use secrets as proof of confidentiality |
| **Redirect URI** | Where RP receives authorization results | Register and match strictly; disallow open redirects |
| **Authorization endpoint** | Starting point for authorization requests | Obtained from trusted configuration |
| **Token endpoint** | Endpoint to exchange authorization code for tokens | TLS channel, client authentication if needed |
| **JWKS URI** | Location to fetch public keys for signature validation | Bound to trusted OP; manage rotation |
| **Scopes** | Data/access scopes requested | Use openid to trigger OIDC; minimize unnecessary claim requests |
| **Claim mapping** | How subject/email/groups/attributes map | Separate identity from display data and permissions |
| **Logout / session policy** | How sessions end and access is blocked | Do not assume cross-app logout works automatically |

An RP can use **OIDC Discovery** from the OP's metadata document—typically at a standard path based on **.well-known/openid-configuration**—to obtain endpoints, supported algorithms, and capabilities. Never load endpoints or JWKS from arbitrary parameters supplied by untrusted users.

### 5.2. Operational Steps for the Trust Relationship

1. Select an OP **approved** by the organization and define permitted user/tenant scope.
2. Register the RP with exact redirect URIs and appropriate client type (public/confidential).
3. Configure **Authorization Code Flow + PKCE** according to client type and approved libraries.
4. Validate issuer, metadata, signing algorithms, and key update mechanisms.
5. Define **issuer + subject** as the basis for identity linking; define how pairwise subjects are handled.
6. Permit only necessary scopes/claims, with contracts covering attribute provenance and freshness.
7. Define login, reauthentication, step-up, sessions, logout, and error handling.
8. Design account/entitlement sources outside login such as SCIM, APIs, or controlled JIT.
9. Maintain monitoring, auditing, configuration change workflows, and procedures to untrust an OP when needed.

**Successful client registration does not mean a partner meets enterprise identity proofing or security requirements.** Business trust must be evaluated and codified in policy.

## 6. Authorization Code Flow + PKCE for OIDC Login

For modern web/mobile apps, **Authorization Code Flow** combined with **PKCE (Proof Key for Code Exchange)** is generally preferred over delivering tokens directly via the front channel. Specific flows and client authentication also depend on the application model.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant RP as Relying Party
    participant B as Browser
    participant OP as OpenID Provider

    U->>RP: Access application
    RP->>RP: Generate state, nonce, PKCE verifier/challenge
    RP-->>B: Redirect to authorization endpoint
    B->>OP: Request scope=openid, code_challenge
    OP->>U: Authenticate, MFA if needed
    U-->>OP: Complete authentication
    OP-->>B: Redirect back to RP with authorization code and state
    B->>RP: Forward code and state
    RP->>RP: Verify state and redirect context
    RP->>OP: Exchange code + code_verifier (and client auth if needed)
    OP-->>RP: ID token + access token (per scopes)
    RP->>RP: Verify ID token, nonce, issuer, audience, exp
    RP-->>U: Establish RP login session
~~~

### 6.1. Step 1 – Create Request

The RP generates random values and binds them to the application-initiated login session:

- **state:** ties the response to the initial request, helping prevent login CSRF and request mix-ups.
- **nonce:** binds the ID token to the authentication request if used; the RP matches the nonce claim against the value sent.
- **code_verifier:** random secret value known solely to the client during the PKCE transaction.
- **code_challenge:** typically computed with S256 from code_verifier and sent in the authorization request.
- **redirect_uri:** URL registered for the client/OP.

In OIDC, **scope containing openid** signals an OIDC authentication request; additional scopes like profile or email should be requested only when needed.

### 6.2. Step 2 – User Authenticates at OP

The OP applies authentication policies, potentially reusing an existing SSO session or demanding reauthentication/step-up. The RP must not infer **MFA strength** solely from a successful redirect; if the app requires specific assurance/freshness, use proper signals/contracts and **verify the returned claims**.

### 6.3. Step 3 – Receive Code and Exchange for Tokens

The OP returns the authorization code to the redirect URI via the browser. The RP checks state, then posts the code to the token endpoint alongside code_verifier and client authentication when applicable.

**PKCE protects against certain forms of authorization code interception/theft** by requiring the exchanging party to prove possession of code_verifier. PKCE does not replace validating issuer, redirect URI, state, TLS, ID token, or account linking.

### 6.4. Step 4 – Verify Results and Create Session

The RP validates the ID token per OIDC profile before establishing a trusted session:

- Token originates from an **approved issuer** and exact tenant/OP for the transaction.
- **Signature/algorithm** is supported and verified with the right trusted key.
- **Audience** contains the exact client ID; when multiple audiences exist, check authorized party (azp) rules per OIDC.
- **exp, iat, nbf if present** and time limits are valid.
- **nonce** matches if sent; auth_time and assurance claims if required by policy.
- **Subject (sub)** is present and linked properly to an application identity.
- Result belongs to the original authorization flow, not reused across sessions.

The RP then creates its own session with protected cookies/mechanisms; **the ID token is not an automatic session cookie**, and ID token expiration does not always equal application session lifetime.

## 7. OIDC Request and Token Examples

### 7.1. Illustrative Authorization Request

~~~text
GET https://idp.example.com/authorize
  ?response_type=code
  &client_id=finance-portal
  &redirect_uri=https%3A%2F%2Ffinance.example.com%2Fcallback
  &scope=openid%20profile
  &state=SERVER_GENERATED_OPAQUE_STATE
  &nonce=SERVER_GENERATED_OPAQUE_NONCE
  &code_challenge=SERVER_GENERATED_PKCE_CHALLENGE
  &code_challenge_method=S256
~~~

This is an **illustrative request shape**, not live executable values. URL, client ID, state, nonce, and challenge must be configured/generated securely in real deployments. An OP may require additional parameters under agreement.

### 7.2. Illustrative ID Token Payload

~~~json
{
  "iss": "https://idp.example.com",
  "sub": "2bf8a24c-identity-subject",
  "aud": "finance-portal",
  "exp": 1795500000,
  "iat": 1795496400,
  "auth_time": 1795496380,
  "nonce": "SERVER_GENERATED_OPAQUE_NONCE",
  "acr": "urn:example:assurance:workforce-mfa",
  "email": "employee@example.com",
  "email_verified": true
}
~~~

This is an **example JSON payload**, not a signed token, nor proof that any OP achieves a given assurance level. A real ID token is typically a JWT with header, payload, and signature; inspecting a decoded payload **never replaces signature verification**.

**Note:** email can change, and email_verified reflects that the OP verified email control under its own workflow, **not proving an employment relationship, company permissions, or that two accounts belong to the same person**. Never use email as the sole identifier key when linking.

### 7.3. Verification and Linking Pseudocode

~~~text
function completeOidcLogin(callback, browserSession):
    transaction = loadPendingOidcTransaction(browserSession)

    require callback.state == transaction.state
    require callback.code is present

    response = exchangeAuthorizationCode(
        trustedTokenEndpoint(transaction.issuer),
        callback.code,
        transaction.codeVerifier,
        registeredRedirectUri(transaction.clientId)
    )

    idToken = validateIdTokenWithOidcLibrary(
        response.idToken,
        expectedIssuer = transaction.issuer,
        expectedClientId = transaction.clientId,
        expectedNonce = transaction.nonce
    )

    require idToken.auth_time satisfies requestedFreshnessIfAny
    require idToken.acr satisfies requiredAssuranceIfAny

    accountLink = findVerifiedLink(idToken.iss, idToken.sub)
    if accountLink is missing:
        return approvedFirstLoginLinkingOrProvisioningFlow()

    currentIdentity = loadCurrentEnterpriseIdentity(accountLink.identityId)
    require identityAndApplicationAccessAllowed(currentIdentity)

    createProtectedRelyingPartySession(accountLink.identityId)
    auditAuthenticationAndLinkingOutcome()
~~~

This is **educational pseudocode**, not a complete OIDC implementation. Production systems should use a **vetted OIDC library** configured strictly, never rolling custom JWT/protocol validators from scratch. CSRF, code reuse, clocks, JWKS caching, client authentication, network timeouts, and safe error messages must all be handled.

## 8. How Do ID Tokens, Access Tokens, Refresh Tokens, and Sessions Differ?

| Component | Intended For / Purpose | Controls Required |
| --- | --- | --- |
| **ID token** | RP learns user authentication outcome from OP | iss, aud, signature, expiry, sub, nonce, auth_time/assurance if used |
| **Access token** | Client calls APIs/resource servers within granted scope | Audience, scope/permissions, expiry, API validation; may be opaque |
| **Refresh token** | Client requests new tokens per OP policy | Secure storage, rotation/revocation when supported, leak risk |
| **RP session** | App maintains user's logged-in state | Cookies, TTL, revocation, CSRF, current permission checks |
| **OP/IdP session** | IdP knows user authenticated and can serve SSO | Timeouts, step-up, logout, device and security policies |
| **SCIM account state** | User/group resources in account-managing apps | Does not automatically reflect session age or all API tokens |
| **Role/entitlement** | Business permissions at apps/APIs | RBAC/ABAC, approvals, provenance, and drift checks |

### 8.1. ID Tokens Are Not Access Tokens

An API must not treat an **ID token intended for an RP** as authorization to call the API without special design and validation. Resource servers must validate **access tokens intended for the API itself** and enforce policies on resources.

Even when both are encoded as JWTs, **their purpose and audience differ**. Sharing the JWT format does not make a token valid for every endpoint.

### 8.2. Token Expiration Does Not Mean Instant Logout

- Expired ID token: RP should not treat it as infinitely fresh proof; however, a previously created valid app session may persist per RP policy.
- Expired access token: API rejects that token upon validation; refresh tokens or another session may allow obtaining a new one.
- IdP disabled: blocks certain new logins/token issuances, yet **does not automatically purge all issued sessions/tokens across all apps**.
- SCIM User.active = false: disables the user within provider-supported scope; does not automatically handle all sessions or local rights.

Therefore, **Leavers** require dedicated strategies for accounts, entitlements, sessions, and tokens.

## 9. Account Linking: Use Issuer + Subject, Not Email

**Account linking** binds the identity asserted by the OP to an account/identity managed by the application. It is one of the most sensitive steps in federation.

### 9.1. Safe Linking Keys

In OIDC, **sub (subject identifier)** is the subject identifier issued by the OP. It must be interpreted **within the scope of the issuer (iss)**. Two different OPs can emit the same sub value for two completely different people.

A linking key typically takes the form:

~~~text
externalIdentityKey = (
  issuer = "https://idp.example.com",
  subject = "2bf8a24c-identity-subject"
)

linkedTo:
  internalIdentityId = "person-1042"
  targetAppAccountId  = "finance-user-719"
  linkStatus          = VERIFIED
~~~

**Never merge accounts using sub alone, email alone, or domain alone.** Usernames and emails can change, be recycled, or be verified by another OP under different standards.

### 9.2. Public and Pairwise Subjects

Some OPs support **pairwise subject identifiers**: the same person receives different sub values for different RPs or RP groups to reduce cross-app tracking.

Consequently, do not expect a sub value from App A to always locate an account in App B. The enterprise needs an **identity registry and linking map** established per source/tenant, with necessary evidence.

### 9.3. First Login and JIT Provisioning

At first login, an RP can:

1. Reject and require accounts to be pre-provisioned via SCIM/APIs.
2. Create an account **Just-in-Time (JIT)** if permitted by contract and policy.
3. Require a manual or approved link verification workflow when the subject cannot be determined with certainty.

A safe JIT flow should verify **allowed issuer, sub, business conditions, workerType, employment relationship state, tenant, policy, and least privilege**. Never auto-grant Admin roles simply because the ID token contains an internal-domain email address.

### 9.4. Rehires and Reassigned Emails

Employee A leaves, and their email is reassigned to Employee B. If an RP looks up accounts by email, B could be mistakenly linked to A's account, inheriting old roles or data.

Use a stable identityId, work relationship history, issuer+sub mappings, and JML processes. Upon rehire, decisions to reuse accounts must rely on **verifying the exact subject and current policy**, never automatically re-opening prior privileges.

## 10. Claims, Attributes, and RBAC/ABAC in Federation

OIDC includes identity claims like sub and, depending on requested scopes/config, name, email, email_verified; enterprise environments may add groups, roles, or organizational attributes via dedicated mechanisms.

**OIDC does not mandate a uniform enterprise group/role schema across all IdPs.** If an RP relies on group claims, there must be a **clear contract** defining names, provenance, semantics, update frequency, and how missing claims are handled.

| Claim or Attribute | Can Be Used To | Avoid |
| --- | --- | --- |
| **iss + sub** | Identify and link subjects from OP | Inferring business permissions solely from subject |
| **email** | Display/contact for permitted purposes | Using as account key or proof of ACTIVE employee |
| **email_verified** | Note OP confirmed email under its workflow | Treating as real-world identity proofing or company rights |
| **name, preferred_username** | UI display or user assistance | Automatic account merging |
| **groups/roles (custom)** | Authorization input if contract permits | Assuming groups across OPs carry identical rights |
| **department/organization** | Controlled ABAC input | Trusting stale attributes in tokens after Mover |
| **acr/amr/auth_time** | Assess assurance and freshness | Trusting method labels without verifying semantics |

### 10.1. From Claims to Permissions

An illustrative policy:

~~~text
PERMIT invoice.read WHEN
    identity.accountLinkVerified == TRUE
    AND identity.lifecycleStatus == ACTIVE
    AND identity.hasApprovedEntitlement("FINANCE_INVOICE_READ")
    AND identity.department == resource.department
    AND session.assuranceSatisfies(policy.requiredAssurance)
ELSE DENY
~~~

This is **pseudocode**, not standard OIDC/RBAC/ABAC syntax. Applications must govern provenance, freshness, and policy precedence; **having a Finance group claim does not mean every invoice can be read**.

### 10.2. Where Do Roles Come From?

Two common options exist:

- **Application-managed roles:** OIDC provides authentication, while roles are provisioned via SCIM/APIs or internal approvals.
- **Roles derived from IdP claims:** the app maps trusted groups/claims to roles, but must monitor mappings, effective permissions, and change events.

Both can coexist, yet an **authoritative source for each entitlement** must be defined so one system does not revoke a role only for another system to re-grant it from stale data.

## 11. Federation in the Joiner–Mover–Leaver Lifecycle

### 11.1. Joiner: Verify, Create Account, and First Login

A secure Joiner typically passes through:

1. HRIS/contract source confirms work relationship, start date, and manager.
2. Identity proofing establishes sufficient trust that the right person is bound to the record.
3. Identity registry creates or links a **stable identityId**.
4. IdP creates/activates the account and enrolls appropriate authenticators, e.g., MFA/passkeys.
5. RP trust is registered with the IdP; the app creates accounts via SCIM/APIs or controlled JIT.
6. Permissions are calculated per RBAC/ABAC, least privilege, SoD, and approvals.
7. Reconciliation verifies actual accounts and entitlements, not just OIDC login success.

**OIDC login may succeed before business permissions are fully provisioned.** Apps should display a missing-access/pending status rather than granting temporary elevated access to mask integration errors.

### 11.2. Mover: New Claims and Old Permissions

An employee moves from Support to Finance; employment status may remain ACTIVE. Then:

- HRIS updates department/manager/job.
- IGA recalculates desired entitlements and requests removing Support rights.
- IdP may change groups or claims; apps may update via SCIM/APIs.
- Tokens minted prior to Mover may still contain old claims until expiration/replacement.
- RP sessions may hold cached old roles or permissions without re-check mechanisms.
- Reconciliation verifies entitlements, direct roles, and residual session exposure.

**Updating claims at the IdP does not ensure old roles inside applications are gone.** On privileged transitions, destroying sessions or demanding re-login/step-up may be needed, alongside **revoking entitlements** per lifecycle.

### 11.3. Leaver: Federation Does Not Automatically End All Sessions

When HRIS/contract source confirms an effective departure:

1. Leaver orchestration blocks new logins at the IdP per policy.
2. Revoke permissions and disable accounts at applications via SCIM/APIs or appropriate workflows.
3. Handle refresh tokens, sessions, keys, certificates, or API keys per each system's capabilities.
4. Check whether independent RP sessions remain valid and still authorize API calls.
5. Reconcile desired/observed state, log errors, and continue remediation.
6. Retain audits proving request, enforcement, and revocation verification timestamps.

**A disabled IdP account cannot be taken as proof every RP logged out immediately.** An app may maintain independent sessions, unexpired issued tokens, or local rights. When immediate cutoff is needed, explicit session/revocation controls, bounded token lifetimes, and backend status re-checks are required.

### 11.4. Leave of Absence, Security Locks, and Rehires

- **Leave of absence:** HR may still record a valid work relationship while sensitive rights should be restricted; do not default every ON_LEAVE to Leaver.
- **Security lock:** HRIS ACTIVE must never auto-unlock an account blocked for security reasons.
- **Rehire:** the identity can be re-linked if verified as the right person, without auto-reactivating old roles/tokens; entitlements must be calculated anew.
- **Multiple work relationships:** a person ends Relationship A while keeping Contract B; evaluate permissions per relationship rather than disabling everything inappropriately.

## 12. Sessions, Logout, and Revocation in Federation

In OIDC federation, at least **IdP sessions**, **RP sessions**, and **API access tokens** can exist. Each has a different lifecycle.

### 12.1. Logout Types to Distinguish

| Action | Objective | Limitations |
| --- | --- | --- |
| **Local RP logout** | Deletes/invalidates session in one application | Does not automatically log out of IdP or other RPs |
| **RP-Initiated Logout** | RP asks OP to end OP session per supported features | Depends on OP capabilities and config |
| **Front-channel logout** | Browser-based notification to participating RPs | Depends on browser, cookies, and integration mechanisms |
| **Back-channel logout** | OP sends server-to-server notification to supporting RPs | RP must validate and process logout tokens |
| **Token revocation** | Revokes tokens when system supports it | Self-contained tokens may remain accepted until expiry unless API checks state |
| **App deprovisioning** | Disables accounts/roles at target | Does not guarantee all tokens/sessions are eliminated |
| **Short session TTL** | Limits access window lacking instant revocation | Risk mitigation only, not a replacement for policy revocation |

Not every OP and RP supports all logout forms. Designs must verify **actual capabilities on each side**, rather than relying solely on protocol spec terminology.

### 12.2. What If Logout Does Not Propagate?

An RP that does not handle back-channel logout may keep allowing old sessions. Systems should implement measures:

- Check current account/entitlements before sensitive operations.
- Use risk-appropriate session and access token lifetimes.
- Support revoking/terminating sessions at the RP where integrated.
- Proactively verify session or token status at appropriate sources per architecture.
- Log exceptions and handle manually when targets lack automated revocation.
- Periodically reconcile observable accounts, roles, and tokens/sessions.

**Never report session termination succeeded simply because a logout message was sent without evidence the RP processed it.**

## 13. Federation with Multiple IdPs and Partner Organizations

An application may accept sign-ins from a **corporate IdP**, **partner IdPs**, or other OPs per policy. This boosts flexibility while opening more trust boundaries.

### 13.1. Each Issuer Is a Trust Domain

For example, two OPs could issue identical subject values:

~~~text
Issuer A:
  iss = https://identity.partner-a.example
  sub = user-1007

Issuer B:
  iss = https://identity.partner-b.example
  sub = user-1007

Two distinct external identities.
Never merge solely because sub or email match.
~~~

The RP must **bind the login transaction to the selected issuer**, verifying responses come from the exact OP and avoiding mix-ups when multiple authorization servers are configured.

### 13.2. Partner Accounts and B2B Federation

For partners, enterprises should establish:

- Trust contracts and permitted user/tenant scope.
- Principal or sponsor accountable for access on the RP side.
- Reliable account linking; never email domain alone.
- Proofing and assurance requirements matched to resources.
- Contract start/end dates and how partners notify Leavers.
- Periodic reviews or revocation when partner sources lag.
- Permission boundaries by organization, project, and resource, preventing one tenant from viewing another's data.

**Federation reduces RP management of partner passwords**, yet does not shift all authorization and offboarding responsibility to the partner IdP. IAM teams still need owners and local revocation controls.

### 13.3. Changing Identity Providers

When switching OPs, issuer/sub typically change. Never auto-merge accounts by email and drop old links. A migration plan is required:

1. Inventory RPs, clients, and current account mappings.
2. Build subject-linking evidence between old/new OPs from authoritative sources.
3. Run controlled parallel operation, attach new account links, and verify permissions.
4. Disable old trusts/credentials on schedule after verification.
5. Verify logout/sessions, JML events, and residual permissions.
6. Retain audits and safe rollback mechanisms that do not restore invalid access.

## 14. Step-Up and Assurance Levels via OIDC

OIDC can let RPs request **authentication levels or contexts** per OP mechanisms, such as certain parameters/claims:

| Signal | Meaning | Watch Out For |
| --- | --- | --- |
| **acr** | Authentication Context Class Reference | Value asserted by OP; exact meaning needs a contract |
| **amr** | Authentication methods used | Not inherently sufficient to infer phishing resistance |
| **auth_time** | Time of authentication | Check freshness per policy |
| **acr_values** | ACR values RP requests OP to apply | A request is not proof the OP enforced it |
| **max_age** | Maximum acceptable authentication age | Can demand reauthentication without upgrading method |
| **prompt=login** | Asks OP to reauthenticate | Not synonymous with stronger MFA |

For example, an RP can demand an appropriate context prior to admin operations, then **verify the actual returned claim** and confirm the role remains valid. If the user just became a Leaver, passing step-up **does not restore access**.

**Step-up is a condition for exercising approved permissions**, not a substitute for authorization. An app granting wrong Admin roles needs role/provisioning fixes and reconciliation, not just adding an extra MFA prompt.

## 15. Risks and Protections in OIDC Federation

| Risk | Failure Mechanism | Control |
| --- | --- | --- |
| **Trusting wrong issuer** | RP accepts tokens from unapproved OP | Issuer allowlist, metadata and exact iss checks |
| **Wrong audience** | ID token meant for another client accepted | Validate aud and azp where applicable |
| **Skipping signature/alg checks** | JWT modified or uses undesired algorithm | Trusted OIDC library, algorithm allowlist, OP-scoped keys |
| **JWKS source hijacked** | Fetching verification keys from untrusted URL | Bind JWKS to trusted OP metadata |
| **Authorization code intercepted** | Attacker exchanges code for tokens | PKCE, TLS, redirect protection, proper client auth |
| **Login CSRF / session swapping** | Callback binds to session other than requester | state, session binding, nonce, and protected cookies |
| **Open redirect** | Redirecting to attacker-controlled URL | Exact redirect registration; disallow arbitrary redirects |
| **Mix-up across multiple OPs** | RP confuses OP A response for OP B | Bind issuer/transaction; standard multi-OP handling |
| **Email-based account takeover** | Linking old account to someone with recycled email | Link issuer+sub; verify and review exceptions |
| **Over-trusting group claims** | Claims misinterpreted or stale | Policies, owned role mappings, rechecks, reconciliation |
| **Token leaked in browser/logs** | Tokens appear in URLs, logs, or unsafe local storage | Authorization code flow, server-side handling, protected storage |
| **RP session persists after Leaver** | RP misses logout/deprovision | Session controls, revocation, TTL, current permission checks |
| **IdP ACTIVE unlocks security lock** | Status sync overwrites security block | Separate security blocks from HR lifecycle |
| **Weak recovery** | Attacker hijacks IdP account then logs into RP | Recovery/proofing, strong MFA, alerts |
| **Ownerless OP/connector trust** | Stale config, unrotated client secrets | Inventory, owners, expirations, reviews, decommission |

### 15.1. Do Not Rewrite Protocol Validators

For real-world applications, use maintained OIDC/OAuth libraries tailored to your environment, enforce **issuer, client ID, redirects, TLS, state/nonce, PKCE**, and handle errors per library docs.

Pseudocode snippets in this lesson illustrate architecture. Handling JWTs yourself by merely base64-decoding or checking one claim before creating a session is **insecure**.

### 15.2. Preventing Token and Personal Data Leakage

Tokens may hold identifying claims and sometimes business attributes. Never log **ID/access/refresh tokens, client secrets, code_verifiers, private keys, or session cookies** in logs or tickets. Minimize shared claims per purpose and data protection rules.

**Base64url-encoded and signed JWTs do not mean contents are encrypted.** Any party able to read the token can decode the payload unless encrypted by a separate security mechanism.

## 16. Service Accounts, Workload Identity, and OIDC Federation

OIDC originally targeted **user authentication** at RPs, yet in cloud/CI/CD infrastructure, platforms use **OIDC tokens issued by trusted issuers** to establish workload federation exchanged for short-lived target credentials.

This must be distinguished from browser user flows:

| Case | Subject | Goal | Specific Controls |
| --- | --- | --- | --- |
| **User signing into RP** | Human identity | Authenticate user and create app session | MFA/passkey, account linking, JML |
| **CI/CD workload federation** | Job/pipeline/workload identity | Prove workload in trusted environment to request API/cloud credentials | Issuer, aud, subject/claims, repo/environment, TTL |
| **Traditional service account** | Non-human principal | Non-interactive API calls | Owner, secret/key rotation, scope, and revocation |

Do not treat a **human OIDC ID token** as cloud/API admin credentials, nor put employee OTPs in pipelines. Workload federation must be **supported by the target platform and trust-configured per exact issuer/audience/subject**, with environment constraints and least-privilege roles.

### 16.1. Workload Federation Design Example

A deployment pipeline may receive tokens minted by a CI/CD platform. The cloud platform trusts the token only if:

- **Issuer** matches the configured party.
- **Audience** targets the credential-issuing service.
- **Subject/claims** match permitted repository, branch, environment, and job.
- Token is unexpired, validly signed, and not misused across audiences.
- Cloud role assigned to the workload has **narrow scope**, short lifetime, and auditing.
- Pipeline sources, repo admins, and workflow edit permissions are protected.

If an engineer maintaining a pipeline undergoes Mover/Leaver, IAM must **transfer ownership, remove that person's admin rights, and verify workload trust/credentials**, rather than deleting workloads still serving production.

## 17. Auditing and Reconciling Federation

### 17.1. Data Needed in the Audit Trail

| Category | Fields / Evidence Commonly Needed | Purpose |
| --- | --- | --- |
| **Trust configuration** | issuer, clientId, policy/trust version | Identify which OP the RP trusted at that time |
| **Login request** | request/correlation ID, timestamp, redirect, flow type | Trace protocol chain without storing secrets |
| **Authentication outcome** | issuer, subject ref, auth_time, verifiable assurance | Know who authenticated and under what policy |
| **Account linking** | internal identityId, RP accountId, method, review | Trace identity binding decisions |
| **Authorization** | role/entitlement, policy version, resource, decision | Explain why access was allowed or denied |
| **JML event** | HRIS source, relationship, effectiveAt, version | Connect to join/role-change/departure dates |
| **Provisioning** | SCIM/API request, status, targetAccountId | Verify permissions applied |
| **Session/logout** | session reference, logout/revoke request and result | Assess post-Leaver accessibility |
| **Reconciliation** | desired/observed, verifiedAt, gaps, and owner | Detect residual rights or orphan accounts |

Never store raw tokens, cookies, authorization codes, or client secrets. For subjects in logs, use IDs or protected internal references to minimize personal data sprawl.

### 17.2. Key Reconciliation Questions

- Which RP accounts lack a valid identity/owner?
- Are any apps using issuers/tenants outside the allowlist?
- Do any Leavers retain active local accounts, roles, or RP sessions?
- Do any Movers retain old app groups/entitlements despite updated IdP claims?
- Which RPs lack logout/revocation support yet hold sensitive data?
- Which accounts were JIT-created without appearing in IGA inventory?
- Do any group/role claims yield unapproved permissions or SoD conflicts?
- Which service/workload trusts stay active despite retired owners or pipelines?

**Reconciliation inspects actual state, not merely noting that prior OIDC sign-ins succeeded.**

## 18. Practical Scenario: One Enterprise, Two IdPs, and Three JML Phases

Suppose an enterprise uses **IdP-A** for employees and partner **IdP-B** for contractors. A reporting application accepts both issuers, yet all data permissions must be approved by the resource-owning team.

### 18.1. Joiner: Contractor Starts Work

A new contractor has a contract record and sponsor. IdP-B authenticates successfully and issues an ID token. The RP checks issuer+sub and finds no account link:

- The RP does not auto-create a FinanceAdmin account based on partner email.
- IGA verifies sponsor, contract, effective date, and proofing/assurance per policy.
- JIT (if permitted) or SCIM/API creates a user with least privilege.
- The RP links issuer+sub to the identity and checks the right tenant.
- Reconciliation verifies role/report access matches scope and expiration.

### 18.2. Mover: Employee Changes Department

An employee in IdP-A transfers from Support to Finance. The IdP updates the department claim, yet the RP holds an old session and local SupportReader role:

- IGA computes new desired state and requests removing SupportReader.
- The RP must not rely on stale claims or local caches to keep granting Support reads.
- If Finance tasks are sensitive, the app can require step-up while still verifying new entitlements.
- Reconciliation flags EXTRA_ACCESS if old roles persist and triggers remediation.

### 18.3. Leaver: Contractor Expires

The contractor's agreement expires. The enterprise terminates RP permissions per contract, even if IdP-B has not locked the account:

- IGA deactivates/revokes app accounts and roles per policy.
- Previously created RP sessions are blocked/revoked per system capability.
- The partner OP might still allow that user into their other services; that **is no basis** for the enterprise's RP to keep granting access.
- Reconciliation confirms related accounts, entitlements, and access paths are handled.

**Lesson:** the OP authenticates the subject, yet the resource-owning organization must still decide **whether the subject retains a business basis and access rights**.

## 19. OIDC Federation Operational Metrics

| Metric | What to Track | Value |
| --- | --- | --- |
| **Federated login success/failure** | Outcomes by issuer, RP, and error type | Detect misconfigurations and outages |
| **ID token validation errors** | Bad iss, aud, nonce, signature, expiry | Monitor trust and attack risks |
| **Account-linking exception rate** | RP cannot find link or finds ambiguous links | Reduce subject mix-ups and duplicate JIT accounts |
| **JIT/SCIM provisioning mismatch** | Login succeeds while account/role is wrong | Track auth–provisioning gaps |
| **Claim freshness/drift** | IdP/RP attributes diverge from authoritative source | Catch stale Mover permissions |
| **Leaver session residual** | Departed users retain in-scope sessions/roles | Reduce residual access |
| **Logout propagation coverage** | Which RPs have logout mechanisms and proof | Recognize revocation limits |
| **Unknown issuer/client count** | Ownerless or unapproved trusts | Curb shadow federation |
| **Trust/secret rotation compliance** | Client secrets, keys, and owners per policy | Reduce stale configs |
| **Workload federation owner coverage** | Workload trusts with accountable person/team | Prevent orphan non-human principals |

Never equate high login success rates with good governance. An RP can sign users in smoothly while granting wrong rights or failing to revoke on Leaver.

## 20. Design Checklist for OIDC Federation

| Check Question | Expected Evidence |
| --- | --- |
| Are OP/issuers approved by the enterprise? | Trust inventory, owners, tenant scope |
| Are clients and redirect URIs registered accurately? | Exact Client IDs and redirect allowlists |
| Is an appropriate flow used with PKCE? | Authorization Code + PKCE per client model |
| Are state, nonce, and transaction binding verified? | Server-side random values, replay/CSRF controls |
| Is the ID token validated with a trusted library? | Issuer, signature, aud/azp, exp, nonce, and policy |
| Are JWKS/discovery prevented from arbitrary sources? | Metadata tied to OP allowlist, rotation controls |
| Are ID token, access token, and RP session separated? | Scoped audience/scope and purpose-bound token storage |
| Is issuer+sub linked instead of email? | Account map, pairwise/reuse/rehire policies |
| Are multi-OP and mix-up risks managed? | Issuer bound to transaction and tenant |
| Do role/group claims have uniform semantics? | Contracts, provenance, TTL, and policy mappings |
| Is authorization checked at backend/APIs? | RBAC/ABAC, SoD, approvals, and resource scope |
| Is SCIM/API/JIT designed independently of OIDC? | Provisioning ownership, avoiding duplicate accounts |
| Is Joiner handled with proofing and effectiveAt? | Identity link, start date, least privilege |
| Does Mover revoke old rights/refresh sessions? | Desired vs. observed and session controls |
| Does Leaver block RP access independently of IdP? | Account, token, session, and reconciliation evidence |
| Are actually supported logout protocols understood? | RP-Initiated/front-/back-channel capability |
| Are step-up policies set for sensitive rights? | Assurance, freshness, and authorization rechecks |
| Do workload identities have distinct lifecycles? | Issuer/audience/subject trust, owner, TTL |
| Does auditing support investigations without tokens? | Correlation IDs, sources, decisions, verifiedAt |
| Can stale trusts and shadow RPs be detected? | Inventory, monitoring, reviews, and decommission |

## 21. Common Misconceptions

1. **"OIDC is OAuth 2.0, so an access token is an ID token."** The two have distinct purposes and audiences.
2. **"An app using OIDC doesn't need SCIM/provisioning."** OIDC authenticates; target permissions/accounts require separate management.
3. **"Successful SSO login means the person is still employed."** The RP must combine business status and current policies.
4. **"Decoding a JWT verifies it."** Signatures, issuer, audience, expiry, and protocol constraints must be verified.
5. **"A verified email is a stable identifier."** Emails change/recycle; linking should rely on issuer+sub and evidence.
6. **"sub is globally unique everywhere."** sub is meaningful within an issuer scope and can be pairwise per RP.
7. **"OIDC just needs redirects and tokens; no state or PKCE needed."** Transactions, CSRF, and code interception must be mitigated.
8. **"When the ID token expires, the RP is logged out."** RP sessions have their own lifecycle.
9. **"Locking the IdP automatically ends sessions in all SaaS apps."** Logout/deprovisioning has limits and needs reconciliation.
10. **"Changing an IdP group fixes app roles instantly."** Stale claims, caches, and local grants may persist.
11. **"An OIDC group claim suffices to grant admin roles."** RBAC/ABAC, SoD, and approvals are needed.
12. **"Workload federation is identical to employee browser login."** Workloads have different issuers/audiences/subjects and lifecycles.
13. **"A contractor signing in via their IdP means the RP must grant access."** Enterprise apps still check contracts and entitlements.
14. **"If one RP logs in cleanly, the entire federation is secure."** OP/RP inventories, token validation, logout, and end-to-end governance are all required.

## 22. Self-Assessment Questions

1. How does OIDC federation differ from SSO and SCIM provisioning? Why do many enterprises need all three?
2. What are the responsibilities of OP/IdP and RP? How does a Resource Server differ from an RP?
3. Walk through Authorization Code Flow + PKCE and the roles of state, nonce, and code_verifier.
4. Why check iss, aud, and the ID token's signature instead of just trusting a decoded payload?
5. What distinguishes ID tokens, access tokens, refresh tokens, RP sessions, and OP sessions?
6. Why is issuer+sub better suited as a linking key than email? How do pairwise subjects affect this?
7. If an app supports multiple IdPs, what stops a response from IdP-B from being processed as IdP-A?
8. When HRIS changes a department while the RP retains stale tokens and roles, what Mover steps are needed?
9. An employee is a Leaver yet retains a local RP session. Does locking the IdP guarantee immediate stoppage of all access?
10. Does OIDC automatically decide financial rights under RBAC/ABAC? Who owns approvals and SoD?
11. If an app supports JIT provisioning, what checks prevent account takeover or overly broad roles?
12. How do auth_time, acr, and amr assist step-up? Why can outcomes not be inferred solely from acr_values?
13. When using an OIDC workload token to obtain cloud credentials, which issuer, audience, subject, and workload conditions must be verified?
14. What audit trails prove access termination for a contractor using a partner IdP?
15. Name three signs indicating federation still logs users in while identity lifecycle governance is unsafe.

## 23. Key Takeaways

**OIDC federation** enables a **Relying Party** to rely on authentication results from a trusted **OpenID Provider**. To remain secure, the RP must establish clear **issuer/client/redirect trust**, use appropriate flows like **Authorization Code + PKCE**, strictly verify **state, nonce, ID token, issuer, audience, signature, and expiration**, and link accounts via **issuer + sub** rather than plain email.

Across the **Joiner–Mover–Leaver** lifecycle, OIDC/SSO handles authentication, while **HRIS/identity proofing** establishes subjects and business relationships, **SCIM/APIs/controlled JIT** manage accounts, **RBAC/ABAC** decide permissions, and **auditing and reconciliation** verify enforcement. When users change roles or depart, **entitlements, local accounts, tokens, and sessions** must be addressed within actual capabilities; **IdP logout or disablement does not automatically prove all applications lost access**. Service identities and workload federation require dedicated issuer/audience/subject rules, owners, and lifecycles.
