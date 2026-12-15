# OpenID Connect (OIDC) – Identity Authentication on Top of OAuth 2.0

## Learning Objectives

After this lesson, learners can:

- Explain what **OpenID Connect (OIDC)** is, why an authentication protocol on top of OAuth 2.0 is needed, and how OIDC differs from **OAuth authorization**, **SSO**, **federation**, **identity proofing**, and **account provisioning**.
- Identify the roles **End User, OpenID Provider (OP), Relying Party (RP), Authorization Server, OAuth Client, and Resource Server**; understand the trust boundaries among them.
- Describe **Authorization Code Flow + PKCE** along with **`state`, `nonce`, `code_verifier`, redirect URI, authorization code, ID token, and access token**.
- Distinguish **ID token, access token, refresh token, OP session, and RP session**; know how to verify core claims before establishing a session.
- Properly use **scopes, claims, UserInfo Endpoint, Discovery, and JSON Web Key Set (JWKS)**; understand attribute provenance and freshness.
- Describe OIDC integration in Java/Spring Security applications using appropriate libraries rather than writing custom protocol verifiers.
- Connect OIDC with **Joiner–Mover–Leaver (JML)**, **IdP/SSO, SCIM, RBAC/ABAC, service accounts, auditing, reconciliation**, and reducing **residual access**.

## 1. What Is OpenID Connect and What Problem Does It Solve?

**OpenID Connect (OIDC)** is an **identity authentication layer** built on **OAuth 2.0**. OIDC gives applications a way to verify that **a user has been authenticated by a trusted identity provider**, while receiving standardized information about the user.

Consider an internal reporting application. If the application manages passwords itself, the enterprise must operate multiple account databases, reset flows, MFA, and account locking when employees leave. With OIDC, the application can delegate **user authentication** to an **Identity Provider (IdP)**, validate the result, and create an application session under its own policy.

OIDC is commonly used for:

- Logging into web applications, enterprise apps, and SaaS.
- Mobile app login using suitable OAuth/OIDC flows.
- Integrating **Single Sign-On (SSO)** across multiple applications with one IdP.
- Federation between an application-owning organization and a partner IdP.
- Evaluating authentication level/freshness when **step-up authentication** is needed.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, OIDC connects **identities verified and created during Joiner** to login activity; however, **Mover** still requires modifying/revoking permissions and **Leaver** must terminate access paths, including live application sessions or tokens. OIDC does not handle all of those tasks automatically.

### 1.1. Why Is OAuth 2.0 Alone Insufficient for Identity Authentication?

OAuth 2.0 was designed primarily to **authorize a client to access resources** on behalf of a subject or under the client's own permissions. An OAuth outcome with an **access token** does not by itself tell an application in a standardized way **who logged in** and what proof of user authentication exists.

If an application arbitrarily treats any access token as login evidence, it may:

- Confuse **audience**, accepting tokens issued for another API or client.
- Misidentify the user from an inconsistently defined data field.
- Skip checks on authentication timestamp and context.
- Confuse API access permission with permission to establish a login session.

OIDC adds the **ID token**, requires the **`openid` scope**, defines validation rules, and provides mechanisms to retrieve subject claims so RPs can perform interoperable authentication across systems.

**Remember:** OAuth primarily answers *what the client is allowed to access*; OIDC adds the answer to *who the user authenticated by the OP is*. The two questions are related, not identical.

## 2. Architecture and Core Roles

| Role | Responsibility | Enterprise Example |
| --- | --- | --- |
| **End User** | Person using the application and being authenticated | Employee, contractor |
| **OpenID Provider (OP)** | Authenticates users, issues ID tokens, and serves OIDC information | Enterprise IdP |
| **Relying Party (RP)** | Application relying on authentication outcomes provided by the OP | Reporting portal, SaaS app |
| **OAuth Client** | Component initiating authorization requests and exchanging tokens | Web backend, mobile app |
| **Authorization Server** | Provides authorization/token endpoints | Usually co-located on the OP platform |
| **Resource Server** | API verifying access tokens and enforcing authorization | Invoices API, Documents API |
| **HRIS / Contract Source** | Confirms employment relationship, manager, effective date | HR system |
| **IGA / Identity Registry** | Identity governance, account linking, approvals, and entitlement lifecycle | JML orchestrator |

**OP** and **RP** are the two central roles in OIDC. One system may simultaneously hold multiple roles, but across every trust path it must be clear **who issues tokens**, **who receives them**, **who validates them**, and **who decides authorization**.

### 2.1. Trust Boundaries

- **User ↔ OP:** passwords, passkeys, MFA, recovery, and authentication policies are the OP's responsibility.
- **RP ↔ OP:** configuration of issuer, client ID, redirect URI, endpoints, and public keys used to verify results.
- **RP ↔ application/API:** user sessions, access tokens intended for APIs, and resource-level permission checks.
- **HRIS/IGA ↔ OP/application:** source data, JML status, accounts, and roles; OIDC **does not** process these automatically.
- **Application ↔ approval source:** RBAC/ABAC, SoD, and approvals determine actual permissions, separate from authentication.

### 2.2. System Diagram

~~~mermaid
flowchart LR
    HR["HRIS / contracts"] --> IGA["Identity Registry / IGA"]
    IGA -->|"Create, update, disable"| OP["OpenID Provider / IdP"]
    IGA -->|"SCIM / API / entitlements"| RP["Relying Party"]
    U["User"] -->|"Access"| RP
    RP -->|"OIDC authorization request"| OP
    OP -->|"Login / MFA"| U
    OP -->|"Authorization code, ID token per flow"| RP
    RP -->|"Audience-matched access token"| API["Resource Server"]
    RP --> AUD["Audit / session events"]
    API --> AUD
    IGA --> REC["Reconciliation"]
    AUD --> REC
~~~

Arrows depict **logical relationships**: the authorization code travels through the browser in the appropriate flow; exchanging the code for tokens typically uses a protected token endpoint channel. Secrets or tokens must not be sent over arbitrary channels merely because an arrow connects two components in a diagram.

## 3. How OIDC Differs from OAuth, SSO, Federation, and Provisioning

| Concept | Core Question | Role in Architecture |
| --- | --- | --- |
| **OAuth 2.0** | How is a client authorized to access resources? | Authorization and access tokens |
| **OIDC** | How does an RP authenticate a user via an OP? | ID token, claims, authentication protocol |
| **SSO** | Can a user leverage an IdP login state across multiple RPs? | Cross-app login experience, typically using OIDC/SAML |
| **Federation** | By what mechanism can an org/app trust another identity source? | Trust agreement, issuer/claims, assurance, and accountability |
| **Identity proofing** | How reliably is the identity in the record established? | Workflow prior to or outside an OIDC session |
| **Provisioning** | Where are users/groups/roles created and revoked? | SCIM, API, controlled JIT, or manual |
| **Authorization** | What may the user do on a specific resource? | RBAC, ABAC, approval, SoD, and API policies |
| **Reconciliation** | Do actual entitlements/accounts match policy? | Desired vs. observed comparison, detecting residual access |

Example: an employee may **successfully authenticate via OIDC** into a finance application yet have no permission to view an invoice because RBAC/ABAC denies it. Conversely, a separated employee might retain an **old application session** even if the IdP no longer allows new logins; therefore, Leaver cannot rely solely on a disabled user flag at the OP.

## 4. Protocol Concepts to Know

| Term | Meaning |
| --- | --- |
| **Issuer (`iss`)** | Identifier of the OP; tokens and metadata must match the configured trust domain |
| **Client ID** | Identifier of the OAuth/OIDC client at the OP |
| **Redirect URI** | Address to which the OP returns the user to the RP with authorization results |
| **Authorization Endpoint** | Entry point initiating login/authorization requests |
| **Token Endpoint** | Endpoint where the client exchanges an authorization code for tokens |
| **Authorization Code** | Short-lived code exchanged for tokens according to the flow |
| **PKCE** | Mechanism requiring the code exchanger to prove possession of the matching `code_verifier` |
| **State** | Value tying the response to the initial request, helping prevent login CSRF/mix-up |
| **Nonce** | Value bound to the ID token to prevent misuse of authentication results |
| **Scope** | Requested scope; **`openid`** is the scope activating OIDC |
| **Claim** | Attribute asserted by the OP about a token or subject |
| **ID Token** | Structured, verifiable authentication result intended for the RP |
| **Access Token** | Authorization credential for calling a Resource Server for its intended purpose |
| **Refresh Token** | Credential to request new tokens when permitted |
| **JWKS** | Public key set used to verify signatures per OP configuration |
| **UserInfo Endpoint** | API for retrieving user claims using an appropriate access token and granted scopes |

Not every system provides all optional features; metadata and agreements with the OP must be verified. Endpoint names, algorithms, or client authentication methods should not be guessed from an untrusted URL.

## 5. Authorization Code Flow + PKCE

This is the key OIDC flow for many modern applications. **The RP does not directly receive a verified identity from the redirect alone**: it must process the request, exchange the code, and validate the ID token according to the protocol.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Browser as Browser
    participant RP as RP / OIDC Client
    participant OP as OpenID Provider

    User->>RP: Open application
    RP->>RP: Generate state, nonce, code_verifier
    RP-->>Browser: Redirect to OP with code_challenge
    Browser->>OP: Authorization request with scope=openid
    OP->>User: Authenticate and MFA if needed
    User-->>OP: Complete login
    OP-->>Browser: Redirect back to RP with code + state
    Browser->>RP: Deliver code and state
    RP->>RP: Validate state and transaction
    RP->>OP: Token request: code + code_verifier
    OP-->>RP: ID token and tokens per scope
    RP->>RP: Validate ID token, issuer, audience, nonce
    RP-->>User: Establish secure RP session
~~~

### 5.1. Step 1 – Preparing the Request

The RP generates **random, unpredictable** values bound to the login transaction:

- **`state`:** stored on the trusted RP side and matched upon callback, preventing a response from being grafted onto another request.
- **`nonce`:** if sent in the request, the RP checks the `nonce` claim in the ID token. In Authorization Code Flow, `nonce` may be optional per OIDC Core, but it is a valuable safeguard when designed appropriately.
- **`code_verifier`:** secret of the PKCE transaction, never sent in the authorization request.
- **`code_challenge`:** value derived from the verifier, typically using **`S256`**, sent to the OP.
- **`redirect_uri`:** must belong to the registered list; never accept arbitrary user-supplied redirects.
- **`scope`:** must include **`openid`**, optionally adding `profile`/`email` as needed.

### 5.2. Step 2 – User Authenticated by the OP

The OP decides whether to reuse an existing SSO session or require login/MFA. The RP may specify **freshness or assurance** requirements through mechanisms supported by the OP.

**An RP must not infer that MFA occurred merely because an authorization request completed.** When policy mandates specific conditions, the application must verify demonstrable outcomes.

### 5.3. Step 3 – Receiving the Authorization Code

The OP redirects the browser to the redirect URI with **`code`** and **`state`**. The RP verifies `state` before using the code; the code is short-lived and should typically be single-use.

**Never take a newly received code and immediately create a session while skipping token exchange and ID token validation.**

### 5.4. Step 4 – Exchanging the Code for Tokens

The client sends `code`, redirect URI, and `code_verifier` to the token endpoint; confidential clients may also need to authenticate via an appropriate mechanism. The OP validates the code and PKCE, then returns tokens.

**PKCE reduces the risk of someone else exchanging an intercepted authorization code**, but it does not replace TLS, `state`, redirect URI allowlists, client authentication, issuer validation, or session management.

### 5.5. Step 5 – Validating the ID Token and Establishing a Session

The RP validates the token, determines the subject, links to the right account, and creates an application session with a protected cookie/session. The application **still must enforce authorization checks** for each business action when calling APIs.

## 6. Authorization Request and Token Examples

### 6.1. Illustrative Session-Opening Request

~~~text
GET https://idp.example.com/authorize
  ?response_type=code
  &client_id=hr-portal
  &redirect_uri=https%3A%2F%2Fportal.example.com%2Flogin%2Fcallback
  &scope=openid%20profile%20email
  &state=OPAQUE_RANDOM_SERVER_STATE
  &nonce=OPAQUE_RANDOM_SERVER_NONCE
  &code_challenge=BASE64URL_SHA256_OF_VERIFIER
  &code_challenge_method=S256
~~~

This is a **structural illustration**, not a configured URL ready to execute. Values for `state`, `nonce`, and `verifier/challenge` must be generated and verified securely per session/transaction; endpoints and client IDs must originate from a trusted OP.

### 6.2. Illustrative ID Token Payload

~~~json
{
  "iss": "https://idp.example.com",
  "sub": "subject-1042",
  "aud": "hr-portal",
  "exp": 1795500000,
  "iat": 1795496400,
  "nonce": "OPAQUE_RANDOM_SERVER_NONCE",
  "auth_time": 1795496380,
  "acr": "urn:example:assurance:workforce",
  "email": "user@example.com",
  "email_verified": true
}
~~~

The data above is merely an **illustrative payload**. A real ID token must **have its signature and protocol conditions verified**; readable content from a JWT is not proof of validity. Timestamps and ACR values are illustrative only and do not certify a specific AAL or OP.

### 6.3. User Subject Key

The **`iss` + `sub`** pair is the essential basis for an RP to identify a subject within an OP's scope. Do not use email as the default stable identifier: email addresses can change, be reassigned, or have differing verification policies across OPs.

If the same person logs into two different RPs and the OP uses **pairwise subjects**, the RPs may see different `sub` values. Thus, never assume accounts can be merged across multiple RPs using `sub` alone or by name/email alone.

## 7. ID Token, Access Token, Refresh Token, and Session

### 7.1. Role Comparison

| Artifact | Purpose | Where Used | Notes |
| --- | --- | --- | --- |
| **ID token** | Tells the RP the user authentication outcome | RP/client | Verify `iss`, `aud`, signature, `exp`, `nonce`, and related conditions |
| **Access token** | Call APIs within granted scope | Resource Server | Verify audience, scope/permissions, token lifetime, appropriate issuer/format |
| **Refresh token** | Request new tokens per OP policy | Client/token endpoint | Sensitive credential requiring proper storage/revocation/rotation |
| **RP session** | Maintain login state at the application | RP and cookie/session store | Has its own TTL and logout, independent of ID token |
| **OP session** | Maintain login state at the IdP | OP | May support SSO across multiple RPs |
| **SCIM user/account** | User record in the application | Target application | Account status is not identical to every session/token |

### 7.2. An ID Token Is Not an Access Token

An API application **must not accept an RP-intended ID token as an access token**. An ID token's audience is typically the OIDC client, whereas an access token must target an authorized Resource Server.

An access token can be a **JWT or an opaque token**, depending on the OP and API contract. Do not assume a JWT can always be decoded to obtain all permissions, or that having a `sub` field makes a token usable at any endpoint.

### 7.3. ID Token Expiration and Session Expiration Differ

An ID token may expire after a short period while the RP maintains a local session per policy. Conversely, an RP may proactively terminate a session even if the token has not expired. Never treat the **ID token's `exp`** as the sole clock for the entire SSO experience.

### 7.4. Refresh Tokens and Residual Risk

A refresh token lets a client acquire new access tokens. If leaked or left unrevoked on Leaver, it can sustain an access path. **Storage, audience/scope, expiration, rotation, revocation, and session/client binding** must be controlled according to OP capabilities.

Do not write raw refresh tokens, access tokens, or ID tokens into logs, emails, tickets, or unprotected URLs.

## 8. ID Token Validation: Mandatory Steps

**The RP must validate the ID token using a trusted OIDC library**, matching the protocol profile and OP configuration, before establishing a session or trusting any claim.

### 8.1. Validation Checklist

| Check | Purpose | Failure if Skipped |
| --- | --- | --- |
| **Issuer (`iss`)** | Token must be issued by the right trusted OP | Wrong IdP/tenant trusted |
| **Audience (`aud`)** | Is this RP the intended recipient of the token? | Token from another client replayed |
| **Authorized Party (`azp`), when applicable** | Verify the authorized client in certain multi-audience cases | Real receiving client indistinguishable |
| **Signature/algorithm** | Verify token is untampered and signed by valid OP | Forged JWT accepted |
| **Key and `kid`** | Select valid key from the right OP's JWKS | Key used from attacker-specified source |
| **Expiration (`exp`)** | Token is still within lifetime | Expired evidence accepted |
| **Issued At (`iat`)** | Issuance timestamp is reasonable | Token with anomalous timestamp accepted |
| **Nonce, if sent in request** | Bind ID token to authorization transaction | Token grafted onto another request |
| **`auth_time`, if required by policy** | Check freshness of authentication | Overly stale evidence used for sensitive action |
| **`acr`/`amr`, if required by policy** | Evaluate assurance/method per OP contract | Unclear label blindly trusted |
| **Subject (`sub`)** | Identify the subject asserted by the OP | Wrong account linked |
| **Flow and session binding** | Response belongs to the right request/`state`/redirect | Login CSRF or session swapping |

Certain checks such as **`at_hash` and `c_hash`** belong to specific flows/cases; neither apply nor skip them mechanically. An appropriate library must understand the profile in use and its associated requirements.

### 8.2. Do Not Simply Decode a JWT and Log the User In

**Unsafe** pseudocode:

~~~text
claims = base64UrlDecode(idToken.payload)
username = claims.email
session.login(username)
~~~

It skips signature, issuer, audience, expiration, and account linking. A readable JWT payload **does not mean it is verified**; the signature must be verified using trusted keys, never fetching keys from arbitrary sources.

### 8.3. Callback Handling Pseudocode

~~~text
onOidcCallback(request, session):
    transaction = loadPendingTransaction(session)

    require request.state == transaction.expectedState
    require request.code exists

    tokenResponse = oauthClient.exchangeCode(
        trustedTokenEndpoint(transaction.issuer),
        request.code,
        transaction.codeVerifier,
        registeredRedirectUri(transaction.clientId)
    )

    identity = oidcLibrary.validateIdToken(
        tokenResponse.idToken,
        expectedIssuer = transaction.issuer,
        expectedAudience = transaction.clientId,
        expectedNonce = transaction.nonce
    )

    require identity.assuranceAndFreshnessSatisfyPolicy()
    link = loadVerifiedIdentityLink(identity.issuer, identity.subject)
    require link is valid or approvedFirstLoginFlow(link)

    require currentLifecycleAndApplicationPolicyAllowsLogin(link)

    establishProtectedApplicationSession(link)
    auditLoginWithoutWritingTokens()
~~~

This is **pseudocode**, not a real library API. Session concurrency, transport errors, timestamps, token replay, and multi-issuer handling must be addressed according to architecture. Writing custom OIDC/JWT validators instead of using maintained libraries is strongly discouraged.

## 9. Scopes and Claims in OpenID Connect

**Scope** expresses groups of information/permissions the client requests. A **claim** is an attribute emitted by the OP in an ID token or UserInfo response.

| Common Standard Scope | General Meaning |
| --- | --- |
| **`openid`** | Requests OIDC authentication; required for OIDC flows |
| **`profile`** | Requests profile info such as `name`, `preferred_username` (when available/permitted) |
| **`email`** | Requests `email` and `email_verified` when supported/granted |
| **`address`** | Requests address information under the corresponding schema |
| **`phone`** | Requests phone number and verification status when available |
| **`offline_access`** | Relates to requesting refresh token capability under OP-permitted conditions |

**Requesting a scope does not guarantee the OP will return every claim**, as that also depends on configuration, consent, available data, and policy.

### 9.1. Core and Optional Claims

- **`iss`, `sub`, `aud`, `exp`, `iat`:** essential in ID tokens.
- **`auth_time`:** needed when evaluating freshness or under relevant OIDC requirements.
- **`nonce`:** used when a nonce was sent or required by the flow.
- **`acr`, `amr`:** can serve context/assurance evaluation if agreed between OP and RP.
- **`name`, `preferred_username`, `email`, `email_verified`:** useful for display, contact, or account metadata.
- **`groups`, `roles`, `department`:** typically custom enterprise claims; not mandatory role schemas across all OPs.

**`email_verified` is not proof that a user is currently employed.** It generally reflects that the OP verified control over an email address under its own mechanism, and does not prove employment status, contract validity, or permission to read internal data.

### 9.2. Claim Mapping and Authorization

A `department` claim might come from HRIS synced to the OP. Yet if an employee has become a **Mover**, an old token may still carry the previous department. For sensitive permissions, the RP should check appropriate current data/policies rather than relying indefinitely on old claims.

Pseudocode example:

~~~text
ALLOW invoice.read IF
    identity.lifecycleStatus == ACTIVE
    AND identity.accountLinkVerified
    AND subject.hasApprovedRole("FinanceReader")
    AND subject.department == resource.ownerDepartment
    AND session.assuranceSatisfies(requiredAssurance)
ELSE DENY
~~~

This is not OIDC syntax. **RBAC/ABAC decides permissions**, while OIDC provides authentication evidence and optionally some input attributes.

## 10. UserInfo Endpoint

The **UserInfo Endpoint** is an OP endpoint that returns claims about the end user when called by the client with an **appropriate access token** and granted scopes.

### 10.1. Illustrative Flow

~~~text
Client has completed OIDC login
        |
        v
Holds access token issued for UserInfo
        |
        v
GET UserInfo Endpoint with Bearer access token
        |
        v
Receives claims, containing "sub"
        |
        v
Verify UserInfo.sub == ID token.sub
        |
        v
Use claims per policy and approved purpose
~~~

**The RP must verify that `sub` returned by UserInfo matches `sub` in the ID token** to prevent attaching another user's attributes to the authenticated session. If the UserInfo response is a signed or encrypted JWT per configuration, validate it using the corresponding mechanism.

### 10.2. UserInfo Does Not Replace HRIS Sources

An OP may return `email`, `name`, or `department`. That does not make UserInfo the **authoritative source of employment relationships**. Joiner/Leaver status, sponsor, contract end date, data entitlements, and exceptions still require authoritative sources or IGA policies.

Do not design internal APIs to accept UserInfo details from a browser and trust them as verified attributes without checking source and transaction.

## 11. Discovery, Metadata, and JWKS

OIDC Discovery lets an RP learn OP metadata without manually configuring every endpoint. Typically, the RP reads a **well-known OpenID Provider configuration** document from a trusted issuer.

### 11.1. Abbreviated Metadata Example

~~~json
{
  "issuer": "https://idp.example.com",
  "authorization_endpoint": "https://idp.example.com/authorize",
  "token_endpoint": "https://idp.example.com/token",
  "userinfo_endpoint": "https://idp.example.com/userinfo",
  "jwks_uri": "https://idp.example.com/keys",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public", "pairwise"],
  "id_token_signing_alg_values_supported": ["RS256"]
}
~~~

This is **illustrative JSON**, not mandatory metadata for a specific provider. The application must verify that **`issuer` in metadata matches the configured issuer** and only trust endpoints/keys from an established trust source.

### 11.2. JWKS and Key Rotation

An OP can publish public keys in a **JSON Web Key Set (JWKS)**. The RP selects the matching key by ID/algorithm in the OP's context, then uses it to verify the ID token signature.

- Never fetch JWKS from an arbitrary URL supplied in an untrusted token or request.
- Never accept out-of-policy algorithms or unsigned algorithms when a token requires authentication.
- Refresh/cache JWKS cleanly when the OP rotates keys, without skipping verification when a key is not yet found.
- Never use OP-A's keys/secrets to verify OP-B's tokens.
- Monitor issuer, signature, `kid`, and key rotation errors to catch misconfigurations.

**A valid JWKS only proves how to verify signatures from a trusted OP**; it does not mean every claim about group, employment status, or role is automatically trustworthy for granting access.

## 12. SSO, Sessions, and Logout

OIDC is often a component of **SSO**: a user already logged in at the OP can enter another RP without re-entering a password if OP policy allows reusing the existing session.

However, several independent states exist:

1. **OP session:** authentication state at the IdP.
2. **RP session:** local login state at the application.
3. **Access/refresh tokens:** credentials for APIs or acquiring new tokens.
4. **Accounts and entitlements in target systems:** managed by provisioning/governance.

### 12.1. Local Logout Does Not Equal Global Logout

| Mechanism | What Can It Do? | Limitations |
| --- | --- | --- |
| **Local logout at RP** | Terminates one application's session | Does not necessarily terminate the IdP session |
| **RP-Initiated Logout** | RP requests OP to process logout per capability | Depends on OP/RP and configuration |
| **Front-Channel Logout** | Delivers logout notifications via browser | Can be limited by browser/cookie restrictions |
| **Back-Channel Logout** | OP sends logout notification to RP via server channel | RP must verify and apply the notification |
| **Token Revocation** | Revokes OP-supported token types | APIs may still accept self-contained tokens until expiry if not rechecked |
| **SCIM deactivation** | Deactivates account within provider scope | Does not guarantee all local sessions, tokens, and roles are destroyed |

**An RP logout does not delete an account**, and **locking a user at the IdP does not automatically terminate all RP sessions or already-issued access tokens**.

### 12.2. Secure Session Design

- Web application session cookies should use **`Secure`, `HttpOnly`, and `SameSite`** suited to the architecture.
- Cap session TTL by risk level; require reauthentication or step-up where appropriate.
- Protect against CSRF, session fixation, logout CSRF, and backend session management flaws.
- Never place access/refresh tokens in insecure browser storage or logs.
- On Mover/Leaver, consider invalidating sessions, updating role caches, and blocking sensitive transactions per policy.
- If a system cannot revoke immediately, explicitly document the **remaining exposure window** and compensating controls.

## 13. Account Linking and First-Time Login

An RP must determine **which identity/account in the application corresponds to the user from the OP**. This is a separate problem from whether a token has a valid signature.

### 13.1. Linking by `issuer` + `subject`

~~~text
External identity:
  issuer  = https://idp.example.com
  subject = subject-1042

Internal mapping:
  identityId      = person-1042
  rpAccountId     = erp-user-718
  linkStatus      = VERIFIED
  linkedByPolicy  = account-linking-v3
~~~

**Never link accounts solely by email, display name, or `sub` without `issuer`.** Emails can change or be reused; different OPs can issue identical `sub` values; pairwise `sub` values can differ across RPs.

### 13.2. What If No Account Exists in the Application Yet?

Options depend on policy:

- **Pre-provision:** IGA/SCIM already created the account; the RP looks up the mapping and allows login.
- **JIT provisioning:** RP creates the account on first login if issuer/`sub`/business conditions are satisfied.
- **Manual review:** Required to handle ambiguous links, contractors without sponsors, or insufficient evidence.
- **Deny:** Do not create an account or grant access when no basis exists.

**JIT provisioning is an RP implementation feature**, not an automatic mandate of OIDC Core. When creating via JIT, enforce an owner, minimal privileges, tenant scope, expiration date, and Leaver capability.

### 13.3. Takeover Risk When Using Email

Employee A leaves and their email is reassigned to B. If an application looks up accounts by email, B could take over A's data access or roles. Maintain a stable `identityId` and an **`issuer + sub → account`** mapping; rehires may only reuse accounts through a subject verification workflow.

## 14. Relationship to Joiner–Mover–Leaver

### 14.1. Joiner: From HR Record to First OIDC Session

A proper Joiner workflow typically includes:

1. HRIS/contract confirms the start event and **`effectiveAt`**.
2. Identity proofing establishes sufficient trust in the subject.
3. IAM/IGA creates `identityId` and links it to the source record.
4. IdP creates/activates the account and registers MFA/passkey securely.
5. RP is configured to trust the OP; accounts are pre-created via SCIM/API or controlled JIT.
6. RBAC/ABAC computes entitlements based on role, employment relationship, approvals, and SoD.
7. Reconciliation checks actual accounts and groups/entitlements.
8. When the user logs in, the RP verifies the ID token, account link, and current access policy.

A user who **successfully completes OIDC login** may still be denied by the ERP because the Reader role has not yet been provisioned. That is a **provisioning** issue to resolve, not a reason to self-grant admin roles.

### 14.2. Mover: Tokens and Roles Can Go Stale

When an employee moves from Support to Finance:

- HRIS updates department/manager/job and effective date.
- IGA recomputes desired access, removes Support permissions, and grants Finance per approval.
- IdP/SCIM updates groups/attributes/accounts in integrated systems.
- **Old ID tokens/access tokens may still carry pre-Mover claims** until expiration or replacement.
- The RP might hold cached roles in a local session.
- Sensitive applications must check current permissions and handle sessions/tokens when needed.
- Reconciliation detects **`EXTRA_ACCESS`** if old roles were not removed.

**Step-up strengthens authentication, not turns old roles into valid permissions.**

### 14.3. Leaver: Blocking Live Access Paths Too

When an employment relationship ends:

1. Authoritative source emits the Leaver event.
2. IdP blocks new authentication and adjusts credentials/accounts per policy.
3. SCIM/API disables accounts or removes entitlements across applications.
4. RPs and APIs handle sessions, refresh tokens, access tokens, role caches, and standalone channels as supported.
5. IAM reconciles and stores revocation evidence; failures must have an owner and deadline.

**IdP disabled does not mean every RP session or issued token is immediately invalidated.** These access paths must be evaluated and handled during offboarding.

### 14.4. Rehire and Multiple Employment Relationships

Someone leaves legal entity A while retaining a valid contract at B. Never default to using A's `TERMINATED` flag to wipe all permissions tied to B. Identity and authorization models must account for **employment relationships** and resource scopes.

Rehires may reuse an internal identity per policy, but authenticators, account linking, and a **fresh entitlement set** must be reviewed, avoiding restoration of old roles or refresh tokens.

## 15. RBAC/ABAC and Assurance Levels from OIDC

OIDC supplies **authentication evidence** and can supply claims as inputs. **RBAC/ABAC** is the authorization decision layer.

### 15.1. Clear Separation of Responsibilities

| Component | Responsibility |
| --- | --- |
| **OIDC/IdP** | Who just authenticated, and by what method/context if claims exist |
| **HRIS/IGA** | Which identity still holds an active work relationship, valid roles, and approvals |
| **RBAC** | Which roles are assigned and what permissions they contain |
| **ABAC** | Conditions on attributes, resources, actions, and context |
| **Application/API** | Final permission check before every sensitive action |
| **Reconciliation** | Comparing desired permissions against observed permissions across systems |

If an RP relies on group/role claims from an IdP, it must verify issuer, claim source, mapping policy version, and freshness. **OIDC does not require all OPs to emit the same group/role format.**

### 15.2. Step-Up via OIDC

Certain parameters and claims help an application request **fresher authentication or higher assurance**:

- **`auth_time`:** authentication timestamp to check freshness.
- **`acr`:** authentication context/assurance level asserted by the OP; values agreed between OP and RP.
- **`amr`:** authentication methods used per contract.
- **`max_age`:** requested maximum authentication age.
- **`prompt=login`:** asks the OP to reauthenticate the user.
- **`acr_values`:** assurance values requested by the client, not guaranteed outcomes.

**Reauthentication does not always equal higher assurance**, and **`acr_values` is only a request**. The application must verify the actual ID token/result before acting. After step-up, **roles and JML status must still be re-evaluated**, as permissions could have changed during authentication.

## 16. Integrating with Java/Spring Security Applications

In Java applications, use a **maintained OIDC/OAuth library** to perform Discovery, Authorization Code Flow, PKCE per configuration, token validation, and login management. Do not write JWT parsers, redirect handlers, and key rotation from scratch.

### 16.1. Illustrative Spring Boot Configuration

**Illustrative configuration example for a server-side web OIDC client**:

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          enterprise:
            provider: enterprise
            client-id: illustrative-client-id
            client-secret: managed-outside-source-code
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
              - email
        provider:
          enterprise:
            issuer-uri: https://idp.example.com
~~~

**Do not use this illustrative `client-secret` in production.** Real secrets must come from protected secret configuration and never be committed to Git. When using a **public client**, configure the client model and PKCE properly for the platform; never pretend a public client has a confidential secret.

Spring Security can use `issuer-uri` for Discovery and ID token validation via framework-supported mechanisms. Policies, endpoint authorization, session security, logout, and proper role mapping still must be configured. **Do not assume the entire security configuration is complete from this YAML snippet alone.**

### 16.2. Illustrative SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class WebSecurityConfig {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .requestMatchers("/admin/**").hasAuthority("APP_ADMIN")
                .anyRequest().authenticated()
            )
            .oauth2Login(Customizer.withDefaults());

        return http.build();
    }
}
~~~

This is an **explanatory pattern**, not a complete application. The **`APP_ADMIN`** authority must be determined by a trusted mapping/authorization mechanism from IAM/IGA or application policy; this snippet does not automatically map group claims into that authority.

A real application must also define sessions, CSRF, exception handling, logout, account lifecycle, step-up, and Resource Server protection if it exposes APIs. **Do not globally disable CSRF just to make login work**.

### 16.3. Business Authorization Checks

Even after framework authentication succeeds, services executing sensitive operations must check **correct identity, account status, role/entitlement, resource, and current policy**.

For example, an invoice-viewing API must verify that the invoice belongs to the department approved for the user; merely checking that the user completed OIDC login is insufficient to read all invoices.

### 16.4. SPA, Mobile, and Backend-for-Frontend

- **Server-rendered web/BFF:** backend handles OIDC and holds tokens server-side; browser uses a protected session cookie.
- **Single-page application:** typically a public client using Authorization Code + PKCE; token storage and browser defenses require careful assessment.
- **Mobile/native:** use an external browser or system authorization agent and registered redirects, avoiding embedded webviews that collect passwords.
- **Backend API:** use a Resource Server to validate access tokens by issuer/audience/scope, rather than substituting RP login cookies without control.

Do not apply the exact same secret/session strategy to every client type. **PKCE and client authentication serve different goals**; configuration must match public vs. confidential clients.

## 17. Common Security Mistakes

| Risk | Cause | Control |
| --- | --- | --- |
| **Accepting tokens from unknown issuer** | RP lacks an issuer allowlist | Verify `iss` and Discovery from trusted OP |
| **Wrong audience** | Reusing a token intended for another client/API | Verify `aud`, and `azp` when applicable |
| **Skipping JWT signature** | Only decoding payload | Validation library with the right OP's JWKS |
| **Trusting attacker-specified algorithm** | Accepting any `alg` | Algorithm allowlist, forbid unsigned configurations outside profile |
| **Login CSRF/session swapping** | Missing `state` and transaction binding | `state`, protected cookies, and bound sessions |
| **Authorization code interception** | Code stolen and exchanged for tokens | PKCE S256, TLS, protected redirects |
| **Open redirect** | Callback accepts arbitrary URLs | Exact redirect allowlist |
| **Broken nonce/replay checks** | Token grafted onto another login attempt | `nonce` when used, check `state`/session/TTL |
| **Multi-OP mix-up** | RP does not know which issuer a response belongs to | Bind issuer to transaction, match OP |
| **Account takeover via email** | Account linking relies solely on email | `issuer+sub` pair and verification workflow |
| **Stale role claims** | Using old tokens after Mover | Check current policy, refresh/revoke sessions |
| **Residual access after Leaver** | Disabling only IdP, forgetting SaaS/local accounts | SCIM/API, session/token revocation, reconciliation |
| **Leaked refresh tokens** | Stored in logs/insecure browser storage | Secret storage, rotation/revocation, and TTL |
| **Unbounded UserInfo** | RP fetches/logs excessive personal data | Minimal scopes, privacy, and retention limits |
| **Weak MFA recovery** | Attacker hijacks IdP account via recovery | Recovery proofing, MFA/phishing resistance, auditing |
| **Shadow OIDC clients** | Ownerless clients/trusts, outdated configurations | Inventory, reviews, decommission unused clients |

### 17.1. Do Not Trust Claims Supplied by Frontend

A client can send JSON claiming its email or role is admin; the backend must never use that data as evidence. Always verify **authenticated tokens or sessions** and authorization from trusted sources.

### 17.2. Do Not Write Tokens into Logs

A signed JWT (JWS) **does not mean its payload is encrypted**; payloads can be read by anyone holding the token. Never put ID/access/refresh tokens, authorization codes, `code_verifier`, client secrets, private keys, or session cookies into logs, exceptions, URLs, or tickets.

## 18. Auditing, Monitoring, and Reconciliation

An IAM/OIDC system must trace **who logged in, via which OP, into which RP, via which account link, with what permissions, and where access was revoked**.

### 18.1. Evidence Categories to Retain

| Category | Example Fields | Purpose |
| --- | --- | --- |
| **Trust/client config** | Issuer, `clientId`, config version, owner | Which OPs the RP trusted |
| **Authorization transaction** | Correlation ID, start time, callback outcome | Diagnose login/CSRF/mix-up issues |
| **Authentication** | Subject reference, method context, `auth_time`, result | Login outcome without storing raw tokens |
| **Account linking** | `identityId`, RP `accountId`, `issuer+sub` reference | Explain how the subject was linked |
| **Authorization** | Role/entitlement, policy version, resource, decision | Why access was permitted |
| **JML event** | HRIS source, `relationshipId`, `effectiveAt`, version | Relevant business status |
| **Provisioning** | SCIM/API task, target account, execution result | Which permissions were granted/removed |
| **Session/token** | Session ID ref, revoke/logout result | Whether access paths remain |
| **Reconciliation** | Desired vs. observed, `verifiedAt`, exception owner | Detect and remediate residual access |

Log only necessary data, use protected references, apply role-based access to logs, and enforce retention policies. Do not turn logs into password stores or full HR dossiers.

### 18.2. Operational Metrics

| Metric | Meaning |
| --- | --- |
| OIDC login success/failure by issuer and RP | Federation availability |
| ID token validation failure | Signature, issuer, audience, nonce, expiration errors |
| State/PKCE error count | Transaction errors, client misconfigurations, or tampering risks |
| Account-linking exception | Valid login unable to link to an identity |
| JIT vs. SCIM account mismatch | Accounts/entitlements created out-of-band |
| Claim/role drift after Mover | Tokens or local roles out of sync with new permissions |
| Leaver residual session/entitlement | Access paths remaining after `effectiveAt` |
| Logout propagation coverage | Which RPs support and verify logout |
| Trust/client owner coverage | Clear accountability for OP/RP registrations |
| Token/recovery incident rate | Credential and recovery risks |

Do not evaluate a system solely by login success rate. An RP can **log in cleanly while granting wrong permissions** or failing to revoke roles after Leaver.

## 19. Practical JML Scenarios

### 19.1. Joiner: Able to Log In, Not Yet Authorized

Employee **Minh** starts on 2026-12-01. HRIS records the employment relationship and `effectiveAt`; identity proofing is complete; IdP created the MFA account. The RP runs Authorization Code + PKCE and validates the ID token successfully.

However, the reporting app has not yet received the `Reader` role via SCIM. The RP reports that the account lacks required permissions and opens a remediation ticket; **it does not auto-grant Admin** simply because OIDC login succeeded. IGA fixes provisioning, reconciliation reads back permissions, and Minh then accesses the authorized scope.

### 19.2. Mover: Token Still Carries Old Department

Employee **Lan** moves from Support to Finance. HRIS/IGA updates desired access, yet Lan still holds an RP session carrying Support group/claims from the morning login. The CRM app also still has a local `SupportReader` role.

The system must update/remove the app role, handle the session, or force re-evaluation when risk requires. A new token carrying Finance department **does not prove** CRM removed `SupportReader`. Reconciliation must inspect observed roles, not just the ID token.

### 19.3. Leaver: IdP Locked, RP Session Still Alive

Contractor **An** ends their contract at 18:00. The partner's IdP keeps the account valid for other purposes, so the RP-owning organization must revoke access per contract. If the RP retains a local session and does not check contract status, An can continue calling APIs.

The Leaver workflow must disable/revoke accounts, entitlements, and sessions within the RP's scope; APIs must check current permissions; reconciliation verifies the outcome. **Waiting on the partner IdP to lock the account is not enough.**

### 19.4. Rehire and Reused Email

A former employee returns using the same email, though their prior account was revoked. IAM must verify the subject, evaluate `issuer+sub` linking, decide on new vs. old account per policy, and recompute permissions. Never use a matching email to automatically restore old refresh tokens or roles.

### 19.5. Service Accounts and Workloads

A CI/CD pipeline can use workload federation based on tokens issued by the platform's issuer to request short-lived cloud credentials. This **differs from interactive human OIDC login**: it requires verifying issuer, audience, workload subject/claims, owner, environment, and narrow permissions. When the owner becomes a Mover/Leaver, transfer ownership and review secrets/trusts rather than blindly deleting a production workload.

## 20. OpenID Connect Implementation Checklist

| Question | Expected Evidence |
| --- | --- |
| Are RP, OP, client, and resource server clearly understood? | Trust diagram and owners |
| Is OIDC distinguished from OAuth authorization? | ID token vs. access token used for proper purpose |
| Is there an inventory of allowed OPs/issuers? | Issuer allowlist and client registrations |
| Are redirect URIs strictly registered? | Exact URIs, no open redirects |
| Does the chosen flow match the client type? | Authorization Code + PKCE, client auth when needed |
| Are `state` and `nonce` protected when used? | Transaction binding and callback checks |
| Are ID tokens validated with an appropriate library? | Issuer, `aud`/`azp`, signature, `exp`, `nonce`, and policy |
| Are Discovery/JWKS bound to the issuer? | Trusted metadata, key rotation |
| Are RP sessions and OP sessions distinguished? | TTL, logout, session store, and policy |
| Is using ID tokens as access tokens prevented? | API validates audience-matched access tokens |
| Are scopes and claims minimized? | Data minimization, purpose, and consent |
| Is `UserInfo.sub` compared against `ID token.sub`? | Identity consistency check |
| Is account linking based on `issuer+sub`? | Link records, anti-duplicate/rehire policy |
| Is JIT provisioning bounded? | Approval, sponsor, minimal roles, Leaver support |
| Are role/group claims mapped per contract? | RBAC/ABAC mapping and freshness |
| On Mover, are old permissions removed? | SCIM/API tasks and reconciliation |
| On Leaver, are RP sessions/tokens handled? | Deprovision, revoke, audit/observed state |
| Is step-up enforced for sensitive permissions? | Assurance/freshness policy, permission recheck |
| Are secrets, tokens, and PII protected? | Vault, log access controls, rotation |
| Are multi-OP and ambiguous account linking tested? | Negative tests: issuer mix-up, email reuse |
| Do service accounts have separate owners and lifecycles? | Trust/credential inventory, JML owner transfer |
| Are OIDC KPIs and incident runbooks in place? | Monitoring, audit, reconciliation, escalation |

## 21. Common Misconceptions

1. **“OAuth 2.0 authenticates users on its own.”** OAuth is primarily authorization; OIDC adds identity authentication rules.
2. **“Succeeding at OIDC login means having access to all APIs.”** Authorization must be checked separately.
3. **“An ID token is an access token.”** They have different purposes and audiences.
4. **“If a JWT decodes, it is a valid token.”** Signature, issuer, audience, and token conditions must be verified.
5. **“Requesting a scope guarantees receiving all claims.”** The OP also enforces policies and available data.
6. **“`email_verified` means the employee is ACTIVE.”** Employment status cannot be inferred from it.
7. **“`sub` is unique across all IdPs.”** `issuer+sub` is required; pairwise subjects can vary by RP.
8. **“With PKCE, `state`/`nonce`/redirect validation are unnecessary.”** These measures mitigate distinct risks.
9. **“ID token expiration means the app logs out.”** The RP session has its own lifecycle.
10. **“Locking the IdP immediately kills every SaaS session.”** Logout/deprovisioning and per-target verification are still needed.
11. **“An IdP group claim is the application's final authorization.”** Mapping, local permissions, and ABAC may differ.
12. **“OIDC automatically creates or revokes SaaS accounts.”** Controlled SCIM/API/JIT is required.
13. **“JIT can auto-link by email.”** Prone to account takeover when emails change or are reused.
14. **“Strong MFA can compensate for an unapproved role.”** Step-up does not grant business permissions.
15. **“Workload identities use an employee's OTP.”** Workloads have non-interactive mechanisms and dedicated governance.

## 22. Self-Assessment Questions

1. What problem does OpenID Connect solve that OAuth 2.0 alone does not fully standardize?
2. What do OP and RP do, and how does a Resource Server differ from an RP?
3. What role does the **`openid`** scope play in a login request?
4. Outline Authorization Code Flow + PKCE step-by-step and why `code_verifier` is needed.
5. What different risk classes do `state` and `nonce` mitigate?
6. Which ID token claims/conditions must be verified before establishing a session?
7. Why can't you just decode a JWT and use `email` to log a user in?
8. How do ID tokens, access tokens, refresh tokens, RP sessions, and OP sessions differ?
9. When using UserInfo, why must `sub` match the ID token?
10. What do JWKS and Discovery tell an RP; why must you never use a JWKS specified by an attacker's request?
11. Why is `issuer+sub` a better linking key than email?
12. How does JIT provisioning differ from SCIM provisioning, and what controls are needed?
13. An employee is a Mover, yet an old token still contains the `Support` claim. What IAM controls are needed?
14. On Leaver, why might disabling the IdP fail to block all applications?
15. A Java application using Spring Security succeeds at OIDC login. What authorization and JML controls must still be added?
16. How do ACR/AMR/`auth_time` support step-up, and why can't you trust a request parameter alone?
17. When integrating multiple OPs, what measures prevent issuer mix-up and account takeover?
18. In what ways do service accounts using workload federation differ from human OIDC logins?

## 23. Summary

**OpenID Connect (OIDC)** is an **authentication layer on top of OAuth 2.0** enabling a **Relying Party** to trust an **OpenID Provider's** authentication result via protocol rules and an **ID token**. A secure deployment must establish **issuer/client/redirect trust**, use an appropriate flow such as **Authorization Code + PKCE**, validate **`state`, `nonce` when used, signature, issuer, audience, lifetime, and subject**, protect tokens/sessions, and link accounts using **`issuer + sub`**.

Within the **Joiner–Mover–Leaver** lifecycle, OIDC/SSO serves login, while **HRIS and identity proofing** establish the subject and business relationship, **controlled SCIM/API/JIT** manages accounts, **RBAC/ABAC** decides entitlements, and **auditing/reconciliation** verifies grant–change–revocation outcomes. **Successful login does not imply valid permissions; locking the IdP does not automatically clear all RP sessions/tokens; step-up does not replace removing old permissions.** Managing both human and workload identities by source, owner, effective dates, and factual evidence is fundamental to reducing **orphaned accounts and residual access**.
