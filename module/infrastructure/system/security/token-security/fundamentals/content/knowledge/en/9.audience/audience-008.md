# Identity Token Audience Differs from Access Token Audience

During an OpenID Connect (OIDC) login, an application can receive both an **ID token** and an **access token** from the same authorization server. Both tokens may be JWTs, both may carry `iss`, `sub`, `exp`, and both may describe the same user. Yet **they are issued for different recipients**: the ID token enables the **OIDC client** to verify the login result; the access token enables a **resource server/API** to decide whether to accept a resource access request.

This is the core distinction of **audience** (the `aud` claim). If an API checks only the signature and accepts an ID token as well, an attacker can use a credential meant for an application to demand permissions at another service. If a frontend treats an access token as proof of login instead of an ID token or verified session, the application can likewise misinterpret identity/authentication context.

This lesson belongs to the **Audience** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its focus is the trust model, OAuth 2.0/OIDC, JWT and opaque tokens, token purpose/claims/scope/audience, issuance and verification, storage protection, revocation, and preventing token substitution or replay.

**Learning outcomes:** after this lesson, you will be able to:

- Explain why the `aud` of an **OIDC ID token** is typically an **OAuth/OIDC client ID**, whereas the `aud` of an **OAuth access token** under a JWT access-token profile is an **API/resource server identifier**.
- Map out verification boundaries among the OIDC client, authorization server, and API.
- Design two separate token validation pipelines so ID tokens are never mistakenly accepted as access tokens.
- Understand how `azp`, `iss`, `sub`, `scope`, `client_id`, and `typ` complement but **never replace** `aud`.
- Handle multi-audience tokens, opaque tokens/introspection, Resource Indicators, and token exchange across multiple APIs.
- Test scenarios involving cross-JWT confusion, token substitution, wrong audience, and owner/tenant authorization bugs.

## 1. What Is Audience?

In JWT, `aud` (audience) designates **the recipient toward which the JWT is issued**. Per RFC 7519, each party intending to process a JWT must **confirm it belongs to the appropriate audience** per contract; if a JWT carries `aud` and the processor is not in the audience, it must reject. The `aud` value can be a string or an array of strings when there are multiple recipients.

Illustrative example:

```json
{
  "iss": "https://login.example.com",
  "sub": "user-42",
  "aud": "orders-web-client",
  "exp": 1795000900
}
```

The value `orders-web-client` may be the client ID of the login application. It **does not by itself state** whether the token is an ID token or an access token; **token type, issuer, audience, and profile** must be interpreted together.

### Do Not Confuse the Questions Answered Inside a Token

| Field/Concept | Question Answered | Example |
| --- | --- | --- |
| `iss` — issuer | **Who issued/asserted the token?** | `https://login.example.com` |
| `sub` — subject | **Which subject is the token about?** | `user-42` or workload depending on profile |
| `aud` — audience | **Which recipient was the token issued for?** | Client ID or resource/API identifier |
| `client_id` | **Which OAuth client received/requested permissions?** | `orders-web-client` |
| `azp` — authorized party (OIDC) | **Which client is the authorized party in ID token context?** | `orders-web-client` |
| `scope` | **Which permission scopes does the access token carry?** | `orders.read` |
| `exp`, `nbf`, `iat` | **When does the token expire, become valid, get issued?** | NumericDate in Unix seconds |

**Issuer is not audience.** One issuer can issue ID tokens for many applications and access tokens for many APIs. Sharing an issuer and user **does not** make tokens interchangeable.

**Scope is not audience.** Scope describes access capabilities, such as reading orders; audience indicates which API may process the token. An access token containing `orders.read` yet `aud=billing-api` cannot be accepted by Orders API simply because the scope string contains "orders."

## 2. Three Roles in OIDC/OAuth and Where Tokens Go

Consider a system with:

- **OpenID Provider (OP)/authorization server** at `https://login.example.com`: authenticates users and issues tokens.
- **OIDC client**, web application `orders-web-client` at `https://shop.example.com`: needs to know who logged in and establish an application session.
- **Resource server**, Orders API with resource identifier `https://api.example.com/orders`: handles order data.

```mermaid
flowchart LR
    USER[User] --> CLIENT[Web app / OIDC client]
    CLIENT -->|OIDC authorization code + PKCE| OP[OpenID Provider / Authorization server]
    OP -->|ID token: aud=orders-web-client| CLIENT
    OP -->|Access token: aud=Orders API| CLIENT
    CLIENT -->|Uses access token to call API| API[Orders API / Resource server]
    API -->|Checks aud=Orders API| PERMISSION[Checks scope and data permissions]
```

**The recipient of the ID token** is **the client performing the login**. **The recipient of the access token** is **the API granted access**. The client may hold the access token to forward to the API, yet the client **possessing** the token does not turn the client into the resource server or default audience of the access token.

OAuth 2.0 is an **authorization** framework; OIDC adds an **identity authentication** layer and ID tokens on top. OAuth does not require every access token to be in JWT format or expose a client-readable `aud` field; that depends on the token profile and authorization server/resource server contract. Conversely, **an OIDC ID token is a JWT**, with mandatory claims under OIDC rules.

## 3. ID Token Audience: OIDC Client ID

An **ID token** lets an OIDC client verify an authentication result from a trusted OP. Under OIDC Core, an ID token must contain an `aud` claim holding the **OAuth 2.0 `client_id` of the Relying Party (RP)/client**. An ID token that does not list that exact client in audience **must be rejected by the client**.

Example ID token payload:

```json
{
  "iss": "https://login.example.com",
  "sub": "user-42",
  "aud": "orders-web-client",
  "iat": 1795000000,
  "exp": 1795000900,
  "auth_time": 1794999900,
  "nonce": "random-nonce-bound-to-login"
}
```

In this example:

- `iss` is the OP configured and trusted by the client.
- `aud=orders-web-client` means **the ID token is intended for this OIDC client**.
- `sub` identifies the user within the OP's namespace; the client should not substitute email as a stable subject identifier.
- `iat` is when the ID token was issued, and `auth_time` (if present) is when the user authenticated.
- `nonce` binds the ID token to the login request per OIDC rules when the client sent a nonce.

If the same OP issues an ID token for `admin-portal-client`, the `orders-web-client` app **must not** accept that token to establish a user session, even if `sub` matches and the signature is valid. Audience here prevents **taking application A's ID token to application B**.

### 3.1. ID Tokens Can Have Multiple Audiences

OIDC `aud` can be an array of strings:

```json
{
  "aud": ["orders-web-client", "trusted-secondary-audience"],
  "azp": "orders-web-client"
}
```

The OIDC client must confirm its own client ID appears in audience **and** reject additional audiences the client does not trust. OIDC Core specifies that when an ID token has multiple audiences, the client **should verify the presence of `azp`**; when `azp` is present, the client **should verify its value equals its own client ID**, per profile and policy. `azp` helps identify the authorized party in applicable cases; it **does not allow skipping `aud`**.

Do not create multiple audiences "for convenience" without clear necessity and explicit contracts. Every extra recipient broadens where a token can be accepted.

### 3.2. An ID Token Is NOT a Bearer Credential for the Orders API

A resource server must never implement logic like:

```text
JWT signature valid?
sub exists?
=> Allow API
```

That logic ignores the token's **purpose** and **audience**. An ID token intended for `orders-web-client` is not an access token intended for `https://api.example.com/orders`. APIs must require access tokens under the OAuth contract, never treating login tokens as proof of API authorization.

## 4. Access Token Audience: Resource Server/API

An **OAuth access token** is issued for the client to present to a resource server when requesting access to resources. In the resource-bound token model, the access token's audience is the **identifier of the target resource server or API**.

Example JWT access token for Orders API (per illustrative profile/contract):

```json
{
  "iss": "https://login.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "client_id": "orders-web-client",
  "scope": "orders.read",
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795000600,
  "jti": "example-order-token-001"
}
```

With this token:

- **Orders API** verifies `aud=https://api.example.com/orders` matching the exact resource identifier it configured.
- The **OIDC client** is `orders-web-client` yet **is not the audience** of the access token in the example; the client only holds and sends the token to the API.
- The `client_id` claim (per relevant profile) identifies the OAuth client granted permissions; it **does not replace `aud`**.
- `scope=orders.read` expresses the permissions granted to the access token; it **does not replace per-order authorization policies**.
- `jti` is the JWT identifier; it **does not itself prevent token replay**.

### 4.1. Access Tokens Are Not Always JWTs

OAuth 2.0 does not mandate that access tokens use JWT format. Systems may use **opaque access tokens**, such as unreadable random strings; the API must then rely on the authorization server or a trusted lookup/introspection mechanism to determine whether the token is still valid and which resource it was issued for.

**RFC 9068** describes the **JWT Profile for OAuth 2.0 Access Tokens**; when using this profile, `aud` inside the JWT access token identifies the intended recipient resource server, and the resource server must validate audience alongside other token conditions. When using another format/provider, **an explicit contract on resource binding is required**; never assume every access token in the world carries a decodable JWT `aud`.

### 4.2. Same `sub` Does Not Mean Same Permissions

One user may receive:

| Token | Subject | Audience | Purpose |
| --- | --- | --- | --- |
| ID token | `user-42` | `orders-web-client` | Client verifies login event |
| Access token A | `user-42` | Orders API | Requests `orders.read` |
| Access token B | `user-42` | Billing API | Requests `billing.summary.read` |
| Access token C | `user-42` | Shipping API | Requests `shipments.track` |

The three access tokens may share issuer and subject yet have **different target resources and permissions**. Billing API must reject Orders API's access token A; Orders API must likewise reject access token B.

## 5. Comparing ID Tokens and Access Tokens Criterion by Criterion

| Criterion | ID Token (OIDC) | Access Token (OAuth 2.0) |
| --- | --- | --- |
| Primary question | "Which user did the OP authenticate for this client?" | "Which access permissions is the client bringing to this API?" |
| Recipient that must validate | **OIDC client/Relying Party** | **Resource server/API** |
| Typical `aud` | **OAuth client ID** | **Resource identifier/API audience** |
| Is the token always a JWT? | **Yes**, per OIDC | **No**; JWT or opaque depending on AS |
| `sub` | Usually the authenticated user | User or client/workload depending on grant/profile |
| `scope` | Not a basis for API authorization from ID token | Used in granted token/metadata per profile |
| `nonce` | Can bind the OIDC request | Not a standard mandatory claim of OAuth access tokens |
| `auth_time`, `amr`, `acr` | Describe authentication context per OIDC | Not present by default; depends on contract and policy |
| Misuse forbidden | API must not use ID token as Bearer access token | OIDC client must not use access token instead of ID token for OIDC login verification |
| Typical usage | Client validates and establishes login context and app session | Client sends to API via `Authorization: Bearer ...` or sender-constrained mechanism |

**An ID token does not grant permission to call any API. An access token does not automatically prove the user just logged in or just completed MFA.** When both appear in the same OAuth/OIDC token response, keep verification flows and usage purposes separate.

## 6. Practical Example: Authorization Code + PKCE Returning Both Tokens

Suppose website `https://shop.example.com` is OIDC client `orders-web-client` and wants to call Orders API. The website initiates an Authorization Code + PKCE flow with the OP.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant C as Web backend / OIDC client
    participant OP as OpenID Provider
    participant API as Orders API
    U->>B: Choose login
    B->>C: Start login
    C-->>B: Redirect to authorization endpoint (state, nonce, PKCE)
    B->>OP: Authorization request: openid, orders.read
    OP->>U: Request authentication per policy
    U->>OP: Complete login
    OP-->>B: Redirect authorization code + state
    B->>C: Callback code
    C->>OP: Exchange code + code_verifier (client auth if needed)
    OP-->>C: ID token + access token (+ refresh token if issued)
    C->>C: ID token: verify aud=orders-web-client
    C-->>B: Create app session cookie
    B->>C: Request order list (session cookie)
    C->>API: Authorization: Bearer access_token
    API->>API: Access token: verify aud=Orders API
    API->>API: Check scope and owner/tenant permissions
    API-->>C: Permitted order list
    C-->>B: Return UI data
```

In a **Backend-for-Frontend (BFF)** architecture, the backend keeps OAuth tokens server-side and returns a browser session cookie with appropriate `Secure`, `HttpOnly`, and `SameSite` flags. The browser does not need to hold both access tokens and ID tokens to render pages. With an SPA calling APIs directly, the client may hold access tokens under the chosen architecture yet must still protect against XSS and never substitute ID tokens for API calls.

### 6.1. Authorization Request with Scope and Resource

Request line-wrapped for readability; implementations must URL-encode and obey registered redirect URIs:

```http
GET /authorize?response_type=code
    &client_id=orders-web-client
    &redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback
    &scope=openid%20orders.read
    &resource=https%3A%2F%2Fapi.example.com%2Forders
    &state=unguessable-state
    &nonce=unguessable-nonce
    &code_challenge=challenge-value
    &code_challenge_method=S256 HTTP/1.1
Host: login.example.com
```

- `client_id` designates the **OIDC client**; the ID token must list this client in `aud`.
- `resource` is a **Resource Indicator** (RFC 8707) when supported by the AS, used to request an access token for Orders API; the AS decides the final token `aud` per contract.
- `scope=openid orders.read` combines the OIDC identity layer and business permissions; scope **does not replace audience**.
- `state` binds the response to the request and mitigates certain CSRF/mix-up risks when implemented properly; `nonce` binds the ID token to the login attempt per OIDC rules; PKCE binds the code to the party that initiated the request.

Not every AS supports `resource` or maps it to `aud` the same way. Clients must use registered resource identifiers and APIs must match the actually issued audience; **do not infer audience from endpoint URLs** if the AS's identifier contract differs.

### 6.2. Sample Token Response

```json
{
  "token_type": "Bearer",
  "access_token": "<access-token-for-orders-api>",
  "id_token": "<id-token-for-orders-web-client>",
  "expires_in": 600,
  "scope": "openid orders.read"
}
```

Angle-bracketed strings are placeholders. Although the response contains both tokens, **they are not interchangeable**. The client should read the **actually granted** scope rather than assuming every requested scope was approved. APIs do not accept the `id_token` field in the Bearer header.

## 7. Two Separate Sets of Validation Rules

A common architectural mistake is sharing one `verifyJwt()` function that checks only signature and `exp`, and applying the result to both login and APIs. A valid signature only proves the token was signed with an accepted key; **it does not prove the token is intended for the current recipient**.

### 7.1. OIDC Client Validating an ID Token

Per OIDC Core and the flow in use, an OIDC client must check at minimum:

1. **OP source:** verify `iss` is the exact configured or securely discovered issuer, choosing trusted keys and algorithms per metadata and policy.
2. **Signature/algorithm:** verify the ID token signature and corresponding algorithm rules; reject self-proposed keys/algorithms from untrusted tokens.
3. **Audience:** `aud` must contain **the client's own `client_id`**; if additional audiences exist, accept only trusted parties. Check `azp` when required under OIDC rules.
4. **Timestamps:** check `exp` and `iat` per OIDC/profile; apply a small configurable clock skew.
5. **Login binding:** check `nonce` if nonce was sent, ensuring binding to the exact login attempt; protect `state` and authorization code/PKCE properly.
6. **Context if required:** check `auth_time`, `acr`, `amr` per contract and policy when sufficiently fresh/strong authentication is required.
7. **Identity handling:** use `sub` scoped to the issuer combined with account-linking policies; never trust unverified email addresses to auto-link accounts.

Illustrative pseudocode:

```text
function handleLoginCallback(code, state, savedLoginRequest):
    assertStateMatches(state, savedLoginRequest.state)
    tokenResponse = exchangeCodeWithPkce(
        code,
        savedLoginRequest.codeVerifier,
        registeredRedirectUri
    )

    idClaims = verifyOidcIdToken(
        tokenResponse.id_token,
        trustedIssuer = "https://login.example.com",
        trustedKeys = configuredOpKeys,
        expectedAudience = "orders-web-client",
        nonce = savedLoginRequest.nonce,
        allowedAlgorithms = configuredIdTokenAlgorithms
    )
    if idClaims INVALID:
        return rejectLogin()

    session = createOwnApplicationSession(idClaims.iss, idClaims.sub)
    storeAccessTokenServerSide(
        session,
        tokenResponse.access_token,
        tokenResponse.scope
    )
    return secureSessionCookie(session)
```

This is pseudocode, not complete OIDC library code. In real environments, use tested OIDC SDKs/frameworks to handle discovery, token endpoint, `state`, PKCE, `nonce`, and all flow/profile conditions.

### 7.2. Resource Server Validating an Access Token

Orders API needs a **different** policy:

1. **Right token type:** accept only OAuth access tokens of the configured profile; reject ID tokens/refresh tokens.
2. **Valid source:** trusted issuer, signature, and safe algorithm if JWT; or trusted introspection if opaque.
3. **Audience:** token must prove it is **intended for Orders API** per the API's resource identifier/configuration.
4. **Timestamps and status:** `exp`, `nbf`, `active` status (if introspection), revocation checks, and TTL requirements.
5. **Permissions:** `scope`/permissions per contract; proceed to evaluate user/service, owner, tenant, object, and business state.
6. **Proof-of-possession when applicable:** verify DPoP proof or mTLS certificate binding rather than merely trusting a `cnf` claim.

```text
function getOrder(request):
    token = getBearerAccessToken(request.Authorization)

    claims = verifyAccessToken(
        token,
        trustedIssuer = "https://login.example.com",
        resourceAudience = "https://api.example.com/orders",
        acceptedTokenProfile = "at+jwt",
        trustedKeys = configuredAsKeys,
        allowedAlgorithms = ["RS256"]
    )
    if claims INVALID:
        return 401 Unauthorized

    scopes = parseScopeAccordingToProfile(claims.scope)
    if "orders.read" not in scopes:
        return 403 Forbidden

    order = database.getOrder(request.orderId)
    if order missing:
        return 404 Not Found
    if !policy.canReadOrder(claims.sub, order, currentTenantMembership):
        return 403 Forbidden

    return 200 OK with allowedFields(order)
```

A `401` typically signals missing or invalid credentials; `403` is typically used when the token is valid yet lacks permissions. With OAuth Bearer, the API may return `WWW-Authenticate` and `insufficient_scope` per RFC 6750. The final result depends on API rules and requirements not to disclose object existence.

### 7.3. Verifier Comparison Table

| Check | OIDC Client Checking ID Token | Orders API Checking Access Token |
| --- | --- | --- |
| Trusted issuer | `https://login.example.com` | `https://login.example.com` |
| Expected audience | `orders-web-client` | `https://api.example.com/orders` |
| Token profile | OIDC ID token | JWT access token `at+jwt` or opaque/introspection |
| `nonce` | Check if requested and contained per OIDC contract | Not used as a general condition for access tokens |
| `azp` | Handle per OIDC conditions if present | Never use instead of `aud` |
| `scope` | Never use ID token as API permission source | Check scopes required for endpoint |
| Object policy | Establish client session, link account properly | Check owner/tenant/role on real data |

Both verifiers may share signature/JSON/JWKS libraries, yet **must not share audience configurations, token types, and authorization decisions**.

## 8. Cross-JWT Confusion: Why Confusing Audience Is So Dangerous

**Cross-JWT confusion** happens when an application accepts a valid JWT that **does not belong to the type or purpose the application expects**. The token may be issued by the same issuer, signed with the same key, and carry the same `sub`, yet be intended for another client or API.

### 8.1. Attack Using an ID Token as an Access Token

Suppose an API writes:

```text
if verifySignature(jwt) and jwt.exp > now:
    user = jwt.sub
    return privateOrdersOf(user)
```

An attacker holds a real ID token issued by the OP for an app with `aud=some-other-client`. Because the API omits audience and token type checks, it may accept that token as a Bearer credential. **Mistake:** valid signature was confused with API calling permission. **Fix:** verify token profile, `iss`, `aud` matching the API, scope, and data policies.

### 8.2. Using API A's Access Token at API B

An access token has `aud=orders-api`, `scope=orders.read`. If Billing API checks only the signature and reads `sub`, it can accept a token not meant for it. This is cross-resource **token substitution**. It is especially dangerous if internal APIs share scope names or generic roles.

### 8.3. Using Application A's ID Token to Log In to Application B

Application B accepts a validly signed ID token with `aud=application-A` simply because it shares the OP. An attacker can use a token not issued for B to establish a session on B. OIDC client B must verify that audience contains **B's client ID** along with other OIDC conditions.

### 8.4. Sending Tokens to the Wrong Endpoint

Refresh tokens are sent to the authorization server to renew tokens, **never sent to resource servers**. ID tokens are not meant for an API's `Authorization: Bearer` header. Session cookies belong to application sessions and are synonymous with neither ID tokens nor access tokens. **Looking alike as JWTs does not make different credential types equivalent**.

## 9. Why `typ`, `azp`, and `client_id` Do Not Replace `aud`

| Claim/Header | Where Commonly Seen | Role | What It Cannot Replace |
| --- | --- | --- | --- |
| `typ` in JOSE header | JWT/JWS, e.g. `at+jwt` per RFC 9068 | Distinguishes JWT profile/type per contract | Does not indicate recipient in place of `aud` |
| `azp` in ID token | OIDC, especially with multiple audiences | Identifies authorized party per OIDC rules | Does not turn another API into a valid audience |
| `client_id` in JWT access token | OAuth JWT access-token profile | Identifies the OAuth client granted access | Does not mean the target API is that client |
| `sub` | JWTs in general | Token subject | Does not tell which API may accept the token |
| `scope` | OAuth access tokens/metadata | Granted access capabilities | Does not fix a wrong audience |

Example JWT access token header under RFC 9068:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "example-signing-key"
}
```

`typ` and `kid` are **JOSE header parameters**, not payload claims. An unverified header cannot establish trust by itself. The resource server must use configured algorithm lists, issuers, and keys; `kid` only helps select a key **from the trusted key set**, never allowing keys to be fetched from arbitrary addresses suggested by the token.

**RFC 8725 — JWT Best Current Practices** emphasizes having sufficiently separate validation rules for **token type, issuer, and audience** to prevent confusion among JWTs serving different purposes. Adding `typ` helps profiles yet cannot replace checking `aud`.

## 10. Multi-Audience Access Tokens: When Should They Be Avoided?

Under RFC 7519, JWT `aud` can be a string or an array. An access token can be designed with multiple audiences if the AS and resource servers share an acceptance contract.

```json
{
  "iss": "https://login.example.com",
  "sub": "user-42",
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/shipping"
  ],
  "scope": "orders.read shipments.track",
  "exp": 1795000600
}
```

However, multiple audiences can expand the **reuse scope of a stolen bearer token copy**. If leaked, the token can be presented to **multiple APIs** instead of one. The APIs also need to agree on scope interpretation, token profile, and policies.

Preferable practices generally include:

- Issuing **separate access tokens per resource** when the architecture permits.
- Using multiple audiences only when there is clear technical justification, an assessed threat model, and mutually trusting recipients per policy.
- When API A needs to call API B, considering **token exchange** or obtaining a token for audience B properly, rather than forwarding an overly broad token.
- Never treating every API under the same domain or gateway as sharing one audience if the system has distinct permission boundaries.

An API gateway can verify tokens at the edge, yet downstream services still need trusted identity/authorization verification and proper resource partitioning. A gateway accepting a token **does not authorize every microservice** behind it.

## 11. Resource Indicators: Specifying Target API in OAuth Requests

**RFC 8707 — Resource Indicators for OAuth 2.0** defines the `resource` parameter for clients to specify the target resource in authorization/token requests when supported by the AS. Example:

```text
client_id = orders-web-client
requested_scope = "orders.read"
requested_resource = "https://api.example.com/orders"
```

The AS decides whether to issue a token for that resource based on client, user, scope, grant, consent, and policy. If a JWT access token is issued under a matching profile, `aud` will reflect the intended recipient resource server per profile/contract rules.

**Sending `resource` in a request does not mean the client can set `aud` inside the token itself.** The resource server must verify audience from the token issued by the AS after verification. If the AS rejects an invalid resource or scope, the client handles the error; never alter the request to ask for a broader resource to bypass authorization.

### 11.1. Must Resource URIs Be Real Endpoint URLs?

Not always. `aud` is an **identifier** of the resource server per contract; it may look like the API's base URL or be a logical identifier. Never match by grabbing the request's hostname/path and "guessing" the audience if the AS defined a different resource identifier. For example, `https://api.example.com/orders` is Orders API's logical ID, not a requirement to make an HTTP GET to that address to verify tokens.

### 11.2. Scope and Audience Must Be Granted Together

| Request | Actually Issued Audience | Actually Issued Scope | Which API May Consider It? |
| --- | --- | --- | --- |
| Client asks to read Orders | Orders API | `orders.read` | Orders API, if other conditions hold |
| Client asks to read Orders | Billing API | `orders.read` | **Orders API rejects** due to wrong audience |
| Client asks for refund | Billing API | `payments.refund` | Billing API must still check transaction permissions |
| Client asks for all APIs | AS rejects due to lack of permission | No token | No API grants access |

**Audience answers "where to send the token"; scope answers "which operations may be requested."** APIs must enforce both alongside object-level permissions.

## 12. API A Calls API B: Do Not Forward Wrong-Audience Access Tokens As-Is

Common microservices scenario:

1. Browser/app calls **Orders API A** with token `aud=Orders API`.
2. Orders API needs payment details from **Billing API B**.
3. Orders API sends the user's raw token to B.
4. Billing API has two outcomes: **correctly reject** due to wrong audience, or **wrongly accept** if checking only signature/subject.

To avoid case (4), A needs a way to request a token intended for B:

```mermaid
sequenceDiagram
    participant USER as User client
    participant A as Orders API
    participant AS as Authorization server
    participant B as Billing API
    USER->>A: Access token (aud=Orders, scope=orders.read)
    A->>A: Verify token and user data permissions
    A->>AS: Token exchange/delegation requesting token for Billing
    AS->>AS: Verify source token, actor, target, scope, and policy
    AS-->>A: New access token (aud=Billing, scope=billing.summary.read)
    A->>B: Call API with Billing token
    B->>B: Check issuer, aud, scope, owner/tenant
    B-->>A: Permitted data
```

**RFC 8693 — OAuth 2.0 Token Exchange** describes the token exchange mechanism when supported by the AS. However, **token exchange does not automatically guarantee downscoping**: the AS must define who may exchange, which audiences and permissions are allowed, subject/actor, and delegation conditions.

If service A calls B **with A's own workload identity** (e.g., periodic data sync), Client Credentials and a dedicated audience may fit. Yet if B must evaluate the **original user's** permissions, a service token alone may not suffice; a controlled on-behalf-of/delegation model and anti-confused-deputy policies are needed.

## 13. Opaque Access Tokens and Introspection: How to Validate Audience?

With opaque tokens, the client/API cannot decode `aud` by splitting a JWT string. The resource server can use **token introspection** (RFC 7662) or a secure lookup mechanism from the AS.

Illustrative introspection response example:

```json
{
  "active": true,
  "iss": "https://login.example.com",
  "sub": "user-42",
  "client_id": "orders-web-client",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "exp": 1795000600
}
```

This example follows a **system contract**. RFC 7662 does not require every AS to return `aud` in every introspection response. If the response **lacks `aud`**, the resource server must not infer the token is meant for it simply because `active=true`; there must be **trusted resource binding per AS configuration**, such as resource-specific introspection, metadata/token policies, or another verifiable mechanism.

API process:

1. Authenticate/connect securely to the introspection endpoint per AS rules.
2. Verify `active` and required metadata.
3. Confirm the token **targets the current API** via trusted audience/resource binding.
4. Verify scope, subject, expiration, tenant, and business permissions.
5. Bound introspection cache TTL to control revocation lag.

An opaque token without JWT format can still be issued with **an overly broad audience** if the AS is misconfigured; an unreadable token string does not itself guarantee audience restriction.

## 14. ID Tokens, Session Cookies, and Frontend Login

**The OIDC client validates the ID token to obtain the authentication result**, and can then establish its **own session** for the application. The browser holding a session cookie does not make that cookie an ID token or an access token.

For BFF/web backends:

- Backend checks ID token, identifies user, and creates a session per policy.
- Browser receives a cookie with appropriate `Secure`, `HttpOnly`, `SameSite`; the application must still defend against XSS, CSRF, and session fixation.
- Backend holds access/refresh tokens server-side, sending only access tokens with the matching audience to target APIs.
- Sensitive operations may require re-authentication/step-up using OIDC `auth_time`, `acr`, and policy, rather than merely checking a freshly refreshed access token.

For mobile/native clients:

- Use Authorization Code + PKCE via the system browser, protect redirect URIs, and store refresh credentials if issued in the OS Keychain/Keystore.
- The ID token has the **mobile app's client ID** as `aud`, while API access tokens have the **resource server audience** per contract.
- Never embed a static client secret and treat a mobile app as a confidential client. Never use ID tokens as Bearer credentials for APIs.

For SPAs:

- Can use an OIDC SDK to manage ID token validation and login state; bearer access tokens sent to APIs must have the right audience.
- Tokens stored in the browser carry XSS risk, even with valid JWT signatures. Minimize privileges, cap lifetimes, prevent XSS, and consider a BFF when suitable.

**Do not conclude a user still holds API permissions simply because the UI session shows "logged in."** API permissions depend on the access token/grant, session state, and current policy.

## 15. Audience and Token Lifecycle: Logout, Refresh, Revocation

Audience is a constraint on **who may use the token**; it does not ensure the token is **still valid or still authorized**. Independent dimensions must be checked:

| Condition | ID Token | Access Token |
| --- | --- | --- |
| Right token purpose and audience | OIDC client ID | API/resource identifier |
| Expiration `exp`/`nbf` | Per OIDC/profile | Per access token profile |
| Permissions/scope | ID token is not used for API permissions | Scope/permissions and object-level policy |
| Renewal | New ID tokens may be issued per corresponding flow/session | New access tokens may be issued via refresh token/grant |
| Revocation | Primarily manages OIDC/client session per architecture | Revoke grant/refresh token, introspection, denylist, or short TTL |

**Refresh tokens** are presented at the **authorization server/token endpoint**, not as access tokens for APIs. Renewing an access token can produce a new `iat` yet does not automatically create a new MFA event (`auth_time`). When the AS issues new tokens, it must enforce audience/scope per policy; a client must not use an Orders API refresh token to request ungranted Billing API permissions.

For **self-contained JWT access tokens verified offline**, logout or revoking a refresh token **does not automatically invalidate** already-issued access tokens before `exp`. If the system must block immediately upon user lock, account compromise, or permission revocation, the resource server needs strategies like introspection, session/credential versioning, denylists, short TTLs, or policy state lookups. Having the right audience does not remove this need.

### 15.1. DPoP and mTLS Do Not Replace Audience

**Sender-constrained access tokens** use DPoP or mTLS to bind token usage to the client's key/certificate. This mechanism reduces the risk of someone stealing just a **copy of a bearer token** and using it. Yet the API must still:

1. Verify the token is intended for the right audience/resource server.
2. Verify proof/certificate binding to the token per profile and prevent replay.
3. Verify scope, expiration, and business permissions.

Proof-of-possession **does not turn API A's token into a token for API B**, nor prove the user completed MFA recently.

## 16. Preventing Token Leakage and Token Substitution in Operations

| Scenario | Why Is It Dangerous? | Defense |
| --- | --- | --- |
| API does not check `aud` | Tokens from other clients/APIs can be accepted | Audience restriction and per-API verifiers |
| API checks only signature, not token type | ID token gets accepted as access token | Separate ID/access token profiles, check `typ` when profile requires |
| Client accepts another client's ID token | Establishes session for wrong recipient | `aud` contains client ID; handle `azp`/additional audiences |
| Unnecessary multi-audience access token | Leaked token works across multiple APIs | Separate per-API tokens, least privilege, reasonable TTL |
| Downstream receives wrong-audience token | Confused deputy/token substitution between services | Token exchange/delegation or right-audience service credentials |
| Client puts ID token in `Authorization` | API mistakes login token for access permission | Use only OAuth access tokens for APIs |
| Access token leaked from browser | Attacker can call right audience within TTL | Prevent XSS, BFF when fitting, safe storage, short-lived, sender constraint |
| Role/permission revoked while JWT unexpired | Token stays accepted if only checking signature | Session/policy lookup, introspection, or TTL/denylist |
| Token in logs/query string | Secret easily copied and replayed | Never log raw tokens; HTTPS; avoid query strings |

**Audience restriction limits how a token can be exploited; it does not prevent all forms of token theft.** When an attacker obtains a valid bearer token targeting the exact Orders API, they can still try calling Orders API before it expires. Protect tokens from leakage, enforce data permissions, consider DPoP/mTLS per threat model, and maintain an incident response plan.

## 17. Four Audience Analysis Exercises

### Scenario A: Same Issuer, Same Subject, Different Audience

`orders-web-client` receives an ID token with `aud=orders-web-client`. Orders API receives an access token with `aud=orders-api`. The dev team sees both share `iss=https://login.example.com` and `sub=user-42`, so they share `verifyJwt` without checking audience.

**What is wrong?** They equated signature verification with **token purpose** validation. **Fix:** separate verifiers for ID tokens and access tokens, configuring distinct expected audiences and accepted token types.

### Scenario B: Billing Token Accepted at Orders

A user holds a token with `aud=billing-api`, `scope=payments.read`. Orders API uses the rule "trusted issuer + user exists" and lets them view orders.

**What is wrong?** The API failed to verify the token was intended for Orders API. **Fix:** require access token `aud=orders-api` and `scope=orders.read`; still check owner/tenant before returning data.

### Scenario C: Microservice Forwards User Token

Orders API receives token `aud=orders-api` and forwards it verbatim to Shipping API. Shipping API rejects it.

**Is that a bug in Shipping API?** No; rejecting **is correct**. Orders API must use an appropriate grant/delegation/token exchange to obtain a token for Shipping API or use service identity per business policy.

### Scenario D: Client ID Matches `client_id` Yet Audience Is Still Wrong

An access token has `client_id=orders-web-client` yet `aud=billing-api`. Orders API sees a familiar client app and allows it.

**What is wrong?** `client_id` tells who was granted permissions; `aud` tells the target resource server. The API must verify exact `aud`, never assuming a trusted client means tokens are meant for every API.

## 18. Audience Test Matrix

Build negative tests for both the OIDC client and every resource server, rather than testing only happy paths.

| Test Case | Validating Party | Expectation |
| --- | --- | --- |
| ID token `aud=orders-web-client`, valid issuer/signature/nonce | OIDC client `orders-web-client` | Accept if other OIDC conditions are valid |
| ID token `aud=another-client` | OIDC client `orders-web-client` | **Reject** |
| ID token with untrusted extra audiences | OIDC client | **Reject** |
| ID token with `azp` matching wrong client ID per OIDC policy | OIDC client | **Reject** |
| ID token matching client ID yet wrong `nonce` when requested | OIDC client | **Reject** |
| Validly signed ID token sent as bearer token | Orders API | **Reject** due to wrong type/audience |
| JWT access token `aud=Orders API`, `scope=orders.read` | Orders API | Evaluate permissions once token and policy are valid |
| JWT access token `aud=Billing API` | Orders API | **Reject** even with same issuer |
| JWT access token right audience yet lacking `orders.read` | Orders API | **403** or `insufficient_scope` error per protocol |
| Access token right audience/scope yet order belongs to another tenant | Orders API | **403/404**, return no data |
| Access token expired, bad signature, or unknown issuer | Orders API | **Reject** |
| Opaque token `active=true` yet does not prove target audience | Orders API | **Do not allow automatically**; require trusted resource binding |
| JWT containing array `aud` per allowed profile | OIDC client/API | Validate format strictly, accept only own identifier and extra policies |
| Token revoked or permissions lost mid-session | Orders API | Behave per designed TTL/introspection/revocation policy |

### 18.1. Interpreting Results

If a "valid signature, wrong audience" negative test still gets accepted, that is a critical bug: the verifier trusts the **issuer** while ignoring the **token's target destination**. If a "right audience, missing scope" test gets accepted, that is an **authorization** bug. If a "right audience/scope, wrong owner" test gets accepted, that is an **object-level authorization** bug. Each of the three must be fixed at the proper layer.

Auditing should record verification outcome, `iss`, expected audience, token type, client/service, endpoint, scope, and rejection reason at an appropriate level—**never logging raw tokens, session cookies, refresh tokens, or unnecessary sensitive data**.

## 19. Pre-Production System Review Checklist

1. **Who is the ID token for?** Does the OIDC client check that `aud` contains its exact client ID and handle `azp`/extra audiences per rules?
2. **Who is the access token for?** Does each API have an explicit expected resource identifier/audience?
3. **Are token types separated?** Can APIs ever accept ID tokens or refresh tokens as OAuth access tokens?
4. **Are verifiers separated?** Does the OIDC client verify ID tokens while APIs verify JWT/opaque access tokens under separate profiles?
5. **Are issuer and keys trusted properly?** Exact `iss` match, signature/algorithm allowlist, securely configured JWKS?
6. **Is scope checked separately?** Are right-audience tokens lacking operation permissions blocked?
7. **Is object policy complete?** Tenant, owner, role, business state, and field-level permissions enforced?
8. **Are Resource Indicators and token exchange governed?** Does the AS issue valid audiences without unwarranted privilege expansion on downstream tokens?
9. **Do opaque tokens have resource binding?** Is `active=true` never treated as sufficient when proof for the API is missing?
10. **Are multiple audiences handled properly?** Are tokens with untrusted extra recipients rejected and overly broad audiences avoided?
11. **Are sessions/credentials managed?** JWT TTL, refresh tokens, logout, revocation, role changes, leak detection, and replay addressed?
12. **Are negative tests sufficient?** Wrong issuer, wrong audience, wrong token type, wrong nonce, missing scope, wrong tenant, expired, leaked, and revoked tokens?

**Conclusion:** Audience is neither "who created the token" nor "which user is inside the token," but **who is permitted to receive and process the token per its issuance purpose**. In OIDC, **ID tokens are issued to OIDC clients and checked by client ID**; in OAuth, **access tokens access resource servers and must be bound to the target API/resource per profile/contract**. Validating audience properly, separating token types, and enforcing scope/object authorization are mandatory layers to stop token substitution and contain damage if tokens leak.

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): definitions and validation of `aud`, `iss`, `sub`, `exp`.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token `aud`, `azp`, `nonce`, and ID token validation rules.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization server, client, resource server, access/refresh tokens, and scope.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): specifying target resources in OAuth requests.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens, resource server audience, and `typ=at+jwt`.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): token type, audience/issuer validation, and cross-JWT confusion.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque/access token status responses and metadata.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging tokens for target resources and delegation.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting access tokens and error responses.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding tokens to sender keys.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security measures and mitigating token abuse.
