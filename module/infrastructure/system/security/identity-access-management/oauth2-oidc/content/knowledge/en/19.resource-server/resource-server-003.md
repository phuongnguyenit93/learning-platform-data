# Identifying the Audience and APIs Permitted to Receive a Token

In OAuth 2.0, the **audience** identifies the intended recipient for which an access token is issued. A resource server (API) must accept a token only if the token was issued for that exact API according to its contract with the Authorization Server (AS). A token with a valid signature that was issued for a different API must still be rejected.

Audience helps prevent **token substitution** and **confused deputy** attacks: a client cannot take a token issued for a less sensitive service and use it to call another, higher-privilege API. Audience answers "which system is this token for?"; scope/permissions and authorization policies answer "what does this token allow doing?". The resource server must check both, along with the issuer, expiration, token status, and resource context.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, audience binds access token issuance to the API actually receiving the token. This is especially important when a system has multiple APIs, API gateways, microservices, or M2M workloads. The principles below apply to web apps, mobile apps, and services in general, independent of Java, Spring, or Spring Security.

## 1. What Is Audience?

Audience is the identifier of the token's intended recipient. In a JWT, audience is commonly represented by the `aud` claim. Its value can be a single string or an array of strings according to the JWT specification. The resource server compares the audience in the token against the resource/API identifier it is configured to serve.

Example of a JWT access token for an orders API:

```json
{
  "iss": "https://id.example.org",
  "sub": "service:report-worker",
  "aud": "https://api.example.org/orders",
  "client_id": "report-worker",
  "scope": "orders.read",
  "exp": 1796375700
}
```

This is an illustrative payload, not a usable token. The orders API can accept the token if the signature and all mandatory claims are valid, `aud` matches the orders API identifier, and the scope is sufficient for the endpoint. The payments API must not accept this token simply because it trusts the same issuer `https://id.example.org`.

### Audience Is Not the Client ID

`client_id` identifies the application or workload that requested the token. `aud` identifies the API/resource allowed to receive the token. The two values serve different roles:

| Field | Question | Example |
|---|---|---|
| `client_id` | Which client requested or is bound to the token? | `report-worker` |
| `aud` | Which API is allowed to receive the token? | `https://api.example.org/orders` |
| `iss` | Which Authorization Server issued the token? | `https://id.example.org` |
| `sub` | Which principal does the token represent per the profile? | `service:report-worker` or user subject |
| `scope` | Which permission set was granted? | `orders.read` |

Do not use `client_id` as the audience merely because the API recognizes that client. One client can call multiple APIs, but each API must verify that the token was issued specifically for its own resource.

## 2. Why Must the Resource Server Validate Audience?

Suppose an organization has two APIs:

- Profile API: `https://api.example.org/profile`.
- Payments API: `https://api.example.org/payments`.

A client may be granted permission to read profiles without permission to perform payments. If both APIs only verify the signature and issuer without checking the audience, a token issued for the profile API can be used against the payments API. This is a **cross-resource token acceptance** vulnerability.

Audience binds the token to its intended resource. The resource server must check:

1. The token was issued by a trusted issuer.
2. The signature or token status is valid for the token type.
3. The audience contains the exact identifier of the current resource server.
4. The token has not expired and satisfies time constraints.
5. Scope/permissions are sufficient for the endpoint and action.
6. Business conditions such as tenant, resource owner, and account status are met.

Checking `aud` alone is not enough to allow an action. An access token intended for the payments API may have the correct audience while carrying only the `payments.read` scope; the endpoint for creating a transaction must reject it.

## 3. Distinguishing Audience, Scope, and Resource

These three concepts frequently appear together, but they do not replace one another:

| Concept | Role | Example |
|---|---|---|
| Resource | The API or resource the client wants to access | Orders API |
| Audience | The recipient identifier recorded inside the token | `https://api.example.org/orders` |
| Scope | The permissions carried by the token for that resource | `orders.read`, `orders.create` |

Resource describes the access target in an authorization request. The AS can use the requested resource to determine the access token's audience. Audience is the recipient constraint checked by the resource server. Scope describes the actions permitted at that resource.

Conceptual request example:

```text
resource=https://api.example.org/orders
scope=orders.read
```

The client is requesting a token for the orders API with read permission. The AS still must verify whether the client is permitted to request that resource and scope. The AS may deny, grant fewer scopes, or apply additional policies. The client must not assume that sending `resource` guarantees the token has the desired `aud`.

## 4. Resource Indicators and the `resource` Parameter

RFC 8707 defines **Resource Indicators for OAuth 2.0**. A client can send the `resource` parameter in an authorization request or token request, depending on the flow and AS capabilities, to specify which resource the access token should target.

Example in an authorization request:

```http
GET /authorize?
  response_type=code&
  client_id=reporting-app&
  redirect_uri=https%3A%2F%2Fapp.example.org%2Fcallback&
  scope=openid%20orders.read&
  resource=https%3A%2F%2Fapi.example.org%2Forders&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=PKCE_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

Example token request for Client Credentials:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Authorization: Basic CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders.read&
resource=https%3A%2F%2Fapi.example.org%2Forders
```

These examples are illustrative. Clients must follow AS documentation on `resource` placement, resource registration, and handling multiple resources. Do not append arbitrary resource URIs to attempt acquiring tokens for unauthorized APIs.

### Choosing a Stable Resource Identifier

A resource identifier should:

- Remain stable across endpoint versions if the API represents the same logical resource.
- Be governed and registered in AS/client policies.
- Not depend on user-supplied or untrusted request URLs.
- Distinguish production, staging, tenants, or APIs with different security boundaries.
- Have explicit conventions for scheme, host, path, trailing slashes, and canonicalization.

Do not use loose matching rules such as "aud starts with `https://api.example.org`". If an API has audience `https://api.example.org/orders`, a token for `https://api.example.org/orders-admin` must not automatically match. Compare against registered identifiers using the system's exact-matching rules.

## 5. JWT Access Tokens and the `aud` Claim

An access token can be a JWT or an opaque string. If the AS issues JWTs under an agreed profile, the resource server can verify the signature and read claims after verification succeeds.

Illustrative JWT access token header and payload:

```json
{
  "alg": "RS256",
  "kid": "as-signing-key-2026-02",
  "typ": "at+jwt"
}
```

```json
{
  "iss": "https://id.example.org",
  "sub": "service:report-worker",
  "aud": ["https://api.example.org/orders"],
  "client_id": "report-worker",
  "iat": 1796374800,
  "exp": 1796375700,
  "jti": "access-token-id-81f2",
  "scope": "orders.read"
}
```

The header and payload in this example omit a complete signature. They illustrate structure only. The resource server must never trust claims before verifying signature, issuer, audience, lifetime, and token profile.

### `aud` Can Be a String or an Array

According to the JWT specification, `aud` can be a single audience string or an array of audiences. The resource server should use a proven JWT library to handle both forms properly per the profile published by the AS. If the current API is not in the audience set, reject the token.

If a token carries multiple audiences, every resource server in that set can be a valid recipient according to the claim's semantics. Consequently, issuing one token for multiple APIs expands the surface where the token can be used. Use multiple audiences only when there is a clear requirement and contract; by default, issue separate tokens per resource server or resource group sharing the same security boundary.

## 6. Token Verification Flow at the Resource Server

The resource server must determine the accepted issuer and token type from trusted configuration. For a JWT access token, the conceptual flow is:

1. Extract the access token from the designated location, typically `Authorization: Bearer`.
2. Check token syntax and size; reject malformed or oversized tokens.
3. Select the trusted issuer configuration based on governed route/client/tenant settings—never select an issuer dynamically from an unverified payload.
4. Verify the signature using the public key of that exact issuer, using an algorithm on the allowlist.
5. Verify that `iss` exactly matches the configured issuer.
6. Verify that `aud` contains the current resource server identifier.
7. Verify `exp`, `nbf`, `iat`, and clock skew according to profile/policy.
8. Verify token type/profile, such as `typ=at+jwt` if the AS issues under the JWT Access Token Profile.
9. Verify scope/permissions and client identity according to the token contract.
10. Verify tenant, subject, sender constraints, and resource policies when required by the endpoint.
11. Execute the API operation only after all checks pass.

```mermaid
flowchart TD
    A[Receive access token] --> B[Check syntax and token type]
    B --> C[Identify trusted issuer from configuration]
    C --> D[Verify signature / token status]
    D --> E{Token valid?}
    E -- No --> X[401 invalid_token]
    E -- Yes --> F[Check iss and expiration]
    F --> G[Check aud contains current API]
    G --> H{Audience matches?}
    H -- No --> X
    H -- Yes --> I[Check scope and client policy]
    I --> J{Sufficient permissions?}
    J -- No --> Y[403 insufficient_scope or access denied]
    J -- Yes --> K[Check tenant and resource permissions]
    K --> L{Policy allows?}
    L -- No --> Y
    L -- Yes --> M[Execute API]
```

### Audience Must Be Checked After Token Verification

Do not read `aud` from an unverified JWT to decide which API to route a request to or which key to select. The payload can be tampered with. Only consume claims after the token has been verified against a trusted issuer and profile.

## 7. Distinguishing Access Tokens and ID Tokens

A critical mistake is using an ID token to call an API. An ID token is issued for an OIDC client to prove an authentication event. An access token is issued for a resource server to access an API.

| Characteristic | ID Token | Access Token |
|---|---|---|
| Audience | OIDC client | API/resource server |
| Purpose | Verify login event and identity for the client | Access authorized resources |
| Typical Claims | `iss`, `sub`, client `aud`, `exp`, `iat`, `nonce`, `auth_time` | `iss`, `sub`/actor, API `aud`, `exp`, `scope`, `client_id` per profile |
| Primary Verifier | OIDC client | Resource server |
| Used as Bearer credential for API? | No | Yes, if token type and policy allow |

An ID token may have a valid signature and the right issuer while its `aud` is the client ID. An API must never accept that ID token simply because it is a JWT signed by the same OP. The resource server must accept only the proper access token type issued by the AS for the API.

## 8. Opaque Access Tokens and Introspection

Not every access token carries an `aud` claim that the client or resource server can read directly. Opaque tokens are typically random strings or internal formats that cannot be self-verified by decoding.

With opaque tokens, the resource server can call the AS's **introspection endpoint** per RFC 7662. The AS returns status information such as `active`, `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, or provider-supported attributes. The resource server must authenticate to the introspection endpoint and trust responses only from the trusted AS.

Illustrative introspection response:

```json
{
  "active": true,
  "iss": "https://id.example.org",
  "aud": "https://api.example.org/orders",
  "client_id": "report-worker",
  "scope": "orders.read",
  "exp": 1796375700
}
```

If `active` is `false`, the token must be rejected. If `active` is `true`, the resource server still must check audience, scope, expiration, and applicable policies. Never check only `active` and skip API-specific authorization.

### Introspection Caching

The resource server can cache introspection results to reduce latency and load on the AS. However, caching delays awareness of revoked tokens or permission changes. TTLs must match risk and token lifetimes; sensitive APIs may require shorter caches or more frequent online checks.

Never cache an `active=true` response longer than the token's lifetime. Caches must be partitioned by issuer, token fingerprint, and context; never allow one token's cached response to be served for another token.

## 9. One Token for Multiple APIs or One Token per API?

In a multi-API architecture, there are two common approaches:

### Separate Token per Resource Server

The client requests a token for the orders API with the orders audience, then requests another token for the payments API with the payments audience. The advantage is tighter usage scoping, revocation, and clearer auditing. The downside is that the client may manage more tokens and the AS handles more token issuances.

### Multi-Audience Token

The AS can issue a token with multiple audiences if profile and policy permit. This reduces token count but expands the set of APIs that can receive the token. A weaker or compromised API increases risk if a shared token also grants access to another sensitive API.

| Criterion | Per-API Token | Multi-Audience Token |
|---|---|---|
| Usage scope | Narrow | Broader |
| Risk on token leak | Limited to the issued API | Can affect multiple APIs |
| Permission management | Easy to isolate scopes/resources | Requires aligned policies across APIs |
| Client operations | Manages multiple tokens | Fewer tokens |
| Revocation/audit | Clearly scoped | Wider blast radius |

Prefer resource-specific tokens. Issue multiple audiences only when the APIs share the same trust boundary, share the same token policies, and have undergone blast-radius assessment in case of token compromise.

## 10. API Gateways and Downstream Services

An API gateway can validate access tokens before forwarding requests to backend services. However, gateway token validation does not automatically mean every downstream service can trust every header sent by the gateway.

Common patterns:

- **Gateway as the sole resource server:** the token audience is the gateway; downstreams accept requests only from the gateway over an authenticated internal channel using signed or protected internal identity/authorization assertions.
- **Each service as a resource server:** tokens carry the target service's audience, and each service verifies the token itself.
- **Token exchange:** the gateway or service exchanges the incoming token for a new token targeting the downstream resource, typically with narrower scopes per RFC 8693 if supported by the AS.

Do not forward a raw bearer token whose audience is the gateway to another API and expect that API to accept it. If a downstream needs its own token, use token exchange or request a token for that exact resource. Do not pass user identity via arbitrary headers like `X-User` or `X-Role` unless the downstream can verify the origin and integrity of that information.

## 11. Audience in M2M and Workload Identity

With the Client Credentials Grant, the token usually represents the client/workload rather than a user. The client must specify the target API and minimal scopes. Example:

```text
client_id=inventory-worker
grant_type=client_credentials
resource=https://api.example.org/inventory
scope=inventory.read
```

The AS verifies the client, policy, and resource, then issues an access token for the inventory API. The inventory API validates the audience, issuer, client identity, and scope. The payments API must reject this token.

If a workload calls multiple APIs, it should use separate tokens per resource. Do not share one broad access token across all microservices merely to simplify configuration. If privileges must be passed across services, design delegation/token exchange with explicit audience and actor contexts.

## 12. Audience, Tenants, and Data Boundaries

Audience identifies which API receives the token, but it does not automatically establish which tenant or record a user is allowed to access. A token targeting an organization management API may be usable across tenants depending on policy; the API still must enforce the tenant context.

Example access token:

```json
{
  "iss": "https://id.example.org",
  "sub": "user:subject-123",
  "aud": "https://api.example.org/organizations",
  "scope": "organizations.read",
  "https://claims.example.org/tenant_id": "tenant-42"
}
```

The API must verify the token first, then verify whether the user is permitted to read organizations within `tenant-42`. Do not take a tenant from a client-supplied URL/path while ignoring verified claims or policies. If a client can access multiple tenants, check membership/authorization on each resource.

## 13. Audience Mismatch and API Responses

If a token is valid but its audience does not contain the current API, the token is not meant for that API. The resource server must reject it and must not attempt to "fix" the token by altering claims or forwarding it to another API.

Typically:

- Missing token, bad signature, wrong issuer, wrong audience, or expired token: return `401 Unauthorized` with an appropriate Bearer error such as `invalid_token` per RFC 6750.
- Valid token with matching audience but missing required scope: return `403 Forbidden`; use `insufficient_scope` per Bearer Token Usage if appropriate.
- Valid audience/scope denied by resource policy, such as different tenant or non-owner: return `403 Forbidden` or a response that avoids disclosing resource existence per API policy.

Do not return sensitive details about keys, internal issuers, or policies to untrusted clients. Internal logs may record standardized error codes and correlation IDs, but never raw access tokens.

## 14. Common Audience Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Not checking `aud` | Tokens issued for other APIs are accepted | Enforce audience checks at every resource server |
| Treating `client_id` as audience | A client's token is accepted by every API | Separate client identity from resource recipient |
| Accepting ID tokens as access tokens | Client-intended tokens are used to call APIs | Check token type, audience, and access token profile |
| Matching audience with broad prefix/wildcard | Similar or admin APIs may be matched accidentally | Use canonical resource identifiers and exact contract matching |
| Accepting unnecessary multiple audiences | A leaked token can access multiple APIs | Issue separate per-resource tokens whenever possible |
| Trusting `aud` before signature verification | Attackers tamper with payload to pick target API | Consume claims only after token verification |
| Skipping `iss` when checking `aud` | Tokens from another issuer may be accepted | Check issuer, signature, and audience together |
| Sharing one audience across all environments | Staging tokens may be accepted in production | Separate resource identifiers by environment and trust boundary |
| Forwarding gateway tokens downstream | Downstream accepts tokens not intended for it | Use token exchange or downstream-specific tokens |
| Treating matching audience as full authorization | Clients can perform out-of-scope actions | Check scopes, permissions, and resource policies |
| Ignoring audience in introspection responses | Opaque tokens can be used on the wrong API | Check `aud`/resource from response per AS contract |
| Using request URL automatically as resource | Clients can request tokens for unauthorized APIs | Allow only registered/permitted resources |

## 15. Resource Server Checklist

- Does the API have a canonical, explicitly configured resource identifier?
- Does the AS issue access tokens with the matching audience for the API?
- Do clients use Resource Indicators (`resource`) per AS configuration when required?
- Does the API verify the issuer before trusting any claims?
- If the token is a JWT, are the signature and algorithm verified with the correct issuer's keys?
- Does the API reject tokens missing `aud` or missing its own audience?
- Is audience matching exact, avoiding broad prefixes or wildcards?
- Does the API distinguish access tokens from ID tokens?
- Is the token type/profile validated per the issuance contract?
- Does the API check `exp`, `nbf`, scope, and client identity?
- Are opaque tokens introspected via a trusted endpoint with audience checked in the response?
- Does introspection caching have an appropriate TTL not exceeding token lifetime?
- Are multi-audience tokens genuinely necessary and assessed for blast radius?
- Do gateways/downstreams have a clear audience/token exchange mechanism?
- Are tenant, owner, and resource permissions checked after audience/scope?
- Does the API return 401 for invalid tokens and 403 for valid tokens with insufficient permissions?
- Do logs avoid recording raw tokens while including correlation IDs for investigation?
- Have tests covered tokens for the right API, wrong API, wrong issuer, ID tokens, missing scopes, multiple audiences, and opaque tokens?

## 16. Example Audience Testing Between Two APIs

Suppose the AS issues two tokens:

| Token | `aud` | `scope` | API Permitted to Receive |
|---|---|---|---|
| Token A | `https://api.example.org/orders` | `orders.read` | Orders API |
| Token B | `https://api.example.org/payments` | `payments.read` | Payments API |

Expected results:

| Request | Token | Result | Reason |
|---|---|---|---|
| `GET /orders` | Token A | Allow if other checks pass | Audience and scope match |
| `POST /orders` | Token A | Deny | Missing scope to create orders |
| `GET /payments` | Token A | Reject 401 | Audience is not for Payments API |
| `GET /payments` | Token B | Allow if policies pass | Audience and scope match |
| `GET /orders` | Token B | Reject 401 | Audience is not for Orders API |
| `GET /orders` | ID token with `aud=reporting-app` | Reject 401 | ID token is for OIDC client, not the API |

Tests must verify that the API actively rejects wrong-audience tokens, not just that the client sends the right token. The resource server is the final boundary for enforcing recipient constraints.

## 17. Standards References

- **OAuth 2.0 – RFC 6749:** access tokens, scopes, resource owners, and authorization servers.
- **JSON Web Token (JWT) – RFC 7519:** the `aud` claim and audience rules in JWTs.
- **Resource Indicators for OAuth 2.0 – RFC 8707:** the `resource` parameter for clients to specify the resource server.
- **JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens – RFC 9068:** JWT access token profile, claims, and validation rules at the resource server.
- **Bearer Token Usage – RFC 6750:** sending bearer tokens and `invalid_token`/`insufficient_scope` errors.
- **OAuth 2.0 Token Introspection – RFC 7662:** checking the status of opaque access tokens.
- **OAuth 2.0 Token Exchange – RFC 8693:** exchanging tokens to constrain audience/actor across multi-service architectures.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** recommendations for protecting tokens and resources in modern OAuth deployments.

Audience defines which API is allowed to receive an access token. A resource server must verify tokens from a trusted issuer, perform exact audience checks, and then evaluate scopes and resource policies. Issuing dedicated tokens per resource limits usage bounds; when tokens traverse gateways or multiple services, explicit delegation/token exchange mechanisms must be used rather than forwarding bearer tokens to APIs outside their audience.
