# Protecting APIs with Right-Audience and Right-Scope Access Tokens

## Context and Objectives

This practice belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Practice** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, and covers authorization code, PKCE, scope, access token and ID token, token verification, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This is a protocol-level security practice applicable across multiple platforms. The content does not depend on Java, Spring, or Spring Security.

In this lab, you build a protection policy for an order management API. The API accepts only access tokens issued specifically for that API and permits only actions matching the granted scopes. The exercise also tests cases involving wrong audience tokens, missing scopes, expired tokens, invalid signatures, or misused ID Tokens.

Two control layers must both be correct:

- **Audience** determines which resource server is permitted to receive the token. A token intended for the Inventory API cannot be used at the Orders API merely because its signature is valid.
- **Scope** describes the group of actions a client has been authorized to request on the resource. A token with `orders.read` can read orders if other authorization checks also pass; it does not implicitly permit modifying or deleting orders.

Scope does not replace audience, and neither audience nor scope replaces per-resource permission checks. The API must still verify the issuer, signature/status, expiration, token type, tenant, and object ownership per policy.

Upon completing this practice, learners can:

- Configure a resource server with trusted issuers and audiences.
- Distinguish JWT access tokens from opaque access tokens and choose the appropriate verification method.
- Check `iss`, `aud`, signature, expiration, and token profile before processing requests.
- Map endpoints/actions to minimum required scopes.
- Distinguish `401 invalid_token` from `403 insufficient_scope`.
- Test valid tokens, wrong-audience tokens, insufficient-scope tokens, and misused ID Tokens.
- Verify tenant and object permissions after token verification.
- Collect diagnostic logs without leaking bearer tokens.

## Practice Scenario

> A sales application calls the Orders API to read and create orders. The system also has an Inventory API to read stock levels. The same Authorization Server issues tokens for both APIs.

You need to protect two endpoints:

| Endpoint | Minimum Scope | Action |
|---|---|---|
| `GET /v1/orders` | `orders.read` | Read the list of orders the principal is permitted to view. |
| `GET /v1/orders/{orderId}` | `orders.read` | Read a single order after checking tenant/ownership. |
| `POST /v1/orders` | `orders.write` | Create an order after checking permissions and business data. |

The Orders API has audience `https://api.example.com/orders`. The Inventory API has audience `https://api.example.com/inventory`. Both may share the same issuer, yet each must enforce its own audience check.

### Components and Flow

```mermaid
flowchart LR
    U[User / Workload] --> C[OAuth Client]
    C -->|Authorization Code + PKCE or Client Credentials| AS[Authorization Server]
    AS -->|Access token: aud Orders API, granted scope| C
    C -->|Bearer access token| O[Orders API]
    O --> V[Token validation]
    V --> A[Audience + scope + resource policy]
    A --> D[(Orders data)]
    C -->|Token with aud Inventory API| I[Inventory API]
```

The Orders API does not need to know whether the client obtained the token via Authorization Code or Client Credentials in order to verify the token. The API must validate the token according to the resource server's profile and policy; how subject/actor is determined may differ by grant.

## Lab Parameters

Use the following simulated values throughout the exercise:

| Attribute | Value |
|---|---|
| Trusted issuer | `https://identity.example.com` |
| Orders API audience | `https://api.example.com/orders` |
| Inventory API audience | `https://api.example.com/inventory` |
| Client ID | `storefront-web` |
| Read orders scope | `orders.read` |
| Create orders scope | `orders.write` |
| Read inventory scope | `inventory.read` |
| Read endpoint | `GET /v1/orders` |
| Create endpoint | `POST /v1/orders` |

Domains and tokens in this lesson are illustrative data only. Do not use production credentials or tokens in the lab environment.

### Prerequisites

- A test Authorization Server/OP with client `storefront-web` registered.
- The Authorization Server supports issuing access tokens for a specific resource/audience. If it supports Resource Indicators per RFC 8707, the `resource` parameter can be used.
- A test Orders API and test Inventory API, or equivalent mock resource servers.
- Known issuer, metadata/discovery endpoint, and JWKS URI verified from a trusted configuration.
- Ability to generate test tokens with varying scopes and audiences.
- An HTTP client tool such as `curl`, a REST client, or a test harness.
- Application logging configured to redact the `Authorization` header.

If the Authorization Server issues only opaque tokens, execute the introspection section. If it issues JWT access tokens, execute the signature/JWKS verification section. Do not force opaque tokens to have JWT claims or try decoding opaque tokens as JWTs.

## Step 1: Register Resource Servers and Audiences

Define a stable identifier for each API. The audience should represent the resource server, not a username or a client name.

```text
Orders API audience:
https://api.example.com/orders

Inventory API audience:
https://api.example.com/inventory
```

In the Authorization Server, configure client `storefront-web` to be allowed to request relevant scopes and access the corresponding resources. Conceptually, the configuration can be represented as:

```yaml
resources:
  - identifier: "https://api.example.com/orders"
    allowed_scopes:
      - "orders.read"
      - "orders.write"

  - identifier: "https://api.example.com/inventory"
    allowed_scopes:
      - "inventory.read"

clients:
  - client_id: "storefront-web"
    allowed_resources:
      - "https://api.example.com/orders"
      - "https://api.example.com/inventory"
    allowed_scopes:
      - "orders.read"
      - "orders.write"
      - "inventory.read"
```

This is an illustrative configuration, not a mandatory OAuth schema. The Authorization Server must decide which scopes are actually granted based on client registration, grant, user consent, and policy. A client requesting a scope does not mean that scope is guaranteed to be granted.

### Requesting a Token for the Orders API

If the Authorization Server supports Resource Indicators, the client can request the appropriate resource and scope in the authorization/token flow per the supported profile:

```text
resource=https://api.example.com/orders
scope=orders.read orders.write
```

In the Authorization Code Flow, resource/scope can be sent in the authorization request depending on server capabilities and profile. With Client Credentials, the client requests a token for the target resource per Authorization Server policy.

Do not manually inject an audience into a JWT or alter a token after receiving it. Only the Authorization Server has authority to issue tokens and decide audience/claims.

### Verifying the Grant Outcome

After the token is issued, check the actual granted scopes in the token response or introspection result. The server may grant a narrower set of scopes than requested. Client applications must handle the actual granted permissions and not assume the initial request was approved in full.

## Step 2: Configure Orders API Trust

The Orders API must have an explicit trust configuration:

```yaml
security:
  trusted_issuer: "https://identity.example.com"
  expected_audience: "https://api.example.com/orders"
  allowed_signing_algorithms:
    - "RS256"
  required_token_type: "at+jwt"
  clock_skew_seconds: 60
```

This example assumes a JWT access token per the corresponding profile with `typ=at+jwt`. If the Authorization Server uses a different token profile, configure according to the agreed contract; do not enforce `at+jwt` on opaque tokens or on a profile that does not publish this field.

Do not take the issuer or JWKS URI from an unverified token. The issuer must be configured from trusted discovery/configuration. `kid` is only used to pick a key from the JWKS bound to that issuer.

### Verifying a JWT Access Token

When the token is a JWT access token, the Orders API must perform the following steps per token profile:

1. Extract the token from `Authorization: Bearer` over HTTPS.
2. Check token structure and type against the configured profile.
3. Select the issuer from trusted configuration; do not trust an unverified `iss`.
4. Fetch keys from the issuer's verified JWKS; choose the key matching `kid`, key type, and allowed algorithm.
5. Verify the signature using an algorithm allowlist; reject `alg=none` or algorithm confusion.
6. Verify `iss` matches the trusted issuer exactly.
7. Verify `aud` contains the Orders API audience per token profile rules.
8. Verify `exp`, `nbf` if present, and time limits per policy.
9. Verify token type/profile, e.g., `typ=at+jwt` when using the JWT Access Token Profile.
10. Read scope/permissions only after the token has been verified.

Do not simply decode the JWT and trust the payload. Even a valid signature is insufficient if `aud` is not intended for the Orders API.

Illustrative JWT access token payload example:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-2048",
  "aud": "https://api.example.com/orders",
  "client_id": "storefront-web",
  "scope": "orders.read orders.write",
  "iat": 1893452400,
  "exp": 1893452700,
  "jti": "at-7c1d9a"
}
```

A JWT header per the JWT access token profile may use `typ: at+jwt`. The payload above is an example only; required claims and actual semantics must follow the Authorization Server and resource server token profile.

### Verifying an Opaque Access Token

An opaque token cannot be verified by reading a JWT header/payload. The Orders API uses the Authorization Server's introspection endpoint per RFC 7662 or the deployed state-checking mechanism.

Example introspection request from an authenticated resource server:

```http
POST /introspect HTTP/1.1
Host: identity.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Example response:

```json
{
  "active": true,
  "iss": "https://identity.example.com",
  "aud": "https://api.example.com/orders",
  "client_id": "storefront-web",
  "sub": "user-2048",
  "scope": "orders.read orders.write",
  "exp": 1893452700
}
```

The Orders API proceeds only if the token is active and its issuer, audience, expiration, scope, and policy attributes match. The introspection response must be protected as security-sensitive data; do not log raw tokens or full responses containing sensitive data.

If the introspection endpoint is unavailable, the resource server must apply an appropriate fail-closed policy. Do not skip introspection and accept tokens merely to keep the API operating.

## Step 3: Write Per-Endpoint Scope Policies

Create a table mapping endpoints/actions to scopes:

| Method | Path | Required Scope | Additional Conditions |
|---|---|---|---|
| `GET` | `/v1/orders` | `orders.read` | Return only orders belonging to tenants/principals permitted to view them. |
| `GET` | `/v1/orders/{orderId}` | `orders.read` | Verify ownership or authorized relationship to the order. |
| `POST` | `/v1/orders` | `orders.write` | Check order creation permission, quotas, and account status. |
| `DELETE` | `/v1/orders/{orderId}` | Not implemented in lab | Do not infer delete permission from `orders.write`; require a separate scope/policy if delete functionality exists. |

Scopes are distinct string values. If a token has `orders.read.all`, it must not be treated as `orders.read` merely because it shares a prefix. Parse scopes into a set of discrete values per profile format, then perform exact matching.

### Request Verification Pseudocode

```text
handle(request):
    token = extract_bearer_token(request)
    if token is missing:
        return 401 with WWW-Authenticate: Bearer

    result = validate_access_token(token)
    if result is invalid:
        return 401 with error="invalid_token"

    principal = result.principal
    granted_scopes = parse_exact_scope_values(result.scope)

    required_scope = policy_for(request.method, request.path)
    if required_scope is not in granted_scopes:
        return 403 with error="insufficient_scope"

    if not authorize_resource(principal, request.resource):
        return 403 or 404 according to disclosure policy

    return execute_business_operation(request)
```

The pseudocode illustrates logical order, not a complete implementation. The `validate_access_token` function must check issuer, audience, signature/status, expiration, and token profile before returning a principal or scopes.

### Scope Does Not Replace Object-Level Authorization

A user with `orders.read` still cannot read every order. For instance, Alice may read orders in tenant A but must not read orders in tenant B. The API must check:

- Verified tenant from the session/token context.
- Current membership or relationship of the principal.
- Order's tenant in the database.
- Ownership or authorized relationship to the object.
- Additional policies such as order status, data region, or business role.

Do not look up only by caller-supplied `orderId` and return the record. Queries/resource lookups must bind to the permitted tenant/principal to prevent IDOR/BOLA and cross-tenant access.

## Step 4: Send a Valid Request

Assume the client holds an access token with:

- `iss=https://identity.example.com`.
- `aud=https://api.example.com/orders`.
- `scope=orders.read`.
- Valid lifetime and valid signature/status.

Request to read the order list:

```http
GET /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <orders-read-access-token>
Accept: application/json
```

Expected result:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id": "ord-1001", "status": "processing"},
    {"id": "ord-1002", "status": "shipped"}
  ]
}
```

The response contains only orders the principal is permitted to view. A valid scope does not exempt per-object permission checks.

## Step 5: Test Insufficient Scope

Use a token whose audience is valid for the Orders API but which only has `orders.read` scope, then send a create order request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <orders-read-access-token>
Content-Type: application/json

{
  "productId": "SKU-42",
  "quantity": 2
}
```

Expected result is `403 Forbidden` because the token is verified but lacks `orders.write`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.write"
Content-Type: application/json

{
  "error": "insufficient_scope",
  "message": "Access token does not grant the required permission."
}
```

Do not return `200` and rely on the UI to hide order creation. Authorization must be enforced on the API server.

## Step 6: Test Wrong Audience

Take a token issued for the Inventory API:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-2048",
  "aud": "https://api.example.com/inventory",
  "scope": "inventory.read",
  "exp": 1893452700
}
```

Send this token to the Orders API:

```http
GET /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <inventory-access-token>
```

Expected result is `401 Unauthorized` with `invalid_token` or equivalent token error per the API error contract. The token is signed by the right issuer, yet its audience is intended for a different API; the Orders API must reject it before checking business scopes.

Do not alter the Orders API configuration to accept both audiences merely because both APIs belong to the same company. If a service genuinely needs to accept tokens for multiple resources, explicitly design the audience/policy and assess blast radius; by default, use separate tokens per resource server.

## Step 7: Test Other Invalid Tokens

Execute each case and record status/reason codes:

| Case | Altered Data | Expected Result |
|---|---|---|
| No token | Omit `Authorization` header | `401`; do not execute business logic. |
| Invalid signature token | Modify payload or use untrusted key | `401 invalid_token`. |
| Expired token | `exp` in the past | `401 invalid_token`. |
| Not-yet-valid token | `nbf` in the future beyond clock skew | `401 invalid_token`. |
| Wrong issuer | `iss` does not match configured issuer | `401 invalid_token`. |
| Wrong audience | `aud` does not include Orders API | `401 invalid_token`. |
| ID Token sent to API | Send ID Token instead of access token | `401 invalid_token`/token type rejected. |
| Inactive opaque token | Introspection returns `active=false` | `401 invalid_token`. |
| Valid token but missing scope | Right audience token, lacks `orders.write` | `403 insufficient_scope`. |
| Lookalike scope | Token has `orders.read.all`, endpoint requires `orders.read` | Reject if policy defines no inheritance mapping. |
| Valid token but wrong tenant | Principal does not belong to order's tenant | `403` or `404` per disclosure policy. |

For invalid signature tokens, do not alter the payload to craft a "lookalike" JWT and expect the API to accept it. The goal is to confirm the verifier rejects invalid tokens.

## Step 8: Verify Client Requests Exact Resource and Scope

Clients must request only the permissions required. For example, an operation that only lists orders should not request `orders.write` or `inventory.read`.

Illustrative authorization request:

```http
GET /authorize?response_type=code&client_id=storefront-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&scope=openid%20orders.read&resource=https%3A%2F%2Fapi.example.com%2Forders&state=<random-state>&nonce=<random-nonce>&code_challenge=<S256-challenge>&code_challenge_method=S256 HTTP/1.1
Host: identity.example.com
```

This is an example when the Authorization Server supports Resource Indicators and the corresponding parameters in the authorization request. Use the provider's exact endpoints/flows and policies.

After token exchange, check that the actual token has the Orders API audience and appropriate granted scopes. If the Authorization Server granted only `orders.read`, the client must not infer that `orders.write` was also granted just because both were requested.

If the client needs to call both Orders API and Inventory API, request separate tokens per resource when supported by the Authorization Server. Do not forward an Orders API token to the Inventory API.

## Step 9: Distinguish Token Validation from Authorization

The resource server needs to classify outcomes:

| Scenario | Failure Layer | Typical Response |
|---|---|---|
| Missing token | Authentication | `401 Unauthorized` |
| Invalid signature/issuer/audience/expiry | Token validation | `401 Unauthorized`, `invalid_token` |
| Inactive/revoked token | Token status | `401 Unauthorized`, `invalid_token` |
| Valid token but missing scope | Authorization | `403 Forbidden`, `insufficient_scope` |
| Right scope but does not own object | Object-level authorization | `403` or `404` per policy |
| Token introspection/JWKS dependency unavailable | Dependency/availability | Fail closed; possibly `503` instead of pretending the token is invalid |

Do not return `403 insufficient_scope` for a wrong-audience token. That blurs the boundary between a token meant for another resource server and an authenticated token lacking permission.

External error details must be sufficient for the client to handle while not disclosing internal details such as key URIs, specific algorithms, stack traces, or sensitive account states. Internal logs can record more detailed reason codes.

## Step 10: Test Token Lifecycle and Revocation

Access tokens have a lifetime. When expired or revoked, the API must reject the token according to the designed status-checking mechanism.

With offline-verified JWTs, the Resource Server may not know immediately that a token was revoked unless a denylist, introspection, or status update mechanism exists. With opaque tokens, introspection typically indicates `active` at check time, though caching results can introduce a revocation delay.

Perform tests:

1. Call the API with a valid token: request succeeds if audience/scope/permission are right.
2. Wait for the token to expire or use an expired test token: API rejects.
3. Revoke the token/grant at the Authorization Server using the test mechanism: measure how long it takes for the API to stop accepting the token.
4. If using introspection, check cache TTL and behavior when `active=false`.
5. If using offline JWTs, verify the denylist/event/revocation strategy aligns with revocation requirements.
6. Confirm refresh tokens are not sent to the Resource Server and are not logged.

Do not claim immediate JWT revocation if the architecture lacks a revocation-state propagation mechanism. State the actual revocation SLA and test against that SLA.

## End-to-End Test Case Table

| ID | Token | Audience | Scope | Request | Expected Result |
|---|---|---|---|---|---|
| T01 | Valid | Orders API | `orders.read` | `GET /v1/orders` | `200` if resource policy permits. |
| T02 | Valid | Orders API | `orders.read` | `POST /v1/orders` | `403 insufficient_scope`. |
| T03 | Valid | Inventory API | `inventory.read` | `GET /v1/orders` | `401 invalid_token` due to wrong audience. |
| T04 | Expired | Orders API | `orders.read` | `GET /v1/orders` | `401 invalid_token`. |
| T05 | Invalid signature | Orders API | `orders.read` | `GET /v1/orders` | `401 invalid_token`. |
| T06 | Wrong issuer | Orders API | `orders.read` | `GET /v1/orders` | `401 invalid_token`. |
| T07 | ID Token | RP Client ID | Not an API scope | `GET /v1/orders` | `401`/token type rejected. |
| T08 | Inactive opaque | Orders API | Any | `GET /v1/orders` | `401 invalid_token`. |
| T09 | Valid | Orders API | `orders.read.all` | `GET /v1/orders` | Reject if no scope mapping is defined. |
| T10 | Valid | Orders API | `orders.read` | Read another tenant's order | `403` or `404`. |
| T11 | Revoked | Orders API | `orders.read` | `GET /v1/orders` | Rejected within the committed revocation SLA. |
| T12 | Valid | Orders API | `orders.read orders.write` | `POST /v1/orders` | `201` if business/resource checks pass. |

## Hands-On Examples with an HTTP Client

Replace placeholders with test tokens issued by the Authorization Server. Do not paste real tokens into documentation, tickets, or shared terminal history.

### Test 1: Read Orders with Right Scope

```bash
curl --request GET \
  --url https://api.example.com/v1/orders \
  --header 'Authorization: Bearer <orders-read-token>' \
  --header 'Accept: application/json'
```

Expect `200 OK` and data strictly within the principal's permitted scope.

### Test 2: Missing Write Scope

```bash
curl --request POST \
  --url https://api.example.com/v1/orders \
  --header 'Authorization: Bearer <orders-read-token>' \
  --header 'Content-Type: application/json' \
  --data '{"productId":"SKU-42","quantity":2}'
```

Expect `403 Forbidden` with `insufficient_scope` because the token only has `orders.read`.

### Test 3: Token from Another API

```bash
curl --request GET \
  --url https://api.example.com/v1/orders \
  --header 'Authorization: Bearer <inventory-token>'
```

Expect `401 Unauthorized` because the token's audience is the Inventory API.

### Test 4: No Token Sent

```bash
curl --request GET \
  --url https://api.example.com/v1/orders
```

Expect `401 Unauthorized`. The API must not return data or execute business operations without a valid credential.

## Safe Logging and Operations

Log for diagnostics without leaking tokens:

| Should Log | Do Not Log |
|---|---|
| Correlation ID/request ID | Raw access tokens or refresh tokens |
| Configured internal Issuer ID | Full JWT payload containing personal data if unnecessary |
| Expected audience and match result | `Authorization` header |
| `kid` and JWKS cache version | Private keys/client secrets |
| Endpoint/action and scope decision | Authorization codes/PKCE verifiers |
| HTTP status and reason code | Session cookies or introspection credentials |
| Pseudonymized resource/tenant reference | Unnecessary sensitive order data |

Useful metrics:

- Token validation success/failure rate by reason code.
- Number of wrong-audience and insufficient-scope requests.
- JWKS refresh failures or introspection latency/errors.
- Propagation time after token/grant revocation.
- Number of API denials due to tenant/object authorization.
- Number of requests sending ID Tokens or inappropriate token types.

Do not use raw tokens as metric labels or trace attributes. Do not create metric labels from arbitrary user IDs due to cardinality and privacy risks.

## Common Mistakes and Defenses

| Mistake | Consequence | Defense |
|---|---|---|
| Verifying only the signature | Tokens from another API can be accepted | Check `iss`, `aud`, expiration, token type, and profile. |
| Ignoring audience | Tokens are accepted across resource servers | Each API has an expected audience and enforces an exact check. |
| Treating scope as audience | Token has the matching scope but is meant for another API | Check audience first, scope second. |
| Checking scope via substring | `orders.read.all` can accidentally match `orders.read` | Parse scopes into a token set and match exactly. |
| Using ID Token to call APIs | Wrong purpose and audience | Use only access tokens for Resource Servers. |
| Trusting scope before verifying signature | Attackers can forge scope claims | Read scopes only after token validation succeeds. |
| Treating right scope as permission on all objects | BOLA/IDOR/cross-tenant access | Check ownership, tenant membership, and object policy. |
| Accepting tokens when introspection fails | Fail open; tokens of unknown status remain accepted | Fail closed per policy; report dependency unavailable. |
| Ignoring revocation delay | Revoked tokens continue to be accepted via cache | Set cache TTL/SLA and test propagation. |
| Granting broader scopes than needed | Leaked tokens cause major damage | Least privilege and action/resource-scoped permissions. |
| Logging bearer tokens for debugging | Credentials leak through logs/traces | Redaction, correlation IDs, and reason codes. |

## Completion Criteria

The lab meets requirements when:

- Orders API trusts only configured issuers.
- Orders API properly verifies JWT access tokens or introspection results per token type.
- Tokens with the Inventory API audience are rejected at the Orders API.
- Tokens lacking `orders.write` cannot create orders.
- Tokens with `orders.read` can read only data the principal is permitted to view.
- ID Tokens are not accepted as access tokens.
- Expired, invalid-signature, wrong-issuer, or inactive tokens are rejected.
- Scopes are matched exactly, without substring matching.
- Tenant/object authorization is checked independently of scope.
- API returns errors distinguishing authentication from authorization per the error contract.
- Logs/traces contain no raw tokens or credentials.
- Revocation behavior and cache delay are documented and tested against SLA.

### Practice Submission

Prepare the following evidence in the learning environment:

1. Table of issuer, audience, and scope configurations for Orders API/Inventory API.
2. Flow diagram of the client obtaining a token and calling the resource server.
3. Table mapping endpoints/actions to scopes and object-level policy checks.
4. Test results for T01–T12, including HTTP status and reason codes; do not attach real tokens.
5. One redacted log example for a wrong-audience case and one for an insufficient-scope case.
6. Description of how the API handles expired/revoked tokens and how revocation propagation is measured.

## Principles to Remember

- An access token must be issued for the exact resource server; if the audience does not match, the API rejects it even if the signature is valid.
- Scope is the granted permission for an action; scope does not replace audience and does not by itself prove permission on an object.
- Verify issuer, signature/status, audience, expiration, and token profile before reading scopes.
- JWT access tokens must be verified via trusted JWKS; opaque tokens require introspection or equivalent state mechanisms.
- ID Tokens are for the RP, access tokens are for the Resource Server; never use them interchangeably.
- Match scopes by exact value; never use substring or prefix checks.
- `401` fits missing/invalid tokens; `403 insufficient_scope` fits valid tokens lacking permissions.
- Even after the scope check, tenant, ownership, and specific resource permissions must still be checked.
- Never log bearer tokens, refresh tokens, authorization codes, verifiers, or client credentials.
- Test both valid tokens and wrong-audience/scope/profile tokens, and record the actual revocation SLA.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
