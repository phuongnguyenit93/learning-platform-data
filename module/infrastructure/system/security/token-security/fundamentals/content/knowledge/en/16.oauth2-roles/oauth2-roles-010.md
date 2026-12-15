# Token endpoint

An application just received an **authorization code** after a user signed in. Can the application take that code and call the Orders API directly to view orders? **No.** An authorization code is only a short-lived credential that the client **exchanges for tokens at the token endpoint** of the **Authorization Server**. Only after the Authorization Server checks the client, code, PKCE, and issuance conditions can it return an **access token** for calling the Resource Server.

The **token endpoint** is a vital protocol gateway in OAuth 2.0: here, the client submits a defined **grant** or credential to request tokens; the Authorization Server verifies conditions and decides **whether to issue tokens or reject**. This endpoint also commonly accepts the **refresh token grant** for obtaining new access tokens and the **client credentials grant** for machine-to-machine access.

This lesson belongs to the **OAuth2 roles** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its goal is to connect OAuth 2.0/OIDC roles to the lifecycles of access tokens, refresh tokens, JWTs, and opaque tokens: issuance, claim verification, scope/audience, transport protection, storage, revocation, and mitigating credential theft or replay.

After this lesson, you will distinguish the token endpoint from other endpoints, read HTTP requests/responses for common grants, understand pre-issuance validation conditions, handle errors, and design clients and Authorization Servers to avoid token substitution, replay, and secret exposure.

## 1. Where does the token endpoint sit among the four OAuth 2.0 roles?

OAuth 2.0 describes these roles:

| Role | Responsibility | Relationship to token endpoint |
|---|---|---|
| **Resource Owner** | Principal with rights over resources, typically a user | May authenticate/authorize in user flows; does not normally send refresh tokens directly to the token endpoint |
| **Client** | Application wanting to access resources under a valid grant | Calls the token endpoint to exchange codes, refresh tokens, or use permitted grants |
| **Authorization Server (AS)** | Authenticates, manages grants/authorizations, issues and manages tokens | **Owns and protects the token endpoint** |
| **Resource Server (RS)** | API storing or protecting resources | Accepts **access tokens** from clients to validate and enforce policy; **not** a default token-issuing endpoint |

In an ordering application:

- **shop-web** is the OAuth client.
- **auth.example.org** is the Authorization Server.
- **orders.example.org** is the Resource Server.
- The ordering user acts as Resource Owner in user flows.

~~~mermaid
flowchart LR
    U["User / Resource Owner"] --> C["shop-web / Client"]
    C -->|"Authorization, interactive login"| A["Authorization Server"]
    C -->|"POST /oauth2/token: code or refresh grant"| T["AS Token Endpoint"]
    A --- T
    T -->|"Issues access token if valid"| C
    C -->|"Authorization: Bearer access_token"| R["Orders API / Resource Server"]
    R -->|"Validates token + resource policy"| R
~~~

**The token endpoint is not a login page.** User interaction typically takes place at the **authorization endpoint**, where the Authorization Server handles authorization requests, authentication, consent, or step-up as needed. The token endpoint is normally a **back-channel** endpoint where the client sends protocol requests to receive tokens. Some grants involve no logged-in user, such as **client credentials**.

Nor is the token endpoint a **business API**. Clients do not send refresh tokens to the Orders API expecting the API to refresh them; refresh tokens must go back to the AS.

## 2. Distinguishing the token endpoint from easily confused endpoints

| Endpoint | Primary purpose | Typical data | Do not confuse with |
|---|---|---|---|
| **Authorization endpoint** | Handles authorization requests via user agent, interactive auth/authorization | `client_id`, `redirect_uri`, `scope`, `state`, PKCE challenge | Not where clients submit refresh tokens for renewal |
| **Token endpoint** | Accepts grants and decides token issuance | `grant_type`, `code`/`code_verifier`, `refresh_token`, client authentication | Not a Resource Server for reading business data |
| **Resource endpoint** | Handles protected API requests | `Authorization: Bearer <access-token>` | Does not accept refresh tokens as access tokens |
| **Introspection endpoint** | Lets authorized parties query token state/metadata (RFC 7662) | `token`, caller auth; response `active` | HTTP 200 does not equate to `active=true` |
| **Revocation endpoint** | Requests token revocation (RFC 7009) | `token`, client info/token type per policy | Revoking a refresh token does not automatically invalidate all issued access tokens |
| **JWKS/metadata endpoint** | Publishes public keys, issuer, endpoints, and AS capabilities per profile | `jwks_uri`, `token_endpoint`, `issuer` | Not an excuse for clients to accept arbitrary untrusted issuers |
| **OIDC UserInfo endpoint** | Supplies permitted user claims per OIDC | Access token intended for UserInfo | ID tokens must not be used in place of API access tokens |

**Path names have no single mandatory standard.** For instance, `/oauth2/token` is purely illustrative. Each Authorization Server may publish its token endpoint URL via **OAuth 2.0 Authorization Server Metadata (RFC 8414)**, **OIDC Discovery**, or an agreed trusted configuration. Clients must never guess URLs from business APIs or read token endpoints from unverified JWTs.

## 3. HTTP contract of the token endpoint

The OAuth 2.0 token endpoint normally accepts **HTTP POST** with parameters formatted as **`application/x-www-form-urlencoded`** in the request body (RFC 6749). Connections must be protected with **TLS/HTTPS**, because requests may carry authorization codes, refresh tokens, and client authentication credentials, while responses may contain security-sensitive access/refresh tokens.

Example request skeleton:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=<registered-or-supported-grant-type>&...
~~~

**`grant_type`** tells the AS which grant type the client is invoking. Each grant defines **its own parameters and validations**; passing an arbitrary string never earns a token. Client authentication methods likewise depend on registration and client type.

Critical operational rules:

1. **Never send tokens/secrets in URL query strings**: URLs appear in reverse proxy logs, history, tracing, monitoring systems, and forwarders.
2. **Never log raw request/response bodies** of the token endpoint: they can contain `code`, `code_verifier`, `refresh_token`, `client_secret`, `access_token`, and `id_token`.
3. **Never confuse form bodies with JSON**: core OAuth 2.0 requests typically use form-urlencoded bodies, whereas success/error responses are JSON per specification.
4. **Never use HTTP GET to exchange grants for tokens**. Never pass tokens in redirect URLs to mimic a token request.
5. **Never cache token responses in shared caches**; per RFC 6749, successful token responses include headers such as `Cache-Control: no-store` and `Pragma: no-cache`.
6. **Do not assume every browser may call the token endpoint directly**. CORS, client type, flow, PKCE, and AS policy must be designed accordingly. CORS never replaces client authentication or grant validation.

Illustrative examples use placeholder values. **Never enter production tokens or secrets into public HTTP testing tools.**

## 4. Authorization Code + PKCE: exchanging the code at the token endpoint

This is the standard flow for user-facing applications. The client first directs the user to the authorization endpoint, where the AS handles authentication and authorization. Once complete, the AS returns an **authorization code** to a permitted redirect URI. The client then calls the token endpoint with the code and **PKCE `code_verifier`**.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant AU as Authorization endpoint
    participant T as Token endpoint
    participant RS as Orders API
    U->>C: Selects sign in
    C->>AU: Authorization request + code_challenge S256 + state
    AU->>U: Authentication/consent/step-up if needed
    U-->>AU: Completes
    AU-->>C: Redirects with authorization code + state
    C->>C: Validates state and flow context
    C->>T: POST grant_type=authorization_code, code, code_verifier
    T->>T: Verifies client, code, redirect URI, PKCE, grant
    T-->>C: Access token; refresh/ID token if appropriate
    C->>RS: Bearer access token
    RS->>RS: Validates token and resource permissions
    RS-->>C: API result
~~~

### Sample request

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<one-time-authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.org%2Fcallback&client_id=shop-public-client&code_verifier=<original-pkce-verifier>
~~~

This illustrates a **public client** using PKCE; it does not mean every client skips authentication. **Confidential clients** must authenticate to the AS per their registered mechanism. When the code was issued with a redirect URI, the token endpoint must enforce URI binding per flow/profile rules.

### What must the token endpoint check?

1. **Grant is supported and client is allowed** to use `authorization_code`.
2. **Client binding:** the authorization code was issued to this exact client; block client B from exchanging client A's code.
3. **Redirect URI binding:** the URI matches the URI bound in the authorization request/code per protocol rules.
4. **Code validity:** the code is unexpired, unused, and unrevoked; **authorization codes are single-use**.
5. **PKCE:** `code_verifier` matches the `code_challenge` stored with the code, typically via **`S256`**; mismatches must be rejected.
6. **Grant and principal:** authorization, consent, or account state still satisfies policy at issuance time.
7. **Scope/audience:** which resources, scopes, and lifetimes the issued token receives per grant and policy.

**`state`** helps the client bind the authorization response to the initial request and block certain CSRF/mix-up attacks; it is **checked by the client upon receiving the redirect**, not a parameter replacing PKCE at the token endpoint. In OIDC, the client must also perform dedicated **ID token** checks, such as **`nonce`** when required by profile.

### Why cannot a code be used to call an API?

An authorization code is not an access token with a Resource Server-verified audience/scope. Only the AS is authorized to **exchange the code for tokens** after verifying bindings. Orders API must reject codes presented in `Authorization: Bearer`.

## 5. Client Credentials: token endpoint for machine-to-machine communication

Not every token request begins with a user login. With the **Client Credentials grant**, a confidential client uses **the client/service's own permissions** to request an access token.

Example of a reporting service calling Reports API:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <encoded-client-credentials>

grant_type=client_credentials&scope=reports%3Aread
~~~

The Basic header merely illustrates one **client authentication** method; it contains no real credentials and is not the only option. An implementation may use **`private_key_jwt`**, **mTLS**, or another method suited to the profile and AS capabilities.

The token endpoint must check:

- The client is registered, authenticated successfully, and **permitted to use `client_credentials`**.
- The client remains active and credentials are not revoked.
- Requested scopes fall within the **client's** permissions, never borrowing an end user's rights automatically.
- Target resource/audience is approved by the AS.
- Token lifetime, protection, and risk policies match.

The resulting access token typically represents a **service principal**. The Resource Server must not assume `sub` is always a user; in client credentials, the subject may represent the client/service depending on profile.

Under OAuth 2.0, **refresh tokens should generally not be issued in the Client Credentials grant** because the client can re-authenticate with the AS for another access token. Issuing unnecessary long-lived credentials increases the attack surface.

## 6. Refresh Token grant: renewing at the AS, not calling Resource Servers

When an access token expires or nears expiration, a client holding a valid refresh token can ask the token endpoint for a new access token without repeating the full user interaction, **provided authorization remains permitted**.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token-value>&client_id=shop-public-client
~~~

This illustrates a public client; the AS must enforce appropriate binding mechanisms. For confidential clients, the token endpoint requires client authentication. **A public client's `client_id` alone does not prove the sender legitimately owns that client.**

The AS must verify:

| Condition | Meaning |
|---|---|
| Refresh token is valid | Unexpired, unrevoked, belonging to an accepted grant |
| Right client | Refresh token is bound to the issued client; confidential clients authenticate cleanly |
| Authorization still holds | Grant, consent, and account/policy status have not barred continuation |
| Scope does not exceed grant | Refresh tokens cannot ask for broader permissions than the original grant |
| Permitted audience/resource | Refresh tokens cannot mint tokens for arbitrary APIs |
| Replay protection | Rotation, reuse detection, or sender-constraining per policy |
| Consistent state updates | Concurrent calls must not split one consumed refresh token into multiple valid branches |

### Refresh token rotation example

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Token endpoint
    C->>T: Refresh token RT1
    T->>T: Verifies grant/client, atomically invalidates RT1
    T-->>C: Access token AT2 + Refresh token RT2
    C->>C: Replaces RT1 with RT2
    C->>T: Old RT1 reappears
    T->>T: Detects reuse, enforces policy
    T-->>C: Rejects; may revoke token family
~~~

If multiple concurrent API calls observe an expired access token simultaneously, the client should implement **single-flight refresh** to avoid sending RT1 multiple times concurrently. With rotation, dropped responses or unchecked retries can cause an old token to reappear; designs must handle concurrency, recover safely, and prompt reauthentication when necessary.

**A revoked refresh token does not automatically invalidate every already-issued JWT access token immediately** at Resource Servers. If an API checks only signatures and `exp`, older tokens remain accepted until expiry; early invalidation requires state/denylist checks or equivalent measures.

## 7. Extension grants do not erase token endpoint boundaries

Beyond the three common grants, an AS may support standard or profile extension grants:

| Example | Purpose | Token endpoint notes |
|---|---|---|
| **Device Authorization Grant (RFC 8628)** | Input-constrained devices run flow with user on another device | Client receives `device_code` from device authorization endpoint and **polls token endpoint** obeying `authorization_pending`, `slow_down`, and expiration |
| **Token Exchange (RFC 8693)** | Exchanges approved evidence for token with matching subject/actor/audience/scope | Never allow arbitrary token swapping across Resource Servers; AS must verify delegation and policy |
| **JWT Bearer Assertion grant (RFC 7523)** | Uses an assertion as an authorization grant or client authentication per profile | Assertion must be verified for issuer/audience, signature, timestamps, and trust policy |

**Never build custom extension grants that skip authentication or authorization.** Every grant requires a `grant_type` and validation suite defined by protocol/profile. The token endpoint must accept only enabled grants that the client is authorized to use.

The **Resource Owner Password Credentials grant** existed in legacy OAuth 2.0 yet carries serious risks because clients handle user passwords; modern security guidance recommends **not using** this flow in new designs. Avoid turning the token endpoint into a direct username/password login API merely for convenience when Authorization Code + PKCE and proper authentication flows exist.

## 8. Client authentication at the token endpoint

**Client authentication** verifies which application is calling the AS. It differs from **user authentication** and from **bearer access token validation** at a Resource Server.

### Public and confidential clients

| Client type | Characteristics | Consequences at token endpoint |
|---|---|---|
| **Confidential client** | Can protect client authentication credentials in a trusted environment by design | AS requires client authentication via the registered method |
| **Public client** | Cannot keep long-lived shared secrets hidden from users/device owners | AS does not treat a `client_secret` embedded in the app as confidential; relies on PKCE, grant bindings, and corresponding controls |

Several **confidential client authentication** methods:

- **`client_secret_basic`:** uses HTTP Basic per OAuth rules over HTTPS; never log `Authorization`.
- **`client_secret_post`:** supported by some ASs, yet putting secrets in bodies risks logging form payloads; use only when permitted by profile/policy.
- **`private_key_jwt`:** client signs an assertion proving possession of a registered key; AS verifies audience, issuer/subject, and profile bindings.
- **mTLS client authentication:** uses a client certificate for authentication; verify certificate setup and binding to the exact client.

**`client_id` alone is not authentication evidence** since it is normally a public identifier. For public clients, protecting authorization codes with PKCE, checking redirect/client bindings, and complementary safeguards are central.

### Sender-constrained tokens

With **DPoP** or **mTLS-bound access tokens** when supported by AS and RS, credentials are bound to proof of key/certificate possession. The token endpoint may verify proofs or bindings at issuance, while the Resource Server must verify matching proofs at usage time. **Issuing tokens with binding claims that the RS never checks provides no real replay protection.**

## 9. Token response: which token types does the AS issue?

A successful token endpoint response for a Bearer access token might look like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<new-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read",
  "refresh_token": "<refresh-token-if-issued>"
}
~~~

This is an **abbreviated example**; not every response contains `refresh_token`. `expires_in=900` means the access token lasts 900 seconds in this example—not a mandatory OAuth standard lifetime, nor the refresh token lifetime. The AS may add fields per supported profiles/extensions.

| Field | Meaning |
|---|---|
| **access_token** | Credential the client will present to the matching Resource Server |
| **token_type** | Contracted usage scheme, typically `Bearer`; not sole proof of audience or purpose |
| **expires_in** | Access token lifetime in seconds when returned, if provided by AS |
| **scope** | Actually granted scopes when AS needs to report them, especially if differing from requested |
| **refresh_token** | Optional credential to obtain new access tokens, sent solely back to the token endpoint |
| **id_token** | May appear in matching **OIDC** responses; for the client to verify login, never used instead of an access token at APIs |

### JWT and opaque tokens are two access token formats

**Self-contained JWT access tokens** let the Resource Server verify signature, `iss`, `aud`, `exp`, and claims per profile. Illustrative JSON payload following RFC 9068 style:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1899999000,
  "exp": 1900000800,
  "jti": "example-at-901"
}
~~~

This is **not a signed JWT**. RFC 9068 JWT access tokens also require specific JOSE headers, claims, and algorithms. **Signed JWS tokens are not encrypted by default**; payloads are generally readable, so never place refresh tokens, passwords, private keys, or unnecessary sensitive data inside claims.

**Opaque access tokens** are typically unguessable strings whose state is managed by the AS. The Resource Server validates them via **introspection** or a trusted state source instead of decoding claims itself. If the AS revokes a token, subsequent lookups can see `active=false`, though introspection caching can delay revocation effect.

**Access token defines purpose**, not format. The token endpoint may issue JWT or opaque access tokens per the AS–RS contract. Clients must never assume format, tamper with claims, or decide validity themselves.

## 10. Scope and audience are decided at the token endpoint

Clients **request** scope/resource; the AS **decides what to grant** based on client, grant, principal, consent, and policy. The token endpoint must never blindly copy request scope or resource values into tokens.

Example:

| Resource Server | Audience | Illustrative scope |
|---|---|---|
| Orders API | **orders-api** | **orders:read**, **orders:write** |
| Payments API | **payments-api** | **payments:read**, **payments:charge** |
| Reports API | **reports-api** | **reports:read** |

If a client holds only `orders:read` yet requests `payments:charge`, the AS must **reject** or narrow per protocol/policy; never grant elevated permissions simply because the request was syntactically valid.

**OAuth 2.0 Resource Indicators (RFC 8707)** lets clients express desired targets via the `resource` parameter in AS-supported flows. For instance, a request may include:

~~~text
grant_type=client_credentials
resource=https%3A%2F%2Fapi.example.org%2Freports
scope=reports%3Aread
~~~

The AS must confirm the client is permitted for that resource. The issued `aud` may be a URI or logical identifier per AS–RS contract—**not necessarily identical to the `resource` string**—and the Resource Server must match its own expected audience.

**Scope does not replace audience**: a token with `scope=orders:read` and `aud=payments-api` cannot be used at Orders API. Conversely, matching `aud=orders-api` still does not grant access to every order; the RS must check ownership, tenant, role, and resource state.

### Permissions at issuance time vs. usage time

An access token may be legitimately issued at 09:00 while the user loses membership at 09:05. An unexpired JWT may still hold stale permission claims. For sensitive actions, the Resource Server must check current permissions or an appropriate version/revocation mechanism; **the token endpoint cannot replace all subsequent policy evaluations**.

## 11. Pre-issuance validation workflow

~~~mermaid
flowchart TD
    A["POST /token over TLS"] --> B{"Valid request and grant_type?"}
    B -->|No| X["Error, issue no token"]
    B -->|Yes| C{"Client properly identified/authenticated?"}
    C -->|No| X
    C -->|Yes| D{"Grant permitted for client?"}
    D -->|No| X
    D -->|Yes| E{"Valid code/PKCE, client proof, or refresh token?"}
    E -->|No| X
    E -->|Yes| F{"Principal, consent/grant, and state still allowed?"}
    F -->|No| X
    F -->|Yes| G{"Scope, audience, and token policy approved?"}
    G -->|No| X
    G -->|Yes| H["Consume single-use grant, create consistent token/state"]
    H --> I["Return no-store token response over TLS"]
~~~

Conceptual AS pseudocode:

~~~text
tokenEndpoint(request):
    requireTlsPostAndFormEncoding(request)
    grantType = parseSupportedGrantType(request)

    client = identifyClient(request)
    authenticateClientIfRequired(client, request)
    requireGrantTypeAllowedForClient(client, grantType)

    grant = validateGrantProof(grantType, client, request)
    # auth_code: check code, redirect, PKCE, single-use
    # refresh: check RT, client binding, revoke/rotation
    # client_credentials: check service principal and client permissions

    requireGrantAndAccountStateAllowed(grant, client)
    grantedScope = evaluateAndLimitScope(grant, request.scope)
    approvedResource = evaluateResourcePolicy(grant, request.resource)

    tokenPolicy = chooseAudienceLifetimeAndProtection(
        client, grant, grantedScope, approvedResource
    )
    requireTrustedIssuerAndHealthySigningOrStorage(tokenPolicy)

    result = atomicallyConsumeGrantIfNeededAndIssueToken(
        grant, tokenPolicy
    )
    return tokenResponseWithNoStore(result)
~~~

This pseudocode **is not a direct OAuth 2.0 implementation**. Use a maintained Authorization Server/framework configured with grant-specific validators, client authentication, PKCE, token state, and proper transactions/locking. Concatenating JSON with Base64url **does not create secure JWTs**; opaque tokens require CSPRNG, sufficient entropy, and safe state storage.

### Atomicity when consuming credentials

**Authorization codes** must be consumed once; **rotated refresh tokens** must never mint additional tokens. Under concurrent requests, the AS must guarantee consumption and issuance cannot spawn two valid branches violating policy. Never check a flag at request start and update it after issuance without concurrency control.

## 12. Error responses: token endpoint rejections differ from API rejections

The token endpoint uses **OAuth 2.0 error codes**; do not turn every failure into `401 invalid_token` like a Resource Server.

| Error code | Typical meaning | Example |
|---|---|---|
| **invalid_request** | Missing/invalid required parameter, malformed request | Missing `grant_type` |
| **invalid_client** | Client authentication failed or invalid client | Wrong client secret |
| **invalid_grant** | Grant, code, or refresh token invalid, expired, revoked, reused, or wrong client | Wrong PKCE/code, revoked refresh token |
| **unauthorized_client** | Client not authorized to use requested grant type | Public client lacking enabled grant |
| **unsupported_grant_type** | AS does not support this grant type | Unknown or disabled grant |
| **invalid_scope** | Requested scope invalid, unknown, or beyond allowed boundaries | Requesting unapproved scope |

Example error response:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
~~~

**Not every error requires HTTP 400.** Per RFC 6749, certain `invalid_client` cases may use **HTTP 401** with matching challenges, especially when the client attempted authentication via the `Authorization` header. Follow exact grant, client authentication, and AS profile rules.

Never return raw requests, authorization codes, `code_verifier`, refresh tokens, client secrets, or internal key details in error descriptions. Clients must distinguish recoverable errors from invalidated grants:

- `invalid_grant` on refresh: stop using the old credential and re-run authorization if needed.
- `invalid_client`: never bypass authentication; inspect client config/credentials.
- Network/5xx errors: bounded retries while recognizing a refresh request **may have succeeded** even if the response was lost.
- API returns **403 insufficient_scope**: do not refresh endlessly expecting extra permissions to appear.

## 13. Security risks centered at the token endpoint

### 13.1. Code interception and PKCE

Attackers who obtain an authorization code can try exchanging it. **PKCE** binds the code to the client-held verifier; the AS must verify accordingly. Still, PKCE does not replace client binding, redirect URI checks, TLS, client CSRF defenses, or client authentication when required.

### 13.2. Refresh token theft, rotation, and replay

Refresh tokens are high-value because they mint new access tokens. Use **rotation or sender-constraining** per client type and applicable security guidance; the AS must handle reuse detection, token family revocation, and concurrency safely.

### 13.3. Credential stuffing and abuse

The token endpoint needs volume and anomaly controls, especially around client authentication, repeated grants, and token exchange. Rate limits, alerting, and credential protections must prevent turning the endpoint into a token/client ID oracle.

### 13.4. Token substitution and token-type confusion

Resource Servers must never accept **OIDC ID tokens**, **refresh tokens**, or authorization codes as access tokens. Nor should the token endpoint accept any bearer access token as a refresh token simply because it shares an issuer/signature. Enforce profile and purpose checks at every receiving endpoint.

### 13.5. Decoding JWTs without verifying and trusting claims

AS/RS must verify signatures or introspection against trusted sources, claim types, issuer, audience, lifetime, and status. **Base64url-decoding only reads the payload**; it verifies neither issuer nor permissions.

### 13.6. Untrusted endpoint discovery and key sources

Clients/RSs must obtain issuers, token endpoints, and JWKS from **trusted configurations or verified metadata**. Never follow URLs asserted inside unverified tokens as new endpoint sources, preventing issuer/key mix-ups and arbitrary URL fetching risks.

### 13.7. Logging raw tokens in logs/analytics

The token endpoint is particularly prone to secret leaks: **`grant_type=refresh_token`** sits in form bodies, and token responses carry access/refresh/ID tokens. Never log raw headers/bodies/responses, never place tokens in URLs, and keep credentials out of APM, tracing, session replay, crash reports, and support tickets.

**TLS and encrypting logs at rest do not replace keeping credentials out of logs in the first place.**

## 14. Token endpoint, Resource Server, and post-issuance responsibilities

Suppose the AS issues a JWT access token for Orders API:

~~~text
issuer:        https://auth.example.org
audience:      orders-api
scope:         orders:read
subject:       user-42
client_id:     shop-web
expiration:    per access token policy
~~~

When the client presents the token to Orders API, the **Resource Server** must still:

1. Verify trusted issuer and key/signature for JWTs, or introspection for opaque tokens.
2. Check exact **audience**: reject tokens issued for other APIs.
3. Verify unexpired status, matching profile/access-token type, revocation status, and key/issuer trust.
4. Check scope sufficient for the action.
5. Verify permissions on the **specific order**, tenant, ownership, role, or current business state.

**A validly issued token does not make every business request valid.** For example, `scope=orders:read` never authorizes `user-42` to read `user-99`'s order.

When an access token expires, the client must renew at the **token endpoint** (if holding a valid refresh token) or re-run authorization. **Never send refresh tokens to Resource Servers** and never let APIs extend a JWT's `exp`.

In multi-API systems, each token should carry narrow **audience and scope**. A token issued for Orders API must never be used at Payments API; if one service needs to call another, acquire a **separate access token with the right audience** via service identity or AS-approved delegation/token exchange.

## 15. Practical scenarios: ordering, reporting, and token renewal

Illustrative system:

| Component | Role | Interaction |
|---|---|---|
| **shop-web** | Public OAuth client | Authorization Code + PKCE to call Orders API |
| **reports-worker** | Confidential OAuth client | Client Credentials to call Reports API |
| **auth.example.org** | Authorization Server | Token endpoint validates grants and issues tokens |
| **orders-api** | Resource Server | Accepts access tokens with right audience, scope, policy |
| **reports-api** | Resource Server | Accepts worker access tokens with `reports:read` |

**Scenario A – User logged in, yet client sends code to Orders API.** The API must reject it. The client must exchange the code at the token endpoint with a valid PKCE verifier to receive an access token.

**Scenario B – Code exchanged twice.** The token endpoint must not issue new tokens on the second attempt. Enforce single-use atomically.

**Scenario C – Worker with client credentials wants to read reports.** The AS can issue an access token with audience **`reports-api`** and scope **`reports:read`** based on client rights without assuming an end user logged in.

**Scenario D – Client sends refresh token to call Orders API.** Resource Server rejects the wrong token type. Refresh tokens are used solely at the AS token endpoint.

**Scenario E – User loses tenant permissions while JWT access token remains unexpired.** The AS can stop refreshes or narrow scopes; the Resource Server still needs current membership checks when required by policy. The token endpoint cannot replace API resource checks.

**Scenario F – AS leaks private signing key.** Attackers can forge JWTs accepted by old verifiers. The AS and all RSs must coordinate **revoking trust in the compromised key/issuer**; merely rotating keys while RSs cache old keys is insufficient.

## 16. Token endpoint test matrix

| Test case | Expected outcome |
|---|---|
| Valid authorization code, right client/redirect/PKCE, valid grant | Issues appropriately scoped access token |
| Already-exchanged authorization code | `invalid_grant`; issues no additional token from that code |
| Code issued to client A exchanged by client B | Reject |
| Valid code with wrong PKCE verifier | Reject |
| Client requests disallowed grant | `unauthorized_client` per context |
| AS does not support sent `grant_type` | `unsupported_grant_type` |
| Confidential client fails authentication | `invalid_client` with appropriate HTTP/challenge |
| Valid Client Credentials requests excess scope | Reject or narrow per protocol/policy |
| Unexpired refresh token, right client, active grant permissions | Issues new access token within permitted bounds |
| Revoked or expired refresh token | `invalid_grant` |
| Already-used rotated refresh token RT1 replayed | Reject, handle reuse/token family per policy |
| Two concurrent refresh calls using RT1 | Must not create two valid branches against policy |
| Refresh asks for audience outside approved grant | Deny out-of-scope audience |
| OIDC ID token sent as refresh token | Reject wrong type/flow |
| Browser/client puts token in URL query | Client forbids; logs/gateways capture no credentials |
| Token endpoint request/response passes through debug logging | Zero raw tokens/secrets in logs, APM, tracing |
| Resource Server receives authorization code or refresh token as Bearer | Reject, never self-issue tokens |
| Resource Server receives access token with right issuer but wrong audience | Reject |
| Token endpoint hits transient network error | Never assume credential unconsumed; safe retry, never issue past policy |
| Signing key/issuer revoked | Stop issuing from affected root; RSs cease trusting per policy |

**Tests must inspect issued tokens, permission scopes, grant state, and side effects**, not just HTTP status codes. Use test codes, keys, and tokens in authorized environments; never copy production credentials into public testing tools.

## 17. Token endpoint implementation checklist

1. **Placement:** Does the token endpoint reside on the trusted Authorization Server, distinct from Resource Servers or login pages?
2. **Transport:** Accepts only POST over TLS with valid content type and parameters per protocol?
3. **Client:** Distinguishes public/confidential clients, authenticates via registered methods, and never trusts `client_id` alone?
4. **Grant:** Enables only required grants and verifies client authorization per grant?
5. **Authorization code:** Unexpired, single-use, bound to client/redirect/PKCE, protected against exchange races?
6. **Refresh:** RT bound to client/grant, valid, rotation/replay protection, concurrency-safe?
7. **Client Credentials:** Scope/audience reflect service/client permissions only, never wrongly assigning user permissions?
8. **Scope:** AS determines actually granted rights and blocks privilege escalation during refresh/exchange?
9. **Audience:** Tokens target specific Resource Servers rather than one credential unconditionally spanning all APIs?
10. **Token type:** JWT/opaque per profile, ID tokens restricted to matching OIDC flows, refresh tokens never sent to RSs?
11. **Key/trust:** Signing keys, issuer, metadata/JWKS, and revocation state protected with an incident response plan?
12. **Response:** Includes `token_type`, lifetime, scope when needed; `no-store`, never caching credential responses?
13. **Errors:** Proper OAuth error codes without exposing raw tokens, codes, verifiers, or client secrets?
14. **Logging:** Never logs `Authorization`, token endpoint requests/responses, tracing/APM, or session replays containing credentials?
15. **Concurrency and load:** Atomic controls, rate limits, and abuse monitoring without storing secrets?
16. **Resource Server:** API still checks issuer, audience, timestamps, scope, and resource permissions post-issuance?
17. **Tests:** Negative tests for wrong client, wrong grant, bad redirect/PKCE, replay, revoked refresh, wrong audience, and key compromise?

## 18. Self-assessment questions

**1. Who owns the token endpoint?** The Authorization Server. Clients call it to exchange valid grants for tokens; Resource Servers are not default token issuers.

**2. How do the authorization endpoint and token endpoint differ?** The authorization endpoint handles interactive authorization/login per flow; the token endpoint receives grant-exchange/issuance requests per protocol and policy.

**3. Can an authorization code act as a Bearer token to call Orders API?** No. The client must exchange the code at the token endpoint with the PKCE verifier and required proofs.

**4. Why must the token endpoint check PKCE and single-use codes?** To bind exchange to the party holding the verifier, curb code interception, and prevent minting multiple tokens from one single-use proof.

**5. Does the Client Credentials grant necessarily involve a user or refresh token?** No. It usually issues tokens under confidential client/service permissions without an end user, and refresh tokens are normally unneeded.

**6. Where are refresh tokens sent?** To the AS token endpoint, never to business APIs. They only allow requesting new tokens while client/grant/state remain valid.

**7. May the token endpoint grant `payments:charge` simply because a client requested that scope?** No. The AS must verify issuance rights, resource/audience, grant, and policy.

**8. Does a successful access token response from the token endpoint excuse the Resource Server from checking scope/ownership?** No. The RS still verifies tokens and enforces per-resource permissions.

**9. How do JWT and opaque access tokens differ in relation to the token endpoint?** Both can be issued by the AS as access tokens. The RS typically verifies JWTs locally via signatures/claims, whereas opaque tokens typically use introspection or a trusted state source.

**10. If a rotated refresh token is reused, should the client retry endlessly?** No. The AS must detect/reject per reuse policy; the client must handle invalidated tokens and re-authenticate when needed.

**Remember:** **The token endpoint is where the Authorization Server validates a grant and decides credential issuance—not where a Resource Server returns business data.** For Authorization Code + PKCE, it exchanges codes bound to client/redirect/verifier; for Client Credentials, it checks application permissions; for Refresh Token grants, it verifies state, client binding, and reuse resistance. Issued tokens must carry the right **purpose, issuer, audience, scope, and lifetime**, transmitted and stored safely. When a client uses an access token, the **Resource Server remains responsible for independent verification and authorization**, while refresh tokens return solely to the token endpoint.
