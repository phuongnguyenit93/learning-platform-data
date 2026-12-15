# Token Endpoint

## Learning Objectives

After this lesson, you will be able to:

- Explain what an OAuth 2.0 **token endpoint** is and its role within the trust boundary between **client**, **Authorization Server**, and **Resource Server**.
- Distinguish **authorization endpoint**, **token endpoint**, **introspection endpoint**, **revocation endpoint**, and **JWKS endpoint**; understand why they do not substitute for one another.
- Describe token endpoint requests and responses for common grants: **authorization_code + PKCE**, **refresh_token**, and **client_credentials**.
- Identify mandatory security controls: TLS, client authentication/binding, single-use codes, redirect URI validation, PKCE, scope, audience, lifetime, privilege restriction, and token protection.
- Analyze token exchange errors, control refresh token rotation, detect reuse, and monitor token issuance activity without exposing credentials.

## 1. Where Is the Token Endpoint in the OAuth 2.0 Model?

In OAuth 2.0, the **Authorization Server (AS)** exposes a **token endpoint** for clients to request access tokens using an appropriate grant. This is an interface belonging to the **token-issuing server**, not a business API endpoint.

Example in a system:

~~~text
Authorization Server:
    https://identity.example.test/oauth2/authorize
    https://identity.example.test/oauth2/token

Resource Server:
    https://orders.example.test/api/orders
~~~

These URLs are **illustrative only**. Specific paths depend on the provider, server configuration, and protocol metadata; OAuth standards do not require every system to use the exact path **/oauth2/token**.

Three roles carry distinct responsibilities:

| Component | Primary Responsibility | Typical Information Handled |
| --- | --- | --- |
| **Client** | Requests authorization and uses tokens within granted scope. | Authorization code, code verifier, access/refresh tokens, and appropriate client authentication credentials. |
| **Authorization Server** | Verifies grants/clients, evaluates policy, and issues tokens. | Client configuration, sessions, delegations, scopes, audiences, signing keys, refresh token state. |
| **Resource Server** | Receives access tokens and decides access to resources. | Issuer, audience, token signature/status, scope, permissions, and resource context. |

**The token endpoint does not replace the Resource Server in deciding whether a user can edit order #123.** The AS decides which token to issue to the client based on the grant and policy. The API must still verify the token and enforce authorization when handling each critical request.

An access token issued by the token endpoint can be a **JWT** or an **opaque token**. The representation format does not alter the role of the token endpoint: it remains the place for **protocol-compliant token issuance/exchange**, not where a client uses a refresh token to directly access business data.

## 2. Distinguishing Easily Confused Endpoints

| Endpoint | Typical Caller | Purpose | Should Not Be Used To |
| --- | --- | --- | --- |
| **Authorization endpoint** | User agent/browser in interactive flows | Initiates authorization request, handles login/consent, and returns results like an authorization code. | Directly submit a refresh token to exchange for an access token. |
| **Token endpoint** | OAuth client | Exchanges a valid grant for tokens or requests new tokens per protocol. | Submit an access token to read order data. |
| **Introspection endpoint** | Resource Server or party authorized by AS | Queries token state/attributes per RFC 7662. | Issue an access token as a token grant. |
| **Revocation endpoint** | Authorized client or corresponding component | Requests token revocation per RFC 7009. | Assume revoking an RT guarantees immediate rejection of all issued JWTs. |
| **JWKS endpoint** | Signature/token verifier | Publishes public keys for verification per trusted configuration. | Accept username/password or grants to issue tokens. |
| **UserInfo endpoint (OIDC)** | Authorized client | Retrieves claim information about the End-User per OIDC. | Serve as a token endpoint or substitute an ID token for an access token. |

Organizations may deploy a subset of endpoints depending on protocol type and features; not every OAuth service exposes all endpoints listed above.

### Finding the Right Token Endpoint via Metadata

When an Authorization Server supports **OAuth 2.0 Authorization Server Metadata (RFC 8414)**, clients can retrieve published configuration including the **token_endpoint** field. For OIDC, clients can use the appropriate **OpenID Provider Configuration**.

Illustrative JSON metadata example:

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
  ],
  "token_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "private_key_jwt"
  ]
}
~~~

This is merely **example metadata**, not configuration from a live service.

**Never take a token endpoint URL from an untrusted user-supplied parameter and send a client secret or refresh token to it.** Clients must verify the issuer/metadata against trusted configuration and protect against Authorization Server spoofing/mix-up attacks.

## 3. General Structure of a Token Request

Per OAuth 2.0, the token endpoint accepts **HTTP POST** with parameters typically formatted as **application/x-www-form-urlencoded**. The connection must be protected by TLS.

Protocol framing example:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=...
~~~

The **grant_type** parameter indicates the basis the client wants to use to request a token, such as:

- **authorization_code**: exchanges an authorization code obtained from an authorization flow.
- **refresh_token**: uses a valid refresh token to request a new access token.
- **client_credentials**: client requests an access token under the application/service's own permissions.

Other grants may be supported via profiles or extensions, such as **device_code grant** or **token exchange**. Never assume every server supports every grant.

**Security note:** The HTTP examples in this lesson use dummy hostnames and values. Each grant type still requires client authentication/binding, policy checks, and specific parameters; merely sending a valid `grant_type` string is insufficient to obtain a token.

### Token Endpoint Does Not Mean "Submit Passwords Here"

A common misconception is thinking every client should send a **user's username/password** straight to the token endpoint. That is not a recommended model for modern applications. The **Resource Owner Password Credentials grant** is a legacy model deprecated by OAuth 2.0 Security Best Current Practice (RFC 9700); user-facing apps should prefer an appropriate flow such as **Authorization Code + PKCE**.

In the Authorization Code flow, user authentication and consent typically occur via the **Authorization Server**, rather than the client collecting passwords and exchanging them for tokens on the user's behalf.

## 4. Authorization Code + PKCE Flow and the Token Endpoint

This is a common flow for interactive login applications. The client sends the user to the authorization endpoint to obtain an **authorization code**, then exchanges that code for tokens at the token endpoint.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as OAuth Client
    participant AS as Authorization Server
    participant API as Orders API

    C->>C: Generate random code_verifier and code_challenge
    C->>AS: Redirect /authorize with client_id, redirect_uri, scope, state, code_challenge
    AS->>U: Authenticate/consent per policy
    AS-->>C: Redirect back with code and state
    C->>C: Verify state and bind to matching session
    C->>AS: POST /token grant_type=authorization_code + code + code_verifier
    AS->>AS: Verify code, client, redirect_uri, PKCE, and policy
    AS-->>C: Access token (+ refresh token/ID token if eligible)
    C->>API: Send access token with valid audience/scope
    API-->>C: Data or deny per current permissions
~~~

**PKCE (Proof Key for Code Exchange, RFC 7636)** uses a secret **code_verifier** value per authorization transaction. The client sends a **code_challenge** (usually using the **S256** method) in the authorization request and provides the **code_verifier** when exchanging the code at the token endpoint. The AS matches them to mitigate authorization code interception and exchange by parties lacking the verifier.

### Example Code Exchange POST for a Public Client

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=dashboard-public&code=EXAMPLE_AUTHORIZATION_CODE&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=EXAMPLE_VALID_CODE_VERIFIER
~~~

This request **illustrates the fields**, not a `code_verifier` meeting full length/entropy requirements. In practice, the verifier must be randomly generated per PKCE rules; never reuse a static string across logins.

A public client may have to send **client_id** so the AS knows which client is exchanging the code, but **client_id is not a secret**. Public clients cannot rely on a client secret embedded in browser code or mobile apps as trustworthy secret proof.

### Critical Checks at the AS

Upon receiving an authorization code exchange request, the token endpoint must verify:

1. The code was issued by this exact AS under a valid flow.
2. The code is still valid, **has never been used**, and is bound to the requesting client.
3. **redirect_uri** matches the value used in the authorization request per flow/profile rules.
4. **code_verifier** matches the `code_challenge` registered for the code and meets the supported PKCE method.
5. The client is allowed to use the grant and is authenticated/bound according to its registered client type.
6. Authorization scope, policy, and required state still allow issuing the token.
7. The new access token has the right audience, scope, and lifetime per the API contract; a refresh token is issued only when policy permits.

**The authorization code must be treated as a single-use credential**, typically very short-lived. When a code is reused, the AS must deny it and respond per protocol/policy rules; never issue additional tokens merely because the code string appears syntactically valid.

### Distinguishing `state`, PKCE, and `nonce`

- **`state`** is typically used by the client to bind the authorization response to the initial request and prevent CSRF/session mix-up; the client checks it upon receiving the redirect and does not send `state` as a replacement for PKCE.
- **`code_verifier`** is used at the **token endpoint** to prove the client exchanging the code possesses the verifier corresponding to the `code_challenge`.
- **`nonce`** belongs to applicable OIDC flows, helping the client bind the ID token to the authentication session and mitigate replay/token confusion attacks per OIDC rules.

These three values solve distinct problems and **do not substitute for one another**.

## 5. Client Authentication at the Token Endpoint

**Client authentication** is how the Authorization Server verifies the identity of a client capable of protecting credentials. It differs from authenticating end users.

| Client Type | Characteristics | Handling at Token Endpoint |
| --- | --- | --- |
| **Confidential client** | Backend/server able to protect secrets, private keys, or certificates. | Uses registered client authentication mechanisms such as `client_secret_basic`, `private_key_jwt`, or mTLS. |
| **Public client** | SPAs, native/mobile apps typically unable to hide embedded client secrets from users/attackers on the device. | Identified by `client_id`, PKCE, and appropriate token/grant protections; never treat embedded secrets as strong authentication. |

Example of a confidential client using HTTP Basic:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Authorization: Basic EXAMPLE_BASE64_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports%3Aread
~~~

**Base64-encoded HTTP Basic is not secret encryption.** TLS is essential; credentials must be stored securely and never logged. This illustration contains no real secrets.

Beyond `client_secret_basic`, systems may use standardized methods supported by the AS, such as:

- **`private_key_jwt`**: the client proves possession of a signing key via a JWT client assertion with the right audience, timestamps, and AS validation rules.
- **mTLS client authentication**: the AS verifies the client certificate and corresponding binding.
- Other methods per provider profile or configuration.

**Never accept a client authentication method merely declared in the request** if the client has not registered it or the AS does not support it. For key-based or assertion-based clients, verify issuer/subject/audience/lifetime and prevent replay per the relevant specification.

## 6. `client_credentials` Grant: Issuing Tokens for Services

In the **client_credentials grant**, an application or workload requests a token under the **client's own** permissions, not necessarily on behalf of a user.

For example, a periodic report worker:

~~~text
Client: nightly-report-worker
Token endpoint: identity.example.test/oauth2/token
Grant type: client_credentials
Requested scope: reports:generate
Target Resource Server: reports-api
~~~

A token request can use a client secret, signing key, or mTLS as registered. The AS checks whether the client is allowed to use the grant and scope; if valid, it issues an access token for the target audience/resource per policy.

Do not apply a logged-in user's roles to a `client_credentials` token without a clear delegation mechanism. In some JWT access token profiles, **sub** may represent the client/workload rather than a user.

### Why Does `client_credentials` Typically Not Need a Refresh Token?

The client already possesses its own authentication credentials to request a new access token, so the AS generally does not need to issue a refresh token for this grant. Per RFC 6749, a refresh token **SHOULD NOT** be included in a `client_credentials` response.

If a service using `client_credentials` still stores a refresh token issued by a custom profile, review the AS contract and real risks rather than assuming a user-session model applies to every workload.

## 7. `refresh_token` Grant: Endpoint for Re-issuing Access Tokens

A client may be issued a **refresh token** by the AS per policy. When the access token expires or is about to expire, the client sends the refresh token to the **token endpoint**, not to Orders API:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=EXAMPLE_REFRESH_TOKEN&client_id=dashboard-public
~~~

This illustrative request uses a public client and omits binding proofs such as DPoP if required; for confidential clients, apply the corresponding client authentication.

The AS must evaluate:

- Does the refresh token exist, remain unexpired/unrevoked, and have a valid status?
- Was the token issued to the **right client** and used with required bindings/keys?
- Is the client still permitted to receive tokens under current delegation, session, and policy?
- Does the requested scope (if present) stay within the originally granted scope?
- Are **refresh token rotation** or sender-constraining applied?
- Is the target audience/resource accepted under the contract?

With **refresh token rotation**, the AS typically issues a new refresh token upon successful refresh while invalidating the old refresh token. Clients must update the new RT consistently and avoid sending multiple parallel refresh requests with the same RT. Reusing an invalidated RT can signal token theft, though it can also stem from racing requests or network glitches; the response policy must be appropriate.

**A refresh token does not grant access to business APIs.** It is strictly a credential sent to the AS to request new tokens when allowed. Revoking a refresh token does not automatically invalidate all circulating JWT access tokens immediately if Resource Servers only verify signatures offline.

## 8. Successful Response: `access_token`, `token_type`, `expires_in`, `scope`

When the token endpoint approves a token request, the AS typically returns JSON similar to:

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

This is an **illustrative response**. Not every grant returns a refresh token. The 900-second lifetime is an example, not a protocol default or universal recommendation.

| Field | Meaning | Notes |
| --- | --- | --- |
| **access_token** | Credential used at Resource Servers authorized to accept it. | Must be protected as a secret; format can be JWT or opaque. |
| **token_type** | How the token is used per profile, e.g., Bearer. | Do not blindly use Bearer when the token is sender-constrained with a dedicated proof mechanism. |
| **expires_in** | Lifetime of the access token in seconds as specified in the OAuth response. | Client can apply a small safety margin when scheduling refresh; RS must still independently verify validity. |
| **scope** | Scopes associated with the issued access token. | Must read the **actually granted scope**, not assume the AS always approved what was requested. |
| **refresh_token** | Token to request new access tokens when policy permits. | Conditional/grant-dependent field; not used at Resource Servers; requires rotation/secure storage when applicable. |

Per OAuth 2.0, in the token response, **scope** must be returned when it differs from the scope requested by the client (other cases depend on specification/profile). With OIDC, the flow's response may include an **id_token** per OIDC rules. An **ID token** serves the client to verify the authentication event and must not be used as an API access token.

Even if the token endpoint returns a readable JWT, the client must not treat every claim as permanent proof of privilege. The Resource Server must verify issuer, audience, scope, and current resource policies when needed.

### Why Must `Cache-Control: no-store` Be Present?

Responses containing tokens carry sensitive data; RFC 6749 specifies appropriate anti-caching headers for token responses. Proxies, shared caches, and logs must not retain copies of the response body. For high-privilege tokens, restricting where tokens can be stored is part of the trust model.

## 9. Issuing Scopes, Audience, and Claims Under Least Privilege

The token endpoint must not grant all scopes merely because the client requested them. Issuance must rely on **client registration**, delegation/consent (if user-involved), policy, and target API/resource.

Suppose a reporting client requests:

~~~text
scope = "reports:read orders:write payments:refund"
~~~

Yet the client is only permitted to read reports. The AS must **not issue permissions exceeding configuration or delegation**; depending on policy, it may grant a narrower scope or return an error. Clients must handle receiving less than requested.

**Audience** limits which Resource Server a token is intended for. For instance, an access token with **aud=reports-api** must not be accepted by Orders API even if signed by the same issuer. If the AS supports **Resource Indicators for OAuth 2.0 (RFC 8707)**, the client can specify the target Resource Server in the request per contract.

Claims inside a JWT access token might include:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "client_id": "dashboard-client",
  "scope": "orders:read",
  "iat": 1730000000,
  "nbf": 1730000000,
  "exp": 1730000900,
  "jti": "example-jti-42"
}
~~~

This is a **mock payload**. Exact claim definitions depend on the JWT access token profile and issuer. `sub` is not always an End-User in `client_credentials`; claims like role and tenant are usually system-defined.

Before signing/issuing, the AS must verify:

- **Issuer** and **key** are properly controlled.
- **Audience** matches the target resource and is not accidentally overbroad.
- **Scope** reflects actually granted permissions, not blindly copied client requests.
- **Lifetime** matches risk and revocation policy.
- **Subject/client identity** is verified from the grant, not taken arbitrarily from request parameters.
- **Minimal claims**: avoid embedding passwords, secrets, or unnecessary personal data.

A digitally signed JWT **does not mean an encrypted payload**. Clients and token holders can usually read JWS claims. To avoid exposing data, minimize claims or choose an appropriate token architecture rather than assuming signing provides confidentiality.

## 10. How Should the Token Endpoint Return Errors?

Not every request to the token endpoint receives a token. Per OAuth 2.0, the server returns JSON error codes when requests are invalid or unauthorized.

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

Common errors:

| Error Code | Common Meaning | Example |
| --- | --- | --- |
| **invalid_request** | Request missing required parameter, duplicated, or malformed per protocol. | Missing `grant_type` or invalid duplicate parameter. |
| **invalid_client** | Client authentication failed or client could not be identified as required. | Invalid secret, assertion, or certificate. |
| **invalid_grant** | Grant is invalid, expired, revoked, mismatched to client, or violates other rules. | Reused code, wrong `code_verifier`, invalidated RT. |
| **unauthorized_client** | Client is not authorized to use the requested grant. | Public client not configured for that grant. |
| **unsupported_grant_type** | AS does not support the requested grant type. | Sending an unconfigured grant. |
| **invalid_scope** | Requested scope is invalid, unaccepted, or exceeds policy bounds. | Client demands admin scope without authorization. |

Some client authentication errors may use **HTTP 401** with **WWW-Authenticate** depending on the applicable authentication method. Avoid forcing every token endpoint error to HTTP 401; follow protocol and profile rules.

**Protect error information:** Responses should help legitimate clients handle failures properly without disclosing secrets, refresh tokens, sensitive user details, or AS internals. Never put real tokens inside `error_description`, logs, or URLs.

### How Should Clients React?

- For **invalid_grant** due to an unusable code/RT: stop using that value, clear invalid state, and restart the appropriate flow if needed.
- For **invalid_client**: check configuration/secret/cert/client assertion; do not loop endlessly with broken credentials.
- For **invalid_scope**: re-request a contract-compliant scope; do not self-escalate privileges.
- For transient network errors: bounded retries with backoff and concurrency management; be especially careful with RT rotation or single-use codes.
- Never replace a failed grant by sending a user password to the token endpoint outside the design.

## 11. What Must a Secure Token Endpoint Design Check?

The pseudocode below outlines the general flow at an **Authorization Server**, not production implementation code or a mandatory execution order:

~~~text
function handleTokenRequest(request):
    require request.method == POST
    require protectedTransportIsTLS(request)
    parameters = parseFormUrlEncodedStrictly(request)

    grantType = parameters.get("grant_type")
    client = resolveRegisteredClient(parameters, request.authentication)

    if grantType not in supportedGrantTypes:
        return oauthError("unsupported_grant_type")

    if not clientIsAllowedForGrant(client, grantType):
        return oauthError("unauthorized_client")

    if client.isConfidential:
        require validateRegisteredClientAuthentication(client, request)
    else:
        require applyPublicClientGrantProtections(client, parameters, request)

    grantContext = validateGrantByType(
        grantType,
        parameters,
        client,
        redirectUriAndPkceWhenRequired = true,
        refreshBindingAndRotationWhenRequired = true
    )
    if not grantContext.valid:
        return oauthError("invalid_grant")

    authorizedScope = determineAllowedScopes(
        client,
        grantContext,
        requestedScopes = parameters.scope
    )
    resourceAudience = determineAuthorizedAudience(
        client,
        grantContext,
        parameters.resource
    )

    if not policyPermitsIssuance(client, grantContext, authorizedScope):
        return appropriateOAuthError()

    accessToken = issueTokenAtomically(
        subject = grantContext.subjectAccordingToGrant,
        client = client,
        audience = resourceAudience,
        scope = authorizedScope,
        lifetime = chooseLifetimeByPolicy(),
        senderBinding = grantContext.senderBinding
    )

    optionalRefreshToken = maybeIssueOrRotateRefreshToken(
        client,
        grantType,
        grantContext,
        policy
    )

    return oauthTokenResponse(
        accessToken,
        optionalRefreshToken,
        noStoreHeaders = true
    )
~~~

A real implementation must design error handling and verification ordering so as **not to leak client/credential details**, prevent race conditions on single-use codes or refresh token rotation, and ensure issuance state is recorded properly even when returning error responses.

**Never allow clients to pick an arbitrary issuer, signing algorithm, private key, subject `sub`, or audience via self-declared parameters.** The AS decides based on verified data and policy.

### Input Validation and Abuse Prevention

- Restrict HTTP method, content type, request size, and parameter count; handle duplicate parameters strictly.
- Apply rate limiting, brute-force monitoring, and protect the token endpoint against abnormal traffic loads.
- Verify client authentication against the **registered method**; store and rotate private keys/secrets securely.
- Never write raw request bodies containing **codes**, **refresh tokens**, **client_secret**, or client assertions to access logs.
- Use properly configured TLS; never transmit credentials over insecure HTTP.
- Design signing key/JWKS rotation and verifiable token issuance schedules.
- Design fail-safe behavior when the grant store, refresh token state, or policy store is unavailable.

## 12. Authorization Codes and Refresh Tokens Are Sensitive Credentials

Both grants have distinct properties, yet both require protection against misuse.

**Authorization codes** are typically very short-lived, bound to one client and redirect URI, and redeemable **only once**. When intercepted, PKCE helps prevent a party lacking the `code_verifier` from exchanging the code at the token endpoint. However, PKCE does not replace all CSRF protection, redirect URI validation, and client checks.

**Refresh tokens** can request multiple new access tokens over their permitted lifecycle. They require absolute or inactivity lifetimes per policy, client binding, secure storage, appropriate rotation/sender-constraining, and revocability.

### Concurrency and Refresh Token Rotation

Suppose two refresh requests both use **RT-1**:

~~~text
First request:
    POST /token, grant_type=refresh_token, refresh_token=RT-1
    -> succeeds: AT-2, RT-2
    -> RT-1 is invalidated

Subsequent request:
    POST /token, grant_type=refresh_token, refresh_token=RT-1
    -> RT-1 is no longer valid; AS denies and may handle reuse
~~~

Clients should synchronize refreshes via a **single-flight** mechanism to prevent multiple requests from using the same RT simultaneously. The AS should perform token issuance and old RT invalidation **consistently/atomically**; reuse detection rules must consider both duplicate requests from network glitches and theft risks.

Exchanging RT-1 for RT-2 **does not automatically revoke all issued access tokens**. Access tokens have their own TTL and verification/revocation mechanisms, especially when Resource Servers verify JWTs offline.

## 13. Should the Token Endpoint Be Called From a Browser?

The answer depends on client type, deployment model, and AS CORS/policy.

- **Backend/confidential clients** typically send token requests from the server side and keep client credentials and access/refresh tokens in a controlled environment; browsers manage sessions via secure cookies when using a BFF.
- **Public SPAs** may participate in Authorization Code + PKCE and call the token endpoint when supported and permitted by the AS's published CORS/scope configuration. Never embed an actual client secret in JavaScript shipped to every user.
- **Native/mobile apps** typically use Authorization Code + PKCE with the system browser per OAuth native apps guidance, storing tokens using OS-level secure storage when appropriate.
- **Service-to-service** workloads typically use client credentials and call the token endpoint directly with registered client authentication.

**CORS is not an authentication mechanism.** Whether a browser can invoke an endpoint does not prove the client is trustworthy. Actual security comes from grants, client binding/authentication, issuance policy, token protection, and API verification.

An internal token endpoint may not need browser access at all; if the design requires browsers to call it directly, the AS must intentionally support and configure it safely rather than opening permissive CORS just to bypass frontend errors.

## 14. Token Endpoint, Issuer, and Verification at the Resource Server

After a token is issued, the Resource Server must still verify it is used for its intended purpose:

| Claim/Info | AS Must Decide at Issuance | RS Must Check at Usage |
| --- | --- | --- |
| **iss** | Right issuer, controlled signing key. | Issuer is in the trusted set. |
| **aud** | Token targets the right API/resource. | Current API is actually in the accepted audience. |
| **sub** | Subject determined from grant/authorization. | Interpret principal type properly; do not assume client token is a user. |
| **scope** | Issue only authorized scopes. | Endpoint-required scope is present via exact matching. |
| **exp, nbf, iat** | Timestamps chosen per policy. | Token is currently valid, handling reasonable clock skew. |
| **jti/status** | Can support tracking/revocation if designed. | Check status/revocation when required by profile or risk level. |
| **sender binding** | Bind token to client key/certificate when applicable. | Verify proof of possession on request per profile. |

A valid access token with **scope orders:read** still does not grant permission to read all orders. The Resource Server needs to verify **tenant-scoped permissions/roles, ownership, and current business conditions**.

If JWTs are verified offline, revoking a role or locking an account at the AS does not automatically change the JWT. If rapid revocation is required, the RS may need to check principal status, introspection, revocation lists, or sync policies; short-lived tokens shrink the window of stale permissions without guaranteeing instant blocking.

## 15. Attack Vectors Related to the Token Endpoint

| Risk | Common Failure Mode | Primary Mitigation |
| --- | --- | --- |
| **Authorization code interception** | Attacker captures code during redirect and tries to exchange it. | PKCE, strict redirect URI, single-use code, flow protection. |
| **Client impersonation** | AS trusts `client_id` or a secret embedded in a public app as strong proof. | Confidential client authentication, PKCE/binding for public clients, registration config. |
| **Token endpoint phishing** | Client sends refresh token/secret to an attacker-controlled URL. | Trust only verified issuers and metadata/endpoints; TLS. |
| **Refresh token theft/replay** | Stolen RT copy is used to request new ATs. | Secure storage, rotation or sender-constraining, revocation, and reuse detection. |
| **Over-privilege** | AS grants broad requested scopes/audiences unchecked. | Per-client allowlists, policy, target resource, and least privilege. |
| **Grant/code replay** | Code is reused yet AS still issues tokens. | Single-use, short TTL, and atomic consumption state. |
| **Credential leakage** | Request body/header or token response gets logged/cached. | Redaction, `no-store`, log access control, secret management. |
| **Token substitution** | API accepts a token with wrong audience/type because of shared issuer. | RS validates token profile, audience, scope, and sender proof. |
| **AS/RS policy drift** | AS issues token while RS uses stale roles or skips authorization checks. | Clear contract, policy sync, resource-level authorization, revocation SLAs. |

Having a **JWT signature** does not automatically solve bearer token theft, grant reuse, or overly broad scopes. Using **opaque access tokens** also does not automatically guarantee correct policy. Both issuance and post-issuance verification must be protected.

## 16. Complete Scenario: Issuing Tokens for Dashboard and Orders API

Suppose an employee accesses an order management dashboard for **tenant-blue**.

**Initial setup:**

~~~text
Client: dashboard-public
Authorization Server: identity.example.test
Resource Server: orders-api
Requested scope: "orders:read orders:update"
Registered redirect URI: https://app.example.test/callback
Client uses Authorization Code + PKCE S256
~~~

Process:

1. Dashboard generates **code_verifier**, derives **code_challenge**, and sends the user to the authorization endpoint of the right issuer.
2. AS authenticates the user per policy and issues an **authorization code** to the client if allowed.
3. Dashboard receives the code at the registered redirect URI, validates **state**, and sends the code plus `code_verifier` to the token endpoint.
4. AS verifies single-use code, PKCE, client, and delegation, then decides to grant only **orders:read** if the user/client lacks write scope rights.
5. Dashboard handles the **actually granted scope** and stores the access token using an appropriate protection model.
6. Orders API receives the token, verifies issuer/audience/validity and **orders:read** scope, then checks whether the employee can read **orders belonging to tenant-blue**.
7. If the user attempts to update an order, the API rejects it because the token lacks **orders:update**, even though the user is logged in and the token has a valid signature.
8. When the AT expires, the dashboard can only refresh if the AS issued an RT and RT conditions remain valid; otherwise, the client must restart the appropriate flow.

Key takeaway: **the token endpoint decides which access token and scope to issue; the Resource Server decides whether a specific request on a resource is allowed.**

## 17. Token Endpoint Testing Checklist

Implementations should include both **positive tests** and **negative tests**:

| Test Scenario | Expected Outcome |
| --- | --- |
| Valid authorization code, right PKCE, right client. | Token endpoint can issue tokens per policy. |
| Already-exchanged authorization code sent a second time. | Rejected; no second token issued. |
| Missing or wrong `code_verifier` when required. | Reject grant. |
| Code belonging to client A exchanged by client B. | Rejected per client binding. |
| Redirect URI does not match authorization request. | Rejected. |
| Confidential client missing/wrong credential. | Reject client authentication. |
| Public client sends hardcoded `client_secret` from app. | Do not treat embedded secret as confidential client authentication. |
| Client requests scopes outside allowlist. | Do not over-issue; respond per policy/standard. |
| Client credentials requests token under arbitrary user permissions. | Reject or issue only under genuinely valid service principal and policy. |
| RT revoked/expired. | Reject refresh, typically `invalid_grant`. |
| Old RT reused after rotation. | Reject and handle reuse per policy. |
| Request to token endpoint uses wrong HTTP method/content type. | Reject non-compliant request. |
| AS or grant state store fails. | Do not issue tokens when mandatory checks fail. |
| API receives access token with wrong audience. | Resource Server rejects; token endpoint should not authorize wrong API. |
| Token response cached/logged. | Protection layers must not persist sensitive data against policy. |

Also measure issuance latency, traffic spikes, `invalid_grant` rate, client authentication failures, response to refresh reuse, and AS resilience during outages. Monitoring must never become a source of token leaks.

## 18. Practice Exercises

**Scenario A.** A SPA registered for Authorization Code + PKCE receives an authorization code but sends it without a `code_verifier`.

**Analysis:** If the code is bound to PKCE, the token endpoint must reject because it cannot verify the party exchanging the code holds the valid verifier. It must never pass merely because `client_id` is present or the token endpoint shares a domain.

**Scenario B.** A batch worker calls the token endpoint with `client_credentials`, requesting scope **payments:refund** while registered only for **reports:read**.

**Analysis:** The AS must not issue an access token with `payments:refund` beyond permitted bounds. The client needs purpose-fit scopes; client credentials cannot be treated as absolute admin rights.

**Scenario C.** Dashboard receives an access token with scope **orders:read** despite also requesting **orders:update**.

**Analysis:** This may be a scope-narrowing decision by the AS. The client must inspect the actually granted scope and must not silently attempt updates merely because it originally asked for that scope.

**Scenario D.** A refresh token was revoked, yet the earlier JWT access token still has 10 minutes remaining before expiry.

**Analysis:** The token endpoint will no longer issue new tokens from that refresh token. However, a Resource Server verifying JWTs offline may still accept the old access token unless a revocation mechanism exists. Separate revocation and current-permission policies must be designed.

**Scenario E.** A gateway receives an OIDC ID token with audience `dashboard-client` and forwards it to Orders API.

**Analysis:** The API must reject it if it requires an access token with audience `orders-api`. An ID token does not become an access token merely by sharing an issuer or containing a subject.

## Conclusion

**The token endpoint is the Authorization Server's token issuance boundary**: it receives valid grants over a protected protocol, verifies the client and delegation, and issues access tokens with **scope, audience, subject, and lifetime** per policy. In certain flows, it also issues or rotates refresh tokens; in OIDC, it may additionally return ID tokens under separate rules.

Secure implementation requires **Authorization Code + PKCE**, client authentication matching client type, single-use codes, TLS, scope/audience restriction, refresh token and response protection, strict error handling, and credential-free monitoring. After token issuance, **the Resource Server must still independently verify tokens and authorize against current resource permissions**. Properly separating both sides' roles prevents confusing authentication with authorization and stops tokens from becoming permanent access passes.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework, Section 3.2: Token Endpoint](https://www.rfc-editor.org/rfc/rfc6749#section-3.2)
- [RFC 6749 — Section 4.1.3: Access Token Request](https://www.rfc-editor.org/rfc/rfc6749#section-4.1.3)
- [RFC 6749 — Section 5: Issuing an Access Token](https://www.rfc-editor.org/rfc/rfc6749#section-5)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
