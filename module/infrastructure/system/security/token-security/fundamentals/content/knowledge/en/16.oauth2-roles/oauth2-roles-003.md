# Authorization server role

## Learning objectives

After this lesson, you will be able to:

- State the exact role of the **Authorization Server (AS)** among the four foundational roles of OAuth 2.0: **Resource Owner**, **Client**, **Authorization Server**, and **Resource Server**.
- Distinguish the AS's responsibility for **issuing and managing tokens** from the Resource Server's responsibility for **validating tokens and deciding resource access**.
- Describe how the AS authenticates clients, evaluates authorization, verifies **grants**, determines **scope/audience**, issues access tokens, and manages refresh tokens.
- Understand AS endpoints such as the **authorization endpoint**, **token endpoint**, **revocation**, **introspection**, and **metadata/JWKS**, along with their corresponding trust boundaries.
- Distinguish an **OAuth Authorization Server**, **Identity Provider (IdP)**, and **OpenID Provider (OP)** in OIDC; understand why **an ID token does not replace an access token**.
- Apply security principles with **Authorization Code + PKCE**, client authentication, token lifetimes, key rotation, refresh token rotation, sender-constraining, and least-privilege issuance controls.

## 1. Where does the Authorization Server sit in OAuth 2.0?

OAuth 2.0 is an **authorization framework**: a client is granted bounded access to protected resources through credentials and workflows controlled by an Authorization Server.

The four core roles:

| Role | Question it resolves | Example |
| --- | --- | --- |
| **Resource Owner** | Who owns or has the ability to authorize access to the resource under the OAuth model? | A user who owns order data; or an organizational entity represented per policy. |
| **Client** | Which application is requesting access to the resource? | Web dashboard, mobile app, batch worker. |
| **Authorization Server (AS)** | Who handles authorization, verifies grants/clients, decides token issuance, and manages token lifecycles? | An identity/authorization service at `identity.example.test`. |
| **Resource Server (RS)** | Which API holds the protected data and verifies whether a request is permitted to execute? | Orders API, Payments API. |

Illustrative diagram:

~~~mermaid
flowchart LR
    RO["Resource Owner / End-User"] -->|"Grants authorization when flow requires"| AS["Authorization Server"]
    C["OAuth Client"] -->|"Requests authorization / exchanges grant"| AS
    AS -->|"Issues access token (and RT when appropriate)"| C
    C -->|"Access token + request"| RS["Resource Server"]
    RS -->|"Checks token / status (when needed)"| AS
    RS -->|"Returns only permitted resources"| C
~~~

The arrows represent a **responsibility model**, not that every API request must call the AS directly. With signed JWTs and trusted keys held by the RS, the RS can verify many properties **offline**. With opaque tokens, the RS typically needs lookup/introspection per contract.

**One-sentence summary:** The Authorization Server **issues and manages authorization represented as tokens**, while the Resource Server **enforces resource access control** when receiving requests.

## 2. What problem does the AS solve?

Before OAuth, a third-party application might be asked to hold a user's password to call APIs on the user's behalf. That approach exposes root credentials, makes it hard to limit permitted actions, and makes per-application revocation difficult.

OAuth reshapes the trust boundaries:

1. **The Client does not need to receive the user's password** in standard Authorization Code flows.
2. The AS authenticates the user when required by the flow and policy, then processes authorization.
3. The Client receives an **access token** with restricted scope, audience, and lifetime.
4. The RS receives the access token and enforces access limits.
5. Authorizations/refresh tokens can be managed, expired, or revoked without changing the user's password.

The AS centralizes **token issuance** policies, such as:

- Which clients are registered and which grants may they use?
- Which scopes did the user or resource owner authorize?
- Which scopes and audiences may the client receive?
- Which resource is the token intended for, and until when is it valid?
- Should a refresh token be issued, and under what constraints?
- Is user reauthentication, step-up, or risk-condition checking needed?
- When a grant/session is revoked, may new tokens still be issued?

At the same time, the AS **does not automatically know** every business condition inside the Orders API—for example, whether an order is locked, whether the creator is forbidden from self-approving, or whether the resource's tenant changed.

## 3. How do authentication and authorization differ at the AS?

In a user-facing flow, the AS may need to verify the user's identity via a login session, password, passkey, MFA, or a federated IdP. That is **authentication**: identifying and verifying the principal.

Next, the AS evaluates **authorization**: whether the client can be granted access as requested, with what scope, resource, and conditions.

Example:

~~~text
User: employee A
Client: dashboard-web
Requested scope: "orders:read payments:refund"
AS policy:
    dashboard-web is allowed to request orders:read
    dashboard-web is not allowed to receive payments:refund
Grant result:
    issue access token with only "orders:read", or deny per policy
~~~

Successful user authentication **does not mean the AS must grant every scope requested by the client**. Nor does a user clicking agree (**consent**) automatically expand permissions beyond organizational policy.

### Not every flow involves a signed-in user

With **`client_credentials`**, the client requests a token under the permissions of the application or workload itself:

~~~text
Client: nightly-report-worker
Grant: client_credentials
Requested resource: reports-api
Requested scope: "reports:generate"
Interactive End-User: not required
~~~

Here the AS authenticates the client and evaluates machine-to-machine issuance policy; it should not invent a fake user simply because some token profiles include a **`sub`** claim.

**The AS can handle both End-User authorization and client authorization**, depending on the grant. OAuth 2.0 does not mean "sign in with OAuth" in every scenario.

## 4. Distinguishing Authorization Server, Identity Provider, and OpenID Provider

These three labels often appear together in an IAM product, yet **are not completely synonymous**.

| Concept | Core function | Commonly associated tokens/artifacts |
| --- | --- | --- |
| **OAuth 2.0 Authorization Server** | Processes grants and issues tokens for resource access. | Access token, possibly refresh token. |
| **Identity Provider (IdP)** | Service that authenticates/asserts identity under a protocol or identity system. | Authentication session, assertions, or identity claims. |
| **OpenID Provider (OP) in OIDC** | Provides OIDC authentication services to relying parties; also serves the OAuth Authorization Server role per OIDC. | **ID token**, UserInfo, and related OAuth tokens. |
| **Resource Server** | Protects API resources and enforces permissions. | Validates access tokens, scopes, audience, and business policies. |

One product can act as both AS and IdP/OP. However, **an OAuth AS is not required to be an OIDC OP**, and the mere presence of an access token does not prove a user underwent an authentication event meeting the client's requirements.

### Access tokens and ID tokens have different recipients

In OIDC:

- An **ID token** describes End-User authentication event details for the **client/relying party**. The client validates the token per OIDC rules, including issuer, audience, timestamps, and other constraints.
- An **access token** is issued for the client to call a **Resource Server**. The RS must check the audience intended for the API, scope, and resource policies.
- A **refresh token**, if issued, is used at the AS **token endpoint** to obtain new tokens; never send RTs to a Resource Server.

For example, an ID token with **`aud=dashboard-web`** must never be used in place of an access token to call an Orders API requiring **`aud=orders-api`**.

## 5. Two core endpoints of the Authorization Server

The AS typically exposes two primary OAuth endpoints:

### 5.1 Authorization endpoint

The **authorization endpoint** participates in user-agent interactive flows to request authorization. In the **Authorization Code** flow, the client redirects the browser to this AS endpoint.

Illustrative request:

~~~http
GET /oauth2/authorize?response_type=code&client_id=dashboard-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&state=EXAMPLE_RANDOM_STATE&code_challenge=EXAMPLE_CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: identity.example.test
~~~

This abbreviated example uses placeholders; real **`state`**, **`code_challenge`**, and random values must be generated per protocol rather than hardcoded.

Here the AS may:

1. Identify the client and validate request parameters.
2. Verify **`redirect_uri`** against registered URIs per applicable rules.
3. Validate the client, grant, and scopes requested by the client.
4. Authenticate the resource owner when required by flow and policy.
5. Display consent or apply existing authorization if appropriate.
6. Issue an **authorization code** bound to the client, redirect URI, PKCE, and authorization.
7. Redirect the user agent back to the client's valid callback with the appropriate result.

The AS must never send an authorization response containing sensitive codes to an unverified redirect URI. Neither `redirect_uri` nor follow-up parameters may become an **open redirect**.

### 5.2 Token endpoint

The **token endpoint** handles exchanging a valid grant for tokens, typically via **HTTP POST** with **`application/x-www-form-urlencoded`** and **TLS**.

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=dashboard-web&code=EXAMPLE_CODE&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=EXAMPLE_VALID_VERIFIER
~~~

This request illustrates a public client and omits other profile-specific details. If the client is a **confidential client**, client authentication must be included per its registered method. A public client must never treat a client secret embedded in JavaScript or a mobile app as a trustworthy secret.

At the token endpoint, the AS must verify:

- The grant was issued by the AS and is still valid.
- The grant matches the right client and registered flow.
- The authorization code is unused, unexpired, and matches the bound redirect URI/constraints.
- **PKCE `code_verifier`** matches `code_challenge` when required.
- Client authentication or sender-binding proof per profile.
- Authorized scope, target audience/resource, and policy are still permitted.
- Output tokens carry claims, TTL, and token type conforming to the contract.

A client simply sending a valid **`grant_type`** string does not earn a token. The AS must evaluate **the proof and authorization** tied to that grant.

## 6. Authorization Code + PKCE flow: how does the AS orchestrate it?

An end-to-end flow:

~~~mermaid
sequenceDiagram
    participant U as End-User / Browser
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Orders API

    C->>C: Generates state, PKCE code_verifier, and code_challenge
    C->>U: Redirects to authorization endpoint
    U->>AS: HTTPS GET /authorize
    AS->>AS: Verifies client, redirect_uri, authentication, and consent/policy
    AS-->>U: Redirects to callback with authorization code and state
    U->>C: Code and state
    C->>C: Validates state, binds code to initial session
    C->>AS: HTTPS POST /token, code + verifier + client auth if needed
    AS->>AS: Verifies one-time code, client, PKCE, redirect, grant/policy
    AS-->>C: Access token and RT/ID token if appropriate
    C->>RS: HTTPS request + access token with matching audience
    RS->>RS: Verifies token, scope, principal, and resource permissions
    RS-->>C: Data or denial
~~~

### What is the AS responsible for regarding the authorization code?

The authorization code must be bound to the **client**, **redirect URI**, and security conditions of the flow. The code must be short-lived and **single-use**.

**PKCE (RFC 7636)** binds the code to a per-transaction secret **`code_verifier`**; the authorization request sends **`code_challenge`**, and the token request sends the verifier for the AS to verify. PKCE reduces the risk of an attacker intercepting the code and exchanging it without the verifier.

**State** helps the client correlate responses with original requests and defend against session confusion/CSRF in applicable models. Depending on the profile, OIDC nonce and mix-up countermeasures also play roles. **State, nonce, and PKCE do not replace one another.**

Per OAuth 2.0 Security Best Current Practice, modern AS/clients should support applying PKCE appropriately even when clients can hold secrets, rather than assuming "a confidential client with a secret does not need PKCE".

### An example of constrained issuance

Suppose a user requests to read reports and approve refunds:

~~~text
Client: dashboard-web
Requested scopes: "reports:read payments:refund"
Client allowlist: "reports:read"
User authorization/policy: only permitted to read reports

AS result:
    access token audience = reports-api
    granted scope = "reports:read"
~~~

The AS may issue a smaller set of scopes than requested or reject per protocol and policy rules. The client must rely on the **actually granted scope**, not use the requested list to grant itself permissions.

## 7. Grant types: the AS checks different evidence per flow

| Grant | Who typically uses it? | What must the AS verify? | Interactive user on every request? |
| --- | --- | --- | --- |
| **`authorization_code`** | Web apps, SPAs, mobile apps in user flows. | Code, client, redirect URI, PKCE, authorization, and client authentication if required. | Interaction during authorization phase, not required on token request. |
| **`refresh_token`** | Clients holding a valid RT. | RT, client binding, status, still-valid authorization, rotation, and scope. | Not necessarily. |
| **`client_credentials`** | Backends/workloads acting with the client's own permissions. | Client authentication, grant allowlist, scope/resource/policy. | No. |
| **Extension grant** | Profiles such as device authorization or token exchange when supported by AS. | Per extension standard/profile and client policy. | Depends on extension. |

Never invent custom grants by checking an arbitrary self-declared parameter and issuing tokens; a grant is a **protocol and security contract**.

### 7.1 Authorization Code

The AS issues a code after resolving the authorization interaction and issues access tokens when the code is properly exchanged. **The client must not choose the final subject, scope, or audience** merely by adding unauthorized parameters to the token request.

### 7.2 Refresh Token

The AS receives the RT at the token endpoint and evaluates client/grant/policy before issuing a new AT. **Refresh tokens are never used at the RS**, and an AT expiring does not mean the RT also expired.

With **refresh token rotation**, the AS issues a new RT and invalidates the old RT per policy. If reuse of an invalidated RT is detected, the AS can treat it as a leak signal and act on the token family/session. Public clients receiving RTs need protection per OAuth 2.0 Security BCP via **rotation or sender-constraining**.

### 7.3 Client Credentials

The AS issues tokens based on **client/workload permissions**, not by default on an End-User's permissions.

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Authorization: Basic EXAMPLE_CLIENT_AUTH
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports%3Agenerate
~~~

Credentials shown are placeholders. Basic uses Base64 encoding for client credentials, **not secret encryption**; TLS is mandatory. The AS must authenticate confidential clients using registered methods such as `client_secret_basic`, `private_key_jwt`, or mTLS depending on profile.

Per RFC 6749, the AS **SHOULD NOT** issue a refresh token for `client_credentials`. Do not issue RTs for workloads merely for operational convenience when requesting a new access token via client authentication suffices.

### 7.4 Legacy grants to avoid

The **Resource Owner Password Credentials grant**, where a client collects the user's password directly, is a legacy pattern misaligned with modern security guidance; RFC 9700 requires not using this grant. For user-facing apps, prefer recommended flows such as Authorization Code + PKCE.

## 8. Which token types does the AS issue?

### Access token

An access token is a credential the client presents to a Resource Server per contract. The AS may issue tokens as:

- **JWT:** carries signed claims (or processed per profile), enabling the RS to verify certain properties locally.
- **Opaque/reference token:** a string the RS does not decode itself; the RS can query the AS via introspection or a configured verification system.
- **Sender-constrained token:** a token bound to a key/certificate per profiles like DPoP or mTLS certificate-bound tokens.

Token format **does not determine permissions**. A JWT with overly broad scopes remains risky; an opaque token can likewise be issued with excessive permissions.

### Refresh token

An RT is a credential for reissuing tokens at the AS per authorization and policy. The AS decides:

- Whether to issue an RT for the client and grant.
- Which client/grant/session/issuer the RT binds to.
- Absolute lifetime and inactivity timeout.
- What rotation or sender-constraining applies.
- Conditions under which the RT is revoked or barred from further exchange.
- Whether scopes requested on refresh remain valid.

RTs must be protected as secrets and transmitted only over HTTPS to the **token endpoint of the correct issuer**. Never put an RT in an API access token audience or use an RT to call the Orders API.

### ID token in OIDC

If the AS also acts as an **OpenID Provider** and the client uses OIDC, responses in appropriate flows may include an **ID token** describing the End-User authentication event.

**The ID token is intended for the client/relying party**; it is not an API bearer access token. The RS must accept **only the token type** the API is configured to receive.

## 9. Claims the AS must issue accurately

Example payload of an **illustrative JWT access token**:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "client_id": "dashboard-web",
  "scope": "orders:read",
  "iat": 1730000000,
  "nbf": 1730000000,
  "exp": 1730000900,
  "jti": "example-token-id-42"
}
~~~

This is a **mock payload, not a complete JWT**. Exact claims and requirements depend on the profile, such as RFC 9068 for OAuth JWT access tokens.

| Claim/info | AS responsibility on issuance | RS responsibility on receipt |
| --- | --- | --- |
| **iss** | Use configured issuer identifier and appropriate trusted key. | Trust only configured issuers; reject arbitrary self-asserted sources. |
| **sub** | Determine subject per grant/profile, never from self-declared user IDs. | Interpret subject per issuer/profile; distinguish user from service. |
| **aud** | Restrict token to permitted target Resource Server/resource. | Reject tokens not intended for this API. |
| **client_id** | Bind the authorized client when applicable to profile. | May use to check client allowance for action/API. |
| **scope** | Issue only scopes authorized by client and grant. | Check exact scopes; still enforce resource permissions. |
| **exp/nbf/iat** | Set lifetime per policy and ensure valid timestamps. | Validate timestamps with bounded allowed clock skew. |
| **jti** | Can support identification/tracing/revocation by design. | Use for revocation/replay policy only if the system defines how to check it. |
| **cnf or binding metadata** | Bind sender-constrained tokens per profile. | Verify key/certificate proof matching the token type. |

**AS-issued claims do not excuse the RS from authorization.** For example, a validly signed token containing **`orders:write`** still does not automatically let a user modify another tenant's order.

### Do not echo client-declared claims

A token endpoint must never accept:

~~~text
POST /token
grant_type=client_credentials
sub=super-admin
scope=admin:all
aud=payments-api
~~~

and blindly sign whatever fields the client sent. The AS must derive principal, scope, audience, and other attributes from **valid grants, client registration, and trusted policies**.

## 10. Scope and audience: the AS enforces least privilege

**Scope** denotes OAuth access boundaries. **Audience** denotes the intended token recipient. The AS must restrict both.

Example:

~~~text
Client: reporting-dashboard
Grant: authorization_code
Requested scope: "reports:read orders:write"
Requested resource: reports-api

AS policy:
  registered client only allowed reports:read on reports-api

Issued token:
  aud = reports-api
  scope = "reports:read"
~~~

This token must not be accepted by Orders API just because it shares the same issuer. Orders API must check its own audience.

If the AS supports **Resource Indicators for OAuth 2.0 (RFC 8707)**, the client can indicate the target resource via the `resource` parameter per contract. Supporting that parameter does not let the client freely pick any API; the AS must still apply policy and bind to client/grant.

### Scope is not per-record permission

A user might hold:

~~~text
tenant-blue: order_manager
tenant-green: order_viewer
~~~

If the AS issues a token with scope **`orders:write`**, the RS must still verify whether the user holds write permission in the **order's actual tenant**. Tenant roles or ownership can change after token issuance.

**The AS constrains permissions granted to the client/token; the RS enforces business conditions on the current resource.** The two steps complement each other.

## 11. Client registration: the AS must know whom it issues to

The AS cannot safely issue tokens simply by seeing a valid **`client_id`** string. It needs client registration records and policies.

Commonly relevant details:

| Client attribute | Security significance |
| --- | --- |
| **client_id** | Registered client identifier; not by default a secret. |
| **client type** | Public or confidential; credential protection capability and allowed methods. |
| **redirect_uris** | Valid callbacks for redirect-based flows; requires strict matching. |
| **grant types** | Flows the client is permitted to use. |
| **token endpoint auth method** | Registered client authentication mechanism, e.g., `client_secret_basic`, `private_key_jwt`, or mTLS. |
| **allowed scopes/resources** | Limits on actions and target APIs. |
| **PKCE/security requirements** | Proof requirements and code-interception defenses. |
| **lifetime/session policy** | Lifetimes and issuance rules for AT/RT for the client. |
| **rotation/binding policy** | How RTs and sender-constrained tokens are protected. |

### Public and confidential clients

A **confidential client** has a server environment able to protect secrets/private keys under operational conditions. **Public clients** such as SPAs and native apps generally cannot keep an embedded secret hidden from the device owner or code executing in the browser.

The AS must distinguish:

- **`client_id`** identifies a client registration, not strong authentication for public clients.
- **Client authentication** verifies a confidential client per its registered method.
- **PKCE** binds an authorization code to the requesting session, not replacing all client authentication policies.
- **Sender-constraining** such as DPoP/mTLS binds a token or request to a key/certificate when permitted by profile.

If an AS lets a public client switch itself to confidential simply by sending a hardcoded `client_secret`, the trust model is broken.

## 12. Supporting AS endpoints

Not every AS implements every endpoint. The endpoints below are **feature/profile-dependent mechanisms**, not interchangeable.

| Endpoint | Common standard | Purpose |
| --- | --- | --- |
| **Authorization endpoint** | RFC 6749 / OIDC | Handles authorization requests via the user agent. |
| **Token endpoint** | RFC 6749 | Validates grants and issues tokens. |
| **Token introspection** | RFC 7662 | Allows authorized callers to query token state and attributes. |
| **Token revocation** | RFC 7009 | Accepts token revocation requests per policy. |
| **Authorization Server metadata** | RFC 8414 | Publishes issuer, endpoints, and supported capabilities. |
| **JWKS URI** | JWK/JWKS standards and profiles | Publishes public keys for token/JWT verifiers per trusted configuration. |
| **UserInfo (OIDC OP)** | OIDC Core | Returns End-User claims to authorized clients. |

### 12.1 Introspection

With opaque tokens or centralized verification architectures, the RS can call the **introspection endpoint**:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic EXAMPLE_RS_AUTH

token=EXAMPLE_OPAQUE_ACCESS_TOKEN
~~~

Illustrative response:

~~~json
{
  "active": true,
  "client_id": "dashboard-web",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1730000900
}
~~~

**`active=true`** per AS state at lookup time does not automatically permit all actions. The RS must still verify audience, scope, client/subject, token type, resource policy, and cache limits on introspection data.

The AS must **authenticate/authorize introspection callers**, preventing the endpoint from becoming an oracle to probe tokens or harvest sensitive claims. The RS should only receive necessary information per policy.

### 12.2 Revocation

The **revocation endpoint** enables clients or authorized parties to request token revocation per RFC 7009. The AS must enforce policy and update the corresponding token/grant state.

**Revoking a refresh token does not guarantee every already-issued JWT access token is immediately rejected by an RS** if the RS only validates JWTs offline. Revocation effectiveness depends on token format, TTL, introspection/caching, or designed state/denylist/notification mechanisms.

### 12.3 Metadata and JWKS

Example metadata published by an AS:

~~~json
{
  "issuer": "https://identity.example.test",
  "authorization_endpoint": "https://identity.example.test/oauth2/authorize",
  "token_endpoint": "https://identity.example.test/oauth2/token",
  "jwks_uri": "https://identity.example.test/.well-known/jwks.json",
  "grant_types_supported": [
    "authorization_code",
    "refresh_token",
    "client_credentials"
  ]
}
~~~

This is mock JSON illustrating how clients/RSs discover configuration **when the AS supports metadata**. Actual URLs and paths depend on implementation.

Clients/RSs must **bind discovery to a trusted issuer**, verify TLS, and never send client secrets/RTs to a `token_endpoint` merely because a URL appeared in untrusted data.

**JWKS holds public keys** for applicable algorithms; the RS must never accept arbitrary signing keys or JWKS URLs suggested by a JWT header while skipping issuer/trust configuration checks.

## 13. Token lifecycle managed by the AS

A token is not permanent proof. The AS must manage **issuance → usage → renewal → revocation or expiration**.

~~~mermaid
stateDiagram-v2
    [*] --> Authorized: Grant approved by AS
    Authorized --> Issued: AT and RT issued when policy permits
    Issued --> Refreshed: Valid RT used at token endpoint
    Refreshed --> Issued: New AT / new RT issued when rotated
    Issued --> Expired: AT expires
    Issued --> Revoked: Token/grant revoked
    Refreshed --> Revoked: RT reuse or policy revokes access
    Expired --> [*]
    Revoked --> [*]
~~~

This diagram illustrates **conceptual states**. AT and RT have independent lifecycles: an AT may expire while the RT remains valid; the AS may revoke an RT while a signed AT continues to be accepted by APIs until the RS learns of the state or the AT expires.

Decisions the AS needs:

1. **Access token lifetime:** aligned with risk, auditability, and revocation capabilities.
2. **Refresh token lifetime:** may include absolute/inactivity limits, session policy, and grant lifetime.
3. **Rotation or sender-constraining:** especially for RTs issued to public clients.
4. **Revocation on risk events:** logout, lost device, credential change, grant withdrawal, or detected reuse.
5. **No unauthorized scope escalation:** a refresh grant must not automatically expand scope beyond the original authorization.
6. **Key rotation:** rotating token signing/issuance keys and publishing appropriate keys so the RS transitions safely.

### Distinguishing key rotation from token revocation

- **Key rotation** changes the keys the AS uses to sign or protect tokens; this is a cryptographic management responsibility.
- **Refresh token rotation** replaces an old RT with a new RT within a grant/session.
- **Revocation** invalidates tokens/grants within state-checking systems.

Rotating signing keys **does not necessarily revoke all tokens** signed with the old key; the RS may still need the old public key during transition to verify unexpired tokens. Conversely, distrusting a compromised key can affect many tokens and requires a dedicated incident procedure.

## 14. Responsibility boundary between the AS and Resource Server

Crucial question: **Once the AS has signed and issued a token, what must the RS still do?**

| Check / decision | Authorization Server | Resource Server |
| --- | --- | --- |
| Verify client/grant on issuance | **Responsible**. | Typically does not rerun the grant flow. |
| Determine granted scope | **Responsible at issuance time**. | Verifies token scope fits the endpoint. |
| Choose audience/TTL | **Responsible on issuance**. | Verifies audience, `exp`/`nbf` of the received token. |
| Sign or manage token state | **Responsible per token format**. | Verifies signature or introspection via trusted configuration. |
| Manage RT, rotation, token endpoint | **Responsible**. | Does not accept RT as an API credential. |
| Revoked account/grant status | AS may track and reflect depending on architecture. | Must meet policy freshness/revocation requirements. |
| Permission on Order #123 | May assist with claims/authorization data. | **Must ensure correct decision on the current resource**. |
| Tenant of business record | Does not necessarily know every record. | Checks trusted server-side data. |
| Duplicate business requests | Does not directly know business state. | Designs idempotency/transaction policy when needed. |

A validly signed token with **`aud=orders-api`** and **`scope=orders:approve`** may still have to be denied if the principal lacks order-approval permission in the current tenant.

To prevent **confused deputy/token substitution**, the RS must accept **only the right token profile, right issuer, and right audience**, rather than treating every JWT signed by the same company as valid for every API.

## 15. Protecting the AS against common threats

The AS is a **high-trust component** because it issues credentials accepted across many Resource Servers. A flaw in the AS can have widespread impact.

| Threat | How can the AS fail? | Key control |
| --- | --- | --- |
| **Redirect URI/open redirect** | Code/response sent to an attacker-controlled location. | Strict redirect URI registration and matching; reject arbitrary URLs. |
| **Authorization code interception** | Another party steals the code and exchanges it for tokens. | PKCE, single-use codes, client/redirect binding, TLS. |
| **Client impersonation** | Relying only on `client_id` or trusting secrets embedded in public apps. | Client auth for confidential clients; grant/binding per client type. |
| **Scope escalation** | Issuing scopes the client or grant is not permitted. | Scope/resource allowlists, policies, and authorization checks. |
| **Audience confusion** | Issuing overly broad tokens or RS accepting wrong target API. | Narrow audiences, resource binding, and RS `aud` validation. |
| **Token replay/theft** | Copied bearer token continues to work. | HTTPS, short TTLs, DPoP/mTLS where appropriate, revocation. |
| **Refresh token reuse** | Old RT reused without AS reacting per policy. | Rotation/sender-constraining, reuse detection, and session management. |
| **Signing-key compromise** | Attacker can forge tokens trusted by RSs. | KMS/HSM, key access controls, rotation, incident response. |
| **Discovery/mix-up** | Client sends grants/secrets to the wrong AS. | Bind trusted issuer, metadata, and endpoints; validate state/issuer per profile. |
| **Phishing login/consent** | Users tricked into fake interfaces. | Accurate issuer endpoints, TLS, anti-bad-redirect, comms and UX policies. |
| **Credential/log leakage** | Codes, RTs, client secrets, or ATs written to logs. | Redaction, restricted log access, protecting token endpoint responses. |
| **AS downtime** | Unable to refresh or introspect tokens. | HA, bounded retries, policy-governed caching, fail-safe design, monitoring. |

### TLS protects transit, not AS decisions

The AS must enforce appropriate HTTPS/TLS for authorization, token, introspection, revocation, and credential-bearing flows. Clients must verify certificates/hostnames and exact token endpoints; never send refresh tokens to a URL injected from untrusted external data.

However, TLS does not replace:

- Client auth, PKCE, and grant checks.
- Least-privilege scope/audience.
- Protecting tokens in DBs/logs/runtime.
- RT reuse detection and revocation.
- Live permissions at the Resource Server.

## 16. Pseudocode: AS token issuance decision

The following pseudocode illustrates **responsibilities**; it is **not a production AS implementation** and does not cover every grant or profile:

~~~text
function tokenEndpoint(request):
    requireHttpsAndValidServerConfiguration()
    requireHttpPostAndValidFormEncoding(request)

    requestedGrant = parseGrantType(request)
    clientRegistration = resolveClientRegistration(request)

    if not supported(requestedGrant):
        return oauthError("unsupported_grant_type")

    if not clientRegistration.allows(requestedGrant):
        return oauthError("unauthorized_client")

    if clientRegistration.isConfidential():
        if not authenticateByRegisteredMethod(clientRegistration, request):
            return oauthError("invalid_client")
    else:
        requirePublicClientProtectionsForGrant(
            clientRegistration, requestedGrant, request
        )

    context = validateGrantAtomically(
        grantType = requestedGrant,
        request = request,
        client = clientRegistration,
        codeIsOneTime = true,
        pkceAndRedirectBindingWhenRequired = true,
        refreshRotationAndSenderBindingWhenRequired = true
    )
    if not context.valid:
        return oauthError("invalid_grant")

    grantedScopes = authorizeScopes(
        client = clientRegistration,
        grant = context,
        requestedScopes = request.scope
    )
    audience = authorizeResource(
        client = clientRegistration,
        grant = context,
        requestedResource = request.resource
    )

    if not issuancePolicyAllows(context, grantedScopes, audience):
        return appropriateOAuthError()

    accessToken = issueAccessToken(
        issuer = trustedServerIssuer,
        subject = context.subjectAccordingToGrant,
        clientId = clientRegistration.id,
        audience = audience,
        scopes = grantedScopes,
        expiry = chooseExpiryByPolicy(),
        senderBinding = context.binding
    )

    refreshToken = maybeIssueOrRotateRefreshToken(
        grantType = requestedGrant,
        context = context,
        client = clientRegistration,
        policy = refreshTokenPolicy
    )

    return responseNoStore(
        access_token = accessToken,
        token_type = accessToken.profileType,
        expires_in = accessToken.lifetimeSeconds,
        scope = grantedScopes,
        optional_refresh_token = refreshToken
    )
~~~

**Points to preserve in real implementations:**

- Strict input parsing, rate limiting, replay prevention, concurrency handling, and invalid-parameter detection.
- Account, client, subject, and permissions must be derived from **verified data**, not self-asserted client claims.
- Authorization codes must be **one-time**, and refresh token rotation requires **atomicity** to prevent races and reuse.
- Credential-bearing responses need **`Cache-Control: no-store`** and must not have bodies written to logs.
- Keys, issuer, audience, algorithms, and TTLs must come from **trusted configuration/policies**.
- A DB/KMS/policy store error must never fall through into an "issue token skipping checks" branch.

### Illustrative token response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "EXAMPLE_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read",
  "refresh_token": "EXAMPLE_REFRESH_TOKEN"
}
~~~

This response is **simulated**. Not every grant issues a `refresh_token`. A 900-second lifetime is only an example, not an OAuth 2.0 default.

## 17. How does the AS handle errors?

The token endpoint must never issue tokens for missing or invalid grants. Typical OAuth 2.0 errors:

| Error | When typically seen? | What the AS must ensure |
| --- | --- | --- |
| **invalid_request** | Missing required parameter, malformed value, or invalid duplicate parameters. | Do not continue processing by guessing request intent. |
| **invalid_client** | Client authentication failed. | Do not issue tokens; avoid leaking secret/cert details. |
| **invalid_grant** | Code/RT expired, revoked, reused, wrong client, or wrong verifier. | Do not accept invalid grants. |
| **unauthorized_client** | Client is not permitted to use the requested grant. | Enforce client registration/grant allowlist. |
| **unsupported_grant_type** | AS does not support the grant. | Do not fall back to a weaker grant. |
| **invalid_scope** | Malformed, excessive, or policy-disallowed scope. | Do not widen permissions just to satisfy the client. |

Example:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
~~~

For **invalid_client**, the response may use HTTP 401 with `WWW-Authenticate` depending on the authentication method used. Follow specific protocol rules; do not map every error to 401.

The AS must not disclose refresh tokens, codes, client secrets, private keys, sensitive payloads, or detailed account information through `error_description`, logs, or telemetry.

**The authorization endpoint** has its own redirect-related error rules; never redirect to an unverified redirect URI just to display an error.

## 18. End-to-end scenario: Dashboard, Orders API, and Payment API

An enterprise has:

~~~text
OAuth Client:
    dashboard-web

Authorization Server:
    https://identity.example.test

Resource Servers:
    https://orders.example.test  (orders-api)
    https://payments.example.test (payments-api)

User:
    Alice, permitted to view tenant-blue orders
~~~

Requirement: Alice opens the dashboard and views the order list; no refunds needed.

### Correct flow

1. Dashboard generates a PKCE verifier/challenge and redirects Alice to the AS authorization endpoint.
2. The AS authenticates Alice per policy, verifying client registration and authorization.
3. The AS permits only **`orders:read`** with audience **`orders-api`**, not **`payments:refund`**.
4. Dashboard exchanges the authorization code at the token endpoint with `code_verifier` and client authentication if confidential.
5. The AS returns an AT with the proper audience/scope, and possibly an RT if policy allows.
6. Dashboard calls Orders API over HTTPS with the AT.
7. Orders API verifies **issuer, signature/active, audience, lifetime, and scope**, then verifies Alice is allowed to read orders in **`tenant-blue`**.
8. If Dashboard sends the same AT to Payments API, Payments API rejects it due to wrong audience and/or scope.
9. If Alice's access is revoked, RS/AS must enforce the designed permission-freshness and revocation policies; the AT signature does not update roles automatically.
10. If the RT is revoked, the AS refuses refresh requests. Circulating ATs may require a separate mechanism to be rejected before `exp`.

### Incorrect flows and causes

**Error A:** Dashboard requests **`payments:refund`** and the AS grants it simply because Alice signed in.

**Problem:** Authentication does not replace client allowlists and authorization. The AS over-issued permissions.

**Error B:** Orders API accepts an OIDC ID token with audience **`dashboard-web`**.

**Problem:** Wrong token type and audience, risking token substitution.

**Error C:** Payments API accepts any JWT from the same issuer without checking **`aud`**.

**Problem:** Cryptographically valid JWT, but not intended for Payments API.

**Error D:** Dashboard sends the RT in the Authorization header when calling Orders API.

**Problem:** RTs belong at the token endpoint, not data APIs; the RS must never treat an RT as an AT.

**Error E:** The AS grants **`admin:all`** to `nightly-report-worker`'s `client_credentials` simply because the client provided a valid secret.

**Problem:** Client authentication does not grant administrative permissions. The AS must also enforce grant policy, scope/resource limits, and least privilege.

## 19. Authorization Server responsibility test matrix

| Test case | Expected result |
| --- | --- |
| Registered client, valid code + PKCE, valid grant. | AS may issue token with proper scope/audience/policy. |
| Already-exchanged code resent. | Reject; do not issue a new AT from the old code. |
| Code issued to client A, client B tries to exchange it. | Reject per binding. |
| Wrong code verifier. | Reject, typically `invalid_grant`. |
| Redirect URI differs from authorization request. | Reject, issue no token. |
| Public client attempts strong auth using hardcoded secret. | Do not treat embedded secret as confidential client authentication. |
| Confidential client fails authentication. | Reject with `invalid_client` per rules. |
| Client requests scope outside allowlist. | Do not grant permissions beyond configuration/policy. |
| Client requests disallowed API audience. | Reject or constrain per contract; never issue arbitrary shared tokens. |
| `client_credentials` requests `sub` of an arbitrary user. | Never issue based on self-asserted subject. |
| Revoked/expired RT. | Reject refresh. |
| Old RT reused after rotation. | Reject and handle reuse per policy. |
| Token missing/invalid `exp` per profile. | AS must not issue malformed tokens; RS rejects if received. |
| RS queries introspection without authorization. | AS refuses to disclose token state/claims. |
| Validly signed JWT access token with wrong API audience. | RS rejects, even though validly issued by AS for another API. |
| AS rotates signing key. | RS continues verifying valid tokens per key rotation plan; never trusts arbitrary keys. |
| Client sends token/RT in HTTP URL. | Client/AS blocks credentials over insecure channels per policy. |
| Token response logged verbatim. | Redaction and log controls prevent credential leaks. |
| AS policy store fails. | Do not issue tokens skipping mandatory checks; handle fail-safe. |
| User locked after AT issuance. | AS stops issuing new tokens outside policy; RS meets designed permission/revocation SLA. |

### Operational observability without leaking secrets

An AS should monitor:

- Token issuance rates by **client, grant, and scope**.
- **`invalid_grant`**, **`invalid_client`**, excess scope, and code reuse errors.
- Refresh token rotation/reuse detection and number of revoked sessions.
- Issued token lifetimes, anomalies in audiences or clients.
- TLS health, key rotation, token/introspection endpoint latency.
- Revocation propagation delay across RSs and introspection cache impact.

Never write **verbatim access tokens, refresh tokens, authorization codes, client secrets, or private keys** to logs/traces merely for debugging convenience.

## 20. Misconceptions to avoid

**"The Authorization Server is the Resource Server."** Not by role. An implementation may co-locate both functions in one system, yet token issuance and resource protection remain distinct responsibilities.

**"Once the AS authenticates the user, the token naturally gets all user permissions."** No. Client registration, scope, resource, authorization, and issuance policy continue to constrain the token.

**"Every OAuth token represents a user."** No. Client credentials can represent a client/workload without an End-User.

**"When the AS issues an AT with `orders:write`, the RS must allow every write."** No. The RS still verifies permissions, tenant, ownership, and resource state.

**"A validly signed JWT works at any API."** No. Audience, issuer, token type, lifetime, and policy must match each RS.

**"Refresh tokens can call APIs or be extended forever."** No. RTs belong at the AS, with client/grant bindings and policy-defined lifecycles/revocation.

**"With HTTPS, PKCE and anti-replay are unnecessary."** No. TLS protects the channel; PKCE, single-use codes, and sender-constraining address different threats.

**"Rotating the signing key revokes all leaked tokens."** Not necessarily. Key rotation and token revocation are distinct mechanisms.

**"An OAuth AS is always an IdP/OP, so access tokens are always login tokens."** No. OAuth focuses on authorization; OIDC defines ID tokens and distinct client authentication rules.

## 21. Self-assessment exercises

**Question 1:** Client A successfully logs in a user, then requests **`payments:refund`**, but client registration only allows **`orders:read`**. What should the AS do?

**Answer:** Do not grant **`payments:refund`** outside the allowlist and policy. Depending on contract, the AS can narrow scopes or return an error; user login does not grant arbitrary permissions.

**Question 2:** With **`client_credentials`**, does the AS require an End-User to log in via a browser for every token issuance?

**Answer:** No. The AS authenticates the client/workload and applies grant/scope policy; the token does not necessarily represent an end user.

**Question 3:** If the AS issues a validly signed JWT containing **`aud=reports-api`**, may the Payments API accept it?

**Answer:** No, if Payments API requires audience **`payments-api`**. The Resource Server must check the intended audience, not just the signature.

**Question 4:** The token endpoint receives an authorization code that was already exchanged successfully. Can it issue a new AT from that code again?

**Answer:** No. Authorization codes must be single-use; reuse must be rejected and handled per AS protections.

**Question 5:** When a user revokes permissions, the AS revokes the RT; is an unexpired JWT AT immediately rejected by the RS?

**Answer:** Not necessarily. A mechanism is needed for the RS to learn of revocation, or the system accepts latency up to AT expiration per SLA.

**Question 6:** If the AS is also an OIDC OpenID Provider, can an ID token be used to call Orders API?

**Answer:** Do not use it in place of an access token. An ID token is authentication evidence for the client per OIDC, with a different audience and purpose than an RS access token.

**Question 7:** If an API has complex business permissions, should every condition be embedded into scopes or checked by the RS?

**Answer:** The AS bounds scopes and audiences, while the RS checks permissions against current resources, tenants, and states; never treat a coarse scope as replacing full dynamic policies.

## 22. Authorization Server design and review checklist

Before deploying or integrating an AS:

1. **Roles:** Have Resource Owner, Client, AS, RS, and OIDC OP (if used) been clearly separated?
2. **Client registration:** Are client types, redirect URIs, grant allowlists, auth methods, and allowed scopes/resources stored?
3. **Authorization flow:** Are redirect URIs strictly validated, codes single-use, PKCE, state/nonce per profile, and mix-up defenses enforced?
4. **Client authentication:** Do confidential clients use registered methods, and are public clients prevented from posing as confidential?
5. **Grant validation:** Are authorization code/refresh token/client credentials checked separately without ad-hoc policy-free grants?
6. **Scope:** Are only scopes permitted by client/grant/owner/policy issued, without trusting self-declared scopes?
7. **Audience:** Do access tokens target the right Resource Server, with resource indicators validated per policy?
8. **Claims:** Are `iss`/`sub`/`client_id`/`aud`/`exp`/`nbf`/`scope` and token type issued per the proper profile?
9. **Format:** Are JWT/opaque formats chosen according to state-checking, privacy, revocation, and RS capabilities?
10. **Token storage:** Does the AS protect RTs, client secrets, and signing keys in KMS/HSM/secret stores or equivalent?
11. **Refresh:** Do RTs have lifetimes, grant bindings, rotation/sender-constraining, and reuse detection per client type?
12. **Sender proof:** When DPoP/mTLS is used, is verification enforced both at issuance and token usage per profile?
13. **Revocation/introspection:** Are callers authenticated, accurate status returned, and cache/revocation latency measured?
14. **Discovery/JWKS:** Are issuer, metadata, endpoints, and public keys distributed with trusted configuration and a key rotation plan?
15. **Resource Server:** Does the RS independently check signature/status, issuer, audience, token type, lifetime, scope, and resource permissions?
16. **Lifecycle:** Are policies defined to stop access on logout, locked accounts, grant revocation, or detected token theft?
17. **TLS and logs:** Are credentials transmitted over HTTPS and kept out of logs, traces, URLs, and error responses?
18. **Testing:** Are negative tests present for code replay, client spoofing, wrong audience, scope escalation, RT reuse, key rotation, and policy outages?
19. **Monitoring:** Are metrics by grant/client/scope, minimal safe audits, and incident response for leaked tokens/signing keys in place?
20. **Assurance limits:** Does documentation clarify that token issuance differs from the RS granting the final operation?

## Conclusion

**The Authorization Server is the center for issuing and managing authorization credentials in OAuth 2.0.** It verifies client registrations, validates grants, handles resource owner authorization where applicable, enforces scope/audience policies, and issues access tokens alongside refresh tokens (when permitted). When implementing OIDC, it can simultaneously act as an **OpenID Provider** and issue ID tokens to clients under distinct authentication rules.

However, **the AS does not replace the Resource Server**. A validly issued access token is merely a credential letting the client **request** access within its granted boundaries; the RS must still validate the token and decide according to current permissions, tenants, resources, and business rules. Separating these two responsibilities—along with Authorization Code + PKCE, permission boundaries, refresh token protection, key management, TLS, and revocation—ensures tokens never become "permanent proof of authority".

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework, Section 1.1: Roles](https://www.rfc-editor.org/rfc/rfc6749#section-1.1)
- [RFC 6749 — Section 3: Protocol Endpoints](https://www.rfc-editor.org/rfc/rfc6749#section-3)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JSON Web Token Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
