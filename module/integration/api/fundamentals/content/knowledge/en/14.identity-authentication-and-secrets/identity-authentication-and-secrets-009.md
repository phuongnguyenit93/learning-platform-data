# Distinguishing Self-Contained Tokens, Reference Tokens, and the JWT Format

## 1. Three terms easily confused as one

An application calls an orders API using an access token:

```http
GET /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Accept: application/json
```

To handle the request, the Orders API needs to know **whether the token is valid**, **who issued it**, **which API it was issued for**, **whether it has expired or been revoked**, and **whether the caller is permitted to read ORD-1042**. However, two systems can achieve this outcome in very different ways:

- **Self-contained token**: a token carrying enough data and cryptographic proof for the resource server to validate a set of conditions without looking up original state for **every request**.
- **Reference token** (often called an *opaque token* in OAuth): a token that is primarily a pointer value used to look up state/permissions at the authorization server or a token-management service.
- **JWT — JSON Web Token**: a **claim-representation format** defined in RFC 7519, protected by JOSE mechanisms such as JWS (signature/MAC) or JWE (encryption). JWT **is not a generic synonym for all access tokens** and does not by itself dictate how a token is used, verified, or revoked.

**Crucial distinction:** "self-contained vs. reference" describes the **information/verification model**; "JWT vs. opaque string" describes the **format**. These are related classification axes, yet **they are not identical**.

In the **Identity, Authentication, and Secrets** chapter of the `INTEGRATION_API_FUNDAMENTALS` module, this lesson approaches API design as a **communication contract** among client, authorization server, and resource server. We examine HTTP, bearer credentials, authentication, authorization, performance, revocation capability, secret protection, and compatibility.

### 1.1. Running scenario

A system includes:

- **Client**: mobile apps and partner systems sending HTTP requests.
- **Authorization Server (AS)**: authenticates principals and issues access tokens per policy.
- **Resource Server (RS)**: Orders API protecting order data.
- **Identity Provider (IdP)**: may participate in login; not necessarily physically separate from the AS.

The RS can validate an access token by checking its signature and claims **locally** or sending it to a trusted **introspection endpoint**. Clients generally only need to treat the token as a credential sent per protocol; they **must not depend on the internal structure of the access token**.

## 2. A token is presented evidence, not synonymous with a login session

In API architecture, a token is a value presented to fulfill a security or authorization function. That value may carry claims directly or serve as a lookup key for server-side state. An access token used with `Authorization: Bearer` grants authority to **the party holding the token** within limits accepted by the resource server, unless additional sender constraints apply.

| Concept | Question answered | Example |
| --- | --- | --- |
| **Authentication** | Who has the subject/caller been verified to be? | User logged in via IdP; client used mTLS or another credential. |
| **Authorization** | What may the caller do on which resources? | `orders:read` scope, tenant check, and order ownership. |
| **Access token** | Credential to access which resource/API? | Token issued by AS for Orders API. |
| **ID token** | Assertion about user authentication meant for which OIDC client? | JWT containing `iss`, `sub`, `aud` per OpenID Connect. |
| **Refresh token** | Credential letting clients request new access tokens per policy. | Token controlled by AS; never sent to Orders API. |
| **Session cookie** | Mechanism maintaining state or a session reference in web apps. | Application/BFF cookie; not automatically an access token. |

A token can be tied to a login session, yet **there is no mandatory equivalence** among "JWT," "session," and "authenticated." A JWT can encode session claims or serve as an ID token or access token; an opaque token can represent the exact same permissions.

### 2.1. Parties in an authorization flow

```mermaid
flowchart LR
    C["Client / App"] -->|"Requests token via allowed flow"| AS["Authorization Server"]
    AS -->|"Issues access token"| C
    C -->|"Authorization: Bearer token"| RS["Orders API / Resource Server"]
    RS -->|"Data after permission checks"| C
    RS -.->|"May introspect token"| AS
```

This flow is a **role model**, not a full guide to every OAuth grant. Public clients such as mobile/browser apps typically need Authorization Code with PKCE under OAuth 2.0; client credentials fit designed machine-to-machine scenarios. Never select a token model solely based on whether the client is "web" or "backend."

## 3. Self-contained tokens: local verification with signed data

A **self-contained access token** can carry claims such as issuer, subject, audience, expiration, and permissions/scopes. When properly signed, the resource server can verify:

1. Signature/MAC using **preconfigured trusted keys and algorithms**.
2. Whether Issuer (`iss`) matches a trusted authorization server.
3. Whether Audience (`aud`) includes the **exact resource server's** identifier.
4. Whether the token is valid according to `exp`, `nbf`, and time policies.
5. Whether the token has the right **type** and **purpose** (access token) accepted by the endpoint.
6. Whether scope/permission claims suffice to proceed to **per-resource authorization checks**.

**Illustrative** claims—not a complete JWT and not a usable credential:

```json
{
  "iss": "https://auth.example.org/",
  "sub": "user-81a",
  "aud": "api://orders",
  "iat": 1900000000,
  "nbf": 1900000000,
  "exp": 1900003600,
  "jti": "token-instance-57",
  "client_id": "mobile-app",
  "scope": "orders:read"
}
```

These timestamps are **hypothetical Unix times for explanation**, not currently valid tokens. A resource server must never trust these claims merely because JSON parses: it must validate them using trusted cryptography and appropriate claim rules.

### 3.1. Benefits

- **Avoids calling the authorization server on every request** when all required checks live in the token and verification keys remain valid.
- Practical for high throughput and distributed services able to fetch public keys/JWKS.
- Avoids introspection network latency during local signature checks.
- Claims let the resource server evaluate initial authorization layers without decrypting a session ID.

### 3.2. Trade-offs

- **Non-instant revocation** if the RS checks only signature and expiration. An issued token can remain accepted until `exp` even after a user is locked or permissions change.
- Permissions/roles inside a token are a **snapshot at issuance time** and may lag behind current state.
- Large claim sets bloat token length, adding header overhead to every request.
- Multiple resource servers must align on algorithms, issuers, audiences, key rotation, and validation rules.
- If unencrypted, claims are **readable** by anyone holding the token.

**Note:** self-contained tokens neither mandate JWTs, nor require pure bearer semantics, nor force treating every claim as eternal truth. The term only describes how a token carries verifiable data in a specific design.

## 4. Reference tokens: a value pointing to managed state

A **reference token** is usually an opaque string carrying no semantics a client or RS can interpret on its own:

```text
4FJ8y2k8cX...<illustrative value truncated>...7pQ
```

This is purely illustrative, not a real token. Strings must be unpredictable with high entropy; servers should never use sequential IDs or personal info as "opaque tokens."

Upon receiving the token, Orders API cannot derive `sub` or `scope` from the string itself. It must rely on **introspection**, a shared token store under a trusted architecture, or a published lookup mechanism.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Orders API
    participant A as Authorization Server
    C->>R: GET /orders + opaque access token
    R->>A: POST /introspect (RS authenticated)
    A-->>R: active, scope, sub, aud, iss, exp...
    R->>R: Check audience, scope, resource permissions
    R-->>C: 200 or appropriate HTTP error
```

### 4.1. Benefits

- The AS can flip active/revoked/expired state in its authoritative datastore.
- Less exposure of claims inside credentials traversing clients, proxies, and logs.
- Certain permissions can update at the source without waiting for old token claims to expire—**provided** introspection reflects those updates and caches do not serve stale data.
- The RS stays decoupled from internal token structure; the AS can alter representations behind the scenes.

### 4.2. Trade-offs

- Validation adds a **network hop or cache dependency**.
- The authorization server and introspection endpoint can become a bottleneck or single point of failure.
- If introspection results are cached for performance, revocation and permission updates lag by the cache TTL.
- Requires RS authentication, network policies, TLS, rate limits, and protection against token probing.
- Opaque tokens cannot be treated as "automatically secure" if stolen **bearer credentials** can still be replayed.

A reference token does not have to live in a relational table: an AS can use varied storage/validation strategies. "Reference" refers to consulting an authoritative decision source, not mandating one backend technology.

## 5. JWT is a claim format, not a revocation model

**JWT (RFC 7519)** is a way of representing JSON claims protected via JOSE. The most common form in OAuth access tokens is a **JWS-signed JWT** with three compact dot-separated segments:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
```

Example contents prior to signing:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "as-key-2026-11"
}
```

```json
{
  "iss": "https://auth.example.org/",
  "sub": "user-81a",
  "aud": "api://orders",
  "exp": 1900003600,
  "iat": 1900000000,
  "scope": "orders:read"
}
```

`alg`, `typ`, and `kid` in the header are **declared by the issuer**, yet the header remains **untrusted data until the entire token is verified**. Resource servers must accept only **policy-configured** algorithms, issuers, and key types—never following arbitrary algorithms or key-fetch URLs inside the token.

### 5.1. Three parts of compact JWS

| Part | What does it contain? | Is it secret? |
| --- | --- | --- |
| Protected header | JOSE metadata like algorithm `alg`, key ID `kid`, type `typ`. | Usually **no**. |
| Payload | JSON claims like `iss`, `sub`, `aud`, `exp`, `scope`. | **Never treat as secret** in a plain signed JWT. |
| Signature/MAC | Cryptographic value detecting tampering and verifying issuer with the right key. | Not an encryption mechanism. |

**Base64url is encoding, not encryption.** Anyone holding a JWS token can generally decode its header and payload and read all claims **without any signing key**. Being able to decode it provides zero basis to trust its claims.

### 5.2. JWTs can also be encrypted with JWE

An **encrypted JWT** can be serialized as a compact JWE with **five segments**:

```text
protected-header.encrypted-key.iv.ciphertext.authentication-tag
```

JWE protects payload confidentiality from parties lacking the decryption key, though algorithms, keys, message authentication, and claim checks still require proper configuration. JWTs can also be **signed then encrypted** (nested JWTs) when security requirements and profiles support it.

Never use rules of thumb like "JWTs always have three segments" or "any token with two dots is a valid access token." Compact JWS typically has **three parts** and compact JWE has **five parts**, yet **shape proves neither origin, purpose, nor permission**.

### 5.3. JWT does not equal self-contained token

A JWT might carry only a reference identifier pointing to external state or requiring live permission lookups. Conversely, a self-contained token could use a format other than JWT if the system provides matching verification. In practice, **signed JWT access tokens** are widely used as self-contained tokens, yet that is **one implementation choice**.

## 6. Classification matrix across independent axes

| Axis | Options | Do not jump to false conclusions |
| --- | --- | --- |
| **Verification / lookup model** | Self-contained, reference/lookup, hybrid | Identical string format does not force the same revocation model. |
| **Format** | JWT/JWS, JWT/JWE, opaque string, custom format | Seeing no dots does not mean a token is weak. |
| **Presentation mechanism** | Bearer, sender-constrained (mTLS, DPoP...), other | A JWT can be bearer **or** sender-constrained. |
| **Purpose** | Access token, ID token, refresh token, specialized token | A JWT is not automatically an access token. |
| **Verification location** | Local signature verification, introspection, combined | Even a JWT can check online status if policy demands it. |
| **Claim confidentiality** | JWS authenticates only, JWE encrypts, opaque | Signatures **do not encrypt** payloads. |
| **Lifecycle** | Short-lived, long-lived, revocable, rotating | `exp` alone does not perform immediate revocation. |

Example hybrid architecture: Orders API verifies signed JWTs locally, yet for **refunds**, it also queries account/transaction permissions from an authoritative system. The token remains self-contained for basic claims while high-risk authorization uses an **online lookup**. There is no contradiction here; it balances performance and consistency.

## 7. Distinguishing OAuth access tokens, OIDC ID tokens, and refresh tokens

### 7.1. Access token

An access token is presented by the **client** to the **resource server** to access protected resources. Its format and how the RS validates it depend on the AS–RS contract. In OAuth 2.0, clients **should not assume access token contents are parseable**; tokens may be opaque or JWTs.

```http
GET /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
```

Bearer tokens in headers are sensitive credentials. Use HTTPS, never write token values into logs/traces or URL queries. A leaked bearer token can be replayed while still valid.

### 7.2. OpenID Connect ID token

An **ID token** reports an **identity authentication event** to an OIDC relying party/client. Per OpenID Connect, an ID token is a JWT carrying claims such as `iss`, `sub`, `aud`, `exp`, and `iat` per profile.

**Never use an ID token as an access token for Orders API.** ID tokens typically set `aud` to the **client ID**, not Orders API. If Orders API accepts any validly signed JWT, it falls prey to **token confusion / cross-JWT confusion**.

### 7.3. Refresh token

A refresh token lets the client request fresh access tokens from the authorization server under an eligible grant/policy. It is a highly sensitive credential, typically longer-lived than access tokens and often protected by rotation/reuse detection. **Refresh tokens are not credentials for calling Orders API directly.**

An AS may issue opaque refresh tokens or another format; OAuth does not require refresh tokens to be JWTs. For public clients, refresh token protection should follow current security practices such as rotation or sender constraints where applicable.

### 7.4. Never infer permissions merely from the word "JWT"

Two tokens that are both signed JWTs can serve completely different audiences, purposes, and policies. The RS must verify **token type/purpose, issuer, audience, and authorization policies**. Matching `sub` values never justify reusing service A's token on service B.

## 8. Self-contained access token verification flow

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Orders API
    participant J as Trusted JWKS
    participant DB as Orders DB
    C->>R: Authorization: Bearer signed JWT
    R->>J: Fetch/refresh public keys as needed
    J-->>R: JWKS for configured issuer
    R->>R: Verify signature + iss/aud/exp/type/scope
    R->>DB: Load order within tenant and check permissions
    DB-->>R: Authorized data
    R-->>C: 200 + representation
```

JWKS should be cached; **never** fetch keys on every request. The JWKS endpoint must come from static configuration or **verified discovery metadata for a trusted issuer**—never follow arbitrary URLs from `jku`/`x5u` headers inside a token.

### 8.1. Mandatory verification checklist per contract

1. **Accept tokens only from allowed sources:** define issuers and trust rules.
2. **Verify signature/MAC:** use a tested JOSE library enforcing configured algorithms and key-type allowlists.
3. **Reject `alg: none`** or any algorithm not configured for that access token profile.
4. **Verify `iss`:** strictly match the issuer; with multiple issuers, isolate trust configs per issuer.
5. **Verify `aud`:** token must target Orders API; reject access tokens meant solely for Payments API.
6. **Verify `exp`:** reject expired tokens with a small, explicit clock-skew tolerance.
7. **Verify `nbf` when present, plus `iat` per profile/policy:** reject implausible timestamps.
8. **Verify token type:** `typ` or mandatory profile markers; distinguish access tokens from ID tokens.
9. **Check scopes/permissions and caller context:** are general operation rights present?
10. **Enforce object-level authorization:** tenant, ownership, and operational state for each order must still be queried and checked.
11. **Enforce anti-replay, revocation, and sender constraints when needed:** check `jti`/`cnf` or other state per design.
12. **Handle errors cleanly:** return appropriate `401`/`403` without leaking tokens or key details.

Verifying a signature only proves the token was signed by the matching key and **its contents were not altered under that scheme**. A valid signature **does not** prove the user is still employed, that the order belongs to their tenant, or that every action is permitted.

## 9. Example JWT verification code using a trusted library

TypeScript sample modeling a modern JOSE library API; this is an **educational example**—verify real library versions and enforce complete policies:

```typescript
import { createRemoteJWKSet, jwtVerify } from "jose";

const trustedIssuer = "https://auth.example.org/";
const expectedAudience = "api://orders";
const jwks = createRemoteJWKSet(
  new URL("https://auth.example.org/.well-known/jwks.json")
);

async function verifyOrdersAccessToken(token: string) {
  const { payload, protectedHeader } = await jwtVerify(token, jwks, {
    issuer: trustedIssuer,
    audience: expectedAudience,
    algorithms: ["RS256"],
    typ: "at+jwt",
    clockTolerance: "30s"
  });

  // Profile-specific checks must still run explicitly:
  if (typeof payload.sub !== "string" || payload.sub.length === 0) {
    throw new Error("TOKEN_SUBJECT_INVALID");
  }
  if (typeof payload.scope !== "string") {
    throw new Error("TOKEN_SCOPE_INVALID");
  }

  const scopes = new Set(payload.scope.split(" ").filter(Boolean));
  if (!scopes.has("orders:read")) {
    throw new Error("INSUFFICIENT_SCOPE");
  }

  return {
    subject: payload.sub,
    issuer: payload.iss,
    scopes,
    keyId: protectedHeader.kid
  };
}
```

**Limitations to understand before applying:**

- `typ: "at+jwt"` exemplifies a matching token profile, particularly when the AS issues OAuth JWT access tokens per **RFC 9068**. If the AS uses another profile, **do not pretend every JWT must have this header**; align on token-type policy explicitly.
- `algorithms: ["RS256"]` illustrates an allowlist; actual algorithms, issuer URLs, JWKS endpoints, and key rotation must be agreed between AS and RS. Never copy lists blindly.
- This function does not yet check per-order permissions, tenant, session/consent/revocation, DPoP/mTLS binding, or all RFC 9068 claims.
- Never treat `kid` as a URL, never log tokens, and never store unverified `payload` data into sessions or trust contexts.
- Keep JOSE libraries patched for security; never hand-roll JWT signatures via string concatenation.

### 9.1. Why decoding a JWT alone is dangerous

Anti-example:

```javascript
// NEVER use this as authentication!
const middlePart = incomingToken.split(".")[1];
const claims = JSON.parse(base64urlDecode(middlePart));
if (claims.role === "admin") {
  // This trusts caller-supplied data without verifying any signature.
}
```

Any sender can craft a string whose payload reads `"role":"admin"`. **Decoding reads data; verification checks provenance and integrity against trust configuration.** Accepting claims prior to verification lets payload edits escalate privileges.

## 10. Reference tokens and OAuth 2.0 Token Introspection

**RFC 7662** defines a standard way for a protected resource to query the authorization server about a token's status and metadata. The authenticated resource server calls the endpoint over HTTPS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.org
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<urlencoded-access-token>&token_type_hint=access_token
```

This is a sample request; `<resource-server-credentials>` and token are placeholders, not real values. The resource server should use an AS-allowed client authentication method, such as a secret, private-key JWT, or mTLS depending on deployment. `token_type_hint` is only a hint, never a reason for the AS to skip full token validation.

A response for an active token might be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read",
  "client_id": "mobile-app",
  "sub": "user-81a",
  "aud": "api://orders",
  "iss": "https://auth.example.org/",
  "exp": 1900003600
}
```

For an **inactive or undisclosed** token, introspection returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active": false}
```

### 10.1. Introspection `200` does not mean the access token is valid

HTTP `200 OK` on an introspection response only means **the status-lookup request succeeded**. The resource server **must inspect** `active`:

- `active: true`: token is active per the AS, yet the RS must still check audience, scope, tenant, token type, and resource permissions.
- `active: false`: token must not be used for access; it does not mean the introspection HTTP call failed.
- Introspection returns `401`/`403` or a network error: **the endpoint or RS authentication has a problem**; never default to treating the token as authorized.

Some AS implementations restrict returned claims based on which RS calls introspection. Do not assume every active response includes all fields shown above; define minimum required fields between AS and RS and fail closed if mandatory fields are missing.

### 10.2. Introspection returns sensitive information

Introspection endpoints require authentication/authorization, TLS, rate limiting, response scoping, and log protection. Never leave an unauthenticated introspection endpoint open where anyone can probe tokens or harvest user/scope details. `active: false` should not disclose why someone else's token is invalid unless a special policy explicitly permits it.

## 11. Caching introspection: balancing performance and revocation speed

Calling introspection on **every HTTP request** adds latency and availability dependencies. Caching results reduces load yet extends how long a revoked token remains accepted at the RS.

Example:

```text
T0:  token active, RS introspects -> true
T1:  RS caches result for 30 seconds
T2:  admin revokes token at AS
T3:  new request hits RS, cache still says active
T4:  cache expires, RS re-introspects -> false
```

Because the RS allows access at T3, **revocation is not instantaneous**. That is an architectural consequence to agree upon, not a flaw unique to JWTs.

### 11.1. Cache TTL must be capped by token expiration

An illustrative policy:

```text
cacheTTL = min(
  policyMaxCacheSeconds,
  max(0, tokenExpiration - trustedCurrentTime)
)
```

Never cache longer than the token's remaining validity. Cap even tighter when endpoints demand rapid revocation. Introspection results can reflect scope/permission changes; TTL bounds **maximum cache staleness** per policy, rather than guaranteeing instant AS propagation across all nodes.

### 11.2. What if introspection fails?

If the AS becomes unreachable:

- **Fail closed** for unverified decisions, especially on sensitive APIs.
- If an **unexpired** cached active entry exists and policy permits, the RS may rely on it within the committed window.
- Never turn `active: unknown` into `true` merely to avoid an outage.
- Use circuit breakers, deadlines, connection pooling, and rate limits to avoid overloading a struggling AS.
- Never expose internals like secrets, stack traces, or tokens in caller error responses.

Distinguishing **invalid tokens** from **unverifiable due to AS outage** helps metrics/alerts and guides HTTP error design. Specific infrastructure error responses should be contracted; never automatically report `401 invalid_token` when token verification never actually ran.

## 12. Revocation, logout, and permission changes: technical options

Self-contained and reference models diverge sharpest when permission state changes after token issuance.

| Scenario | Self-contained local verification | Reference / introspection |
| --- | --- | --- |
| Natural token expiry | RS checks `exp`. | AS/RS checks expiry from state metadata. |
| Logout / access token revocation | Local verifier may keep accepting until `exp` without out-of-band checks. | AS marks inactive; RS observes change on next introspection/cache expiry. |
| User immediately locked | Old claims don't reflect lock; requires status check, denylist, or epoch. | Reflected via AS status, bounded by cache/replication lag. |
| Role or scope changed | Old claims remain an issuance-time snapshot; may require fresh token. | AS can return updated metadata per policy. |
| Signing key compromised | Needs new key, old key revocation, and safe JWKS rollout. | Rotate token store/state and AS–RS credentials per incident; if AS still signs JWTs, key policy also applies. |
| Temporary AS outage | Valid unexpired JWTs still verify locally using cached keys. | Fresh introspection fails. |

**A JWT revoked "on the AS" is not automatically rejected by an RS** that checks only signature/`exp`. Document this boundary clearly between AS–RS and for users when logout carries security expectations.

### 12.1. Ways to speed up revocation with self-contained tokens

- **Short-lived access tokens**: caps how long a leaked token stays usable, at the cost of more frequent refreshes.
- **Denylist by `jti` or token digest**: RS checks revocation status; requires storage/TTL and consistency management.
- **User/session security epoch**: RS compares a token claim against the user's current security generation, still needing a sufficiently fresh state source.
- **Back-channel notifications / policy pushes**: push signals to RS/caches, which can lag or drop without reliable recovery.
- **Additional introspection for sensitive operations**: hybrid validation, trading performance for up-to-the-moment permission certainty.
- **Sender-constrained tokens**: limits misuse of stolen tokens by third parties, **without replacing revocation**.

No mechanism magically makes "browser logout wipe out all issued access tokens instantly" unless resource servers are explicitly engineered to enforce that policy.

## 13. Token size, network overhead, and latency

A signed JWT with multiple claims and a signature is typically longer than an opaque reference token. Because clients send access tokens in `Authorization` on **every request**, large tokens increase:

- Request header bandwidth, even on tiny-payload endpoints.
- Serialization/transmission overhead across proxies, API gateways, and service meshes.
- Parsing/verification and key-handling CPU cost.
- Risk of hitting infrastructure header-size limits or log truncation.
- Exposure footprint if accidentally logged.

Reference tokens can be compact, yet add **introspection** costs if the RS doesn't cache or the AS sits far away. Caching cuts latency while introducing revocation lag and requiring strict scope isolation.

| Metric to measure | Self-contained | Reference |
| --- | --- | --- |
| Header bytes per request | Usually larger if JWT carries many claims. | Usually smaller with compact opaque strings. |
| Token verification p95/p99 | Crypto + key cache; locally predictable. | Network + AS/cache; depends on infrastructure health. |
| Per-request AS dependency | Not required on every call. | Typically present directly or via cache. |
| Cost of permission updates | Stale claims / RS state may need synchronization. | Can inspect live state, trading for lookup overhead. |
| Claim exposure on leak | JWS claims are generally readable. | Opaque tokens hide claims, yet remain credentials. |

**Never pick JWT just because "it's faster" or reference tokens just because "revocation is easier"** without measuring SLOs, threat models, RS count, token exchange frequency, permission churn, and availability needs.

## 14. Claims do not replace object-level authorization

A token containing `"scope":"orders:read"` may allow calling the general order-reading API. Still, `orders:read` **does not grant access to every customer's orders**.

A handler should check:

```text
1. Is the credential valid for Orders API?
2. Does the caller hold read scope/permissions?
3. Which tenant does the caller belong to per trusted source?
4. Does ORD-1042 belong to the authorized tenant/scope?
5. Do policies forbid reading sensitive data or specific fields?
6. Is the order restricted or owned by another principal?
```

Never take `tenantId` from the request body or query string as authorization proof; even if the token includes a tenant claim, it must come from a trusted issuer, match audience, and align with server policies. In multi-tenant environments, identifier scoping and unique keys must stay consistent across APIs.

### 14.1. Scope, role, and permission

- **Scope** usually expresses permissions delegated to a client for APIs/resources.
- **Role** may describe a user's business role within an app/tenant.
- **Permission** can be finer-grained, bound to operations or resources.

Claim names and semantics belong to the AS–RS design; never treat `role=admin` as global authority regardless of issuer or tenant. Even with valid scopes, role changes may warrant checking current permissions before high-risk operations.

### 14.2. Nonexistent resources and permissions

If a user calls `GET /orders/ANOTHER-TENANT-ORDER`, the API may return `403 Forbidden` or `404 Not Found` under its information-disclosure policy. A valid token never obligates the RS to confirm whether an unauthorized resource exists.

## 15. Signed JWTs do not protect payload confidentiality

Example token carrying claims:

```json
{
  "sub": "user-81a",
  "email": "an@example.org",
  "internalRole": "finance-approver",
  "customerAddress": "..."
}
```

When signed solely with JWS, anyone holding the token can decode and read these claims. Never embed personal data or secrets inside a token merely because the payload isn't displayed as plain JSON on the HTTP request line.

### 15.1. What should not go inside a token

- Passwords, API secrets, client secrets, private keys, or refresh tokens of other services.
- Payment card info, full bank account numbers, or sensitive profiles unnecessary for the RS.
- Entire user profiles when only an identifier and scope are required.
- Huge permission lists causing header bloat and difficult revocation.
- Data needing rapid edits or redaction without waiting for old tokens to expire.

If sensitive claims are required, consider reference tokens or JWE under controlled key/consumer management. JWE solves **payload confidentiality** under proper cryptography; it **does not solve** revocation, token theft, resource authorization, or XSS.

### 15.2. Signatures are not encryption; hashes are not signatures

| Mechanism | Primary purpose | Does not guarantee by itself |
| --- | --- | --- |
| JWS signature/MAC | Integrity and origin verification under trusted keys. | Payload confidentiality. |
| JWE | Content confidentiality and protection per encryption algorithm. | Token lifecycle or access authorization policies. |
| Hashing tokens in storage | Reduces raw credential exposure from certain storage leaks. | JWT validity or resource authorization. |
| TLS | Protects tokens in transit between trusted TLS endpoints. | Does not protect tokens once logged or leaked at endpoints. |
| Opaque token | Avoids exposing claims directly inside the string. | Replay protection if a bearer token is stolen. |

## 16. Signing keys, JWKS, algorithms, and key rotation

Resource servers validating JWTs **must not guess keys** solely from a token's `kid`. They require trust configuration, such as issuer `https://auth.example.org/` and a JWKS URI obtained from the AS over a trusted channel.

Illustrative public JWKS:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "as-key-2026-11",
      "alg": "RS256",
      "n": "<base64url-modulus-redacted>",
      "e": "AQAB"
    }
  ]
}
```

**This is not a usable JWK:** `n` is a placeholder. With asymmetric signatures, the AS keeps the **private key** secret while the RS retrieves the **public key** to verify. Never distribute the signing private key to every RS just so they can check JWTs.

### 16.1. Safe key rotation workflow

1. AS generates a new key pair using chosen algorithms and protections.
2. Publishes the new public key via JWKS prior to or alongside minting new tokens, accounting for propagation and caching.
3. Begins signing with the new `kid`.
4. RS accepts both old and new keys **within a defined compatibility window**.
5. Once no valid tokens signed by the old key remain, removes/retires the old public key per policy and coordinates cache invalidation.

On **key compromise**, immediate key revocation and invalidation of unexpired tokens may be necessary despite user impact. That is an incident response workflow, distinct from routine rotation.

### 16.2. Preventing algorithm and key confusion

- Never accept token-specified `alg` values outside an allowlist.
- Never let tokens point to arbitrary key-fetch URLs (`jku`, `x5u`), preventing SSRF or key injection.
- Never treat an RSA public key as an HMAC secret due to `RS256`/`HS256` algorithm confusion.
- Never reuse one key for incompatible purposes when forbidden by key policy.
- Never trust a `kid` unless it resolves to a key belonging to a **verified issuer**.
- Never ignore JOSE library errors or allow `alg: none` simply because a token parses.

In multi-issuer setups, **isolate** the mapping from issuer → allowed algorithms/JWKS/audience so a valid key from one issuer cannot verify tokens pretending to come from another.

## 17. Bearer tokens, sender-constrained tokens, and replay risk

Pure bearer tokens follow "whoever holds the token can present it." If an attacker steals a token from logs or XSS, they can call the API until expiry/revocation within the token's permissions.

**Sender-constrained tokens** tie token usage to proof that the caller holds an authorized key or identity:

- **mTLS-bound access tokens**: token bound to a client certificate per OAuth mTLS (RFC 8705).
- **DPoP-bound access tokens**: client presents a DPoP proof signed with its key (RFC 9449); RS verifies method, URI, proof freshness, and token binding per profile.

```text
Bearer:
  Authorization: Bearer <token>

DPoP (conceptual illustration):
  Authorization: DPoP <access-token>
  DPoP: <proof-JWT-signed-by-client-key>
```

Never mix the two schemes or "just slap on an extra header" superficially. DPoP requires full verification of proofs, binding claims, replay rules, nonces where applicable, and profile requirements. DPoP reduces standalone stolen-token replay, yet **is not a silver bullet for XSS**: malware inside the same client environment may still misuse signing capabilities or keys depending on runtime protections.

### 17.1. Replay and idempotency are separate concerns

**Token replay** is reusing a credential to access an API; an **idempotent API operation** means repeating the same request yields the same intended effect. A replay-protected token does not automatically make `POST /payments` idempotent. An API using `Idempotency-Key` does not stop a stolen token from invoking brand-new operations.

For financial transactions, you generally need **both credential protection and duplicate-effect prevention**.

## 18. Storing tokens and secrets by client type

### 18.1. No single storage mechanism suits all applications

| Context | Considerations |
| --- | --- |
| Backend-to-backend | Secrets/refresh tokens in secret managers or secure credential stores; least-privilege file/process ACLs, rotation, and audit. |
| Web app with BFF | Backend holds access/refresh tokens; browser holds only a secure session cookie per architecture; requires CSRF and session policies. |
| Browser SPA | Weigh XSS exposure, token lifetimes, PKCE, sender constraints, and token storage policies; no option is zero-risk. |
| Mobile/native | Use OS-protected storage where suitable, Authorization Code + PKCE as public client; never embed long-lived client secrets as true secrets. |
| CI/CD or service workload | Prefer workload identity, short-lived credentials, least privilege, and auditing; minimize static secrets when infrastructure allows. |

**Never put access/refresh tokens in URL queries** when safer channels exist; URLs leak into access logs, browser histories, and analytics. Keep tokens out of crash reports, consoles, APM traces, analytics events, and error responses.

### 18.2. Cookies, XSS, and CSRF

- `HttpOnly` cookies reduce JavaScript's ability to read cookie values, yet do not eliminate all XSS impacts.
- `Secure` requires sending cookies only over appropriately secure connections.
- `SameSite` mitigates certain CSRF cases; applications still need context-appropriate CSRF protections.
- Tokens in JS memory are not immune to XSS; tokens in `localStorage` are readable by any same-origin JavaScript.
- A BFF's session cookie and a resource server's access token are **two credentials at different layers**; never equate them just because both participate in login.

### 18.3. Logging and monitoring rules

Mask `Authorization`, refresh tokens, client secrets, form/query tokens, DPoP proofs, and sensitive introspection payloads. For correlation, use request IDs or controlled fingerprints rather than printing raw tokens. Avoid attaching unbounded-cardinality `sub`/token IDs as metric labels.

## 19. HTTP errors and response contracts for invalid tokens

For HTTP Bearer tokens per RFC 6750, a resource server can respond:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/invalid-access-token",
  "title": "Unable to authenticate access token",
  "status": 401,
  "code": "INVALID_ACCESS_TOKEN"
}
```

`WWW-Authenticate` carries protocol semantics in `401`. `Content-Type: application/problem+json` and `code` are application contract choices; RFC 9457 does not mandate every error include a body.

If the token is **valid** yet lacks required scopes, `403 Forbidden` can be returned with a Bearer challenge stating `insufficient_scope` per spec:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
```

Never turn every `403` into `401`, or every nonexistent resource into `401`. After validating the token, the resource server still enforces per-resource authorization and considers `404` to conceal existence when required by policy.

### 19.1. Quick handling table

| Scenario | Typically appropriate outcome | What should the client do? |
| --- | --- | --- |
| Missing credential on auth-required endpoint | `401` + appropriate challenge | Obtain credential via permitted flow. |
| Malformed/expired/bad-signature token | `401 invalid_token` | Stop reusing bad token; fetch new token via valid flow if allowed. |
| Valid token lacking scope | `403 insufficient_scope` | Never retry endlessly; request proper permissions via process. |
| Valid token lacking access to specific order | `403` or `404` per policy | Do not probe IDs or bypass authorization. |
| Introspection endpoint temporarily unreachable | Infrastructure error per RS contract | Consider bounded retries; do not assume token is invalid. |
| RS lacks key due to unsynced rotation | Verification failure; never accept unverified token | Check JWKS/cache/issuer; alert operations. |
| Token/introspection rate limit | `429` or AS-defined code | Backoff, cap attempts, and protect availability. |

No HTTP response exists when DNS/TLS/network fails; clients must not assume such failures equal `401`, nor endlessly retry side-effecting writes merely because of network errors.

## 20. Compatibility between issuers and resource servers

Changing a token format can cause widespread outages even when business endpoints remain untouched.

| Change | Risk |
| --- | --- |
| AS switches opaque access token to JWT | Clients parsing/limiting token length break; RS not yet configured to verify JWTs. |
| AS switches JWT to opaque | RS doing local-only verification without introspection rejects tokens. |
| Issuer or audience string changes | Valid `iss`/`aud` checks reject older tokens. |
| Signing algorithm or key type changes | RS lacks matching algorithm allowlist/key support. |
| Rotating `kid` before JWKS distributes | RS cannot find the public key to verify. |
| Adding or removing `scope`/`roles` claims | RS misauthorizes or fails reading expected claims. |
| Changing token lifetime | Increases refresh load or extends revocation lag. |
| Changing introspection cache TTL | Alters revocation lag and AS load. |
| Changing access token `typ`/profile | Risks token-type confusion if RS checks inconsistently. |

A sound design keeps **clients agnostic to access token format**, while AS and RS share an explicit validation/rollout contract covering issuer IDs, allowed audiences, algorithms, JWKS/introspection metadata, claim schemas, clock skew, key rotation, and deprecation windows.

### 20.1. Changing format is more than keeping the word `Bearer`

`Authorization: Bearer` specifies how a bearer credential is transmitted; it **says nothing about whether the token is a JWT or opaque**. If the AS switches formats, Bearer-sending clients may not change headers, yet resource servers must update verification. With DPoP/mTLS, sender-constraining also alters protocol/credential binding—not just swapping token strings.

## 21. Describing Bearer mechanisms in OpenAPI 3.1

Example for an API accepting **OAuth access tokens** via HTTP Bearer:

```yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
components:
  securitySchemes:
    ordersBearer:
      type: http
      scheme: bearer
      bearerFormat: JWT
      description: >
        Access token issued by https://auth.example.org/ for
        audience api://orders. bearerFormat is only a tooling
        hint and does not enforce JWT verification.
paths:
  /orders/{orderId}:
    get:
      summary: Read a single authorized order
      security:
        - ordersBearer: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order read successfully
        "401":
          description: Missing or invalid access token
        "403":
          description: Valid access token with insufficient permissions
        "404":
          description: Not found or not disclosed
```

`bearerFormat: JWT` is an **OpenAPI hint**; it does not make runtimes automatically verify signatures or audiences. If the API accepts opaque tokens under the same Bearer scheme, you can **omit `bearerFormat`** or clarify which credential types the AS issues. OpenAPI also supports `type: oauth2` and `flows` for describing OAuth flows; pick what fits consumers and toolchains without mistaking docs for runtime security enforcement.

This snippet does not cover full OAuth discovery, token profiles, JWKS, introspection, sender binding, or complete authorization policies. Those require dedicated AS–RS specs/metadata and integration tests.

## 22. Choosing an architecture for real-world requirements

No single option always wins. Use this table as a guide, validated against your threat model and SLOs.

| Dominant requirement | Direction to consider | Trade-offs |
| --- | --- | --- |
| High API volume, latency-sensitive, AS might briefly hiccup | Signed self-contained access tokens with local verification | Revocation/permission updates need out-of-band controls or short expiry. |
| Near-instant permission updates / revocation needed | Opaque/reference tokens with frequent introspection or online permission lookup | Network dependency and AS load; caching delays revocation. |
| High claim sensitivity | Reference tokens, or JWE if confidential self-contained claims are truly needed | Must protect storage/introspection or decryption keys properly. |
| Microservices with multiple audiences | Resource-specific tokens checking `aud` and scopes, plus token exchange when needed | Multiple tokens/profiles; complex issuer/key operations. |
| High-risk payment APIs | Short-lived tokens, least privilege, sender constraints / online checks when needed | Extra round trips / key management and recovery logic. |
| Offline validation required | Self-contained tokens + pre-distributed keys at verifiers | Must accept expiration/revocation cannot go online immediately. |
| Compact token strings needed | Opaque reference tokens are typically short | Still requires online lookup/caching infrastructure. |
| Uncontrolled clients | Opaque access tokens or hiding token contents adds defense-in-depth | Opaqueness still does not protect stolen bearer tokens. |

### 22.1. Questions to ask before deciding

1. Who **issues tokens** and who **verifies** them?
2. Which **API/audience** is the token for, and what are its scopes and lifetime?
3. Must revocation take effect within seconds, minutes, or only at `exp`?
4. How long can a resource server tolerate losing connectivity to the AS?
5. Are claims sensitive or frequently changing?
6. What are latency, token byte size, key rotation, and introspection costs at target scale?
7. Is the caller browser/mobile, machine-to-machine, or an internal service; is sender binding feasible?
8. Who checks tenant, ownership, and **per-resource** permissions?
9. How does the system handle token theft/replay, logout, key compromise, and AS outages?
10. Are consumers wrongly depending on access tokens "always being JWTs"?

## 23. Testing token verification and lifecycle contracts

| Test group | Scenario | Expectation |
| --- | --- | --- |
| Signature | JWT payload edited without re-signing | RS rejects; never trusts decoded claims. |
| Algorithm | JWT specifies `alg: none` or disallowed algorithm | Rejected. |
| Issuer | Properly signed token with untrusted AS `iss` | Rejected. |
| Audience | Token meant for Payments API sent to Orders API | Rejected despite valid signature. |
| Token type | OIDC ID token sent as access token | Rejected per profile/type/audience. |
| Timing | Past `exp`, or future `nbf` beyond skew tolerance | Rejected. |
| Key rotation | New token uses new `kid`, public key present in JWKS | Verifies cleanly after policy-compliant cache refresh. |
| Key compromise | Old key removed from trust policy | Tokens signed by revoked key rejected as planned. |
| Scope | Missing `orders:read` | Appropriate `403`/Bearer challenge; resource not returned. |
| Object authorization | Has `orders:read`, yet order belongs to another tenant | Data not leaked; `403`/`404` per policy. |
| Introspection inactive | `HTTP 200` + `{"active":false}` | RS rejects access token. |
| Introspection outage | AS times out or returns 5xx | Never defaults to active; fails closed / uses valid unexpired cache per policy. |
| Revocation | Token revoked between two calls | RS stops accepting within committed TTL/revocation window. |
| Cache TTL | Token expires in 5 seconds | Introspection cache never exceeds `exp`. |
| Multi-issuer | Two AS instances share the same `kid` | Keys/trust never mixed across issuers. |
| Replay | Leaked token used by another client | Bearer exposure acknowledged; sender constraint mitigates misuse per design. |
| HTTP logging | Request with token passes gateway/traces | Credential redacted, never exposed in logs. |
| Compatibility | AS switches JWT ↔ opaque | RS uses published verification; client does not parse tokens. |

### 23.1. End-to-end path testing

Do not unit-test the JWT verification function alone. Send requests from clients through CDN/gateway and verify:

- `Authorization` is never logged or accidentally forwarded to out-of-scope origins.
- RS never trusts client-declared identity headers like `X-User-ID`.
- TLS termination and trust boundaries between gateway and backend are enforced.
- HTTP caches never serve one caller's private data to another.
- JWKS/introspection caches behave properly during key rollouts, AS outages, and token revocations.
- APIs returning `401`/`403` produce **zero side effects** on unauthorized requests.

## 24. Case study: JWT remains valid after permissions are revoked

### 24.1. Context

A support agent receives a 30-minute JWT access token with scope `orders:read`. Five minutes later, an admin revokes access to sensitive orders and disables the account in the identity system.

The Orders API checks the JWT using a cached public key and validates `exp`, `iss`, and `aud`; all pass. The API **does not query current permission status**, so it keeps accepting the token for the remaining 25 minutes.

### 24.2. Design mistake

The team equated "JWT has a valid signature" with "the user still holds current permissions." Because the business required **rapid effective revocation**, the verification architecture failed to satisfy that requirement. Self-contained tokens avoid calling the AS, yet **cannot automatically reflect changes occurring after issuance**.

### 24.3. Remediation paths

1. Define a **revocation SLA** aligned to each operation's sensitivity.
2. Shorten access token TTLs where appropriate, without relying solely on TTL when immediate revocation is needed.
3. Add user/permission status lookups in the security zone, denylists, or security epochs.
4. Consider opaque tokens + short-TTL introspection for permissions requiring continuous updates.
5. When caching introspection, publish and measure revocation propagation lag.
6. Enforce per-resource and per-tenant permissions, not just `orders:read`.
7. Test key rotation, token binding, auditing, and actual user logout/disablement against every RS.
8. Distinguish active access tokens from revoked refresh tokens: stopping new token issuance **does not invalidate** already-minted access tokens.

### 24.4. Lesson learned

JWTs are not "insecure" because they hold claims or verify locally. Incidents occur when **the verification architecture fails to match revocation and authorization requirements**. Reference tokens would suffer the exact same bug if an RS cached introspection results too long or failed open during an AS outage.

## 25. Practice exercises

**Exercise 1 — Classification.** Token A is a signed JWT with `iss`, `aud`, `exp`, and `scope`, verified locally by Orders API. Token B is an opaque string introspected by Orders API every 15 seconds. Which is self-contained and which is a reference token? Must a JWT always be a bearer token?

**Exercise 2 — Signatures and confidentiality.** An RS256-signed JWT includes customer bank account numbers in its payload. Can someone holding the token read those claims? If payload confidentiality is required, which approaches should be evaluated?

**Exercise 3 — Token confusion.** A client takes an OIDC ID token and sends `Authorization: Bearer <id-token>` to Orders API. Why must it be rejected even if its signature and `sub` are valid?

**Exercise 4 — Audience.** A JWT access token carries `aud:"api://payments"`, signed by the same AS as Orders API. Should Orders API accept it to read orders? Why or why not?

**Exercise 5 — Introspection.** The AS returns `HTTP 200` with `{"active":false}`. How should the RS interpret this result? What if introspection returns HTTP `503`?

**Exercise 6 — Revocation.** A JWT lives for 1 hour. After 10 minutes, the user is locked out. The API verifies only signature/`exp`. What is the risk and three ways to improve it?

**Exercise 7 — Introspection cache.** A token has 12 seconds left; the cache is configured for 60 seconds. How long at most should the RS cache it? What about revocation lag?

**Exercise 8 — JWT decoding.** A developer uses `atob()`/Base64 decoding to read `role=admin` and skips verification because "the token looks right." Why is this dangerous?

**Exercise 9 — Key rotation.** The AS starts signing with `kid=new`, while the RS only has the old JWKS. What happens? How should key rollout work?

**Exercise 10 — Resource permissions.** An access token has `scope=orders:read`, yet order ORD-9 belongs to another tenant. What should the RS return and why?

**Exercise 11 — Opaque tokens and security.** Does an opaque token hiding email and roles stop a token thief from sending Bearer requests? What extra controls are needed?

**Exercise 12 — Sender constraints.** How does a DPoP-bound token differ from a pure bearer token? Does DPoP alone prevent all XSS risks or make payment POSTs idempotent?

**Exercise 13 — Format migration.** The AS switches from JWT to opaque tokens without notice. Clients decode JWTs to extract user IDs, and RSs only have JWT verifiers. Which contracts break?

**Exercise 14 — Distributed systems.** An API requires low latency yet must revoke admin rights in under 5 seconds. Should you choose 60-minute JWTs without lookups, or a hybrid mechanism? Describe trade-offs.

<details>
<summary>Suggested answers</summary>

1. A is a self-contained token using JWT/JWS format; B is a reference/opaque token. JWT does not dictate bearer vs. sender-constrained; that is a presentation/usage choice.
2. Signed JWTs can be decoded and read because signatures do not encrypt claims. Avoid placing sensitive data in access tokens; consider reference tokens or JWE with proper key management.
3. ID tokens serve OIDC clients and login events; Orders API expects access tokens with matching issuer, audience, type, scope, and permissions. Accepting ID tokens causes token-type confusion.
4. No. `aud` must target Orders API; a valid AS signature never grants access to every resource server.
5. Introspection HTTP `200` means the lookup succeeded; `active:false` means the token is inactive. HTTP `503` is an AS error, neither `active:true` nor definitively `active:false`; RS should fail closed or rely on valid unexpired cache per policy.
6. Old tokens stay valid until `exp`. Use shorter TTLs, denylists/security epochs/permission lookups, or introspection/online checks for sensitive rights; measure against revocation SLA.
7. Never cache past `exp`; here at most 12 seconds, and potentially shorter per revocation policy. Even capped at `exp`, caching creates revocation lag up to the TTL.
8. Decoding verifies neither origin nor integrity; attackers can forge claims without valid signatures. Always use a trusted JOSE verifier checking algorithm, `iss`, `aud`, `exp`, token type, and permissions.
9. RS may reject new tokens for missing keys, causing `401` or validation errors per policy. AS should publish public keys beforehand, allow cache-refresh/rotation overlap, then switch signing keys.
10. Deny access. Depending on policy, return `403` or `404` to hide existence; broad scopes never replace object-level authorization / tenant isolation.
11. No. Opaque bearer tokens are still credentials anyone holding them can replay within scope. Protect transit/storage, enforce expiry/revocation, least privilege, and consider sender constraints.
12. DPoP requires cryptographic proof tied to the token per profile, reducing misuse of standalone leaked tokens. It does not fully protect against malware running inside the client, and payment idempotency is a separate problem.
13. Clients broke the contract rule treating access tokens as opaque; RS lacked introspection support. Requires coordinated AS–RS rollout, multi-format handling, deprecation notice, and stopping client token parsing.
14. 60-minute local-only JWTs cannot meet sub-5-second revocation. Use short-lived tokens plus lookup/denylist/online permission checks or very short-TTL reference introspection, while measuring availability/latency.

</details>

## 26. Checklist for designing API access tokens

1. **Roles:** clearly separate client, AS/IdP, and resource server; who issues and who verifies?
2. **Purpose:** are access tokens, ID tokens, refresh tokens, and session cookies kept strictly distinct?
3. **Design axes:** are self-contained/reference, JWT/opaque, bearer/sender-constrained, and signed/encrypted kept separate rather than conflated?
4. **Claims:** are `iss`, `aud`, `exp`, `nbf`, `iat`, `sub`, `scope`, `jti`, and token type verified per matching profile?
5. **Algorithms/keys:** are JOSE allowlists, JWKS trust, `kid` handling, rotation, compromise response, and multi-issuer isolation designed?
6. **Introspection:** are RS auth, TLS, `active`, scope/audience, response confidentiality, timeouts/caching/fail-closed clear?
7. **Revocation:** do logouts/disables/permission changes reach the RS within committed windows? Is revocation lag measured?
8. **Resource permissions:** are token scopes paired with object/field-level authorization, tenant isolation, and state rules?
9. **Token theft:** are bearer exposure, XSS/CSRF, secure storage, sender constraints, logging, and secret management addressed?
10. **Performance:** are token size, verify/introspection p95/p99, JWKS caching, AS capacity, and outage behavior measured?
11. **HTTP contract:** are `401`/`403`/`404`, `WWW-Authenticate`, error bodies, and client retries/error handling accurate?
12. **Compatibility:** when the AS changes format/alg/issuer/audience/key/TTL, are RS rollouts coordinated and clients kept independent of token internals?
13. **Tests:** do tests cover bad signatures, wrong issuer/audience/type, expiry, key rotation, revocation, AS outages, and cross-tenant access?
14. **Claim minimization:** avoid stuffing unnecessary secrets or sensitive data into signed JWTs merely because payloads are Base64URL-encoded.

## 27. References and key takeaways

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): claim format and registered claims `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signature/MAC mechanisms and JWS compact serialization.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): content encryption and protection.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK and JWKS for publishing public keys.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): preventing algorithm/key confusion, claim validation, and cross-JWT confusion.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, access/refresh tokens, and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `Authorization: Bearer`, `WWW-Authenticate`, and the bearer model.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection endpoint, `active`, and token metadata.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): OAuth JWT access token profile, claims, and `typ`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): updated OAuth security recommendations.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-based sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding token usage to client keys.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens and OIDC authentication model.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): declaring Bearer/OAuth security schemes in API contracts.

**Key takeaway:** **Self-contained tokens** emphasize local verification using embedded token data; **reference tokens** emphasize looking up state at an authoritative source; **JWT** is a claim format that can be signed or encrypted. Never equate "JWT = secure," "JWT = bearer," "opaque = always needs network calls," or "valid signature = full permission." Reliable API design combines **exact token type, issuer/audience, signature or introspection, lifecycle/revocation, resource authorization, secret protection, and operational readiness** for real integration needs.
