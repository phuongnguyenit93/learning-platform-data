# Authorization Server in OAuth and OIDC: Center of Grant Issuance, Token Minting, and Access Lifecycle Management

The **Authorization Server (AS)** is the component in the **OAuth 2.0** ecosystem responsible for processing valid authorization requests and **issuing access tokens to clients** once applicable conditions have been satisfied. Depending on the flow, the AS may need to authenticate users, obtain consent decisions, verify the client, restrict access scopes, manage refresh tokens, and expose endpoints for systems to inspect or revoke tokens.

In **OpenID Connect (OIDC)**, an Authorization Server that supports OIDC acts as an **OpenID Provider (OP)**, adding the capability to issue **ID tokens** and supply user authentication information to a **Relying Party** per the protocol. However, **OAuth is primarily an access authorization protocol**, not automatically equivalent to a login protocol; and **an access token is not an ID token**.

This lesson belongs to the **OAuth and OIDC** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. Under the **Joiner–Mover–Leaver (JML)** model, the AS coordinates with **IdP/SSO, SCIM, RBAC/ABAC, applications, and APIs** to ensure a verified identity can only use legitimate resources and scopes. When a user changes roles or leaves the organization, related permissions, sessions, and tokens must be evaluated and appropriately revoked to limit **residual access**.

**Core idea:** The AS decides **whether to issue a token, to which client, for which resources/scopes, and under what conditions**. Yet whether a token is accepted for a specific action also depends on the **Resource Server** and business policy. Successful token issuance **does not automatically mean all access remains valid throughout the token's lifetime**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **Authorization Server**, **Resource Server**, **Client**, **Resource Owner**, **IdP/OP**, and identity lifecycle governance systems.
2. Describe the Authorization Code flow with **PKCE**, its endpoints, and the checks performed by the AS.
3. Explain the differences among **authorization code, access token, refresh token, ID token**, and **session**.
4. Understand how the AS controls **client registration, redirect URI, scope, audience/resource, consent, policies, and token lifetimes**.
5. Describe the Client Credentials flow for **service accounts/workloads** without confusing it with single-user login.
6. Recognize the roles of **OIDC discovery, JWKS, introspection, revocation**, and the limitations of each mechanism.
7. Analyze attacks involving redirects, codes, tokens, client impersonation, phishing, signing keys, and insecure configurations.
8. Connect the AS to **Joiner–Mover–Leaver, IdP/SSO/SCIM, RBAC/ABAC, MFA, auditing, and residual access remediation**.

## 2. Fundamental Roles in OAuth 2.0

OAuth 2.0 divides responsibilities into logical roles. They can be deployed on separate services or servers; each role does not have to map to a separate physical machine.

| Role | Primary Responsibility | Example |
|---|---|---|
| **Resource Owner** | Entity capable of authorizing access to protected resources | User owning data; in some flows there is no interactive user |
| **Client** | Application requesting access to resources per the OAuth protocol | Web app, mobile app, backend service |
| **Authorization Server (AS)** | Processes authorization requests, authenticates clients when applicable, issues tokens per policy | Organization's OAuth/OIDC service |
| **Resource Server (RS)** | Server/API protecting resources; validates tokens and enforces access permissions | CRM API, reporting API |
| **Identity Provider (IdP) / OP** | Authenticates user identities; OP provides OIDC functionality | Enterprise login platform |
| **IAM/IGA lifecycle** | Manages identities, accounts, JML status, roles, and entitlements | Syncs HR/VMS status, grants/revokes groups and permissions |

### 2.1. Authorization Server vs. Resource Server

The **AS** primarily issues tokens once a valid authorization decision is made. The **RS** receives tokens from clients and decides whether a **specific request** is permitted.

Example: the AS issues an access token with the `reports.read` scope to an application. The RS must still verify **which project the report belongs to, whether the user has permission for that project, whether the token targets the right API, and whether the account remains eligible**. Holding `reports.read` alone does not automatically allow reading reports across all tenants or regions.

### 2.2. How Does an Authorization Server Differ from an IdP?

One product may implement **both an AS and an IdP/OP**, yet conceptually:

- **OAuth AS:** Issues access tokens based on grant type, client, permissions, and policy.
- **IdP:** Authenticates users and governs authentication methods within system capabilities.
- **OIDC OP:** Provides federated authentication built on OAuth, including **ID tokens** and claim-handling rules.

In the **Client Credentials flow**, an AS can issue a token to a **workload client** after authenticating the client and checking policy, **without an interactive user logging in**. Therefore, an AS cannot be defined as “a server that always prompts for a user's password.”

## 3. How the AS Participates in IAM Architecture

~~~mermaid
flowchart LR
    H["HR / VMS<br/>Joiner–Mover–Leaver"] --> I["IAM / IGA<br/>Identity + entitlement"]
    I --> D["IdP / OP<br/>User authentication, MFA"]
    I --> AS["Authorization Server<br/>Grant decision and token issuance"]
    D --> AS
    C["Client<br/>Web / Mobile / Workload"] --> AS
    AS --> C
    C --> R["Resource Server<br/>API + RBAC/ABAC"]
    R --> I
    R --> L["Audit / monitoring"]
    AS --> L
    I --> P["SCIM / API provisioning"]
    P --> R
~~~

Simplified diagram: IdP and AS capabilities may reside in the same platform; entitlement governance may occur via token claims, RS policies, or authorization stores. **SCIM is not an access token issuance protocol**, and the AS is not the sole place deciding every business permission.

**Flows to distinguish:**

1. **Lifecycle:** HR/VMS sources determine whether an individual has a valid relationship; IAM computes target permissions and accounts.
2. **Authentication:** IdP verifies the subject per policy if the flow involves a user.
3. **Authorization grant:** AS confirms client, user/subject, scope, and grant conditions.
4. **Token issuance:** AS mints tokens with appropriate audience/scope/lifetime.
5. **Resource access:** RS validates tokens and enforces permissions on actual requests.
6. **Reconciliation:** IAM/RS/AS log trails, detect ungrounded permissions, and handle Mover/Leaver events.

## 4. Common Authorization Server Endpoints

An AS may expose multiple endpoints depending on standards and product configuration. Not all are always present or open to every client.

| Endpoint | Purpose | Frequent Consumer |
|---|---|---|
| **Authorization endpoint** | Receives authorization requests via user agent in interactive flows, typically handling login/consent and returning codes | Browser, redirect-initiating client |
| **Token endpoint** | Exchanges authorization codes for tokens or issues tokens under other grants | Clients allowed to use the grant |
| **Revocation endpoint** | Enables revoking supported tokens when the client has permission | Clients and governance components per design |
| **Introspection endpoint** | Returns token status/metadata to authorized callers | RS/API gateway or security systems |
| **JWKS endpoint** | Publishes public keys to verify signatures when signed tokens are used | RP, RS, verification components |
| **Authorization Server metadata / OIDC discovery** | Publishes issuer, endpoints, and supported capabilities | Client, RP, RS per trust configuration |
| **UserInfo endpoint (OIDC, if supported)** | Supplies user claims given an appropriate access token | RP/OIDC client |
| **Logout / end-session endpoint (OIDC, optionally supported)** | Supports certain federated session termination flows | RP and browser |

**Note:** JWKS publishes **public keys**; private signing keys must never be exposed. OIDC discovery is **protocol configuration**, not automatic proof that any issuer/tenant may be trusted. **Revocation/introspection endpoints may be optional features, and exact behavior must be verified in the target system.**

## 5. Authorization Code Flow with PKCE: The Standard Flow for User-Facing Apps

In modern web/mobile applications, **Authorization Code flow with PKCE** is a foundational choice. The client redirects the user to the AS via a browser, the AS handles authentication/authorization and returns an **authorization code**, and the client exchanges the code for tokens at the token endpoint in a protected transaction.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant C as Client / RP
    participant A as Authorization Server + OP
    participant R as Resource Server / API

    U->>B: Open app
    B->>C: Request feature
    C-->>B: Redirect to authorization endpoint
    B->>A: client_id, redirect_uri, state, PKCE challenge
    A->>A: Validate client, redirect, policy
    A->>U: Login/MFA or reuse valid session when needed
    U->>A: Complete verification
    A->>A: Evaluate grant, scope, resource, consent when applicable
    A-->>B: Redirect callback containing code + state
    B->>C: Send code + state to callback
    C->>C: Verify state and transaction
    C->>A: Exchange code with code_verifier and client auth when applicable
    A->>A: Validate code, client, PKCE, expiry, and reuse
    A-->>C: Access token and other tokens if eligible
    C->>R: Call API with access token
    R->>R: Validate token + API / resource permissions
    R-->>C: Result within authorized scope
~~~

The diagram depicts a **confidential web client**; flows for **public mobile/browser clients** differ in how tokens are protected and how client authentication is handled. PKCE is valuable for both public and confidential clients; **a `client_secret` must not be considered secret if embedded in mobile or frontend source code**.

### 5.1. Client Initiates the Request

Familiar parameters:

| Parameter | Meaning |
|---|---|
| `response_type=code` | Client requests an authorization code |
| `client_id` | Registered client identifier |
| `redirect_uri` | Callback accepted/registered by the AS |
| `scope` | Scopes the client wishes to request, e.g., `openid reports.read` |
| `state` | Value correlating request and response, helping prevent CSRF and transaction mix-ups per design |
| `code_challenge` | Derived from the PKCE transaction's `code_verifier` |
| `code_challenge_method=S256` | Challenge generation method using SHA-256 |
| `nonce` (OIDC when used) | Binds the ID token to the session/transaction per OIDC |
| `resource` / audience request if supported | Indicates the RS/token recipient the client intends to access |

Example **illustrative URL structure**:

~~~http
GET https://auth.example.test/oauth2/authorize?
  response_type=code
  &client_id=report-portal
  &redirect_uri=https%3A%2F%2Fportal.example.test%2Fcallback
  &scope=openid%20profile%20reports.read
  &state=RANDOM_PER_TRANSACTION_STATE
  &nonce=RANDOM_PER_TRANSACTION_NONCE
  &code_challenge=DERIVED_S256_CHALLENGE
  &code_challenge_method=S256
~~~

This is an example for reading parameters, **not a literal URL to send verbatim**; in real HTTP, parameters belong on a single properly encoded request URL. Values for `state`, `nonce`, and `code_verifier` must be generated randomly and stored securely per transaction. Do not use fixed example strings as real values.

### 5.2. AS Validates Request and User

The AS must confirm the **client is registered**, redirect URI complies with policy, grant type/response type is permitted, requested scopes are valid, and transaction conditions hold. If the flow involves a user, the AS/IdP verifies **whether the account is valid, whether the user is authenticated at the required level, and whether MFA/step-up is needed**.

The user does not need to re-enter a password every time: if the IdP has a valid session meeting policy, it may reuse the session; sensitive operations may require additional authentication.

If **consent** is shown, the consent screen must accurately state the permissions the client requests, the receiving application, and the access scope. In enterprises, **administrative policy or admin authorization** may replace user consent; users should not be assumed to have authority to let clients access organization-wide data.

### 5.3. AS Issues Authorization Code

Once grant conditions are met, the AS redirects the browser to the **registered redirect URI** with `code` and `state`. The authorization code:

- Is short-lived and strictly bound to the corresponding client/transaction.
- Must be exchanged at the token endpoint and never used to call APIs.
- Should be designed as single-use; the AS rejects used, expired, or transaction-mismatched codes.
- Is bound to appropriate client, redirect, and PKCE conditions.

**An authorization code is not proof of long-term resource access.** If a code is leaked, PKCE helps reduce the risk of someone else exchanging it for tokens without knowing the matching verifier.

### 5.4. Client Exchanges Code for Tokens

Token request example:

~~~http
POST /oauth2/token
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=ONE_TIME_CODE&
redirect_uri=https%3A%2F%2Fportal.example.test%2Fcallback&
client_id=report-portal&
code_verifier=PRIVATE_PKCE_VERIFIER
~~~

The AS validates that **the code matches the transaction, is unexpired, unused, matches the client, and passes PKCE**. Confidential clients must perform **client authentication** via their registered mechanism; supplying `client_id` alone does not authenticate a client. Public clients cannot securely retain long-lived client secrets.

### 5.5. AS Returns Tokens and Client/RS Validate

The AS may return `access_token`, `token_type`, `expires_in`, and, if policy permits, `refresh_token`. When a valid OIDC `openid` request is made, the OP may return **`id_token`**.

- **RP** validates the ID token per OIDC to establish the login event and subject.
- **RS** validates access tokens meant for it and enforces authorization on each action.
- **Client** protects tokens, manages sessions, and keeps tokens out of logs, URLs, or insecure channels.
- **IAM** continues managing accounts and entitlements as JML status changes.

## 6. Token Types and Authorization Code

| Artifact | Issued By / Used Where? | Purpose | Mistakes to Avoid |
|---|---|---|---|
| **Authorization code** | AS returns to client in code flow | Exchanged for tokens in a protected transaction | Using as an access token or storing as a long-lived session |
| **Access token** | AS issues to client for sending to RS | Allows RS to evaluate access requests per scope/audience/policy | Using as a login ID token |
| **Refresh token** | AS issues when permitted | Requests new access tokens under client/token conditions | Treating as an endless session, storing publicly |
| **ID token (OIDC)** | OP issues to RP | Supplies claims about authentication event and subject | Using as a bearer token to call arbitrary APIs |
| **Session cookie** | IdP or application per design | Maintains session state | Treating one app's logout as revoking all tokens |
| **API key / PAT** | May be issued by app or AS/product | Authentication/authorization via separate mechanism | Assuming every key is managed by the OAuth AS |

**Audience distinction rule:** In OIDC, an **ID token's** `aud` typically targets the **client/RP**. A **JWT access token's** `aud` (when used) must identify the **appropriate RS/API** per profile and policy. Never forward an ID token to an API as if it were an access token simply because its signature verifies.

## 7. On What Conditions Does the AS Decide Token Issuance?

The AS must not merely check that “the client sent a well-formed request.” A token issuance decision may require multiple layers:

1. **Client:** Registered, active, with matching grant type, redirect URI, and authentication method?
2. **User/subject:** If user-involved, is the identity properly linked, account/engagement valid, and authentication level compliant with policy?
3. **Grant/consent:** Is there a valid approval/authorization basis under the product model?
4. **Scope:** Is the client allowed to request those scopes? Do the user or policies permit them?
5. **Resource/audience:** Which API is the token targeting, and is that API within the client's allowed set?
6. **Lifetime:** How long should the token live, should a refresh token be issued, and what absolute/inactivity limits apply?
7. **Risk:** Are MFA/step-up, device compliance, network policy, or fraud signals triggered?
8. **Token binding:** Is the token bearer or bound to a key/certificate when supported by the platform?
9. **Lifecycle status:** Has the account been suspended, contractor expired, role revoked, or token/consent revoked?

Illustrative decision example:

~~~text
Client:        report-portal
Grant:         authorization_code + PKCE
Subject:       P-2048 (active employee)
Requested:     reports.read, reports.export
Allowed by app registration: reports.read, reports.export
Allowed by policy and current role: reports.read

Result:
  Do not issue reports.export without an appropriate basis/workflow.
  May reject the request or downscope per policy/protocol.
  Never use a requested scope as proof that it was approved.
~~~

### 7.1. Scope Is Not the Same as Role, Entitlement, or Record-Level Permission

- **OAuth scope:** Capability granted to a client in a token by the AS, e.g., `reports.read`.
- **RBAC role:** Responsibility-based permission group, e.g., `finance_analyst`.
- **ABAC attribute:** Conditions like `department`, `projectId`, `region`, `engagementStatus`.
- **Permission at RS:** Actual decision for the action, resource, and context.

An access token with `reports.read` does not prove a user can read **every customer's reports**. The RS must check permissions on **specific resources**, data partitions, SoD, and application policies.

### 7.2. Should All Permissions Be Embedded in Tokens?

Some systems embed scopes/roles/claims inside a JWT so the RS can verify locally. The advantage is fewer calls to the AS per request; the drawback is **claims can go stale** if Mover/Leaver happens after token issuance.

An alternative is having the RS check current info via a policy service, entitlement store, or **introspection** if the architecture allows. Each model has trade-offs in latency, availability, and revocability; there is no single universal answer.

## 8. Client Registration and Client Authentication

Before issuing authorizations, the AS must know which client is requesting them. **Client registration** typically defines:

| Setting | Meaning |
|---|---|
| `client_id` | Client identifier recognized by the AS |
| Client type | **Public** or **confidential**, based on credential protection capability |
| Allowed grant types | Authorization code, client credentials… per design |
| Redirect URI | Allowed callbacks, matched strictly per specification |
| Client authentication method | Client secret, private-key JWT, mTLS… when appropriate |
| Allowed scopes/resources | Scopes and APIs for which tokens may be requested |
| Token policy | Lifetimes, refresh tokens, rotation, binding, and other policies |
| Owner | Team/individual accountable for operating the client and credentials |
| Environment | Development, staging, production must remain properly isolated |

### 8.1. Public Clients vs. Confidential Clients

A **public client** is an application that cannot reliably keep client credentials secret, such as code running in a browser or a native app. Never treat a `client_secret` string embedded in a mobile app as a real secret.

A **confidential client** operates in an environment capable of protecting credentials, such as a backend server. It still requires secure secret/key storage, rotation, and least privilege.

**PKCE does not completely replace client authentication** for confidential clients. The two solve different problems: PKCE binds a code to the transaction initiator; client authentication verifies a confidential client's identity at the token endpoint.

### 8.2. Securely Registering Redirect URIs

The AS must protect the redirect URI list; for web flows, avoid **wildcards, open redirects, or arbitrary user-supplied URIs**. Native client profiles may have distinct callback rules and must follow corresponding specifications. Changes to redirect URIs require configuration management and cross-checks.

**Do not turn the AS into an issuer for every client sharing a hostname.** Client IDs, redirects, and policies must bind to the **right application and right environment**.

## 9. Token Endpoint and Refresh Token Lifecycle

The token endpoint serves more than authorization code exchanges. Depending on permitted grants, it handles token requests and associated policies.

### 9.1. When a Client Uses a Refresh Token

A refresh token lets a client request a new access token without forcing the user through a full login flow every time. The AS must verify:

- The refresh token belongs to the right client/grant and has not been revoked/expired.
- Client authentication or token binding meets requirements.
- Underlying grant/consent and related policies remain permitted.
- **Rotation** rules, reuse detection, and token-family handling when applicable.
- Absolute expiration and inactivity timeouts per design.

**Rotation** invalidates the old refresh token once a new one is issued. If an old token reappears, it may indicate theft or a client concurrency bug; handle it based on policy and server capability.

### 9.2. Do Not Confuse Access Token Lifetime with Refresh Token Lifetime

| Type | How Is Lifetime Typically Designed? | Key Controls |
|---|---|---|
| **Access token** | Relatively short based on risk/RS capabilities | Audience, scope, expiry, validation, revocation strategy |
| **Refresh token** | May be longer but bounded by policy | Secure storage, rotation, binding, expiry, revocation |
| **Authorization code** | Very short, single-use | Client/redirect/PKCE, replay prevention |
| **ID token** | Per policy and OIDC, not an API session | Verify `iss`, `aud`, `exp`, `nonce` when applicable |

Do not apply a single duration across all systems. Tokens for sensitive APIs or public clients may need tighter policies than low-risk environments; the model must still meet operational needs.

## 10. JWT Access Tokens vs. Opaque Access Tokens

An AS can issue access tokens in several formats. The format dictates how the RS validates them and how dependent it is on the AS during requests.

| Property | Self-Contained JWT | Opaque Token |
|---|---|---|
| Format | Structured claims with an appropriate signature | Reference string requiring no meaning to the client |
| Verification at RS | Signature/claims can be checked locally per profile | Typically queries AS/token service via introspection or data store |
| State freshness | Claims can be stale until expiry without extra checks | Can look up current state depending on design |
| Performance | Fewer calls back to AS when valid | Network/cache/availability cost depending on design |
| Immediate revocation | Not guaranteed merely by disabling a user | Can be easier when AS checks state, though not automatic everywhere |
| Privacy | Claims are readable if leaked, even when signed | Contents are not necessarily exposed to string holders |

**A signed JWT is not an encrypted JWT.** Do not put unnecessary PII/sensitive data into access tokens, ID tokens, or logs. The RS must **verify the token's audience, issuer, algorithm, lifetime, and purpose**; clients must not use a token meant for API A to call API B against policy.

### 10.1. Example JWT Access Token at the Claim Level

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "person-P-2048",
  "aud": "https://api.example.test/reports",
  "client_id": "report-portal",
  "scope": "reports.read",
  "iat": 1790000000,
  "exp": 1790000900,
  "jti": "example-token-id"
}
~~~

This is **not a complete JWT** (missing header/signature) and cannot be used for real access. Claims vary by token profile and product; OAuth 2.0 does not mandate that every access token share this exact structure.

**`sub` must also be interpreted carefully:** In delegated access it may represent a user; in the Client Credentials flow it may represent a client or workload depending on profile. Never infer from `sub` alone that an employee is always logged in.

## 11. JWKS, Issuer, Audience, and Federation Metadata

When using signed JWTs or OIDC, the AS/OP can publish **metadata/discovery** and **JWKS** for verifiers.

Abbreviated OIDC configuration example:

~~~json
{
  "issuer": "https://auth.example.test",
  "authorization_endpoint": "https://auth.example.test/oauth2/authorize",
  "token_endpoint": "https://auth.example.test/oauth2/token",
  "jwks_uri": "https://auth.example.test/.well-known/jwks.json",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"],
  "id_token_signing_alg_values_supported": ["RS256"]
}
~~~

Consumers must verify the **exact trusted issuer**, permitted URLs and keys, proper algorithm selection, and applicable OIDC/OAuth rules. A JWT with a `kid` header must not dictate which key URL the application fetches; only select keys from pre-configured sources.

### 11.1. Rotating a Signing Key Is Not Rotating a Client Secret

- **AS signing private key:** Signs tokens or corresponding messages; must be protected.
- **JWKS/public key:** Verifies signatures; may be published openly.
- **Client secret/private key:** Authenticates confidential clients to the AS when applicable.
- **TLS certificate:** Protects the HTTPS channel; has a separate lifecycle.
- **Encryption key:** If tokens/data are encrypted, distinct role from signing keys.

A TLS/certificate change does not automatically rotate JWT signing keys. During **key rollover**, the AS must publish the new key in a controlled manner, ensure RPs/RSs fetch/update it, switch to signing with the new key, and retire the old key once policy and token lifetimes permit. If a key is compromised, execute an **incident response** procedure rather than waiting for caches to expire.

## 12. Introspection and Revocation: Inspecting or Revoking Tokens

### 12.1. Token Introspection

**Introspection** allows an RS or authorized caller to ask the AS about the status and metadata of a token when supported by the AS. The response can indicate whether the token is **`active`** along with validation attributes such as scope, client, subject, audience, or expiry per protocol capability.

Illustrative response example:

~~~json
{
  "active": true,
  "client_id": "report-portal",
  "sub": "person-P-2048",
  "scope": "reports.read",
  "aud": "https://api.example.test/reports",
  "exp": 1790000900
}
~~~

**`active=true` does not prove the user can read every object.** The RS still must check the resource and current context. Moreover, introspection results may be cached; **freshness bounds and fail-closed/fallback strategies** aligned with risk must be defined.

### 12.2. Token Revocation

The **revocation endpoint** lets a client or authorized component ask the AS to invalidate supported tokens. Revoking refresh tokens vs. access tokens can have different effects; actual behavior depends on token type, token coupling, and AS/RS architecture.

**Key takeaway:** Revocation accepted by the AS **does not automatically terminate every JWT access token that an RS validates offline**. If the RS does not re-query the AS and the token has not expired, it may continue accepting the token as designed. Reducing revocation lag may require short-lived tokens, introspection, revocation lists, session/account state checks at the RS, or other mechanisms.

### 12.3. Logout Does Not Replace Revocation

Logging out of an application may end the **local session** without revoking standalone access tokens. Logging out at the IdP may not clear sessions across all RPs. Leaver requires examining **all granted access paths**, including local accounts, sessions, PATs, refresh tokens, API keys, and direct permissions.

## 13. Client Credentials Flow for Service Accounts and Workloads

A backend service calling an API without an interactive user can use the **Client Credentials grant** if both AS and client are properly configured.

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Workload / Client
    participant A as Authorization Server
    participant R as Resource Server / API

    W->>A: Client authentication + grant_type=client_credentials
    A->>A: Validate client, grant, scope, resource, policy
    A-->>W: Access token for workload
    W->>R: Call API with appropriate token
    R->>R: Validate signature/status + scope/audience + permissions
    R-->>W: Response for authorized action
~~~

Conceptual request example:

~~~http
POST /oauth2/token
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=invoice.read
~~~

The client must perform **AS-accepted client authentication** using an appropriate method, such as private-key JWT, mTLS, or a protected secret; the example intentionally omits real credentials. `client_id` alone is not proof of an authenticated client.

### 13.1. Workload Identity Responsibilities

- Maintain a **stable workload ID / client ID**, never sharing an employee account.
- Assign a **service owner** and specific application/task.
- Restrict **scope, audience, environment, and network** to the task.
- Manage keys/certificates/secrets in a secure platform, never in repos or logs.
- Monitor token issuance and usage, alerting on anomalies.
- Maintain a **rotate/revoke** workflow if secrets leak, owners change, or the workload is retired.

**Client Credentials is not “logging in on behalf of a user.”** If an API needs decisions based on an acting human's identity, use delegated access, token exchange, or an appropriate authorization design; never inject a `userId` into a workload request to impersonate someone.

## 14. MFA, Step-Up, and AS Decisions

In user-facing flows, the AS/OP can combine the IdP and **Multi-Factor Authentication (MFA)**:

- **Knowledge factor:** Password/PIN in an appropriate context.
- **Possession factor:** Key-holding authenticator, security key, OTP-generating device.
- **Inherence factor:** Biometrics in proper design, typically unlocking a local authenticator.
- **Step-up:** Requiring an additional or fresher authentication factor/level before a sensitive resource/action.

When evaluating a grant, the AS can inspect **assurance level, authentication methods, and authentication freshness** via supported claims and policies (such as `acr`, `amr`, `auth_time` in an OIDC context).

**MFA does not replace authorization.** An employee authenticated with a passkey still does not automatically receive permission to export financial data if role, project, or SoD forbids it. Nor can the AS force an RS to enforce permissions properly if the API only verifies token signatures and ignores business policy.

## 15. Authorization Server in Joiner–Mover–Leaver

### 15.1. Joiner: Accounts and Permissions Must Be Ready Before Token Issuance

A new employee requires:

1. **Identity proofing:** Verify the right person commensurate with risk.
2. **Authoritative source:** HR/VMS confirms engagement and effective timestamp.
3. **Account provisioning:** Create accounts in IdP and apps via SCIM/API or suitable mechanism.
4. **Authenticator enrollment:** Register MFA/passkeys and secure recovery methods.
5. **Authorization policy:** Compute allowed roles, scopes, and needed audiences/resources.
6. **Token issuance:** AS issues tokens only when client, user, and grant conditions are valid at that moment.
7. **Resource enforcement:** API validates tokens and permissions per request.

**Staging accounts before a start date** does not permit issuing access tokens to work data before the effective milestone. AS/IdP/RS must respect authoritative account status and policy.

### 15.2. Mover: Roles Change, Yet Old Tokens May Remain Valid

For example, employee An moves from Sales to Finance. IAM revokes `crm.customer.export` and grants `invoice.read` per the new role. The AS must update **policy for newly issued tokens**, yet an **old access token** may still carry `crm.customer.export` until expiration if the RS trusts self-contained tokens blindly.

Mechanisms to consider:

- Revoke grants/refresh tokens that are no longer valid.
- Cap access token age and add status checks at the RS.
- Refresh roles/entitlements in apps and RSs, clearing caches.
- Require step-up or changed MFA rules when entering sensitive data.
- Read back effective permissions, not just inspect newly minted token claims.

### 15.3. Leaver: Stopping New Token Issuance Is Not Enough

A contractor finishes their contract and their IdP account is disabled. **Stopping the AS from minting new tokens** is important, yet rarely sufficient:

- Refresh tokens may remain at the client and must be revoked.
- Access tokens may still be unexpired and validated locally by an RS.
- Applications may hold local sessions independent of the IdP.
- Personal access tokens/API keys may have been issued separately by applications.
- Direct roles or ACLs at an RS may leave another access path open.

Thus, **deprovisioning and verification** workflows are required across IdP/AS/SCIM/API/RS, handling sessions/tokens per policy and storing readback evidence to reduce residual access.

### 15.4. Rejoiner and Multiple Engagements

A person returning to the organization may reuse a stable identity, yet authenticators, grants, old permissions, and activation conditions must be re-evaluated. If a contractor still holds engagement B after engagement A ends, the AS and RS must distinguish **A permissions to revoke** from **B permissions that remain justified**; never treat an active account as a reason to preserve all old scopes.

## 16. Authorization Server-Specific Security Risks

| Threat | Potential Consequence | Control Measure |
|---|---|---|
| **Uncontrolled redirect URI** | Codes or transaction info redirected to malicious endpoint | Exact redirect registration, prevent open redirects |
| **Authorization code interception** | Third party tries exchanging captured code for tokens | PKCE S256, single-use/short-lived code, client/redirect checks |
| **CSRF/login mix-up** | Client confuses transactions or logs into wrong subject | `state`, issuer/transaction verification, secure libraries |
| **Client impersonation** | Rogue client requests tokens bypassing policy | Proper client authentication; dedicated controls for public clients |
| **Scope escalation** | Requesting tokens with broader scope than allowed | Validate client registration, consent, policy, and owner |
| **Token substitution** | Token intended for another API misused | Verify issuer, audience, token type, and purpose |
| **Key compromise** | Attacker can forge tokens if signing key is stolen | Key protection, rotation, incident response, monitoring |
| **Refresh token theft/reuse** | Unauthorized minting of new tokens | Storage protection, rotation, binding, reuse detection |
| **Credential stuffing/phishing** | Hijacking user account before grant | Phishing-resistant MFA, brute-force defenses, recovery protection |
| **Stale entitlement/token** | Old permissions survive Mover/Leaver | Current policy, token lifetime, RS checks, revoke/reconcile |
| **Metadata/JWKS injection** | Trusting forged keys or issuers | Pin issuer and JWKS source, SSRF protection, allowlist |
| **Overly long bearer token** | Stolen token can be abused for a long period | Limit lifetime/scope, revocation controls |
| **M2M credential leak** | Rogue workload obtains tokens via Client Credentials | Secret manager, mTLS/private key, client grant restrictions |
| **Authorization Server outage** | Cannot issue or introspect tokens | HA design, policy-bounded caching, and recovery plans |

**Do not fix connectivity errors by disabling issuer, audience, or signature checks or letting clients grab arbitrary scopes.** Doing so may restore superficial login while breaking trust boundaries.

### 16.1. Flows Not to Choose by Default

In new designs, prefer **Authorization Code with PKCE** for interactive clients according to profile and platform. Historically popular patterns such as **Implicit grant** or **Resource Owner Password Credentials grant** have significant security drawbacks and should not be default choices for new applications.

In particular, requiring a client to directly collect **the user's IdP password** to exchange for tokens destroys the trust-separation advantage of federated login. Use flows supported by the AS/application aligned with current security guidance.

## 17. Token Verification Process at the Resource Server

The AS issues tokens; **the RS is the actual access enforcement point**. Depending on token type, the RS may verify JWTs locally or query the AS via introspection.

Conceptual model:

~~~mermaid
flowchart TD
    A["API receives request + access token"] --> B{"Valid token type<br/>and trusted source?"}
    B -->|No| X["Deny"]
    B -->|Yes| C{"Valid signature or<br/>token status?"}
    C -->|No| X
    C -->|Yes| D{"Issuer, audience, expiry,<br/>scope, and token binding met?"}
    D -->|No| X
    D -->|Yes| E{"Current identity/client and<br/>entitlement valid?"}
    E -->|No| Y["Deny action"]
    E -->|Yes| F{"RBAC/ABAC for<br/>specific resource passed?"}
    F -->|No| Y
    F -->|Yes| G["Allow within scope"]
~~~

Verify the **token intended for the RS**; never accept an ID token merely because it has `sub` and a signature. For token introspection, authenticate the channel/RS before returning sensitive metadata, check `active` alongside relevant fields, and cross-check current permission data.

### 17.1. Illustrative Pseudocode

~~~python
# Pseudocode depicting RS responsibilities; do not implement cryptography manually.
def can_read_report(request, trusted_token_validator, policy_engine):
    token = extract_bearer_token(request)

    if token is None:
        return deny_unauthenticated()

    claims = trusted_token_validator.validate_access_token(
        token,
        expected_issuer="https://auth.example.test",
        expected_audience="https://api.example.test/reports"
    )

    if not claims.is_active_or_valid:
        return deny_unauthenticated()

    if "reports.read" not in claims.scopes:
        return deny_forbidden()

    # Final decision requires current attributes and state.
    allowed = policy_engine.evaluate(
        subject_or_client=claims.subject,
        action="report.read",
        resource_id=request.report_id,
        context=request.authorized_context
    )

    if not allowed:
        return deny_forbidden()

    return serve_authorized_report(request.report_id)
~~~

This pseudocode does not fully cover signature/JWKS checks, token types, DPoP/mTLS, tenants, infrastructure failures, logging, idempotency, policy caching, or other permission models. Production systems should use **middleware/libraries suited to the chosen token standard** and vetted security policies.

## 18. Practical Scenarios

### 18.1. Scenario A: Valid Access Token, Yet API Returns 403

**Context:** An application holds an AS-issued `reports.read` access token with valid signature and lifetime. The user calls the API to read a report belonging to another project and gets `403 Forbidden`.

**Explanation:** A valid token proves the client was granted conditional access capability, **not permission over every record**. The RS enforces ABAC on `projectId` and denying it can be completely correct behavior. Never fix this by expanding scope to `reports.admin` or disabling project checks.

### 18.2. Scenario B: AS Disables Account, Yet Old Token Stays Alive

**Context:** A contractor ends their contract at 18:00. IAM disables the IdP and the AS stops issuing new tokens. A client still holds a JWT access token with `exp` later than the Leaver timestamp, and the RS validates tokens offline.

**Question:** Is Leaver complete?

**Analysis:** There is insufficient evidence if the old token still permits access past the policy cutoff. Revocation/token validity mechanisms at the RS, sessions, refresh tokens, local accounts, and direct grants must be verified. Current account/permission checks at the RS, short-lived tokens, or dedicated blocking measures may be needed. Record readback results and when access actually ceased.

### 18.3. Scenario C: Client Credentials Using an Employee's Password

**Context:** A nightly job uses an administrator employee's password to obtain tokens from the AS and call production APIs.

**Analysis:** This design lacks traceability and is tied to personal lifecycles. If the employee leaves, the job may break; if the password leaks, the API suffers unauthorized access. Migrate to a **dedicated workload identity/client**, proper client authentication, minimal scope, technical owner, credential management, and rotation.

### 18.4. Scenario D: Mover and Old Scope

**Context:** An employee transfers from Sales to Finance. New tokens issued by the AS omit old CRM scopes, yet a previously issued token remains valid.

**Analysis:** The AS updated policy **for future issuances**, while actual access still depends on the RS. You must verify old token validity, application roles/ACLs, sessions, and how the RS evaluates new permissions, then reconcile per Mover requirements.

### 18.5. Scenario E: Client Requests a Token for the Wrong API

**Context:** A Portal client holds a token for the Reports API and attempts to reuse the same token to call the Payments API.

**Analysis:** The Payments RS must check **audience** and reject the token if it is not intended for it, even with a valid signature. The AS and client must design resource/scope requests properly; never share a single “works on every API” token merely to reduce requests.

## 19. Operations and Auditing of the Authorization Server

### 19.1. Events to Monitor

| Event Category | Useful Evidence | Information Not to Log |
|---|---|---|
| **Authorization request** | Timestamp, client ID, grant/response type, policy, and outcome | Authorization code, session secret |
| **Authentication step** | Authentication method/level and MFA decision per policy | Password, OTP, PIN, raw biometric data |
| **Token issuance** | Token ID/reference hash, client, subject/workload, scope, audience, expiry | Verbatim access/refresh token |
| **Token refresh** | Client, chain/session reference, timestamp, and outcome | Usable refresh token value |
| **Revocation/introspection** | Requester, purpose, outcome, correlation ID | Secret credentials or verbatim token |
| **Client management** | Owner, redirect changes, grant/scope edits, credential rotation | Client secret or private key |
| **JML** | Identity/engagement status, change timestamp, and affected permissions | Personal dossier data beyond purpose |
| **Signing key** | Key ID, rollover schedule, approver, and status | Signing private key |
| **Security anomaly** | Login/consent/token anomalies, alerts, and triage | Sensitive data unnecessary for investigation |

The goal of auditing is **tracing authorization decisions and token usage**, not creating a secret store ripe for theft. Log data requires access controls, integrity protection, retention limits, and incident handling procedures.

### 19.2. Suggested Metrics

- **Token issuance success rate:** Rate of tokens issued for valid requests, segmented by grant and client.
- **Authorization denial reasons:** Invalid redirect, disallowed scope, client auth failure, ineligible user…
- **Token validation/introspection latency:** Impacts API experience and fault tolerance.
- **Refresh token reuse detection:** Signals that a refresh token chain was used improperly.
- **Key rollover readiness:** Share of RSs/RPs that fetched the new signing key and verify cleanly.
- **Unowned/unused clients:** Clients lacking an owner or valid workload/application.
- **Stale scope after Mover:** Cases where effective access retains ungrounded grants.
- **Time to verified revocation after Leaver:** Time from termination milestone until mandatory access paths are actually blocked.
- **Audience policy violations:** Tokens sent to wrong APIs or clients requesting out-of-policy scopes.
- **Residual session/token findings:** Tokens, PATs, and sessions remaining valid against policy after deprovisioning.

No single time target fits every system. Metric thresholds depend on resource sensitivity, token type, grant, cache model, enterprise policy, and operational capability.

## 20. Self-Check Questions

**Question 1:** Does an OAuth Authorization Server always authenticate a user with a password before issuing a token?

**Hint:** No. In the Client Credentials flow, the AS issues a token to a client/workload after authenticating the client and checking policy, without requiring an interactive user.

**Question 2:** Why shouldn't an authorization code be used instead of an access token to call an API?

**Hint:** The code is a short-lived, single-use intermediate artifact exchanged at the token endpoint; an access token is the credential processed by the RS under proper audience/scope.

**Question 3:** A client sends `scope=reports.admin`. Must the AS grant that scope?

**Hint:** No. The AS must check registration, grant, policy, consent, or subject rights; it can deny or downscope per protocol/policy.

**Question 4:** An ID token has a valid signature; can it be sent to the Payments API?

**Hint:** Not automatically. An ID token targets the RP and verifies a login event; the API requires an access token meant for the RS along with proper authorization.

**Question 5:** On Mover, the AS issued new tokens without old permissions. Are old permissions completely revoked?

**Hint:** Not necessarily. Check already-issued tokens, sessions, actual app roles/ACLs, and RS authorization logic.

**Question 6:** Why is `client_id` insufficient to authenticate a confidential client?

**Hint:** `client_id` is public-capable identification metadata; confidential clients require a registered client authentication mechanism such as an appropriate secret/key/certificate.

**Question 7:** Does revoking a refresh token guarantee that prior JWT access tokens immediately stop working at every RS?

**Hint:** No. If an RS validates JWTs offline without state-update mechanisms, the token remains valid until expiration. A dedicated approach matching revocation requirements is needed.

**Question 8:** The RS receives a token with `reports.read`, yet the user does not belong to the report's project. Who must block the operation?

**Hint:** The RS/API must enforce RBAC/ABAC and resource conditions. Scope is one condition, not permission to read all data.

## 21. Authorization Server Design Checklist in IAM

- [ ] **Clear roles:** Are AS, IdP/OP, client, RS, and IAM/IGA responsibilities properly separated?
- [ ] **Authoritative sources:** Do account/engagement JML states govern token issuance decisions?
- [ ] **Client registration:** Are client ID, type, owner, grant, redirect, scope, and resource governed?
- [ ] **Client authentication:** Do confidential clients use protected credentials; do public clients avoid assuming secrets stay confidential?
- [ ] **Interactive flows:** Are Authorization Code + PKCE S256, `state`, redirect, and OIDC `nonce` (when applicable) handled properly?
- [ ] **User auth:** Does IdP/OP enforce MFA, step-up, and session freshness per risk?
- [ ] **Authorization grant:** Does the AS verify scope, audience, client, consent/rights, and policy conditions rather than blindly trusting client requests?
- [ ] **Token types:** Are code, ID token, access token, refresh token, and session distinguished and used for their proper purposes?
- [ ] **RS enforcement:** Do APIs check issuer, audience, lifetime/signature or introspection, and RBAC/ABAC permissions on resources?
- [ ] **M2M:** Does Client Credentials have workload IDs, technical owners, minimal scopes/audiences, and credential lifecycles?
- [ ] **Token lifecycle:** Are expiry, refresh token rotation, revocation, token binding (when supported), and session controls designed?
- [ ] **Metadata/keys:** Are issuer, JWKS, algorithms, signing keys, rollover, and trust sources verified?
- [ ] **Least privilege:** Do clients avoid requesting or receiving overly broad scopes; do RSs avoid treating scope as full entitlement?
- [ ] **Joiner:** Are tokens withheld from work resources until account/engagement conditions are met?
- [ ] **Mover:** Are new permissions applied and old permissions in claims/tokens/caches and apps reconciled?
- [ ] **Leaver:** Are logins disabled, new tokens blocked, refresh/access tokens, sessions/PATs, and RS permissions addressed?
- [ ] **Audit:** Are correlation IDs, policies, client/subject, decisions, timestamps, and outcomes logged without exposing secrets?
- [ ] **Readback:** Is actual effective access verified at RSs and apps rather than only checking AS success codes?
- [ ] **Ownership:** Do clients, signing keys, federation connections, and service accounts have clear owners, change controls, and expiry?
- [ ] **Residual access:** Are remaining valid tokens/permissions checked periodically after Mover/Leaver, with exceptions tracked?

**Key Takeaway:** **The Authorization Server is the authorization-evaluating and token-issuing component of OAuth/OIDC**, not an automatic pass for every operation. A secure design must check **client, grant, user or workload, scope, audience, lifetime, tokens, and keys**, while the **Resource Server enforces RBAC/ABAC permissions on each action**. Connected with **IdP/SSO, SCIM, service accounts, auditing, and Joiner–Mover–Leaver events**, an organization can manage both **new issuance and actual permission termination**, reducing residual access risk.
