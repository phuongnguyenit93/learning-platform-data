# Distinguishing ID Tokens from Access Tokens at the API

## Goals and Problem to Solve

After logging into Keycloak via OIDC, an application may receive both an ID token and an access token. Both values may be JWTs, issued by the same realm, and containing the same subject. Nevertheless, they are created for different purposes and must never be used interchangeably at business APIs.

A dangerous integration bug is taking the ID token, placing it in `Authorization: Bearer`, and having the API accept it because the signature is valid and it contains user info. When that happens, the API has accepted a login proof intended for the client as a resource-access credential.

After this lesson, learners can:

- Identify the intended recipient and purpose of each token type.
- Interpret audience, authorized party, subject, scope, and roles correctly in an API context.
- Design validation that accepts only appropriate access tokens.
- Configure audience in Keycloak without blurring the frontend/API boundary.
- Verify that the API rejects ID tokens even when their signatures are valid.

The content applies to APIs and applications generally, independent of language or framework.

## 1. Two Tokens Answer Two Different Questions

| Criterion | ID Token | Access Token |
|---|---|---|
| Purpose | Conveys user authentication result to the OIDC client | Authorizes access to a resource server within granted scope |
| Primary consumer | Relying Party, e.g. `portal-web` | Target API, e.g. `orders-api` |
| Audience to inspect | Must include the RP's client ID per OIDC | Must match the resource/API receiving the token per contract |
| Common data | Subject and authentication info, profile per scopes/mappers | Subject, scopes, roles, or authorization data per configuration |
| Usage at orders API | Do not use as a bearer credential for this API | Use if fully validated and authorized |
| How it is managed | Validated by the RP during the OIDC flow | Validated by the resource server on resource access requests |

OIDC Core defines the ID token as a token carrying claims about user authentication and requires the audience to include the RP's client ID. See [OpenID Connect Core, ID Token section](https://openid.net/specs/openid-connect-core-1_0.html#IDToken).

Do not interpret "the ID token is for the client" as meaning it is non-sensitive. An ID token may contain personal data and session/authentication information. It still requires protection; it simply has no role replacing an access token at business APIs.

An illustrative token response:

```json
{
  "access_token": "<access-token>",
  "id_token": "<id-token>",
  "refresh_token": "<refresh-token-if-issued>",
  "token_type": "Bearer",
  "expires_in": 300
}
```

This illustrates structure, not a real response. `token_type` describes how the access token is used in the response; it does not turn any string following `Bearer` into a valid access token.

## 2. Tracing the Exact Flow from Login to API Call

Suppose:

```text
Issuer: https://id.example.test/realms/workforce
OIDC client: portal-web
Resource server: orders-api
```

```mermaid
sequenceDiagram
    actor User as User
    participant Portal as Portal / OIDC client
    participant KC as Keycloak
    participant API as Orders API
    User->>Portal: Log in
    Portal->>KC: Start Authorization Code flow
    KC-->>Portal: OIDC result via callback and token endpoint
    Note over Portal: Validate ID token to process login result
    Portal->>API: Authorization: Bearer access_token
    Note over API: Validate access token intended for orders-api
    API->>API: Check scope/roles and order permissions
    API-->>Portal: Permitted result
```

With a backend/BFF, the OIDC client can reside on the server while the browser holds only a session cookie. With an SPA, OIDC handling can live in the browser runtime. Different token storage architectures do not alter the roles of ID tokens and access tokens.

When a downstream API needs to be called, the caller must retrieve the exact `access_token` managed by the library. A variable named `token`, `jwt`, or `sessionToken` in an application wrapper is not unambiguous enough; check which type it actually holds.

Refresh tokens are likewise never used as bearer credentials at APIs. They are used by the client against the token endpoint per policy to obtain new tokens.

## 3. Reading Payloads: Similar Shape Does Not Mean Similar Usage Rights

Illustrative abbreviated ID token:

```json
{
  "iss": "https://id.example.test/realms/workforce",
  "sub": "user-minh",
  "aud": "portal-web",
  "azp": "portal-web",
  "nonce": "login-transaction-value",
  "name": "Minh",
  "email": "minh@example.test",
  "iat": 1796000000,
  "exp": 1796000300
}
```

Illustrative access token intended for Orders API:

```json
{
  "iss": "https://id.example.test/realms/workforce",
  "sub": "user-minh",
  "aud": ["orders-api"],
  "azp": "portal-web",
  "scope": "openid orders:read",
  "resource_access": {
    "orders-api": {
      "roles": ["order-reader"]
    }
  },
  "iat": 1796000000,
  "exp": 1796000300
}
```

These payloads are solely for conceptual comparison, unsigned, and not for calling APIs. Actual claims depend on version, mappers, client scopes, and deployment configuration.

Points to read carefully:

- Same `iss` means same issuing source, not same purpose.
- Same `sub` may denote the same subject, not that the two tokens are interchangeable.
- `aud` indicates the intended recipients; Orders API must find its own identifier in the permitted audience.
- `azp` indicates the authorized party in the token context; it does not replace the API's audience.
- The `openid` scope inside an access token does not turn that token into an ID token.
- Roles for `orders-api` are configured authorization data, not independent proof that the token has the right type.

An ID token can have roles added by mappers. An access token can also contain a name or email. Therefore, never classify tokens by asking "does it have roles?" or "does it have personal info?"

## 4. Why Signature Verification Alone Is Insufficient

Suppose Orders API has the logic:

```text
If JWT is signed by the workforce realm key:
    take subject as the user
    allow request processing
```

A valid ID token issued by that realm would also pass signature verification. If the API ignores audience and token-type contracts, it can accept a token meant for `portal-web`.

This is **token substitution**, where a token issued for one context is used in another. RFC 8725 calls one form of this Cross-JWT Confusion and requires rules preventing confusion across JWT types. See [RFC 8725, section 2.8](https://www.rfc-editor.org/rfc/rfc8725.html#section-2.8).

It is also insufficient if the API only checks:

```text
Token has sub.
Token has verified email.
Token is not expired.
Token has azp equal to portal-web.
```

All those conditions can hold true for an ID token. A cryptographically valid token may still not be a credential the API is permitted to accept.

The HTTP header name does not validate the token type either:

```http
Authorization: Bearer <id-token>
```

Putting an ID token in this position does not transform the token's purpose. The API must reject it per resource server validation rules.

## 5. APIs Need an Explicit Access Token Acceptance Contract

A contract for Orders API might specify:

```text
Trusted issuer source: configured workforce realm
Required audience: orders-api
Credential type: access token per deployment profile
Algorithms and key source: configured set
Expiration: validate exp and related timing conditions
Accepted principals: per endpoint
Permissions: scopes/roles and resource rights required for the operation
```

This is an application specification, not a direct Keycloak configuration schema.

### 5.1. Order of Authentication and Authorization

Illustrative pseudocode:

```text
function getOrder(request):
    rawToken = requireBearerAccessToken(request)

    claims = verifyJwtAccessToken(
        rawToken,
        trustedIssuer = configuredIssuer,
        allowedAlgorithms = configuredAlgorithms,
        trustedKeys = issuerKeyProvider,
        requiredAudience = "orders-api",
        expectedAccessTokenProfile = deploymentContract,
        validateTime = true
    )

    principal = buildPrincipal(claims)
    requireScopeOrRole(principal, "orders:read", "order-reader")

    order = loadOrder(request.orderId)
    requirePermissionOnOrder(principal, order)
    return allowedOrderFields(order)
```

`verifyJwtAccessToken` and other names represent conceptual responsibilities, not a specific library API. The actual library must be configured to enforce these conditions rather than merely decoding payloads.

Implementation points:

- Select the issuer from trusted configuration; never automatically trust a new issuer declared by a token.
- Keys must come from the key source bound to that issuer; never fetch arbitrary URLs from an unverified token.
- Audience may be a string or an array; use exact identifier matching, never substring searches.
- `exp` is evaluated as JWT numeric time, not a caller-supplied date string.
- Clock skew must have a reasonable bound; never drop expiration checks to fix clock issues.
- After validation, the API still checks tenant, owner, and business state.

### 5.2. Right Audience Still Requires the Right Token Type

A configuration may place the same client ID in multiple roles or add unexpected audiences to an ID token. In that case, checking audience alone may not fully distinguish credential types.

Use a rule set designed specifically for access tokens, including token-type markers or profiles agreed upon by issuer and resource server, combined with issuer, audience, expiration, and signature. Never build a generic "accept any realm JWT" function shared across ID tokens, access tokens, and other protocol JWTs.

Do not use an OIDC library's ID token verifier for access tokens simply because it also checks issuer and signature. Verification rules for RP ID tokens and API access tokens must be chosen for their respective roles.

## 6. Understanding `typ`: JWT Header vs. Payload Claim

A JWT has a JOSE header and a payload. Both locations can contain a field with the same name, yet their meanings and processing rules differ.

RFC 9068 defines a JWT access token profile with header `typ` set to `at+jwt` or `application/at+jwt`, along with profile validation requirements. See [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068.html).

However:

- Do not assume every Keycloak access token in every deployment automatically follows the RFC 9068 profile.
- A header `typ: JWT` only describes the general format and is insufficient to distinguish ID tokens from access tokens.
- A `typ` field in the payload per product convention differs from `typ` in the JOSE header.
- Never trust token-type indicators before completing mandatory cryptographic and semantic checks.

Thus, if a deployment uses RFC 9068, use a validator enforcing that profile. If a deployment uses a Keycloak access token contract with another format, verify actual tokens, documentation, and library capabilities to enforce the right token-type recognition rules.

Do not fix compatibility issues by removing all token-type checks. Nor hardcode `at+jwt` against a deployment not issuing that profile and conclude Keycloak lacks API support.

## 7. Configuring Audience in Keycloak So APIs Receive the Right Token

Separating frontend and API roles keeps the contract clear:

```text
portal-web: client participating in login
orders-api: resource server receiving access tokens
```

In Keycloak, access token audience is governed by mapper and client scope configurations. Audience Resolve may involve client roles; Hardcoded audience serves cases requiring a fixed configured audience. Never infer "the client logged in" means the access token contains the API's audience.

Keycloak documentation recommends restricting audiences, configuring services to verify audiences, and avoiding using the same client as both frontend and REST service in a way that blurs the two roles. See [Audience support](https://www.keycloak.org/docs/latest/server_admin/index.html#_audience).

A conceptual configuration workflow:

1. Define the audience accepted by Orders API.
2. Configure appropriate client scopes/mappers so access tokens serving Orders API calls include that audience.
3. Attach this scope only to clients permitted to participate in the flow.
4. Inspect actual access tokens across user, client, and scope combinations.
5. Verify ID tokens have not been turned into credentials that the API also accepts.
6. Enable audience validation at the API and run negative rejection tests.

When audience is missing, fix the token-issuance contract or request the appropriate scopes. Never change `requiredAudience=orders-api` to `portal-web` merely because the ID token currently carries that audience.

With multiple APIs, restrict audience sets based on need. A valid token for Orders API must not work by default at Payments API.

## 8. Common Misconceptions

### 8.1. "The ID token has more complete roles than the access token"

This is typically a mapper or role scope mapping issue. Put appropriate authorization data into the access token per design, rather than switching the API to ID tokens to avoid fixing configuration.

Also determine which roles genuinely belong to the API. An administrative role for another client does not automatically grant permission to read orders.

### 8.2. "The access token lacks email, so the user cannot be identified"

Principal identification should rely on verified issuer and subject, independent of whether email appears. Email is an attribute with its own lifecycle and may be omitted from API tokens for data minimization.

If the API needs profile data, choose a designed lookup or mapping approach. Do not send an extra ID token for the API to arbitrarily trust all its claims.

### 8.3. "A token with the `openid` scope is only for login"

`openid` is an OIDC scope in the request. An access token issued in an OIDC flow may carry that scope and still be an access token. The API should examine business scopes and its own authorization contract rather than using the presence of `openid` to infer token type.

### 8.4. "UserInfo uses a token, so the ID token can call APIs too"

UserInfo is a protocol endpoint with its own access token usage. Keycloak documents UserInfo as protected by a bearer token in [OIDC endpoints](https://www.keycloak.org/securing-apps/oidc-layers). Having an endpoint providing identity info does not change which credential type the orders API accepts.

### 8.5. "Access tokens are always JWTs and always represent users"

OAuth does not mandate every access token use the same format. Even within one system, the API must know the issuer's token contract, using JWT validation or introspection per design and deployment capability.

An access token may also represent a service account in a client credentials flow. The presence of `sub` does not prove a user logged in. User-only endpoints require an explicit principal policy.

### 8.6. "MFA info in the ID token suffices for the API to skip other checks"

If an API needs high authentication assurance, there must be a trusted contract conveying and verifying details such as assurance or authentication time as required. Do not pass an `X-MFA: true` header or an additional ID token and bypass token type, audience, and resource access checks.

An ID token can serve properly in certain protocol operations, such as an `id_token_hint` for standard logout. That does not convert it into a bearer credential for business APIs.

## 9. Returning Errors and Troubleshooting Without Leaking Tokens

Per bearer token conventions, missing or invalid tokens typically yield `401`, whereas a valid access token with insufficient scope can yield `403`. RFC 6750 defines `invalid_token`, `insufficient_scope`, and the `WWW-Authenticate` header; see [Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html).

Example response for an unacceptable credential:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Full validation details need not be exposed externally. Internal logs can record reason codes such as wrong audience, wrong profile, or expired, along with a correlation ID for investigation.

Never log full ID tokens, access tokens, or refresh tokens in logs, URLs, or support tickets. When comparison is necessary, inspect minimal claims in a controlled environment and mask personal data.

In a BFF or frontend SDK, name variables clearly, such as `accessTokenForOrdersApi` and `idTokenForOidcSession`. Avoid a generic `jwt` variable shared across both login callbacks and API HTTP clients.

## 10. Verifying by Deliberately Sending the Wrong Token

The scenarios below are verification criteria for deployment, not live test results within this lesson.

| Input Sent to Orders API | Expected Result |
|---|---|
| Access token with valid issuer, audience, profile, and sufficient permissions | Permitted within granted resource scope |
| Validly signed ID token intended for `portal-web` | Rejected |
| ID token with `order-reader` role added | Still rejected as the wrong credential type |
| Access token intended for Payments API | Rejected because it is not intended for Orders API |
| Access token with `azp` `portal-web` lacking `orders-api` audience | Rejected per audience contract |
| Access token with right audience but expired | Rejected |
| JWT with modified payload or disallowed algorithm | Rejected |
| Same-realm token with wrong profile/purpose | Rejected |
| Refresh token in Authorization header | Rejected |
| Valid access token lacking permission to read order | Rejected by authorization |
| Service account access token calling a user-only endpoint | Handled per principal policy; not treated as a user by default |
| Valid access token of tenant A requesting tenant B order | Rejected per resource authorization |

One especially valuable test is taking the ID token and access token from the exact same login transaction and sending each sequentially to the same endpoint. The API must distinguish the two credential types using its validation contract, not merely check that both carry Keycloak's signature.

If both are accepted, inspect audience validation, the validator type in use, mappers, and access-token recognition rules. Never treat that as a sign of "flexible integration."

An API is properly protected when it accepts only access tokens intended for it, validates tokens per a defined contract, and proceeds to enforce resource permissions. The ID token fulfills its role in the RP's login flow; the access token fulfills its role in accessing the resource server.