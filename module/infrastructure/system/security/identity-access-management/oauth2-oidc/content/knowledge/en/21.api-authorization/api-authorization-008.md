# Do Not Use Unverified Claim Data for Authorization Decisions

In an API protected by OAuth 2.0 and OpenID Connect (OIDC), tokens typically carry claims describing the subject, access scope, or request context. The API may use these claims only after validating the token and verifying that they carry the expected meaning within the system's security contract. A readable JWT payload is not synonymous with trustworthy data.

If an API extracts a value such as `role=admin` from an unverified payload and grants administrative privileges, callers can modify the payload themselves to bypass access controls. Even a token with a valid signature may be intended for a different API, expired, or contain stale permissions. Therefore, token validation and authorization decisions are two consecutive steps with distinct purposes.

After this lesson, learners will be able to:

- Distinguish verified claims from data that was merely decoded or self-asserted by the caller.
- Identify the appropriate token type and claim sources for an API.
- Describe validation steps for signature, issuer, audience, expiration, and intended token usage.
- Apply scopes, roles, tenants, and resource-level permissions according to an explicit policy.
- Recognize common mistakes when using claims for authorization.

## 1. What Is a Claim?

A claim is a statement about a subject or context represented inside a token. For example:

- `sub`: identifier of the subject to whom the issuer granted the token.
- `iss`: issuer that issued the token.
- `aud`: intended recipient of the token.
- `exp`, `nbf`, `iat`: timestamps governing token validity.
- `scope`: access scopes granted to the token.
- `roles`, `groups`, `permissions`: role or permission information per system conventions.
- `tenant_id`: organization or tenant context, if defined by the issuer.
- `acr`, `amr`: authentication level or method details in OIDC flows that use them.

Not every claim is a permission. `sub` helps identify the subject; `aud` indicates which recipient the token is intended for; `exp` indicates expiration time. These claims can participate in security checks, but do not automatically grant read, write, or delete rights on a resource.

Claim semantics depend on the contract between the authorization server, client application, and API. For example, a `roles` claim might describe organization-wide roles, roles within one application, or simply profile data. The API must know clearly which issuer asserts the claim, which audience it applies to, how values are defined, and when permissions are updated.

### Choosing the Right Token Type

APIs typically receive an **access token** to control resource access. An access token may be a JWT or an opaque token:

- With a JWT, the resource server can validate the token locally using the issuer's trusted keys.
- With an opaque token, the resource server typically queries the authorization server via an introspection endpoint to learn whether the token is active and retrieve its attributes.

An OIDC **ID token** serves the client in confirming the user's authentication outcome during a sign-in session. An ID token is issued to the client and has an audience corresponding to that client. APIs should not use ID tokens in place of access tokens to authorize resource access. An ID token valid in a web app may still not be a valid token for an API.

## 2. Why Decoding the Payload Is Not Enough

A JWT typically has three Base64URL-encoded segments: header, payload, and signature. The header and payload can be decoded without any secret key. Decoding only reveals what string data the token contains; it does not prove that the data was issued by a trusted issuer and remains unmodified.

Suppose an API receives a token with the payload:

~~~json
{
  "sub": "user-184",
  "roles": ["reader"],
  "aud": "orders-api"
}
~~~

If the API merely decodes the payload, a caller can change `reader` to `admin` and resend the tampered token. The original token's signature no longer matches the new payload. A resource server that verifies signatures will reject the token; a resource server that only reads the payload may wrongly grant privileges.

A JWS-signed JWT is also not encrypted by default. Anyone holding the token can usually read the claims in its payload. Therefore, do not place passwords, secret keys, or sensitive personal data in payloads under the assumption that signing hides them.

Three independent questions must be answered before using claims:

1. **Integrity and origin:** was the token signed by an issuer the API trusts?
2. **Suitability:** was the token issued for this API, of the right token type, and still within its validity window?
3. **Authorization eligibility:** do the claims convey permissions required by the API's policy, and do those permissions remain valid under current state?

A valid signature only answers part of the first question. It does not by itself prove the token is intended for this API or that the principal still holds permissions in business data.

## 3. Validate the Token Before Reading Claims

A resource server should follow a consistent validation sequence before placing claims into the authorization context.

### Step 1: Receive the Token from the Designated Channel

For bearer access tokens, the API typically receives the token in the Authorization header over TLS. The API must validate format and enforce appropriate input size limits. Never take identity or permissions from client-sent fields such as `X-User-Role`, `X-Tenant-Id`, query parameters, or JSON bodies.

If the system uses an API gateway to authenticate and pass identity down to services, ensure the gateway authenticates properly, strips external identity headers sent by callers, and permits only protected internal channels. A header with a trusted-sounding name remains untrusted data if callers can forge it.

### Step 2: Verify the Signature Using Trusted Keys

For signed JWTs, the API must:

- Select the issuer and trusted key source from managed configuration.
- Verify the signature with the corresponding public key, typically distributed via the issuer's JWKS.
- Restrict accepted algorithms via API configuration. Never let the `alg` field inside the token dictate which algorithm the API trusts.
- Use `kid` to select a key from the trusted key set retrieved from JWKS. Never fetch keys from arbitrary URLs supplied inside the token.
- Reject the token if the signature is invalid, the key is unknown, or the algorithm is not on the allowlist.

When the issuer rotates keys, the API must refresh JWKS in a controlled manner. If `kid` is not found, the API may refresh the trusted key set per policy and retry verification; if verification still fails, it must reject the token. Never fall back to skipping signature verification to maintain availability.

### Step 3: Validate Standard Claims and Token Purpose

After signature verification, the API continues checking:

- `iss` must match the exact issuer configured as trusted by the API.
- `aud` must include the identifier of the receiving API. Tokens intended for another service must not be accepted automatically.
- `exp` must still be valid, and `nbf`, if present, must permit token use at the current time. A small, bounded clock skew tolerance may be configured.
- The token type and claim profile must match the access tokens accepted by the API. Do not infer purpose merely because a token looks like a JWT.
- Claims required by the contract, such as `sub` or `scope`, must exist and have valid data types.

Depending on the deployed protocol and profile, the API may need to validate additional claims such as `azp`, `client_id`, `jti`, or `typ`. Apply these checks per the specific token contract; never treat a single claim name in isolation as sufficient proof to grant access.

### Step 4: Construct the Verified Security Context

Only after these steps does the application construct a security context from verified claims. Normalize data types and representations—for instance, splitting scopes into a set of exact strings, checking that `sub` is a non-empty string, and validating `tenant_id` against the defined format.

If a claim is missing, mistyped, or outside the contract, reject per policy. Never assign high-privilege defaults such as `admin`, `owner`, or a default tenant. The default must be no permissions granted.

### If the Access Token Is Opaque

Opaque tokens have no JWT payload for the API to validate locally. The resource server must call the authorization server's configured introspection endpoint, authenticate the connection as required, and validate the response—especially the `active` status along with audience, scope, and contract-defined attributes.

If introspection results are cached to reduce latency, cache duration must align with token lifetimes and permission revocation requirements. Caching too long can allow revoked tokens to remain accepted. Never accept introspection responses from an untrusted server.

## 4. Reading Claims According to Exact Authorization Semantics

| Claim or data | Common meaning | Limits in authorization decisions |
|---|---|---|
| `sub` | Subject identifier within the issuer scope | Does not by itself prove the subject has permissions on any resource. Identify subjects using issuer and subject together when avoiding collisions across issuers. |
| `scope` | Access scope granted to the access token | Typically represents delegated permissions for the client or token. Match exact scope strings per contract; never use substring checks. |
| `roles`, `groups` | Roles or groups per issuer convention | Use only when issuer, audience, tenant, and meaning of each value are defined. Group membership does not implicitly grant API admin rights. |
| `tenant_id` | Tenant context confirmed by the issuer | Must be cross-checked against the resource's tenant and current membership status. Never accept a tenant from the request to override verified claims. |
| `aud` | Intended recipient of the token | Token suitability condition, not a scope or business permission. |
| `exp`, `nbf` | Token validity window | Determines whether the token is temporally acceptable; does not indicate whether the user is still an administrator. |
| `email`, `name` | Profile attributes | Can change or be reassigned; should not be used as primary identity keys or grounds for sensitive permissions. |
| `acr`, `amr` | Authentication level or method | Use only when explicitly required by policy, such as requiring MFA for sensitive operations. |

In particular, scope and role cannot substitute for each other. Scope usually represents the boundary granted to a client in a single authorization, such as `orders:read`. Role usually represents a principal's position or responsibility within an organization or application, such as `billing-manager`. Someone holding a manager role may still not have granted the current client the scope to perform a specific operation.

The API should define an explicit combined policy. For example, to read an order, the token must carry the `orders:read` scope, the principal must have access to the tenant containing the order, and business policy must allow the principal to read that order. Satisfying only one of these conditions is insufficient.

## 5. Combining Verified Claims with Resource Checks

Token validation answers "who is calling and is this token valid for the API?". Authorization must also answer "is this principal allowed to perform this action on this specific resource?".

For example, an order-reading API might apply the following flow. This is language- and framework-agnostic pseudocode:

~~~text
rawToken = readBearerToken(request)

verified = verifyAccessToken(
    rawToken,
    trustedIssuer = configuredIssuer,
    expectedAudience = "orders-api",
    allowedAlgorithms = configuredAlgorithms
)

if verified is invalid:
    return 401 Unauthorized

claims = verified.claims
subject = requireString(claims["sub"])
tenantId = requireString(claims["tenant_id"])
scopes = parseExactSpaceDelimitedScopes(claims["scope"])

if "orders:read" not in scopes:
    return 403 Forbidden

order = loadOrder(request.orderId)

if order does not exist:
    return 404 Not Found

if order.tenantId != tenantId:
    deny according to resource disclosure policy

membership = loadCurrentMembership(subject, tenantId)

if membership is not active:
    return 403 Forbidden

if policy does not allow subject to read order:
    return 403 Forbidden

return order
~~~

Key points to note:

- The verification function must fully validate the token; never simply decode the payload and return claims.
- Scopes are parsed into exact tokens. Never check by substring matching, because `orders:read-all` is not equivalent to `orders:read`.
- `tenant_id` is taken solely from the verified token context per the issuer contract. The API must still compare it against the order's actual tenant.
- For permissions revocable while a token remains valid, the API must verify current membership or entitlement status from an authoritative data source.
- Whether to return 403 or 404 when a resource belongs to another tenant depends on anti-enumeration policy. Either way, the API must never return another tenant's data.

For sensitive operations such as changing permissions, payments, or bulk exports, verifying latest permission state, authentication level, secondary approvals, or business constraints may be necessary. A valid token does not replace those controls.

## 6. Common Mistakes

### Decoding a JWT Without Verification and Granting Access

**Mistake:** The API reads the payload, sees `roles: ["admin"]`, and permits administrative operations.

**Fix:** Validate signature, issuer, audience, expiration, and token type first. Use claims only from successful verification output.

### Trusting Token-Declared Algorithms or Key Sources

**Mistake:** The API accepts any algorithm in the header, or fetches keys from a URL such as `jku` specified by the token.

**Fix:** Configure an allowlist of permitted algorithms and the trusted issuer's JWKS. Use `kid` only to select a key within that key set.

### Using an ID Token to Call an API

**Mistake:** The client sends an ID token after login and the API treats it as authorization to access resources.

**Fix:** The API requires an access token issued for its exact audience. Clients use ID tokens for OIDC login session verification.

### Trusting Client-Sent Identity Headers

**Mistake:** The API trusts `X-User-Id`, `X-Role`, or `X-Tenant-Id` without authenticating the header's origin.

**Fix:** Use verified access tokens or context forwarded by a trusted gateway over a protected channel. The gateway must strip same-named headers sent by clients.

### Treating Token Roles as Always Up-to-Date Permission State

**Mistake:** A user has been removed from the admin group, yet an old access token remains unexpired and carries the old role.

**Fix:** Choose appropriate token lifetimes, revocation or introspection mechanisms when needed, and verify current permissions from an authoritative source for sensitive operations. A valid signature does not make an old claim represent current state.

### Using Email as the Primary Identifier

**Mistake:** The API binds permissions to email addresses. Emails can change or be reassigned to someone else.

**Fix:** Use a stable subject identifier per the issuer contract, typically `iss` combined with `sub`; use email for contact or display when appropriate.

### Skipping Per-Resource Permission Checks

**Mistake:** Users with the `orders:read` scope are permitted to read all orders, including orders belonging to other tenants.

**Fix:** Combine scopes with tenant, ownership relationships, memberships, and resource business policies. Check permissions at every data access point, even across multiple API endpoints or internal call paths.

## 7. Secure Design and Operations

A clear token contract helps services make consistent decisions. Development teams should agree on:

- Trusted issuers and how keys are fetched, refreshed, and rotated.
- Audiences and access token types each API accepts.
- Allowed algorithms and required claims.
- Structure, data types, and semantics of scopes, roles, groups, and tenants.
- Authoritative sources for checking memberships, account status, and rapidly changing permissions.
- Access token lifetimes, introspection cache durations, and revocation requirements.
- How allow/deny decisions are logged without storing bearer tokens or unnecessary sensitive data.

Authorization servers should issue only claims needed by the corresponding audience. Putting excessive roles or profile data into tokens increases the data surface to protect and makes APIs prone to misinterpreting claims. When a permission needs to change immediately, do not rely solely on a long-lived JWT holding a stale state copy.

Security tests should cover at least these scenarios:

1. Modified payload causing signature mismatch.
2. Token with valid signature but wrong issuer or wrong audience.
3. Expired token, not-yet-valid token, or wrong token type.
4. Valid token missing required scopes.
5. Similar-looking scope that does not match exactly.
6. Missing or mistyped required claims.
7. Principal in tenant A requesting a resource in tenant B.
8. Role or membership revoked while an old token remains valid.
9. Client forging identity or role headers.
10. Signing key rotated or `kid` no longer present in JWKS.

When logging, prefer recording request ID, API, action, decision outcome, verified issuer, and appropriate internal identifiers. Never log raw bearer tokens. If token correlation is needed, use a safe identifier like `jti` per data protection policies and restrict log access.

## 8. Real-World Scenario

An order management service receives access tokens and exposes `GET /admin/reports`. The development team decoded the JWT to extract `department` and `role`, then allowed access if `role` equaled `admin`. During testing, a caller modified the payload to set role to admin. Because the service did not verify the signature, the request was accepted.

After fixing the flaw, the service validates the access token using the configured issuer's keys, checks issuer, audience, expiration, and token type, and accepts only the administrative scope defined for the API. For department-level reports, the service also checks that the principal holds current membership in that department and that the resource falls within permitted bounds.

Some time later, a user had administrative privileges revoked while an already-issued token had not yet expired. If the API relied solely on the role inside the token, old privileges persisted until expiration. For high-impact endpoints, the service checks current permissions via an authoritative data source or an appropriate introspection/revocation mechanism. Thus, signature verification prevents claim forgery, while current-state checks address the lag between permission changes and token expiration.

## 9. Self-Check

**Scenario 1:** A JWT payload contains `"role": "admin"`, yet the API has only Base64URL-decoded it without verifying the signature. Can the API use this claim to grant access?

No. The data has only been decoded; neither origin nor integrity has been proven. The API must fully validate the token before using claims.

**Scenario 2:** An access token has a valid signature and carries the `orders:read` scope. Does that mean the user can read all orders?

No. Scope satisfies only part of the policy. The API must also check tenant, permissions on the specific resource, and business constraints.

**Scenario 3:** An API receives a valid ID token from a client and wants to use its `sub` claim to permit calling a data endpoint. Is this acceptable?

It should not be accepted. The API requires an access token issued for the API's exact audience. ID tokens have a purpose and audience intended for clients in OIDC flows.

**Scenario 4:** The access token signature is valid, yet the user just had their tenant membership revoked. Should the API continue permitting sensitive operations simply because the role claim remains in the token?

No. For permissions requiring timely updates, the API must verify current state from an authoritative source or apply appropriate revocation/introspection mechanisms and token lifetimes.

## 10. Principles to Remember

- Decoding a token only reads data; validating a token establishes trust.
- Accept only access tokens matching the expected issuer, audience, token type, signature, and validity window.
- Use claims strictly per contract and semantics; scope, role, subject, tenant, and audience serve distinct roles.
- Combine verified claims with current entitlement checks and per-resource permissions.
- When trusted data is missing or policies are unsatisfied, deny access by default.