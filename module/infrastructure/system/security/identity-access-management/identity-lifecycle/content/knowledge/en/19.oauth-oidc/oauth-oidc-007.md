# Access Tokens in OAuth 2.0, OIDC, and IAM Identity Lifecycle

## 1. What Is an Access Token?

An **access token** is an authorization credential issued by an **Authorization Server (AS)** to a client to access protected resources at a **Resource Server (RS)** within scopes and conditions accepted by the system. In OAuth 2.0, tokens let a client present authorization without directly sending user passwords to every API.

For example, Lan logs into the corporate portal through an Identity Provider (IdP). The dashboard application receives an access token for the reporting API. When calling the API, the app presents the token; the API verifies whether the token came from a trusted issuer, targets the right API, is still valid, and carries sufficient permissions for the operation.

**An access token is not a password, not an identity profile, not an RBAC role, and not standalone proof that a user completed identity proofing.** It is a time-bounded credential for exercising a scoped grant. For bearer tokens, any party holding a valid token risks using it within the granted scope.

This lesson belongs to the **OAuth and OIDC** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. It connects access tokens with **Joiner–Mover–Leaver (JML)**, verification and enrollment, **IdP/SSO, SCIM provisioning, RBAC/ABAC, service accounts, auditing**, and the risk of **residual access** after work relationship changes.

### Core Questions

1. **Who issued the token?** Is the authorization server/issuer on the trusted list?
2. **Who was it issued to?** Which client received the token, and is there a user behind it?
3. **Where can it be used?** Which resource server/audience may accept it?
4. **What is it for?** Which scopes, entitlements, and business conditions apply?
5. **When is it valid?** What are its expiration, revocation status, and session rules?
6. **Who can present it?** Is it a bearer token or bound to the presenter's key/certificate?
7. **When JML changes, is access still valid?** How must existing sessions and issued tokens be handled?

## 2. Roles in OAuth 2.0 and Trust Boundaries

OAuth 2.0 separates several roles rather than equating them all with a single server:

| Role | Function | Enterprise Example |
|---|---|---|
| **Resource Owner** | Entity authorized to permit resource access under an appropriate grant model | Employee or data owner, depending on scenario |
| **Client** | Application requesting and using tokens to call APIs | Web frontend with backend, mobile app, batch job |
| **Authorization Server** | Authenticates/enforces policies and mints tokens per valid grant | IAM/IdP platform with an OAuth server |
| **Resource Server** | API or service validating tokens and permissions | HR, CRM, billing APIs, gateway |
| **Identity Provider / OpenID Provider** | Authenticates identities and may supply OIDC ID tokens | Enterprise SSO system |

A single vendor may serve as both IdP and authorization server, yet these are **distinct logical roles**. An access token for the HR API is **not automatically valid** at the finance API, even if both applications share the same IdP.

~~~mermaid
flowchart LR
    H[HRIS / JML] --> IAM[IAM / IGA]
    IAM --> AS[IdP / Authorization Server]
    U[User] --> C[Client App]
    C -->|Request token via grant| AS
    AS -->|Access token| C
    C -->|Access token + API request| RS[Resource Server]
    RS -->|Validate token and policy| POL[RBAC / ABAC / status]
    IAM --> PROV[SCIM / Provisioning]
    PROV --> RS
    RS --> LOG[Audit / Reconciliation]
    AS --> LOG
~~~

**The access token flow and the provisioning flow are two different mechanisms.** OAuth conveys access rights per session/token; SCIM or connectors create/update/disable accounts and groups at target systems. Success on one side does not prove the other side has finished.

## 3. How Access Tokens Differ from ID Tokens, Refresh Tokens, and Session Cookies

In the OAuth 2.0 / OpenID Connect (OIDC) ecosystem, users encounter multiple artifacts loosely called “tokens,” yet each has a different purpose and recipient.

| Artifact | Primary Recipient / User | Purpose | What Not to Do |
|---|---|---|---|
| **Access token** | **Resource Server** / API | Permits resource access per scope and policy | Use as RP login proof without OIDC validation |
| **OIDC ID token** | **Relying Party (OIDC client)** | Conveys authentication event and subject info | Send as a bearer access token to an API |
| **Refresh token** | Legitimately issued client | Requests new access tokens when policy allows | Send to resource servers as an API credential |
| **Session cookie** | Browser and application/IdP | Maintains session per local policy | Assume app cookies and IdP sessions always live/die together |
| **API key** | Specific integration | Access secret under a separate mechanism | Assume it is an OAuth access token or auto-expires under JML |
| **SAML assertion** | SAML Service Provider | Federates authentication results and attributes | Present directly to an OAuth API as a bearer token without a valid exchange design |

**OIDC does not make an access token equivalent to an ID token.** When a client logs in via OIDC, the **ID token is for the client**, while an API needs an access token issued **specifically for that API** under matching policy. Do not infer security equivalence merely because both tokens are JWTs.

### Example of Token Confusion

Application A receives an ID token with audience `client-A`. If API B checks only the signature from the same issuer and accepts that ID token, API B ignores **purpose and audience**. Anyone holding the ID token could misuse it at the wrong recipient. The resource server must confirm **the token is meant for this resource**, not merely “signed by the IdP.”

## 4. How Are Access Tokens Issued?

Clients do not mint valid API tokens simply by generating a string. They must go through an **authorization grant** accepted by the authorization server. Grant type depends on user presence and application characteristics.

### 4.1. Authorization Code Flow with PKCE

For many interactive user-facing apps, **Authorization Code Flow with PKCE** is preferred in modern OAuth design. Summary:

1. Client initiates an authorization request with client ID, registered redirect URI, appropriate scopes, **`state`**, and **PKCE code challenge**.
2. Browser navigates to the authorization server; user authenticates, completes MFA, or reviews consent when required.
3. Authorization server returns a short-lived **authorization code** to the valid redirect URI.
4. Client sends the code and matching **code verifier** to the token endpoint; confidential clients also authenticate as required if applicable.
5. Authorization server validates the grant, client, redirect URI, PKCE, and policy, then issues an access token for permitted resources.
6. Client uses the access token to call the right resource server; the API validates the token and access permissions.
7. The access token expires or is revoked per supported mechanism; the client can obtain a new token via a valid flow.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client App
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Open application
    C-->>U: Redirect with state and PKCE challenge
    U->>AS: Authorization request
    AS->>AS: Authenticate, MFA, and policy
    AS-->>U: Authorization code + state
    U->>C: Callback on valid redirect URI
    C->>AS: Token request: code + code_verifier
    AS-->>C: Access token and related data
    C->>RS: API request + access token
    RS->>RS: Verify token, audience, scope, and policy
    RS-->>C: Authorized result
~~~

**PKCE does not replace `state`, redirect URI, issuer checks, or protecting tokens after issuance.** It primarily binds the authorization code to the initiating client. For public clients, never treat a client secret embedded in mobile or JavaScript code as a safe secret.

### 4.2. Client Credentials Grant for Machine-to-Machine

A batch job or backend can obtain tokens **representing the client itself** via **client credentials**, if allowed by the authorization server and the client authenticates properly. No interactive user exists in this grant; therefore, never arbitrarily assign an employee ID as the subject merely because that employee manages the job.

~~~mermaid
sequenceDiagram
    participant W as Workload / Client
    participant AS as Authorization Server
    participant API as Resource Server
    W->>AS: Authenticated client credentials
    AS-->>W: Access token for approved API and scope
    W->>API: Bearer authorization or appropriate proof
    API->>API: Validate token and workload policy
    API-->>W: API result
~~~

In many deployments, **client credentials does not issue refresh tokens**; when an access token expires, the workload re-authenticates as a client for a new token. Never treat a workload token as an “employee SSO session.”

### 4.3. Other Grants and Patterns

**Token exchange**, **device authorization**, or appropriate delegation flows can be used in distributed architectures. However, **each new token must have a clear audience, scope, subject, and delegation origin**. Never forward an access token intended for API A directly across other services if they are not permitted audiences.

Legacy patterns such as **Implicit Grant** or **Resource Owner Password Credentials** should not be default choices for new systems; they carry major security limitations and do not fit modern security practices.

## 5. Bearer Tokens and Sender-Constrained Tokens

### 5.1. Bearer Tokens

With a **bearer access token**, any party presenting a valid token can request access within its scope. The API does not inherently know whether the token arrived from the original process to which it was issued.

Illustrative HTTP example:

~~~http
GET /api/v1/reports/quarterly HTTP/1.1
Host: reports.example.org
Authorization: Bearer <REDACTED_ACCESS_TOKEN>
Accept: application/json
~~~

Real token values must never appear in documentation, screenshots, tickets, or logs. **HTTPS/TLS** protects tokens in transit, yet cannot stop tokens from being stolen out of browser storage, logs, servers, or compromised endpoints.

### 5.2. Sender-Constrained Tokens

A **sender-constrained access token** is bound to a key or certificate, so the resource server requires both the **token** and **proof that the presenter holds the matching key**.

Two commonly cited mechanisms:

| Mechanism | Concept | Operational Requirements |
|---|---|---|
| **mTLS sender-constrained tokens** | Binds access token to a client certificate on the TLS channel | Clients and APIs/gateways must manage TLS client certificates and verify bindings |
| **DPoP – Demonstration of Proof-of-Possession** | Client signs proofs with an asymmetric key; API verifies proof and token binding | Must verify HTTP method/URI, time, replay, `nonce` when applicable, and key binding |

DPoP typically uses a proof JWT bound to **HTTP method/URI**, timestamp, anti-replay identifier, and token hash (per context), not just an arbitrary header. The API must **actually verify** the proof, token binding, and replay checks; seeing a DPoP header without verification adds zero security.

**Sender constraints reduce the replay risk of stolen tokens**, yet do not fully stop malware from commanding a legitimate client to sign proofs or abuse an active session. Protecting client keys remains critical.

## 6. JWT Access Tokens vs. Opaque Access Tokens

OAuth 2.0 **does not mandate that every access token be a JWT**. Tokens can be issued as opaque strings or structured tokens. The resource server must understand and process them per the **issuer's contract**, rather than guessing from dots in a string.

| Criterion | JWT Access Token | Opaque Access Token |
|---|---|---|
| Format | Structured string, typically a signed JWT | String without direct meaning to the resource server |
| Verification | Can verify signature and claims locally per trust config | Typically uses token introspection or trusted backend lookup |
| Advantages | Fewer runtime queries if sufficient data exists for decisions | Easier to centralize validity/revocation state at the AS |
| Risks | Token remains cryptographically valid after workforce status changes without extra checks | Introspection/cache/network becomes an operational dependency |
| Revocation | Often requires short TTL, blocklists, status lookups, or equivalent | AS can return `active=false`, yet RS must query/refresh per policy |
| Data exposure | Base64URL-encoded JWT payload is readable unless JWE is used | Opaque tokens hide claims from clients, yet remain secrets |

**A signed JWT (JWS) does not mean the payload is encrypted.** Anyone holding the token can read its payload. Never stuff sensitive HR data, secrets, or overly detailed permission lists into access tokens merely because they are signed.

**Opaque does not mean automatically safer**: tokens must still be unpredictable, protected, and verified for the right issuer/resource, status, and permissions.

### JWT Access Token Profile

Some systems adopt the **JWT Profile for OAuth 2.0 Access Tokens** to standardize structure and validation rules. However, mandatory/optional claims must match the exact **profile, standard version, and issuance contract**; not every JWT access token automatically conforms to a specific profile.

## 7. Reading the Structure of a JWT Access Token

A JWT typically has **header, payload, and signature** Base64URL-encoded and separated by dots. Merely decoding header/payload **does not validate a token**. The resource server must verify the signature using algorithms and keys from a trusted source, then validate claims and policy.

An **illustrative payload** for a structured access token:

~~~json
{
  "iss": "https://id.example.org",
  "sub": "person-2046",
  "aud": "https://api.reports.example.org",
  "exp": 1795403100,
  "iat": 1795402500,
  "nbf": 1795402500,
  "client_id": "reports-web",
  "jti": "token-a61b",
  "scope": "reports:read"
}
~~~

This is **JSON illustrating claims**, not a signed token, carries no access value, and **does not assert that every issuer uses this schema**.

| Claim | Common Meaning | Required Verification |
|---|---|---|
| **iss** | Issuer / token source | Must match configured trusted issuer |
| **sub** | Subject, depending on grant | Map to the right account/relationship, or represent client in M2M per profile |
| **aud** | Audience / receiving resource | Must include this exact API, avoiding misdirected tokens |
| **exp** | Expiration timestamp | Reject when expired per clock skew policy |
| **nbf** | Not-before timestamp | Reject before effective time |
| **iat** | Issuance timestamp | Useful for anomaly checks and token age limits per policy |
| **scope** | Granted authorization scopes | Not sole proof of permission to operate on every object |
| **client_id** | Receiving client, if provided by profile | Check in policy when needed; do not infer from subject |
| **jti** | Token ID for tracing/anti-replay or denylists per design | Do not assume presence or support across all APIs |
| **cnf** | Key/certificate binding confirmation if present | Verify actual proof, not just claim presence |

Some issuers use **`scp`, `roles`, `permissions`**, or custom claims. Never treat any claim labeled *roles* as trustworthy authorization without an **approved schema and issuer**.

### What Not to Put in Tokens

Avoid embedding **passwords, refresh tokens, secrets, ID document images, health records, termination reasons, biometric data**, or HR metadata unnecessary for API decisions. For other needs, expose info through controlled internal APIs rather than broadcasting it with every request.

## 8. How Must a Resource Server Validate an Access Token?

This is the most important lesson takeaway: **possessing a token is not enough to allow an operation**.

### 8.1. Typical JWT Validation Sequence

1. **Identify trusted issuers from server-side configuration**, never accepting arbitrary issuers from untrusted headers/payloads.
2. **Check format and size limits** to prevent malformed payloads.
3. **Verify signature** with an appropriate algorithm and public key from trust-bound JWKS/metadata, handling key rotation.
4. **Block disallowed algorithms**, preventing HS/RS confusion or input-controlled `none` algorithms.
5. **Verify token type/profile** when separating access tokens from ID tokens (such as the `typ` header per appropriate profile).
6. **Verify `iss` and `aud`**, ensuring the token came from a trusted source and targets the receiving API.
7. **Verify `exp` and `nbf`**, handling clock skew within approved bounds.
8. **Check scope, client, and subject** against the resource and policy; verify lifecycle status if required.
9. **For sender-constrained tokens**, verify key/certificate proof of possession and corresponding binding.
10. **Enforce per-request authorization**, including tenant, resource ownership, RBAC/ABAC, approvals, time-bound access, SoD, and risk.
11. **Write audit metadata** without raw tokens and return the appropriate outcome.

### Illustrative Pseudocode

~~~text
function authorizeApiRequest(request):
    token = extractAuthorizationCredential(request)

    if token is absent:
        return UNAUTHENTICATED

    verified = accessTokenVerifier.verify(
        token,
        trustedIssuers = configuredIssuers,
        expectedAudience = thisResourceServer,
        allowedAlgorithms = configuredAlgorithms
    )

    if verified is invalid or verified.expired:
        return UNAUTHENTICATED

    if verified.senderConstrained:
        if not validateProofAndBinding(request, verified):
            return UNAUTHENTICATED

    identity = resolveTrustedSubject(verified)
    if not lifecyclePolicyAccepts(identity, verified.client):
        return FORBIDDEN

    if not authorizationPolicyAllows(
        identity,
        verified.scopes,
        request.tenant,
        request.resource,
        request.action,
        request.context
    ):
        return FORBIDDEN

    return ALLOW
~~~

This is **conceptual pseudocode**, not complete security middleware. Real implementations require maintained libraries, revocation/introspection handling, trust policies, rate limiting, consistent caching, and tenant-isolation defenses.

### 8.2. API Gateway and Backend Must Align on Trust

An API gateway can validate tokens and pass **authenticated context** downstream to a backend. However, the backend must never trust external headers like `user-id` or `role` crafted by outsiders. The gateway → backend channel must be protected with proper internal trust. If backend APIs can be reached bypassing the gateway, they must validate tokens themselves or block direct paths.

### 8.3. Authentication vs. Authorization Errors

- **401 Unauthorized** typically signals missing or invalid authentication proof.
- **403 Forbidden** typically signals a valid identity/session lacking permission for the operation.

Avoid returning excessive details about tokens, role lists, or issuer configs to untrusted clients.

## 9. Opaque Tokens and Token Introspection

When an access token is opaque, the resource server cannot verify claims by decoding alone. It commonly queries the **authorization server** via the **token introspection** endpoint under a trust relationship.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: API request + opaque access token
    RS->>AS: Token introspection (authenticated client)
    AS->>AS: Check token validity and attributes
    AS-->>RS: Active status and allowed metadata
    RS->>RS: Audience, scope, lifecycle, and RBAC/ABAC
    RS-->>C: API result
~~~

Illustrative introspection response, solely to explain structure:

~~~json
{
  "active": true,
  "client_id": "reports-web",
  "token_type": "Bearer",
  "scope": "reports:read",
  "sub": "person-2046",
  "aud": "https://api.reports.example.org",
  "exp": 1795403100
}
~~~

**`active=true` does not automatically permit every operation.** The RS must still verify audience, scope, and business permissions. The introspection channel needs client authentication/authorization, TLS, data protection, and access limits.

### Caching Introspection

To cut latency, an RS may cache introspection results per policy. In return, **caching delays reflecting revocation**. For sensitive systems, tune cache TTLs, event-driven cache invalidation, and Leaver cut-off requirements. You cannot simultaneously keep multi-hour caches and guarantee instant revocation without another update mechanism.

### When the AS Is Unavailable

Design must specify **fail-closed** or alternative handling based on risk and application nature. Never allow all requests by default simply because the introspection endpoint is temporarily failing.

## 10. Scope, Audience, Roles, and ABAC Are Distinct Dimensions

**Scope** expresses the delegated capability granted to a client, such as reading reports or calling an API. **Audience** identifies the receiving API/resource. **Role** represents business privilege groupings under **RBAC**. **ABAC** evaluates identity, resource, and context attributes.

### Example

A token for the reporting API carries:

- audience: `reports-api`;
- scope: `reports:read`;
- subject: Lan;
- client: `reporting-web`.

Lan sends a request to read a report belonging to **Finance**. The API must still verify whether **Lan currently has permission for Finance reports**, not just check `reports:read`. If Lan works in Sales, the scope allows invoking the read API capability, yet **does not grant access to Finance data**.

| Control Layer | Question | Example |
|---|---|---|
| **Audience** | Was the token issued for this exact API? | `reports-api` |
| **Scope** | Which category of operations may the client perform? | `reports:read` |
| **Identity/lifecycle** | Does the subject still hold a valid relationship? | `ACTIVE` |
| **RBAC** | Does the subject hold a matching role? | `Finance-Reader` |
| **ABAC** | Do attributes and context allow it? | `department=Finance`, `recordOwner` |
| **Resource ownership** | Is access allowed for the specific object? | Report of an assigned unit |
| **SoD/approval** | Is there a segregation-of-duties conflict or missing approval? | Cannot approve a transaction one created |

**Avoid using one ultra-broad scope across every API** merely for integration convenience. That widens blast radius if a token leaks. Request tokens with **narrow scopes and audiences**, least privilege, bounded lifetimes, and matching clients.

### The `resource` Parameter

In OAuth, deployments supporting **Resource Indicators** allow clients to specify target resources when requesting tokens. This helps the AS mint tokens for the right audience. Check product docs to confirm AS support; never assume all token endpoints accept identical parameters.

## 11. Token Lifetime and Residual Access Risk

**Access tokens normally expire.** Short lifetimes bound how long a stolen or retained token can be used after a JML event. However, short tokens **do not replace revocation** when rapid cut-off is required.

### Typical Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Requested: Client requests token
    Requested --> Issued: Grant and policy valid
    Requested --> Denied: Conditions unmet
    Issued --> Active: RS accepts token
    Active --> Expired: Past exp limit
    Active --> Revoked: AS/RS marks unacceptable
    Active --> BlockedByPolicy: Lifecycle/permission changed
    Active --> Active: Subsequent valid request
    Expired --> [*]
    Revoked --> [*]
    BlockedByPolicy --> [*]
    Denied --> [*]
~~~

**Note:** A self-contained JWT can still **verify its signature and remain within `exp`** even after the AS records revocation, if the RS checks only signature/`exp` without an update mechanism. The diagram depicts **policy-level acceptability**, not a guarantee that every system supports instant revocation.

### Timestamps to Observe

- **`issuedAt` / `iat`:** when the token was issued.
- **`notBefore` / `nbf`:** when the token becomes usable, if present.
- **`expiresAt` / `exp`:** expiration boundary.
- **`revokedAt`:** when AS/RS recorded revocation per implementation.
- **`lastAcceptedAt`:** last time an RS actually accepted the token if logged appropriately.
- **Leaver `effectiveAt`:** timestamp when the organization requires access to terminate.

The window from **`effectiveAt`** to **`lastAcceptedAt`** or until resource servers verify blocking is a useful indicator of residual risk, within system observability limits.

### No Single TTL Fits Every Service

Financial APIs, privileged actions, sensitive data access, and low-risk read APIs may demand different TTLs and check mechanisms. Balance **risk, performance, user experience, and revocability**. Do not claim a value like 5 or 60 minutes is a universal standard requirement.

## 12. Revoking Access Tokens and Limitations to Understand

**Revocation** is the decision to make a token no longer acceptable. OAuth includes a **token revocation endpoint** when supported; how that decision reaches and takes effect at resource servers depends on architecture.

| Token Pattern | Available Revocation Enforcement Mechanisms | Limitations |
|---|---|---|
| **Opaque + introspection** | AS reports `active=false`, RS re-queries | Introspection cache introduces lag |
| **Self-contained JWT** | Short TTL, ID-based denylist, subject status lookup, API gateway, event-driven policy | Checking only signature and `exp` misses new revocation decisions |
| **Sender-constrained** | Revoke token and/or bound key/certificate | Token binding does not replace lifecycle policy |
| **Refresh token** | Revoke at AS, rotation/reuse detection when applied | Already-issued access tokens may stay valid until RS blocks |
| **App session** | Destroy session/cookie at RP or trigger logout | Does not revoke standalone API tokens automatically |

### Distinguishing Operations

1. **Stop minting new tokens:** AS stops issuing new access tokens for the subject/client.
2. **Revoke refresh tokens:** prevents clients from continuing to renew sessions/tokens per policy.
3. **Revoke existing access tokens:** RS must receive or look up revocation status.
4. **Terminate SSO/app sessions:** affects interactive users, not synonymous with every API credential.
5. **Revoke entitlements or accounts:** updates RBAC/ABAC, SCIM/APIs, and target accounts.
6. **Revoke machine credentials:** deletes/rotates related API keys, certificates, or client secrets.

**Locking only the IdP account does not ensure already-issued self-contained access tokens stop immediately.** If urgent cut-off is needed, design additional RS/gateway controls or near-real-time state validation.

### Logout and Tokens

When a user clicks “sign out,” the app may delete its session and revoke refresh token usage. Yet a **previously copied access token** can keep working if the RS lacks a blocking mechanism. Never treat a sent logout notice as proof all access tokens are invalidated.

## 13. Protecting Access Tokens in Transit and Storage

Access tokens are **sensitive credentials**. Whether JWT or opaque, they must never appear in routine logs, URLs, analytics, emails, operational docs, or source code.

### In Transit

- Use properly configured **HTTPS/TLS** across clients, AS, gateways, and RSs.
- Send bearer tokens in the **`Authorization` header** per appropriate mechanism, never in URL query strings.
- Prevent leaks via **`Referer`, browser history, reverse proxy access logs, crash reports**, and monitoring systems.
- Never return raw tokens in error messages or tickets.
- Never pass an access token for one audience to another service outside the delegation contract; use an appropriate token issuance mechanism when calling multiple APIs.

### In Browsers / Web Apps

Browsers face risks from **XSS, malicious extensions, compromised devices**, and leaks through third-party libraries. Do not default to storing long-lived bearer access tokens in **`localStorage`** as a universal rule.

**Backend-for-Frontend (BFF)** can keep access/refresh tokens server-side while the browser uses a protected session cookie. For SPAs without a backend, apply OAuth patterns for browser-based apps, PKCE, TTLs, script/XSS defenses, and risk-appropriate storage; never claim any single client-side storage mechanism is completely immune.

### On Mobile and Backend

- Use **OS secure storage/keystore** when appropriate for mobile apps.
- On backends, keep tokens and client secrets in controlled memory/secret stores; avoid environment dumps and sensitive data logging.
- Limit permissions and lifetimes; isolate tokens by environment, app, and audience.
- When automated services need access, prefer **workload identity, short-lived credentials, and secret managers** over static ownerless tokens.
- On potential token compromise, revoke as supported, audit sessions/clients/permissions, and investigate usage trails.

### What an Access Token Does Not Prove

A strong token does not prove the endpoint is malware-free, the operation wasn't social-engineered, the user is still employed, or the request is authorized for specific data. Protecting tokens is essential, while **authorization at the resource server** remains independent.

## 14. How Access Tokens Coordinate with IdP, SSO, and SCIM

In IAM, three capabilities are often confused:

- **SSO/OIDC:** IdP authenticates the user and lets apps establish federated sessions.
- **OAuth access token:** authorizes a client to access APIs/resource servers within scope.
- **SCIM provisioning:** creates/updates/disables users/groups and identity attributes in target systems.

### Example

Lan succeeds at SSO login into a portal. The portal needs to read reports via an API. It obtains a valid access token for `reports-api` and calls the API. Meanwhile, IAM uses SCIM to sync the `Finance-Reader` group into the reporting system.

If **SSO succeeds** yet SCIM has not granted the group, the API may return **403** for insufficient permissions. If **SCIM granted the group** yet the access token has the wrong audience or expired, the API may return **401**. If both succeed yet Lan requests another unit's report, ABAC policies can still deny it.

### Layers to Evaluate Separately

| Layer | Outcome to Verify |
|---|---|
| **Identity proofing** | Verified the right person and source to required level |
| **Enrollment** | Account/authenticator properly bound |
| **Authentication** | Proper auth session, MFA/step-up when needed |
| **OAuth issuance** | Token issued to right client, audience, scope, lifetime |
| **Resource server validation** | Token valid, from trusted source, right purpose |
| **RBAC/ABAC** | Person/app allowed to act on specific resource |
| **SCIM/provisioning** | Target account, groups, and entitlements match desired state |
| **Reconciliation** | Observed reality has no residual permissions/records |

**Never use a client-supplied claim like `isAdmin=true` in place of RBAC/ABAC sources.** If the AS embeds permissions inside tokens, the RS still requires a trust contract, matching audience, and a strategy to update rights when status changes.

## 15. Access Tokens in Joiner: Issuing to the Right Person at the Right Time

### 15.1. Valid Workflow

1. **HRIS emits Joiner event** with `personId`/`relationshipId` and `effectiveAt`.
2. **IAM/IGA verifies source**, correlates identity, and completes proofing/enrollment per policy.
3. **IdP/AS prepares account and policy**; never opens permissions ahead of approved timing or conditions.
4. **New hire enrolls MFA/security key** or accepted authentication method.
5. **App receives SSO authentication result**, then requests an access token for the required API/scope.
6. **AS evaluates subject/client and policy** before minting tokens.
7. **RS verifies token and permissions**, not just token existence.
8. **SCIM/API connector reconciles accounts and groups** at target systems and handles drift.

If HRIS created an account ahead of the start date, the AS may still need to **block token issuance or API access** until `effectiveAt`. A user object existing at the IdP does not prove the person is authorized to process work data yet.

### 15.2. Avoid Issuing Tokens to the Wrong Account

Emails and usernames can collide or change. User tokens must bind to a trusted identity via issuer/subject mapping; when a new hire reuses a former employee's email, RSs/apps must never inherit permissions merely from matching email.

### 15.3. Completion Notification

An “activated” status should rely on verified **account and entitlement states**, not merely that the AS returned an access token. A narrow-scope token does not guarantee the application received all entitlements needed for the job.

## 16. Access Tokens in Mover: Risk of Old Permissions Remaining Valid

**Mover** is when an employee changes role, department, contract, or access scope. It can alter RBAC/ABAC, client-granted scopes, and MFA requirements.

### The Problem of Tokens Issued Before the Change

Suppose Lan held the `Sales-Exporter` role and received a JWT access token carrying export claims with 30 minutes left before `exp`. Lan then moves to Finance and `Sales-Exporter` is revoked in IAM.

If the API only checks signature/`exp` and accepts the **old role embedded in the token**, Lan can keep exporting data until the token expires. This is a form of **privilege lag**.

### Mitigation Approaches

- Recompute desired state from authoritative sources and approvals; revoke old rights rather than only adding new ones.
- Limit scopes/TTLs for sensitive APIs, avoiding long-lived broad tokens.
- For high-risk actions, check **current permission state** at the RS/policy engine instead of trusting old role claims alone.
- If using introspection, tune caching/revocation to reflect changes on time.
- Consider revoking tokens/sessions upon sensitive role changes per policy.
- Inspect related **direct grants, group memberships, SSO sessions, local accounts, and client tokens**.
- Enforce **stronger step-up/MFA** before new privileges when needed.
- Reconcile effective permissions on apps and record any exposure window if old rights lingered.

**Raising MFA assurance or issuing a new access token does not erase old permissions on target systems.** Mover requires both authorization updates and properly scoped revocation.

## 17. Access Tokens in Leaver: Actually Cutting Access

**Leaver** is when residual token risk becomes acute: the user no longer holds a valid relationship, yet previously issued tokens may still work. Distinguish **stopping new issuance** from **invalidating already-issued credentials**.

### Layered Leaver Runbook

| Layer | Action | Required Evidence |
|---|---|---|
| HRIS/IAM | Verify separation event, `effectiveAt`, identity, and relationship | Authoritative source, version, timestamp |
| IdP/AS | Disable/restrict account and **stop issuing new tokens** for ended relationship | Token issuance policy / identity state |
| Refresh token | Revoke ability to request new access tokens | Revocation/rotation state at AS |
| Access token | Block active tokens via RS/gateway, introspection, denylist, or bounded TTL | Verified RS rejects out-of-policy tokens |
| SSO/app session | Terminate sessions and app tokens as supported | Session state across each RP/SP |
| SCIM/API | Deactivate accounts, remove groups and target permissions | Account and entitlement readback |
| API key/SSH key | Revoke credentials outside OAuth | Key/token list at target systems |
| VPN/cloud/PAM | Block connections / privileged roles | Actual state at target systems |
| Related service accounts | Transfer owner, review/rotate secrets the leaver may know | New owner, secret state, approved rights |
| Audit/reconciliation | Record drift, timestamps, and open exceptions | Ticket, evidence, owner, deadline |

### Example of a Token Remaining Valid After Locking the IdP

- **17:00:** HRIS Leaver becomes effective.
- **17:00:05:** IdP locks the user; AS issues no new access tokens.
- **17:01:** A JWT issued at 16:55 still has `exp` at 17:25.
- **17:02:** If the API checks only signature/`exp`, it can accept this JWT despite the ended work relationship.
- **17:03:** RS checks lifecycle or receives the revocation event; subsequent requests are blocked per deployed mechanism.
- **17:05:** App sessions and standalone credentials are revoked while reconciliation continues.

These timestamps are **hypothetical examples**, not SLA guarantees. APIs requiring emergency cut-off must apply immediate mitigations rather than waiting for token expiry if risk does not allow it.

### Do Not Treat Logout as Deprovisioning

Logging out at the IdP may not terminate copied API access tokens or other app sessions. **Complete Leaver** must be evaluated across **all access paths in scope**, including OAuth and non-OAuth credentials.

## 18. Machine-to-Machine, Service Accounts, and Workload Identity

An access token can represent a **client/workload**, not a human user. In client credentials, the subject or identifying field follows the issuer's profile; never fabricate an employee subject when no specific human delegated access.

### Design Principles

- Each service/app should have a managed **client identity** and technical owner.
- Grant **minimal scopes and audiences**; never use one shared token across all organizational APIs.
- Prefer **strong client authentication** or suitable workload identity/federation over long-lived static client secrets whenever possible.
- Protect keys/certificates/secrets in a **secret manager or trusted infrastructure**; never embed them in source code or CI logs.
- Bound access token age and protect refresh tokens if a grant permits them; do not assume client credentials always uses refresh tokens.
- Tie token lifecycles to a **workload/service registry**, not solely HRIS.
- When a workload retires, revoke client permissions and credentials; when an owner leaves, **transfer ownership and review secrets** rather than blindly deleting a production workload.
- Reconcile purposeless tokens/clients, cloud rights, and residual API keys.

### Token Exchange and Confused Deputy

In multi-service architectures, exchanging a token for another audience may require a designed, approved **token exchange** mechanism. Never simply **forward a bearer token** from service A to B and let B use it across arbitrary resources. Audience rules, inter-component delegation, and the acting principal must be clear to prevent **confused deputy** and privilege escalation.

## 19. Common Security Risks and Preventions

| Mistake or Attack | Consequence | Mitigation |
|---|---|---|
| API accepts ID token instead of access token | Token used at wrong recipient | Separate token types, audiences, and profiles |
| Decoding JWT without verifying signature | Forged payloads may be accepted | Verify signature, allowed algorithms, and trusted keys |
| Skipping audience validation | Token for API A replayed on API B | Enforce exact `aud`/resource |
| Trusting attacker-supplied issuer/JWKS URL | Accepts keys from untrusted source | Trust configured issuers and controlled key rotation |
| Token leaked via URL/logs | Attacker replays bearer token | Proper headers, TLS, redaction, token protection |
| JWT holds sensitive PII | Anyone holding token reads payload | Minimize claims; never equate JWS with encryption |
| Overly long access token lifetime | Residual access after Mover/Leaver | Appropriate TTL, revocation/state checks |
| Unprotected refresh tokens | Enables prolonged new token minting | Secure storage, rotation/revocation |
| Overbroad scopes | Amplifies blast radius on leak | Least privilege and resource-specific tokens |
| Checking only scope | Accesses another user's/tenant's data | Object-level RBAC/ABAC, tenant isolation |
| Checking only DPoP/mTLS header presence | No real proof-of-possession | Verify proof, binding, replay, key ownership |
| Overly long introspection cache | Revocations fail to reflect on time | Cap cache, invalidation, risk-based policy |
| Disabling only IdP on Leaver | JWT/session/API keys keep working | Multi-layer revocation and RS readback |
| Reusing tokens across services | Wrong audience or confused deputy | Audience restrictions, controlled token exchange |
| Ownerless bot tokens | Nobody revokes or rotates them | Registry, owner, review cycles, retirement cleanup |
| Replaying stale JML jobs | Re-opens revoked permissions | Versioning/fencing, authoritative source checks |

**Token substitution/mix-up** attacks can also occur when apps accept tokens from multiple issuers or tenants without strict context binding. Verify **issuer, audience, client/subject, tenant, and protocol** per each API's contract.

## 20. Auditing and Monitoring Access Tokens

### What to Log

Never log raw token values. Record metadata sufficient for traceability:

- **Token issuance events:** issuer, client ID, subject/workload ID, audience, scope, `iat`/`exp`, policy/version.
- **API requests:** resource server, operation, correlation ID, authorization outcome, safely handled token identifier if available.
- **Denial events:** wrong audience, issuer, `exp`, signature, scope, lifecycle, sender proof, or policy.
- **Revocation events:** authorized actor, timestamp, token/credential type, propagation status to RSs.
- **JML:** person/relationship ID, `effectiveAt`, policy change, deprovisioning connectors, and readback outcomes.
- **Exceptions:** APIs lacking immediate revocation, cache TTLs, owners, compensating controls, and deadlines.

Token IDs, claims, and subjects can be **sensitive or behavior-correlating data**. Protect logs with access controls and retention limits, logging only what is needed. Never put access tokens, refresh tokens, client secrets, private keys, or session cookies into SIEMs, analytics, tickets, or routine screenshots.

### Useful Metrics

| Metric | Interpretation |
|---|---|
| **Token validation failure rate** | Signature, issuer, audience, expiry, and format errors |
| **Insufficient-scope/authorization denials** | Rejections due to permissions/tenant/resource |
| **Expired/revoked token acceptance incidents** | Cases where unacceptable tokens were still honored |
| **Effective-to-block latency** | Time from Leaver/Mover block milestone until RS verifies blocking |
| **Access token TTL distribution** | Token ages by client, resource, and sensitivity |
| **Introspection latency/cache age** | Performance impact and revocation reflection lag |
| **Residual token-related access** | Access occurring after relationship or entitlement ended |
| **Refresh token reuse alerts** | Signals of leaked/compromised refresh tokens if supported |
| **Unknown-owner OAuth clients** | Client/workload identities lacking owners or approvals |
| **Audience/scope overbreadth** | Tokens carrying broader reach than integration needs |
| **Token revocation coverage** | Share of APIs enforcing revoked-token blocking as required |
| **Audit/reconciliation coverage** | APIs, principals, and credentials verifiable in practice |

Never declare “100% of access tokens revoked” solely because the AS accepted a revocation call. If RSs lack proof of stopping token acceptance or local credentials remain, explicitly record **observability limits**.

## 21. Access Token Incident Runbook

When an API keeps allowing unwanted access or a client reports token errors:

### Step 1 — Identify the Failure Layer

- **Cannot obtain token:** check OAuth grant, client authentication, redirect URI, PKCE, requested scopes, and AS policy.
- **Got token, API returns 401:** check expiry, issuer, signature, audience, token type, and sender proof.
- **API returns 403:** check scope, RBAC/ABAC, tenant, object ownership, and lifecycle.
- **Leaver still calls API successfully:** check whether AS stopped minting new tokens, whether old token is JWT or opaque, whether RS enforces revocation, and which caches/tokens/sessions remain.

### Step 2 — Collect Exact Minimum Evidence

Gather **client ID, issuer, audience, resource, correlation ID, safely masked/transformed token ID, issued/expiry times, policy version, lifecycle state, and HTTP status**. Never ask users to paste raw access tokens into tickets or chat.

### Step 3 — Check Source Status and Permissions

Cross-check HRIS/relationship, IGA approvals, role mappings, resource policy, user/client status, and latest Mover/Leaver events. Do not replay old permissions to “fix a 403” if access was legitimately revoked.

### Step 4 — Choose Remediation

| Issue | Appropriate Remediation |
|---|---|
| Token expired | Obtain a new token via valid grant; do not disable `exp` checks |
| Wrong audience/issuer | Fix resource/issuer configuration and request proper token |
| Wrong scope | Review needed permissions, approve only least privilege |
| Signature/`kid` error on rotation | Fix JWKS/trust/cache source; do not disable verification |
| Opaque introspection failing | Restore AS/connectivity and enforce risk-based fail behavior |
| Token leaked | Revoke, check replay exposure, and investigate logs |
| JWT still works after Leaver | Block at RS/gateway or status policy; clean up sessions/other credentials |
| Stale role claim after Mover | Update policy, revoke tokens if needed, shrink TTL/cache, and read back |
| Workload owner became Leaver | Transfer owner, revoke/rotate secrets, and review scopes |

### Step 5 — Reconcile and Close

Verify **legitimate requests still succeed** and **unauthorized requests are rejected** at the API in scope. Record token/session/entitlement status, verification time, and remaining gaps. If a risky access path cannot yet be closed, open an incident with owner, SLA, and compensating control rather than concluding “AS returned success.”

## 22. End-to-End Scenario: Access Tokens Across Joiner, Mover, and Leaver

Suppose **Minh** joins the sales team, using an SSO portal and a reporting API.

**Joiner — Start Date:** HRIS emits an event with a stable identity ID and effective date. IAM verifies proofing/enrollment; IdP lets Minh log in with MFA. The reporting client requests an access token via Authorization Code Flow with PKCE. The AS issues tokens only once policy permits. The resource server checks audience, scope, and current `Sales-Reader` rights rather than signature alone.

**Active Employment:** Minh calls the API to read Sales reports. Tokens live briefly per policy; any refresh token is stored securely by the client. When calling a Finance report, the API denies it because RBAC/ABAC forbids it, despite the token holding a read-reports scope.

**Mover — Transfer to Finance:** HRIS emits a role change. IAM revokes obsolete Sales groups and grants Finance after approval. An old access token of Minh's remains unexpired with a `Sales` claim. Sensitive APIs must check current permission states or proper revocation mechanisms so Minh cannot keep reading out-of-scope Sales data. Issuing a new Finance token **does not destroy the old token**.

**Token Leak Detected:** Monitoring detects Minh's token written to a service's logs. Security responds within token scope: revoking or blocking usage at the RS, scrubbing/isolating logs containing secrets per procedure, checking anomalous requests, and assessing related refresh tokens, client secrets, and sessions. Do not merely reset a password and consider it resolved.

**Leaver — Effective Termination:** AS stops minting new tokens for Minh; refresh tokens are revoked. Resource servers must block unexpired access tokens via appropriate mechanisms, especially financial APIs. IAM simultaneously deactivates accounts via SCIM and handles app local sessions/tokens/API keys. Reconciliation confirms actual access has ended. If a legacy system lacks instant revocation checks, the workflow logs an exception and applies risk-based mitigations.

**Rejoiner — New Relationship:** Minh returns in another department. Account linking must verify the new relationship and new permissions, never resurrecting old access tokens, client grants, or sessions. The identity may keep its historical key while permissions follow current policy.

Lesson learned: **an access token is scoped, time-bounded authorization evidence; its lifecycle must depend on current permissions and identity relationships, not solely on `exp` or one SSO app's state**.

## 23. Checklist for Secure Access Token Implementation in IAM

1. **Clear purpose:** Are access tokens for resource servers separated from OIDC ID tokens for relying parties and refresh tokens for clients?
2. **Trusted sources:** Does the resource server pin and change-control issuer/JWKS/introspection configs?
3. **Signature/profile:** Are JWTs verified for signature, algorithm, token type, and key rotation rather than only decoded?
4. **Audience:** Are tokens issued for and accepted solely by the right API/resource?
5. **Scope:** Are token scopes narrow and aligned with grant/client, avoiding broad defaults?
6. **Timing:** Are `exp`/`nbf`/`iat` handled accurately with bounded clock skew and risk-based TTLs?
7. **Users/tenants:** Are subjects/clients/tenants linked to true identities, never inferred from email/username alone?
8. **Authorization:** Does the API enforce RBAC/ABAC, object permissions, SoD, and lifecycle beyond token checks?
9. **Bearer security:** Are tokens transmitted over TLS in proper headers, kept out of URLs/logs/analytics/chat?
10. **Sender constraints:** If using mTLS/DPoP, does the RS genuinely verify proofs and key bindings?
11. **Grants:** Do interactive clients use modern flows like Authorization Code+PKCE, and workloads use proper grants without human passwords?
12. **Introspection:** Are opaque tokens introspected over trusted channels with managed cache/expiry/revocation?
13. **Refresh tokens:** Are they protected with rotation/revocation and anomaly handling as supported?
14. **Sessions:** Are IdP logout, app sessions, and unexpired access tokens distinguished?
15. **Joiner:** Are tokens issued only after identity, enrollment, and relationship effective conditions are met?
16. **Mover:** Are old permissions and stale tokens/cached claims revoked or re-evaluated per risk?
17. **Leaver:** Has the AS stopped minting, RS stopped honoring stale tokens, and SCIM/APIs and standalone credentials been handled?
18. **Non-human:** Do service/client credentials have owners, registry entries, minimal scopes, expiry, rotation, and retirement revocation?
19. **Observability:** Do logs carry correlation IDs without raw tokens and support measuring revocation latency?
20. **Reconciliation:** Have actual API/account/credential states been verified with coverage gaps explicitly documented?

### Key Takeaway

**An OAuth access token is a credential enabling a client to access the right resource server within a specific authorization scope; it is not an OIDC ID token and does not prove a user may perform all actions.** The resource server must verify **issuer, audience, signature or introspection status, timing, scope, subject status, and RBAC/ABAC**. Bearer tokens must be guarded like secrets; DPoP or mTLS can add sender constraints without replacing authorization controls. Across **Joiner–Mover–Leaver**, organizations must manage **issuance, lifetime, renewal, revocation, and reconciliation** alongside IdP/SSO, SCIM, app sessions, and machine credentials to prevent **residual access**.
