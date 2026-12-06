# Token Lifetime, Scope, Audience, and Token Validation

## 1. A valid signature is not enough to use an API

An integration platform has two services: **Orders API** and **Billing API**. A client calls:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

The fact that the request contains **Authorization: Bearer** does not mean the token is permitted. The Orders API must know **who issued the token**, **whether it is still valid**, **which API it was issued for**, **which operations it permits**, and **whether the caller has permission on order ord_42**.

| Token | Signature | Timing | Audience | Scope | Decision at Orders API |
| --- | --- | --- | --- | --- | --- |
| **A** | Valid | Unexpired | orders-api | orders:read | Proceed to resource-level permission check |
| **B** | Valid | **Expired** | orders-api | orders:read | Reject token |
| **C** | Valid | Unexpired | **billing-api** | orders:read | Reject due to wrong audience |
| **D** | Valid | Unexpired | orders-api | **orders:create** | Deny order read due to missing scope |
| **E** | Valid | Unexpired | orders-api | orders:read | Still denied if ord_42 belongs to an unauthorized tenant |

These checks belong to the lesson **"Token Lifetime, Scope, Audience, and Token Validation"** in the **Identity, Authentication, and Secrets** chapter of the **INTEGRATION_API_FUNDAMENTALS** module. The module treats APIs as **communication contracts between systems**, spanning request-response semantics, HTTP, exchanged data, errors, versioning, security, reliability, and performance.

**Lesson objectives:**

1. Distinguish access tokens, ID tokens, refresh tokens, and API keys.
2. Understand the **iss**, **aud**, **sub**, **exp**, **nbf**, **iat**, **scope**, and **client_id** claims.
3. Design validation for JWT and opaque access tokens, covering trust sources, signatures, lifetimes, and intended purpose.
4. Distinguish **scope**, **role**, **tenant**, **ownership**, and operation-specific permissions.
5. Handle **401/403**, expiration, revocation, key rotation, introspection, and authentication outages.
6. Test tampered tokens, validly signed wrong-audience tokens, expired tokens, stale permissions, leaked tokens, and wrong token types.

> **Key rule:** A cryptographically valid token does not automatically mean **valid for the receiving API**, and a token accepted by the API does not automatically mean **authorized to access every resource**.

## 2. Access tokens, ID tokens, refresh tokens, and API keys differ

| Type | Purpose | Typical target recipient | Misuse risk |
| --- | --- | --- | --- |
| **OAuth access token** | Client proves granted permissions when calling a resource server | Designated API/resource | Wrong audience or forwarding token across services |
| **OpenID Connect ID token** | Information about an authentication event for the client / Relying Party | Application's Client ID | API accepting an ID token as an access token |
| **OAuth refresh token** | Client requests a new access token at the authorization server | Authorization server / token endpoint | Sending a refresh token to a resource server |
| **API key** | Credential governed by service-specific rules | Service issuing/accepting the API key | Assuming JWT claims and OAuth semantics exist |
| **Session cookie** | Maintains browser session with a web application | Corresponding app/session | Using cookies like bearer tokens across APIs |

This lesson focuses on **access tokens** used to call APIs.

### 2.1. Bearer token does not specify the token format

~~~http
Authorization: Bearer <token>
~~~

**Bearer** describes how a token is used in HTTP: a party can use the token if they possess it and the server accepts it. The token may be a **JWT**, an **opaque** string, or a format defined by the issuing system. Never conclude a token is a JWT solely from the word Bearer.

Bearer tokens require TLS and storage protection because copying one allows misuse while it remains valid, unless additional sender-constraining mechanisms apply.

### 2.2. JWT vs. opaque access tokens

- A **JWT access token** embeds claims in its payload. The resource server can validate signature and claims locally with a trust configuration.
- An **opaque access token** has no structure the resource server is meant to interpret directly. The resource server can use **introspection** or look up state via a trusted mechanism.

JWTs generally reduce authorization server calls yet make revoking permissions before expiration harder. Opaque tokens enable centralized active-state checks yet add network, caching, and latency dependencies.

**Neither is universally superior**: weigh data sensitivity, latency, scale, revocation SLAs, and trust boundaries.

### 2.3. APIs must not accept ID tokens

ID tokens normally carry the application's client ID in **aud** and serve OpenID Connect login flows. If Orders API verifies only the JWT signature while skipping **token type/audience**, ID tokens can be misused as access tokens.

Resource servers must accept **only the token profile intended for them**. For JWT access tokens per RFC 9068, **typ: at+jwt** helps distinguish them from other JWTs; the issuer/API contract must state the actual profile.

### 2.4. Refresh tokens are never sent to Orders API

Refresh tokens, when issued, belong exclusively to obtaining fresh access tokens via the authorization server. They require strict storage, rotation, and revocation. **Never forward a refresh token via Authorization: Bearer to a business endpoint.**

With **client credentials**, clients normally acquire new access tokens by authenticating themselves again; never assume a refresh token will be issued.

## 3. Four dimensions of token validation

A useful verification workflow asks independent questions:

~~~mermaid
flowchart TD
    C["Caller sends Bearer access token"] --> I{"Issuer / token type / crypto valid?"}
    I -->|No| U["401 invalid_token"]
    I -->|Yes| T{"exp / nbf and time rules valid?"}
    T -->|No| U
    T -->|Yes| A{"Does audience match this API?"}
    A -->|No| U
    A -->|Yes| S{"Scope sufficient for operation?"}
    S -->|No| F["403 insufficient_scope"]
    S -->|Yes| R{"Authorized for specific resource?"}
    R -->|No| D["403/404 per policy"]
    R -->|Yes| OK["Execute operation per contract"]
~~~

This diagram describes **conditions to check**, not a rigid execution sequence across gateway and backend. A gateway might return 413/429 prior to authentication; resource permissions are typically verified inside the service after authentication.

| Dimension | Goal | Inputs verified |
| --- | --- | --- |
| **Origin & authenticity** | Did the token come from a trusted party without tampering or revocation? | `iss`, `typ`, signature/JWKS or introspection `active` |
| **Timing** | Is the token allowed for use right now and unexpired? | `exp`, `nbf`, `iat`, clock skew |
| **Target recipient** | Was the token minted for this resource server? | `aud`, resource identifier |
| **Permissions** | Does it hold sufficient operation and object rights? | `scope`, roles, user/client, tenant, ownership |

**Issuer**, **audience**, and **scope** are not interchangeable. One issuer minting tokens for both Orders and Billing does not mean either API may accept the other's token.

## 4. JWT structure and common claims

A JWS Compact Serialization JWT typically takes the form:

~~~text
base64url(header).base64url(payload).base64url(signature)
~~~

Example decoded header:

~~~json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "integration-key-2026-11"
}
~~~

Example decoded payload:

~~~json
{
  "iss": "https://identity.example.test/realms/integration",
  "sub": "user_42",
  "aud": "orders-api",
  "exp": 1795770900,
  "nbf": 1795770000,
  "iat": 1795770000,
  "jti": "tok_7b9c",
  "client_id": "partner-portal",
  "scope": "orders:read orders:create",
  "tenant_id": "tenant-a"
}
~~~

These are **simulated values**, not a usable token.

| Claim | Meaning | What to remember |
| --- | --- | --- |
| **iss** | Issuer: issuing authority | Must match configured trusted issuer |
| **sub** | Subject described by the token | May be a user or service principal depending on grant/profile |
| **aud** | Audience: intended receiving resource | API must check its own audience |
| **exp** | Expiration time | Token must be rejected once past expiry per policy |
| **nbf** | Not Before | Token is not yet valid before this timestamp |
| **iat** | Issued At | Issuance timestamp, not expiration |
| **jti** | JWT ID | Usable for identification/denylist; does not guarantee anti-replay alone |
| **client_id** | OAuth client application | Distinct from user identity when both exist |
| **scope** | Granted scopes | Does not replace per-resource permissions |
| **tenant_id** | Issuer-specific extension | Trusted only under verified token profiles |

Several claims beyond RFC 7519 are **OAuth or application-specific profile claims**, such as `scope`, `client_id`, and `tenant_id`. Never assume every issuer emits these fields with identical names or types.

### 4.1. Decoding is not verifying

Anyone holding an unencrypted JWT can read its header and payload via Base64URL decoding. Attackers can also craft forged JWTs claiming **sub=admin**, **scope=orders:read**, or **aud=orders-api**.

**Never authorize based on unverified claims.** A function named **decodeJwt** may only parse bytes without checking signatures. Use claims only after full validation succeeds.

### 4.2. Signed JWTs do not conceal content

JWS protects integrity and provenance; **it does not encrypt claims**. Never place credentials, payment details, or unnecessary PII inside a JWT merely because it is "signed."

When content confidentiality is needed, consider opaque tokens, supported authenticated encryption profiles, or claim minimization.

### 4.3. Validate claim types

The JSON below parses validly yet violates profile rules:

~~~json
{
  "aud": 42,
  "exp": "tomorrow",
  "scope": {"orders": ["read"]}
}
~~~

**exp** must conform to JWT NumericDate rules, **aud** to valid string/array types, and **scope** to the published profile. Never loosely coerce invalid types or treat malformed scope objects as blanket permissions.

## 5. Lifetimes: exp, nbf, iat, and NumericDate

### 5.1. exp is the expiration timestamp

JWT uses **NumericDate**, representing seconds since the Unix epoch in **seconds**, not JavaScript Date milliseconds. For example:

~~~json
{
  "iat": 1795770000,
  "nbf": 1795770000,
  "exp": 1795770900
}
~~~

Here, the token has a nominal lifetime of **900 seconds (15 minutes)** from `iat` to `exp`. This is not a universal OAuth TTL.

~~~text
now < exp     -> Unexpired under basic check
now >= exp    -> Expired
~~~

A **very small policy-defined leeway** may accommodate clock skew, without turning leeway into an unbounded token extension.

### 5.2. nbf is when the token becomes usable

If **nbf** lies in the future, the token is not yet valid even with a valid signature. Basic validation requires current time not precede `nbf`, allowing bounded leeway.

### 5.3. iat is issuance time, not expiration

**iat** does not replace **exp**. Systems may add constraints such as:

~~~text
exp must be present per access token profile.
iat must not be excessively far in the future.
exp - iat must not exceed maximum token lifetime per policy.
~~~

These are **additional profile/system constraints**, not universal claims required on every JWT.

### 5.4. Time unit mismatches cause severe bugs

In JavaScript:

~~~javascript
const nowEpochSeconds = Math.floor(Date.now() / 1000);
// Compare JWT NumericDate against nowEpochSeconds, never Date.now() directly.
~~~

Comparing **exp (seconds)** against **Date.now() (milliseconds)** marks every token immediately expired. Issuing tokens with millisecond timestamps while consumers read seconds makes tokens appear valid for millennia.

### 5.5. Clock skew and clock synchronization

Backend nodes with drifting clocks may yield inconsistent 401s near `exp`/`nbf` boundaries. Always:

- Synchronize system clocks.
- Configure small skew leeway per threat model, e.g., 30–60 seconds if policy permits.
- Monitor clock drift; fix drift causes rather than endlessly widening leeway.
- Evaluate tokens against the **trusted server clock**, never caller-supplied timestamps.

### 5.6. Token expiring mid-request on long operations

No general HTTP/OAuth rule forces aborting an in-flight request the instant `exp` passes. Services need clear policies:

- Validate the token when the request arrives.
- For long-running sensitive operations, re-check permissions/state at critical milestones.
- When GETting async job results, verify identity and permissions **against the current result-read request**.
- Never queue user tokens to replay hours later after expiration.

## 6. Choosing token lifetimes and expiration policies

Long-lived tokens reduce token requests yet widen the window during which stolen bearer tokens remain usable. Overly short tokens increase refresh traffic, clock-skew sensitivity, and authorization-server load.

| Policy | Benefits | Trade-offs |
| --- | --- | --- |
| Short access token | Shrinks leaked-token exposure window | Refresh load and retries |
| Moderate access token lifetime | Balances performance and security | Requires revocation and permission management |
| Overly long access token | Fewer refreshes | Slow to neutralize stolen privileges |

**There is no mandatory universal number.** Choose TTLs based on data sensitivity, client type, token-binding support, revocation SLOs, and traffic volume.

### 6.1. Expiration does not equal revocation

Offline-verified JWTs can remain accepted until `exp` even if the user was locked earlier, unless the API checks a revocation list or live permissions. Short TTLs **bound risk** without guaranteeing instant revocation.

### 6.2. Sessions, access tokens, and refresh tokens have separate lifecycles

Do not conflate:

- **Session lifetime**: user's login session at the identity provider.
- **Access token lifetime**: window the token is valid for calling APIs.
- **Refresh token lifetime**: token exchange, rotation, and revocation policy.
- **Authorization state**: current permissions per tenant/resource and policy version.

Logout, account lockouts, or membership changes may require separate mechanisms to affect each layer.

## 7. Issuer (iss): explicitly defining the trust source

A token contains:

~~~json
{
  "iss": "https://identity.example.test/realms/integration"
}
~~~

Resource servers should accept only **preconfigured trusted issuers**, along with their matching profiles and signing keys.

### 7.1. Never trust an issuer just because the token claims it

A dangerous design:

~~~text
Decode unverified JWT
-> read arbitrary iss
-> fetch JWKS from URL dictated by iss
-> verify signature using fetched key
-> treat issuer as trusted
~~~

Attackers can host their own issuer/JWKS and self-sign tokens. Letting tokens choose fetch URLs also creates **SSRF** risks.

**Safer approach:** issuer identifiers and JWKS endpoints must originate from trusted config or trusted discovery metadata. The `iss` claim only selects an entry from a pre-trusted allowlist—never dynamically expanding trust.

### 7.2. Discovery must verify the actual issuer

OAuth Authorization Server Metadata or OIDC discovery can locate JWKS URLs. Still, the resource server must enforce **consistency between the configured issuer and returned metadata**. Reject metadata advertising an unexpected issuer outside policy.

### 7.3. Trusting multiple issuers requires isolated policies

Multi-partner systems may trust multiple issuers, provided they define:

- Which issuer may mint tokens for which resources.
- Per-issuer audience and scope mappings.
- Token types/profiles, signing algorithms, and key sources.
- How colliding subjects across two issuers are kept separate.
- Never merging **sub=user_42** from issuer A and issuer B into one subject without trusted mapping.

## 8. Signatures: algorithms, keys, and kid

Example JWT header:

~~~json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "key-2026-11"
}
~~~

Headers come from the token itself, so **`alg`/`kid` carry no inherent authority**.

### 8.1. Configuring algorithms and keys properly

APIs must enforce an algorithm allowlist per issuer/profile and check key types and usage. Prevent:

- Accepting **alg: none** in profiles requiring signatures.
- HMAC vs. RSA algorithm confusion.
- Using public keys as HMAC shared secrets.
- Verifying with another issuer's keys.
- Skipping signature checks when no key is found.

Use mature JWT/JWS verification libraries; never hand-roll cryptographic verification.

### 8.2. kid must never become a URL or file path

**kid** selects a key inside a **trusted JWKS**. It is not a filesystem path or URL to dereference directly from token input.

Illustrative JWKS:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "key-2026-11",
      "alg": "RS256",
      "n": "<base64url-rsa-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

**n** is a placeholder, not a valid RSA key. Token headers like **jku**, **jwk**, and **x5u** must never expand trust or fetch arbitrary URLs without explicit, hardened profile protections.

### 8.3. typ prevents JWT type confusion

RFC 9068 defines the JWT access token profile with **typ: at+jwt**. One issuer may mint ID tokens, access tokens, and specialized tokens. Resource servers must enforce the profile meant for their API rather than accepting any JWT signed by the same issuer/key.

### 8.4. Key rotation

A safe process can:

1. Publish the new key in the trusted JWKS.
2. Begin issuing new tokens signed with the new key.
3. During an appropriate overlap window, keep verifying unexpired old tokens with the old key.
4. Once old tokens expire / policy window closes, retire the old key.
5. On key compromise, execute emergency revocation and assess impact.

For an **unknown kid**, perform a bounded refresh of JWKS from the trusted source and re-verify. **Never fail open** by skipping signature verification to avoid 401s.

## 9. Audience (aud): token intended for the right recipient

Token:

~~~json
{
  "iss": "https://identity.example.test/realms/integration",
  "aud": "billing-api",
  "scope": "orders:read"
}
~~~

Even though scope says **orders:read**, Orders API must reject it because **aud=billing-api**.

### 9.1. aud does not have to match a DNS URL

One system uses **aud=orders-api**, another uses a resource URI. Both are valid per policy. APIs must compare against their **published resource identifier**, never guessing "the hostname contains 'orders' so it's fine."

### 9.2. aud can be single or multiple recipients

~~~json
{
  "aud": ["orders-api", "reporting-api"]
}
~~~

If the profile allows multiple audiences, the resource server must confirm itself appears in the list alongside any extra conditions. Issuing tokens for too many resources widens abuse exposure; prefer narrow audiences per **least privilege** when feasible.

### 9.3. Resource indicators

OAuth **RFC 8707** lets clients specify the intended resource when requesting tokens if supported by the authorization server:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&resource=https%3A%2F%2Forders.example.test%2F&scope=orders%3Aread
~~~

This condensed example **omits required client authentication**. Production calls must use real client authentication and keep secrets out of docs and logs.

**Audience must be minted legitimately by the issuer**, never appended to a JWT payload by the client.

## 10. Scope: what level of operation permission?

A token may carry:

~~~json
{
  "scope": "orders:read orders:create"
}
~~~

In common OAuth profiles, **scope** is a space-delimited string; scope names are system-defined, with no universal cross-API scope catalog.

| Example scope | Permits attempting operation | Does not guarantee |
| --- | --- | --- |
| orders:read | Reading orders | Viewing orders across all tenants |
| orders:create | Creating orders | Creating for arbitrary `customerId`s |
| orders:update | Updating orders | Editing all fields/statuses |
| inventory:reserve | Reserving stock | Reserving beyond sellable limits |
| reports:export | Exporting reports | Accessing another tenant's data |

### 10.1. Scope differs from roles and ownership

Scope describes granted capability, roles can describe business permission groups, and **resource authorization** checks whether the caller may act on a specific object.

A token with **orders:read** does not unlock **ord_private_b**. A user with a "sales" role cannot access every tenant if authorization is tenant-scoped.

### 10.2. Least privilege

An app syncing orders needs **orders:read**, not refund or account-deletion rights. Broad scopes amplify damage if a token is stolen.

### 10.3. Scope claim name depends on token profile

Some issuers use a string **scope**, others an array **scp** or **roles/permissions** per profile. Never blindly treat every permission-like claim as authoritative outside published profile guarantees.

### 10.4. In client credentials, sub is not necessarily a user

Server-to-server tokens often represent a **service principal**. Never treat `sub` as an end user automatically. Check grant type, subject mapping, and scope/tenant policies per trusted issuer.

## 11. Resource permissions: blocking cross-tenant access

A valid access token:

~~~json
{
  "iss": "https://identity.example.test/realms/integration",
  "aud": "orders-api",
  "sub": "user_42",
  "scope": "orders:read",
  "tenant_id": "tenant-a"
}
~~~

Client calls:

~~~http
GET /v1/orders/ord_private_b HTTP/1.1
Host: orders.example.test
Authorization: Bearer <token-for-tenant-a>
~~~

If `ord_private_b` belongs to tenant B, the API must reject the request. Never let client-sent parameters like **tenantId=tenant-b** override the authenticated tenant.

### 11.1. Enforcing permissions alongside datastore queries

~~~text
auth = validateAccessToken(request.Authorization)
requireScope(auth, "orders:read")

order = repository.findVisibleOrder(
    id = request.path.orderId,
    tenantScope = auth.allowedTenantScope,
    actor = auth.subject
)

if order is not visible:
    return 403 or 404 per policy

return order
~~~

An API may return `404` to **conceal the existence** of unauthorized resources; public classification must be consistent without disclosing other owners or tenants.

### 11.2. Token scope does not freeze live permissions

Tenant membership, user accounts, and permissions can change after token issuance. When fast revocation is required, combine short token lifetimes with live permission checks, introspection, denylists, or permission versioning per policy.

Never rely solely on stale claims when business rules require fresh entitlement checks on every read.

## 12. Token validation workflow at the resource server

~~~text
1. Extract exactly one access token via a supported mechanism.
   Validate header syntax and token size; reject ambiguity.

2. Select token profile and issuer from configured allowlist.
   Never fetch JWKS from URLs dictated by unverified tokens.

3. Verify signature/key/algorithm (JWT) or active state (opaque).
   Never treat decoding or introspection HTTP 200 as full validation.

4. Validate required claims and data types.
   iss, aud, exp, nbf, iat, client_id, typ... per profile.
   Compare timestamps using server clock and small leeway.

5. Verify audience matches this resource server.
   Reject tokens minted for other resources.

6. Check operation scopes.
   GET orders requires orders:read; POST orders requires orders:create.

7. Enforce resource authorization.
   Tenant, ownership, roles, state, and business constraints.

8. Execute request or return contracted error.
   Never log raw tokens or sensitive claims.
~~~

**Steps need not run in separate processes.** Depending on gateways/frameworks, some checks occur in earlier layers; the final outcome must remain protected before touching resources.

### 12.1. Never accept tokens missing mandatory claims

If the access-token profile requires **exp, iss, aud, client_id**, never fill in defaults for missing claims. "Letting it slide" effectively expands permissions by server guesswork.

### 12.2. Token validity and authorization result are separate outputs

Middleware may produce an **AuthContext** after validation, yet the application service must still decide whether **AuthContext is allowed to read ord_42**. Never pass unverified raw claims down to business layers.

## 13. Pseudocode ensuring multi-condition checks

~~~typescript
type AuthContext = {
  subject: string;
  clientId: string;
  scopes: Set<string>;
  tenantScope?: string;
};

async function authenticateOrdersRequest(request: HttpRequest): Promise<AuthContext> {
  const token = parseSingleBearerHeader(request.headers);

  const trustedIssuer = resolveFromConfiguredIssuerAllowlist(token);
  // Never fetch keys from URLs declared by the token itself.

  const claims = await verifyAccessToken(token, {
    issuer: trustedIssuer.id,
    trustedJwks: trustedIssuer.jwks,
    allowedAlgorithms: ["RS256"],
    requiredType: "at+jwt",
    audience: "orders-api",
    requiredClaims: ["iss", "sub", "aud", "exp", "iat", "client_id"],
    clockSkewSeconds: 30
  });

  return {
    subject: claims.sub,
    clientId: claims.client_id,
    scopes: parseAllowedScopeFormat(claims.scope),
    tenantScope: extractTrustedTenantScope(claims)
  };
}

async function readOrder(request: HttpRequest) {
  const actor = await authenticateOrdersRequest(request);

  if (!actor.scopes.has("orders:read")) {
    throw new InsufficientScopeError();
  }

  const order = await ordersRepository.findVisible({
    id: request.path.orderId,
    tenantScope: actor.tenantScope,
    actor: actor.subject
  });

  if (!order) {
    throw new NotVisibleError();
  }

  return order;
}
~~~

This is **pseudocode**; verify/resolve/parse functions are illustrative placeholders, **not copy-pasteable production libraries**. Real implementations must use vetted JWT/OAuth libraries configured accurately for issuer, audience, algorithms, profile, clock skew, and permission mapping.

### 13.1. "Decode" vs. "verify" must be scrutinized in code reviews

Some SDKs expose functions that decode claims **without verifying signatures**. Never build trusted `AuthContext` objects from decoded-only payloads. Tests must submit signature-tampered tokens to confirm rejection.

### 13.2. Supporting multiple issuers does not mean trusting all issuers

Issuer selection may inspect an unverified `iss` **solely to look up an entry in a preconfigured allowlist**. If absent, reject; never auto-discover new endpoints just because a token asks.

## 14. Opaque access tokens and token introspection

With **opaque access tokens**, the resource server cannot self-interpret the token string into trusted claims. When **RFC 7662 Token Introspection** is supported, the API queries the authorization server for token status.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Orders API
    participant A as Authorization Server
    C->>R: GET /orders + Bearer opaque token
    R->>A: Introspect token over authenticated channel
    A-->>R: active + permitted metadata
    R->>R: Verify audience, scope, and permissions
    R-->>C: Resource or HTTP error
~~~

Example introspection response:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "partner-portal",
  "sub": "user_42",
  "aud": "orders-api",
  "iss": "https://identity.example.test/realms/integration",
  "exp": 1795770900
}
~~~

An inactive token returns:

~~~json
{
  "active": false
}
~~~

### 14.1. Introspection HTTP 200 does not mean the token is valid

The authorization server can return **HTTP 200** with JSON **active: false**. `200` only means **the introspection request succeeded**, not that the bearer token is accepted.

Even with **active: true**, Orders API must verify **audience, scope, and resource permissions** per returned metadata and introspection contract. If security-critical metadata is missing, never let the request pass.

### 14.2. Resource servers must authenticate to the introspection endpoint

Introspection exposes token metadata; if left public, attackers can probe tokens and harvest identities. Calling resource servers must use agreed client authentication/authorization, TLS, and minimal data disclosure policies.

Never forward raw introspection responses to external clients inside error bodies, especially when containing sensitive subjects or scopes.

### 14.3. Introspection caching involves trade-offs

Network introspection on every call adds latency and authorization server load. Caching results helps, yet extends how long revoked tokens remain seen as active.

A safe cache requires:

- TTL capped below **exp** and revocation policies.
- Separating cache entries by resource/client context if introspection discloses different metadata per caller.
- Never reusing cached outcomes across tenants or differing permission contexts.
- Explicit timeout handling when the introspection server stalls.
- Preventing unauthorized reads of raw cached tokens.
- Monitoring hit rates, staleness, and latency.

**Never cache `active=true` indefinitely** and never **fail open** when the authorization server is unresponsive.

## 15. Revoking tokens prior to expiration

Tokens may need invalidation before `exp` when:

- A user logs out or their account is locked.
- A client secret leaks.
- A service account is revoked.
- A user loses access to a tenant.
- Refresh token reuse is detected.
- An issuer signing key is compromised.

### 15.1. Offline JWTs do not revoke instantly by default

An API verifying only signature and `exp` locally keeps accepting old JWTs until expiration. To shrink the revocation window:

- Use sufficiently short access token lifetimes.
- Maintain a denylist by **jti** or token identifier where needed.
- Query live permission/account state for sensitive operations.
- Use introspection or token-status mechanisms per policy.
- Use permission-version or tenant-membership counters when practical.
- Revoke signing keys in severe incidents, weighing impact on other active tokens.

Each approach carries availability, consistency, and operational costs. No single JWT property magically provides instant revocation across every resource server.

### 15.2. Revocation endpoint vs. every resource server knowing

OAuth Token Revocation (RFC 7009) lets clients ask the authorization server to revoke tokens where supported. Still, offline-verifying resource servers need a channel to **learn revocation state** or rely on short TTLs. Never promise "logout instantly invalidates tokens across all APIs" unless your architecture actually enforces it.

### 15.3. Define revocation latency requirements

Sensitive systems must specify the maximum delay between **locking an account** and APIs rejecting previously issued access tokens. A 5-minute un-invalidated introspection cache cannot simultaneously claim sub-second revocation.

**Expiry**, **revocation**, and **authorization state** are three distinct inputs, even though all govern the final decision.

## 16. Refresh tokens, rotation, and acquiring fresh access tokens

Clients must never edit **exp** inside an issued token or mint tokens themselves. They must contact the authorization server via permitted grants/mechanisms.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant O as Orders API
    C->>A: Request access token with proper grant
    A-->>C: Access token + expires_in (optionally refresh token)
    C->>O: Bearer access token
    O-->>C: API response
    Note over C: Token nearing expiry
    C->>A: Request new token via supported mechanism
    A-->>C: Fresh access token
    C->>O: Fresh bearer token
    O-->>C: API response
~~~

### 16.1. expires_in and client clocks

The token endpoint can return **expires_in** in seconds indicating token lifespan. Clients can proactively refresh before expiration with a safe buffer. Still, the **resource server holds final authority verifying expiration**, never trusting client clocks or client-computed expiry.

### 16.2. Refresh token rotation

In some profiles, the authorization server issues a brand-new refresh token on each refresh and invalidates the old one. Clients must persist new tokens **atomically** so concurrent workers do not reuse an already-rotated refresh token and trigger reuse detection.

If a refresh request times out, clients must follow provider policies rather than endlessly retrying the old token.

### 16.3. Token storage

- Never commit access tokens, refresh tokens, or client secrets to source control.
- Use secret managers / credential vaults for server-to-server workloads.
- For browser/mobile, follow OAuth/OIDC architectures and platform-secure storage.
- Never write tokens into tickets, screenshots, request logs, or traces.
- Never share refresh tokens arbitrarily across multiple services as a long-lived credential.

## 17. 401 and 403: validation differs from authorization

### 17.1. Missing token: 401 with challenge

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "code": "AUTHENTICATION_REQUIRED"
}
~~~

**WWW-Authenticate** is HTTP's challenge mechanism. `401` requires an appropriate challenge; it is not the place to expose secrets or full issuer internals.

### 17.2. Rejected token: 401 invalid_token

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-token",
  "title": "Access token was not accepted",
  "status": 401,
  "code": "INVALID_ACCESS_TOKEN",
  "requestId": "req_auth_42"
}
~~~

Tokens may fail due to **signature, issuer, audience, type, exp, nbf, or revocation**. You do not need to disclose deep internal details publicly: saying **"aud was payroll-api"** can leak configuration.

### 17.3. Valid token lacking scope: 403

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/insufficient-scope",
  "title": "Insufficient scope",
  "status": 403,
  "code": "INSUFFICIENT_SCOPE"
}
~~~

Per RFC 6750 Bearer Token Usage, **insufficient_scope** pairs with **403**. Disclose **scope="orders:read"** only if safe to expose; APIs may return generic messages depending on threat model.

### 17.4. 403 and 404 for unauthorized resources

A caller may be authenticated and hold **orders:read**, yet lack access to another tenant's order. Services can return **403** or **404** to hide existence per policy, while disclosing zero owner, tenant, quantity, or state details.

### 17.5. How should clients respond?

| Status / error group | Appropriate action |
| --- | --- |
| 401 missing token | Request an access token via permitted flow |
| 401 expired | Fetch new token / refresh per policy, bounded retries |
| 401 wrong audience/issuer/type | Fix token-request config; do not endlessly refresh the wrong target |
| 403 insufficient_scope | Request proper grant/scope; never retry blindly |
| 403/404 from resource permissions | Do not probe other IDs to bypass authorization |
| 429 | Backoff and honor `Retry-After` if present |
| 503 from auth service | Never treat tokens as valid merely because a dependency failed |

**Not every 401 can be fixed by refreshing.** If a client keeps requesting `billing-api` tokens, minting 100 fresh tokens will never make Orders API accept them.

### 17.6. Retrying write requests after 401 and Idempotency-Key

When an order-creation `POST` receives **401** due to an expired access token, the client can acquire a **new access token** and retry once authentication succeeds, per retry policy. Because it represents the **same business intent**, the client should preserve the exact **Idempotency-Key** and business key per contract, rather than generating a new key just because `Authorization` changed.

**Access tokens** prove caller authentication/permission context; **Idempotency-Key** links retries of the same intent to prevent duplicates. They serve distinct purposes and lifecycles. If a response was lost or replaced across proxy layers, never assume a write did not occur solely from incomplete observation; reconcile by operationId/business key when needed.

## 18. Protecting tokens in transit and storage

### 18.1. Send in Authorization header over TLS

~~~http
GET /v1/orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

This is standard practice. Enforce HTTPS and validate server certificates; never send bearer tokens over plain HTTP.

### 18.2. Avoid access tokens in URL queries

Discouraged:

~~~http
GET /v1/orders?access_token=<secret> HTTP/1.1
Host: orders.example.test
~~~

URLs/queries linger in history, reverse proxies, browsers, logs, analytics, monitoring, screenshots, and referrers. RFC 6750 highlights the risks of URI query bearer tokens; prefer the `Authorization` header.

### 18.3. Authorization must not forward across audiences

HTTP clients or gateways may follow redirects automatically. If a target shifts to an unauthorized host/resource, **never auto-forward Authorization**. Tokens issued for Orders are invalid for Inventory, Billing, or third-party hosts.

### 18.4. Safe logging

- Redact `Authorization` headers case-insensitively.
- Never put tokens in Error Detail, `WWW-Authenticate`, or Problem Details.
- Never place decoded JWT payloads or raw opaque tokens into metric labels.
- Use `requestId`/`traceId` and categories like **wrong_audience** or **expired** in access-controlled telemetry.
- Audit gateways, tracing middleware, proxies, and job logs—not just controllers.

## 19. Bearer vs. sender-constrained access tokens

Copied bearer tokens remain usable while valid. Some systems add sender binding:

| Mechanism | Additional check | Limitation |
| --- | --- | --- |
| **Bearer JWT** | Signature/claims | Does not bind to device/holder |
| **Bearer opaque** | Active/metadata via introspection | Same bearer exposure if stolen |
| **mTLS-bound access token** | TLS client certificate matches token binding | Still needs `aud`/scope/permissions |
| **DPoP-bound token** | Proof signed with matching key, method, target URL, timestamp, anti-replay, and token binding | Still requires private-key protection and authorization |

### 19.1. DPoP is not just "sending an extra JWT"

A DPoP proof per RFC 9449 binds to the HTTP method, target URI, timestamp, replay identifier, and key/token binding. Checking only the proof signature while ignoring **method/URI/replay/binding** leaves protection incomplete.

### 19.2. Token binding does not replace scopes and permissions

A client with a valid private key still cannot read another tenant's orders, and a token matching an mTLS certificate must still have the **right audience**.

## 20. Downstream calls: never blindly forward API A's token to API B

Suppose Orders API calls Inventory API:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Orders API
    participant AS as Authorization Server
    participant I as Inventory API
    C->>O: Bearer token aud=orders-api
    O->>O: Verify token and Orders permissions
    O->>AS: Request credential/token suited for Inventory
    AS-->>O: Token aud=inventory-api
    O->>I: Bearer token aud=inventory-api
    I->>I: Verify issuer, aud, scope, permissions
    I-->>O: Reservation result
    O-->>C: Orders contracted result
~~~

Orders API can use **client credentials**, **OAuth Token Exchange (RFC 8693)**, or an appropriate delegated/on-behalf-of mechanism depending on architecture. Never assume the downstream token shares the same **sub** or holds unrestricted permissions.

### 20.1. Confused deputy

If Inventory API accepts tokens with **aud=orders-api** merely because both share an issuer, Orders API can become an unintended bridge escalating token reach. **Audience checking at every resource server** curtails cross-target token misuse.

### 20.2. Avoid spoofed identity headers

Never treat external caller-supplied headers like **X-User-Id: admin** as verified downstream identity. When passing user context internally, enforce trust boundaries against injection and spoofing.

## 21. Async jobs when the original token expires

An API can accept work outliving an access token:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-exports/job_42
Content-Type: application/json

{
  "jobId": "job_42",
  "state": "queued",
  "statusUrl": "/v1/order-exports/job_42"
}
~~~

If a job runs for 30 minutes while the initial token lasts 15 minutes, workers must not store raw user tokens in queues and treat them as permanently unexpired.

### 21.1. Separate initiation, execution, and result-access permissions

One sound design:

1. Verify token and **reports:export** scope upon submission.
2. Persist actor, tenant, intent, and policy version in a protected job record.
3. Worker runs under an appropriate service identity, enforcing permission rules at needed business steps.
4. Track job progress independently of the original caller token's expiration.
5. When a user GETs job status or downloads files, **validate the current access token and result-access permissions**.

### 21.2. Permission revocation mid-job

Publish clear policy: abort immediately, finish under initiation authorization while blocking download, or re-evaluate permissions before export. No single rule fits every product; `exp` alone does not define job lifecycle.

## 22. JWKS cache, introspection cache, and reliability

### 22.1. Three distinct caches

| Cache | What does it store? | Stale risk |
| --- | --- | --- |
| **JWKS cache** | Trusted issuer's public signing keys | Missing new keys or keeping revoked keys |
| **Introspection cache** | Token active flag and metadata | Continuing to trust revoked tokens |
| **Authorization cache** | Roles, tenant memberships, or entitlements | Permitting access after permission removal |

**A valid JWKS cache does not prove the user isn't locked.** Public keys only verify signatures; they carry no account state.

### 22.2. When JWKS is unavailable

If trusted cached keys remain unexpired, the API can keep verifying tokens per policy. On an **unknown kid** when the trusted issuer cannot be reached, **never disable signature verification**. Reject or return an appropriate dependency error—never pass unverified tokens.

### 22.3. When introspection is unavailable

Never fail open. APIs may rely on valid unexpired caches per risk policy, or return a temporary error. Separate **confirmed invalid tokens** from **unverifiable due to dependency outage** so clients react appropriately.

### 22.4. Observability and limiting logged fields

Example metrics:

~~~text
token_validation_total{reason="expired"}
token_validation_total{reason="wrong_audience"}
token_validation_total{reason="invalid_signature"}
token_validation_total{reason="insufficient_scope"}
jwks_refresh_total{result="failure"}
introspection_latency_seconds
authorization_denied_total{policy="tenant"}
~~~

Never put raw tokens, `sub`, email, `jti`, or user IDs into high-cardinality metric labels. Those identifiers belong in access-controlled, retention-bounded, redacted logs and traces.

## 23. Auth error contract: actionable to fix, leaking no secrets

| Scenario | Common status | Example public code | Client action |
| --- | --- | --- | --- |
| Missing credential | 401 | AUTHENTICATION_REQUIRED | Obtain token |
| Wrong signature/type/issuer/audience | 401 | INVALID_ACCESS_TOKEN | Fix config / token issuance |
| Expired / not-yet-valid token | 401 | INVALID_ACCESS_TOKEN | Fetch unexpired token / check clocks |
| Revoked / `active=false` token | 401 | INVALID_ACCESS_TOKEN | Re-authenticate/reissue per policy |
| Missing scope | 403 | INSUFFICIENT_SCOPE | Request proper permissions |
| Unauthorized for resource | 403/404 | ACCESS_DENIED or RESOURCE_NOT_FOUND | Stop unauthorized access |
| Unable to introspect due to outage | 503 or appropriate code | AUTH_SERVICE_UNAVAILABLE | Controlled retry |
| Rate limited | 429 | RATE_LIMIT_EXCEEDED | Backoff per `Retry-After` |
| Unexpected internal error | 500 | INTERNAL_ERROR | Provide `requestId` to support |

### 23.1. Safe Problem Details

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_auth_42

{
  "type": "https://api.example.test/problems/invalid-token",
  "title": "Access token was not accepted",
  "status": 401,
  "code": "INVALID_ACCESS_TOKEN",
  "requestId": "req_auth_42"
}
~~~

**code** and **requestId** are API contract extensions, not mandatory RFC 9457 fields. Never echo `Authorization`, JWT payloads, signing keys, sensitive scopes, or other tenants' info in `detail`.

### 23.2. 401 and insufficient scope have different semantics

When a token is valid yet lacks permissions, **403 insufficient_scope** tells clients to request broader grants. When the token itself is rejected, **401 invalid_token** fits. Never return `500` for tampered signatures or expired tokens; those are client input credential errors.

### 23.3. Do not over-expose security check internals

A generic public error **INVALID_ACCESS_TOKEN** can suffice publicly, while internal logs classify **expired**, **wrong_audience**, and **invalid_signature** for operators. Saying a token "was issued for service X, user Y, tenant Z" leaks configuration and data.

## 24. OpenAPI 3.1 for OAuth scopes and security requirements

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
servers:
  - url: https://orders.example.test
components:
  securitySchemes:
    ordersOAuth:
      type: oauth2
      description: >
        Orders API accepts only access tokens from trusted issuers,
        targeting audience orders-api, unexpired, with appropriate scopes.
        Tenant and resource permissions are verified separately.
      flows:
        clientCredentials:
          tokenUrl: https://identity.example.test/oauth2/token
          scopes:
            orders:read: Read authorized orders.
            orders:create: Create orders per policy.
            orders:update: Update authorized orders.
  schemas:
    Order:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
        requestId:
          type: string
paths:
  /v1/orders:
    get:
      summary: List orders
      security:
        - ordersOAuth: [orders:read]
      responses:
        '200':
          description: Authorized orders.
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/Order'
        '401':
          description: Missing or invalid access token.
          headers:
            WWW-Authenticate:
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '403':
          description: Insufficient permissions.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
    post:
      summary: Create order
      security:
        - ordersOAuth: [orders:create]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [externalOrderId]
              properties:
                externalOrderId:
                  type: string
      responses:
        '201':
          description: Order created per contract.
        '401':
          description: Token not accepted.
        '403':
          description: Not authorized to create order.
~~~

### 24.1. What does OpenAPI help with?

**securitySchemes** describes OAuth2 models and supported scopes; per-operation **security** declares required scopes. `401`/`403` responses help SDKs classify errors.

### 24.2. OpenAPI does not automatically validate tokens

Declaring **tokenUrl** alone does not make an API verify signatures, issuers, audiences, `exp`/`nbf`, revocation, tenant ownership, or proof-of-possession. Those require runtime policy, libraries, tests, and profile docs.

This example illustrates **client credentials** for server-to-server calls. User-facing clients may need Authorization Code + PKCE or another suitable flow; never turn one example into a universal rule for all clients.

## 25. Practicing curl and observing token errors

**identity.example.test** and **orders.example.test** are illustrative domains. Substitute authorized staging/lab hosts; never test with live production credentials just to capture logs.

### 25.1. Calling an endpoint with a Bearer token

~~~bash
# ACCESS_TOKEN loaded via an appropriate secret management mechanism.
curl -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json' \
  'https://orders.example.test/v1/orders'
~~~

**Note:** Command-line arguments and environment variables can still leak via process inspection, shell history, scripts, or telemetry depending on the host. In sensitive environments, use secure tool credential stores and avoid printing tokens to logs.

### 25.2. Testing a missing token

~~~bash
curl -i \
  -H 'Accept: application/json' \
  'https://orders.example.test/v1/orders'
~~~

Per the example contract: **401** and **WWW-Authenticate**. If you receive an HTML 200 login page instead of an API error, inspect gateway redirects and documentation.

### 25.3. Testing an under-scoped token

Use a valid token carrying only **orders:create** to call **GET /v1/orders**. Contracted expectation: **403 insufficient_scope**.

**Never tamper with a JWT** by decoding, adding scopes, and re-encoding. Proper signature verification rejects it; if modified tokens pass, that is a security vulnerability.

### 25.4. Never share verbose outputs containing tokens

~~~bash
curl -i -v \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  'https://orders.example.test/v1/orders'
~~~

Verbose mode can print request headers depending on tool version/config. Use only when strictly required, control output access, and **redact before sharing**.

### 25.5. HTTP status differs from curl exit code

Curl can complete a transfer and exit with code 0 even on **401/403** HTTP responses depending on flags. Tests must inspect **HTTP status**, **WWW-Authenticate**, and error bodies, not just process exit codes.

## 26. Anti-patterns to avoid

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Decode JWT and trust claims | Tokens can be trivially forged | Verify signature and entire profile |
| Verify signature only | Wrong audience/type/expiry passes | Validate `iss`, `aud`, `exp`, `nbf`, `scope` |
| Accept ID tokens as access tokens | Cross-JWT confusion | Enforce token profiles |
| Let tokens specify JWKS URLs | SSRF / attacker-controlled trust | Allowlist issuers and JWKS |
| Accept `alg=none` | Disables signature security | Pin allowed algorithms |
| Pass when key is missing | Fail-open | Reject / report validation unavailable |
| Billing `aud` accepted by Orders | Cross-resource token reuse | Enforce audience checks |
| Scope `orders:read` reads any `orderId` | IDOR/BOLA | Enforce tenant/ownership |
| User loses rights yet long token works | Stale authorization | Revocation / entitlement checks |
| Log raw tokens in access logs | Credential leakage | Redact and use field allowlists |
| Send refresh token to resource API | Token misuse | Restrict to token endpoint |
| Forward Orders token to Inventory | Confused deputy | Audience-targeted tokens / token exchange |
| Refresh endlessly on every 401 | Refresh storm | Bounded retry policy |
| Treat `exp` as logging out all sessions | Confused lifecycles | Separate session, token, and revocation |
| Treat opaque introspection HTTP 200 as active | Accepts revoked tokens | Explicitly check `active=true` |
| Skip auth on job result GET after expiry | Potential data leak | Reauthorize at result retrieval time |

## 27. Matrix for testing token validity and permissions

Tests must cover **validly signed yet semantically invalid** tokens, not just completely malformed ones.

| # | Scenario | Expectation |
| --- | --- | --- |
| 1 | Valid issuer/audience/scope, unexpired token | Passes validation; still checks resource permissions |
| 2 | Missing Authorization | 401 with appropriate challenge |
| 3 | Unsupported Authorization scheme | Not accepted as Bearer |
| 4 | Duplicate / ambiguous Authorization headers | Rejected per policy |
| 5 | Malformed / wrong-segment JWT | No 500 or stack trace |
| 6 | Valid JWT payload with forged signature | Rejected |
| 7 | `alg=none` under signed profile | Rejected |
| 8 | HMAC/RSA algorithm confusion | Rejected |
| 9 | Unknown `kid` | Bounded refresh of trusted JWKS, then reject if missing |
| 10 | `kid` containing URL or file path | Never dereferenced arbitrarily |
| 11 | `jku` pointing to attacker host | No trust expansion or SSRF |
| 12 | Wrong `iss` outside configuration | `401 invalid_token` |
| 13 | Valid issuer, `aud=billing-api` | Rejected by Orders API |
| 14 | Valid `aud` array containing Orders | Handled per multi-audience policy |
| 15 | Wrong `aud` type (number/object) | Rejected |
| 16 | Missing `aud` in mandatory profile | Rejected |
| 17 | `exp` in the past | Expired token, 401 |
| 18 | `exp` equal to `now` | Expiry/leeway enforced per policy |
| 19 | Future `nbf` past leeway | Rejected |
| 20 | `iat` or lifetime violates profile | Rejected |
| 21 | Missing `exp` in mandatory profile | Rejected |
| 22 | Clock skew between two nodes | Within skew tolerance and monitored |
| 23 | Validly signed ID token sent to resource API | Rejected for wrong token type/audience |
| 24 | Refresh token sent to Orders | Rejected |
| 25 | Opaque introspection `active=false` | Rejected |
| 26 | Introspection HTTP 200 with `active=false` | Never mistaken for valid token |
| 27 | Introspection endpoint timeout | Never fails open |
| 28 | Introspection cache TTL expired | Never serves stale `active` forever |
| 29 | `orders:create`-only token calling GET | `403 insufficient_scope` |
| 30 | `orders:read` token accessing another tenant's order | `403`/`404` per policy |
| 31 | User locked after token issuance | Revoked per SLO/permission policy |
| 32 | Orders token forwarded to Inventory | Inventory rejects on audience mismatch |
| 33 | mTLS/DPoP token binding mismatch | Rejected |
| 34 | DPoP proof replayed or altered method/URI | Replay/binding validation catches it |
| 35 | Signing key rotated within TTL | Overlap or explicit revocation policy works |
| 36 | Old key revoked in emergency | Rejected under updated trust policy |
| 37 | JWKS unavailable with trusted cached key | Policy-compliant behavior, still verifies |
| 38 | JWKS unavailable with unknown `kid` | Rejects unverified tokens |
| 39 | Token sent in query string | Rejected/alerted per policy without sensitive logging |
| 40 | Redirect to untrusted host | Bearer token never forwarded improperly |
| 41 | Concurrent requests hit 401 on expiry | Client avoids refresh/retry storms |
| 42 | 403 lacking scope | No infinite refresh loops with wrong scopes |
| 43 | 401/403 responses | Proper HTTP status, `WWW-Authenticate`, Problem Details |
| 44 | Proxy returns HTML 502/503 | Client branches cleanly by status/content-type |
| 45 | Token expires while async job runs | Worker avoids old token; result GET reauthorizes |
| 46 | Tenant permissions change mid-job | Follows job and result-read policies |
| 47 | Token/credentials in failing request | Logs and Problem Details redacted |
| 48 | Cross-context introspection cache | No cross-tenant/principal privilege leak |
| 49 | JWT scope edited without re-signing | Signature check rejects |
| 50 | Guessable `orderId` of another tenant | Resource auth prevents BOLA/IDOR |

### 27.1. Testing across three layers

**Unit tests:** time policies, claim types, issuer/audience allowlists, scope mapping, and error mapping.

**Integration tests:** test issuer/JWKS or introspection server using real profiles, testing gateway, revocation, key rotation, and token exchange.

**Security/failure tests:** tampering, wrong audience, ID tokens, stale roles, introspection outages, clock skew, cross-tenant access, leaked tokens, long-running jobs, and concurrency.

Self-signed test tokens work well for **negative tests**, while positive tests should use tokens minted by a real test issuer flow.

## 28. Case study: "Valid signature, yet Orders API returns 401"

A partner calls Orders API and decodes their token:

~~~json
{
  "iss": "https://identity.example.test/realms/integration",
  "sub": "partner-service",
  "aud": "billing-api",
  "iat": 1795770000,
  "nbf": 1795770000,
  "exp": 1795770900,
  "scope": "orders:read",
  "client_id": "partner-service"
}
~~~

The partner checks the signature against the issuer's JWKS and concludes: "Token signature is valid, it has `orders:read`, 401 is an API bug."

### 28.1. Diagnosis

1. **iss** matches the trusted issuer.
2. **signature** is valid and untampered.
3. **exp/nbf** are valid only when checked against the current server clock and policy.
4. **aud=billing-api** is the **wrong audience** for Orders API: reason enough to reject.
5. **scope=orders:read** does not change the token's intended recipient.
6. **sub=partner-service** is likely a service principal per grant/profile, not an end user.
7. Once reissued with the right `aud`, the API still checks scope and per-order permissions.

### 28.2. Remediation

- Client requests an access token targeting **orders-api** per authorization server resource indicators / audience policies.
- Authorization server mints a token with appropriate issuer, type, `aud`, and `scope`.
- Orders API validates fully without editing payloads or disabling audience checks.
- To call Billing or Inventory, obtain resource-specific tokens and use proper delegation models.

### 28.3. Self-assessment questions

1. How does `exp` differ from `nbf` and `iat`?
2. Why does decoding a JWT not prove validity?
3. Why is a validly signed token with the wrong audience still rejected?
4. Does `orders:read` grant permission to read orders from another tenant?
5. Must `sub` in client credentials always be a user?
6. Can signature verification be temporarily skipped on an unknown `kid`?
7. If introspection returns `active=false`, can the token still be used?
8. Should refresh tokens ever be sent to Orders API?
9. How does `401 invalid_token` differ from `403 insufficient_scope`?
10. What does offline JWT verification need to revoke permissions early?
11. Do DPoP/mTLS replace scopes and ownership checks?
12. When are permissions evaluated for GETting an async job's result?

**Hints:** (1) Expiration, start of validity, issuance time. (2) Decoding only reads the payload. (3) Token belongs to another recipient. (4) No. (5) No. (6) No. (7) No. (8) No. (9) Rejected credential vs. missing permissions. (10) Revocation/entitlement checks and suitable TTLs. (11) No. (12) At the moment the caller retrieves the result.

## 29. Checklist for designing API tokens

1. **Token type:** Accept only profile-matched access tokens; reject ID/refresh tokens?
2. **Issuer:** `iss` matches allowlist; trusted JWKS discovery?
3. **Audience:** API knows its resource identifier and rejects tokens meant for other resources?
4. **Signatures:** Allowed algorithms/key types enforced; `none`/algorithm confusion blocked?
5. **Key rotation:** `kid`, JWKS caching, key overlap, and emergency revocation defined?
6. **Lifetimes:** `exp`/`nbf`/`iat`, NumericDate, max lifetime, and skew explicit?
7. **Scope:** Each operation requires least-privilege scopes?
8. **Identity:** `sub`/`client_id` profiles clarify user vs. service principal?
9. **Resource:** Tenant/owner/business policies checked per request?
10. **Revocation:** Permission revocation latency meets requirements?
11. **Opaque tokens:** Introspection `active`/metadata, endpoint auth, and fail-closed configured?
12. **Caching:** JWKS/introspection/permission caches maintain separate TTLs and invalidation?
13. **Refresh:** Clients fetch new tokens from the authorization server without forwarding refresh tokens?
14. **Downstream:** Token propagation/exchange targets exact audiences and trust boundaries?
15. **Transport/storage:** TLS, headers, secret storage, log redaction, URL/redirect protections?
16. **Binding:** Are mTLS/DPoP, proof validation, and anti-replay needed?
17. **Error contract:** `401`/`403`/`404`, `WWW-Authenticate`, codes, and Problem Details aligned?
18. **Client retry:** Avoids refresh storms and infinite retries on wrong issuer/audience?
19. **Async:** Workers avoid expired user tokens; jobs/results reauthorized?
20. **Telemetry:** Access/refresh tokens, sensitive claims, and high-cardinality IDs kept out of metrics?
21. **Versioning:** Migration plans exist for changes to issuers, audiences, scopes, or token profiles?
22. **Tests:** Tested wrong `iss`/`aud`/`type`, tampering, `exp`/`nbf`, revocation, stale permissions, tenants, and JWKS outages?

## 30. Key Takeaways

- **Access tokens differ from ID tokens and refresh tokens.** Resource servers accept only tokens of the right type and purpose.
- **A valid signature is not enough:** also validate issuer, token type, timestamps, audience, scope, and resource permissions.
- **`exp`** is expiration, **`nbf`** is not-before, and **`iat`** is issued-at; JWT NumericDate uses seconds.
- **`iss`** answers who issued it; **`aud`** answers which resource it targets. Scope never fixes a wrong audience.
- **Scope** bounds granted capabilities; resource authorization still protects tenant/owner/state.
- **Signed JWTs do not encrypt payloads.** Base64URL is not a confidentiality tool.
- **JWKS/introspection require trusted sources.** Never fail open when unverifiable; early revocation requires controls beyond `exp`.
- **`401`** generally covers missing/invalid tokens; **`403`** covers insufficient permissions/scopes; use safe challenges and error contracts.
- **Never forward wrong-audience access tokens downstream or send refresh tokens to resource servers.**
- **Authentication operations** also require clock sync, key rotation, TTL/caching, revocation, and security testing under dependency outages.

**Standard references:** [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519), [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068), [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750), [RFC 7662 — Token Introspection](https://www.rfc-editor.org/rfc/rfc7662), [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009), [RFC 8707 — Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707), [RFC 8693 — Token Exchange](https://www.rfc-editor.org/rfc/rfc8693), [RFC 9449 — DPoP](https://www.rfc-editor.org/rfc/rfc9449), [RFC 8705 — Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705), [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457), [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0).

A secure API asks not merely **"Does this token exist?"**, but **"Who issued it, who is it for, when is it valid, what permissions does it carry, and at the moment of this request is the caller allowed to act on this specific resource?"** That forms the bedrock of a testable, evolvable integration contract.
