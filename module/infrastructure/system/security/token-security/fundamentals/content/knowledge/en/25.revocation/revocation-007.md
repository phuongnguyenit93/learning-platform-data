# Opaque Tokens and Server State

Suppose `orders-api` receives access token `T1` from an application authorized by the user to read orders. At 10:00, the user clicks **Revoke access**; the Authorization Server (AS) updates the token status to `REVOKED`. At 10:01, a stolen copy of `T1` continues calling the API. How does the Resource Server (RS) know `T1` was revoked when the token itself is just an unpredictable string without a decodable JWT payload?

**Opaque tokens** solve part of this problem by making the credential a **non-self-describing reference**: the RS does not infer user, scope, audience, or status from the token string itself, and instead relies on a **trusted state source** such as the Authorization Server, token store, or **OAuth 2.0 Token Introspection (RFC 7662)**. Once the AS updates token state, the next verification can observe that the token is no longer active. However, if the RS caches introspection results, revocation **may not take effect immediately**.

This lesson belongs to the **Revocation** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**. It connects trust models/token lifecycles, distinguishing JWTs from opaque tokens, access/refresh tokens, scopes, audiences, claims, storage, revocation, and preventing theft/replay in OAuth 2.0 and OIDC.

> **Core Idea:** Opaque tokens do not mean "absolute security," "never replayable," or "always revoked instantaneously." Their core value is **metadata and usage state managed by a trusted system**, whereas actual revocation speed depends on the RS's state-checking mechanism, caching policy, availability, and authorization checks.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what an opaque token is, why **authorization cannot be performed simply by inspecting the token string**, and why it commonly serves as a *reference token*.
2. Describe the lifecycle of issuance, usage, expiration, revocation, rotation, and invalidation in the AS-side token store.
3. Distinguish **opaque access tokens**, **opaque refresh tokens**, **JWT access tokens**, and **ID tokens** by purpose, format, state, and recipient.
4. Properly use **RFC 7662 Token Introspection**: requests, `active=true/false`, metadata, RS authentication, and handling returned data.
5. Distinguish **RFC 7009 Token Revocation** from introspection; explain why `HTTP 200` at the revocation endpoint does not prove a token ever existed.
6. Design a Resource Server that checks issuer, audience, expiry, scope, client, principal/tenant, resource permissions, and sender proof.
7. Evaluate trade-offs among **introspection caching, latency, availability, and revocation effective time** instead of promising instant revocation without measuring.
8. Write illustrative code generating opaque credentials with `SecureRandom`, storing fingerprints/token state, and configuring Spring Security Resource Server.
9. Design refresh-token replay detection, family revocation, race handling, incident response, and secure auditing.
10. Build an end-to-end test matrix defending against token reuse, token theft, wrong audience/scope/tenant, and stale caches.

## 2. What Is an Opaque Token? Non-Self-Describing Does Not Mean Missing Metadata

An **opaque token** is a token whose consumer **does not rely on internal structure to parse or verify claims**. It can be a high-entropy random string, for example:

~~~text
aNlmLa7ohpTczQ7R3N-4hhPv0PQ8jNo8cBW7nSkFNcs
~~~

This example string merely illustrates format. Upon receiving it, the RS **cannot directly read** `sub`, `aud`, `scope`, `exp`, or `status`. Those fields can reside in the AS token store and be returned via trusted introspection/lookup.

### 2.1. JWT vs. Opaque: Different Ways to Carry Information

| Feature | Opaque Access Token | JWT Access Token |
|---|---|---|
| External appearance | Usually a string with no public claims. | Usually a compact JWS with header/payload/signature; other profiles exist. |
| How RS reads claims | Introspection or trusted server-side lookup. | Decode and **verify** signature/issuer/audience/time/profile. |
| Revocation state | Can be queried at the token store whenever checked. | Must add state/denylist/introspection, or wait for `exp` if offline-only. |
| AS independence | Typically depends on online lookup service or cache. | Can validate offline using cached JWKS. |
| Per-verification cost | Network/lookup/cache depending on design. | Crypto + local validation, potentially with no AS call. |
| Exposed claims if viewed? | Token string does not self-reveal claims. | JWS payloads are usually **unencrypted**; anyone seeing the token reads claims. |
| Replayable if leaked? | **Yes**, while bearer token remains valid. | **Yes**, while bearer token remains valid. |
| Final decision authority | AS + RS policies/metadata. | AS-issued claims + RS policies, optionally with state. |

**Do not infer that opaque tokens are always random strings**, or that JWTs must always have three dot-separated segments. Opacity from the RS perspective means **not self-interpretable by contract**, and an AS may combine both formats. An access token can be opaque even while an OP simultaneously issues a **JWT ID token** in OIDC.

### 2.2. An Opaque Token Is Not a Refresh Token by Definition

Two independent classification axes:

~~~text
Purpose:
  ACCESS_TOKEN
  REFRESH_TOKEN
  ID_TOKEN (OIDC)
  AUTHORIZATION_CODE

Representation:
  OPAQUE
  STRUCTURED/JWT
~~~

For example, an AS may issue:

- **Opaque access token** for Orders API, verified via introspection.
- **Opaque refresh token** for a confidential BFF, presented only to the token endpoint during refresh.
- **JWT ID token** for the OIDC Client, with `aud` set to the client itself.
- **Authorization code** as a short-lived single-use string, unusable as an access token.

An RS **never accepts refresh tokens** to call APIs; the token endpoint never treats an opaque access token as a client secret; an **ID token must never be sent as a bearer access token** merely because it shares the same issuer.

### 2.3. "Opaque" Does Not Mean the AS Doesn't Know Who Owns the Token

The AS can store metadata such as:

~~~json
{
  "token_reference": "internal-record-9841",
  "kind": "ACCESS_TOKEN",
  "issuer": "https://login.example.com",
  "subject": "user-742",
  "client_id": "shop-bff",
  "audience": ["orders-api"],
  "scopes": ["orders:read"],
  "tenant_context": ["tenant-beta"],
  "issued_at": "2026-11-23T10:00:00Z",
  "expires_at": "2026-11-23T10:10:00Z",
  "status": "ACTIVE"
}
~~~

This is an **illustrative server-side record**, not a standard RFC token response. `tenant_context` is internal policy data and not automatically a mandatory OAuth standard claim. **Never return raw database records directly to clients**; return only required metadata over authorized channels.

## 3. Trust Model: Who Issues, Who Verifies, Who Revokes?

- **Authorization Server (AS)** issues access/refresh tokens, maintains state/grants, and handles revocation/introspection per policy.
- **OAuth Client** receives and stores tokens, calls Resource Servers; confidential clients authenticate to the AS as required by protocol.
- **Resource Server (RS)** receives access tokens, verifies they **are acceptable for this exact API**, and enforces resource permissions.
- **Resource Owner/End-User** can withdraw consent/grants where supported; not necessarily present directly in Client Credentials Grants.
- **OpenID Provider (OP)** is an AS providing OIDC functions; user logout or UserInfo access **does not automatically revoke all access tokens**.

### 3.1. Flow Using an Opaque Access Token

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant ST as Trusted Token Store
    participant RS as Orders Resource Server

    C->>AS: Authorization Code grant + PKCE, client auth as required
    AS->>ST: Store token fingerprint + grant metadata, ACTIVE
    AS-->>C: opaque access token T1 + expires_in
    C->>RS: GET /orders/42, Authorization Bearer T1
    RS->>AS: POST /introspect token=T1, RS auth
    AS->>ST: Look up token and check state/time/policy
    ST-->>AS: ACTIVE + subject/client/aud/scope metadata
    AS-->>RS: active=true + disclosable metadata
    RS->>RS: Check audience, scope, tenant, object authorization
    RS-->>C: 200 or 403 per policy
~~~

Even with `active=true`, the RS must still check scopes and record permissions; a user holding `orders:read` cannot by default view orders from another tenant.

### 3.2. Which Layers Does Revocation Cross?

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User or Authorized Client
    participant AS as Authorization Server
    participant ST as Token Store
    participant RS as Resource Server
    participant Cache as Introspection Cache

    U->>AS: Request grant/token revocation (authenticated)
    AS->>ST: Mark REVOKED / revoke token family per policy
    AS-->>U: Processing result
    RS->>Cache: Look up metadata for T1
    alt No cache or cache expired
      RS->>AS: Introspect T1
      AS->>ST: Check latest state
      ST-->>AS: REVOKED
      AS-->>RS: {"active":false}
      RS-->>RS: Reject Bearer T1
    else Cache still records ACTIVE
      Cache-->>RS: active=true (stale)
      RS->>RS: Risk of accepting T1 until cache expires
    end
~~~

**A server-side record marked revoked does not mean every RS knows immediately.** Consider caches, replica lag, in-flight requests, network partitions, and middleware holding authentication contexts established prior to revocation.

## 4. Token Lifecycle and State Machine

### 4.1. Typical States

~~~mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> ACTIVE: Commit issuance
    ACTIVE --> EXPIRED: now >= expiresAt
    ACTIVE --> REVOKED: Explicit revocation / grant cancellation
    ACTIVE --> SUSPENDED: Risk or policy hold
    SUSPENDED --> REVOKED: Confirmed compromise
    SUSPENDED --> ACTIVE: Policy-approved restoration
    REVOKED --> [*]
    EXPIRED --> [*]
~~~

This diagram is an **internal model**, not mandatory status fields in OAuth RFCs. A system might store only `revoked_at` and `expires_at`, computing active state on lookup. "EXPIRED" is often a **clock-derived state** requiring no background job updating records at the exact second of expiry.

### 4.2. Active Condition as a Computation

~~~text
isActive(token, now):
    token exists
    AND token.issuanceCommitted
    AND token.revokedAt == null
    AND now < token.expiresAt
    AND now >= token.notBefore (if defined)
    AND token.grant is active
    AND client/user/policy state permits continued use
    AND required binding/purpose constraints are satisfied
~~~

Not every AS computes all conditions above with the exact same formula; **introspection contracts and revocation policies must be explicitly specified**. RFC 7662 uses `active` for validity according to the AS, yet never replaces RS authorization checks.

### 4.3. Do Not Confuse Token State with Session State

| Object | Example | Lifecycle and Impact |
|---|---|---|
| **Access token** | T1, 10-minute TTL | Expires, is revoked, or is blocked per policy. |
| **Refresh token** | R1, longer TTL | Can be rotated/revoked to prevent minting new access tokens. |
| **Refresh token family** | R1 → R2 → R3 | Reusing R1 can lock the whole family. |
| **OAuth grant/consent** | User grants `orders:read` | Withdrawing grant stops new issuance; effect on old tokens varies by AS/RS. |
| **Client registration** | `shop-bff` active | Disabling client blocks new tokens, while old tokens need explicit revocation semantics. |
| **Browser/BFF session** | Session cookie `SID` | Session logout does not automatically revoke issued tokens. |
| **User account/tenant membership** | `user-742` locked | RS/AS need policy refresh; unexpired tokens do not automatically reflect changes. |

### 4.4. "Revoke Access Token" vs. "Revoke Grant"

The AS can revoke **one** access token or an entire **grant/token family**, depending on requirements/policy. Revoking a refresh token can affect related access tokens per policy. **Never assume** revoking T1 always revokes R1, or revoking R1 immediately kills all JWT/offline-cached access tokens.

### 4.5. Never Resurrect After REVOKED

A revoked token should never be **restored to ACTIVE** due to lagging replicas, stale caches, or delayed sync workers. If business requires restoring access, issue a **new token** with a new token ID/fingerprint and valid grant; never "unrevoke" a bearer credential that might have leaked.

## 5. Issuing Opaque Tokens: Entropy, Uniqueness, and Lookup

### 5.1. Use a CSPRNG

Opaque bearer tokens must be unpredictable. A common pattern is generating **32 random bytes using `SecureRandom`** and encoding with **unpadded Base64URL**, yielding roughly a **43-character** string.

Never construct tokens from:

- User ID + timestamp.
- `Math.random()` or low-entropy UUIDs unless properly assessed.
- Auto-incrementing database counters/IDs encoded in Base64.
- SHA-256 of email, client ID, or current date.
- Predictable strings from sessions/cookies/hostnames.

### 5.2. Java 17: Token Generation and SHA-256 Fingerprint

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;
import java.util.HexFormat;

public final class OpaqueAccessTokens {
    private static final SecureRandom RANDOM = new SecureRandom();

    private OpaqueAccessTokens() {}

    public static String generate() {
        byte[] bytes = new byte[32];  // 256 random bits.
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(bytes);
    }

    public static String sha256Fingerprint(String token) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(token.getBytes(StandardCharsets.US_ASCII));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }
}
~~~

**Example limitations:** a SHA-256 fingerprint is a simple way to avoid storing **raw tokens** in a token store for **random, high-entropy** tokens. It is **not sufficient to protect weak passwords** or guessable tokens. In higher-assurance systems, use an **HMAC fingerprint with a dedicated key in Secret Manager/HSM**, separating key read access from database access. When rotating HMAC keys, design lookup/migration carefully; never hardcode keys in source code.

### 5.3. Store Fingerprints Instead of Raw Tokens Where Appropriate

~~~text
Raw opaque token sent to client:
  T1 = high-entropy random Base64URL string

Server:
  lookupKey = SHA256(T1) or HMAC(key, T1)
  record[lookupKey] = {
    client, subject, grant, resource, scopes,
    issuedAt, expiresAt, revokedAt, tokenType
  }

At introspection:
  lookupKey = sameFingerprint(providedToken)
  record = database.get(lookupKey)
~~~

If a raw token gets logged, it remains a live bearer credential; **hashing in the database does not make raw tokens safe to log**. Metadata in the token store contains identities, scopes, grants, and permissions, so it still requires encryption at rest, RBAC, auditing, backup protection, and retention limits.

### 5.4. Illustrative Database Schema

~~~sql
CREATE TABLE oauth_access_tokens (
    token_fingerprint   CHAR(64) PRIMARY KEY,
    issuer_id           VARCHAR(255) NOT NULL,
    client_id           VARCHAR(160) NOT NULL,
    principal_type      VARCHAR(32) NOT NULL,
    subject_id          VARCHAR(255) NOT NULL,
    grant_id            VARCHAR(120) NOT NULL,
    audience_ref        VARCHAR(255) NOT NULL,
    scope_set_json      TEXT NOT NULL,
    issued_at           TIMESTAMP NOT NULL,
    not_before          TIMESTAMP NULL,
    expires_at          TIMESTAMP NOT NULL,
    revoked_at          TIMESTAMP NULL,
    revoke_reason       VARCHAR(64) NULL,
    version             BIGINT NOT NULL DEFAULT 0
);
~~~

This is an **illustrative schema only** (not complete portable DDL). `scope_set_json`/tenant entitlements and timestamp types depend on your DBMS. A token may target multiple audiences/scopes, so production may require join tables/JSONB/indexes. **Never store raw bearer tokens in any column if fingerprint lookup suffices.**

### 5.5. Avoiding Token Collisions and Half-Committed Issuance

- Token fingerprints require a unique constraint; on an astronomically rare collision, regenerate.
- Commit metadata/authorization grant before or consistently with handing the token to the client.
- If a token response fails midway, enforce cleanup/TTL bounds.
- Never reuse the same opaque string for both access and refresh tokens; separate **purposes**.
- When revoking records, retain data only per policy/audit retention rather than hoarding tokens forever.

## 6. Token Response and How OAuth Clients Use Opaque Tokens

After a fully validated Authorization Code Grant (client/code/PKCE/consent), the AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "OPAQUE_ACCESS_TOKEN_EXAMPLE",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

**OAuth token responses do not require the access token to be a JWT**; opaque strings are completely valid. If the grant/policy allows, the response may include a `refresh_token`; clients must store it separately and send it only to the token endpoint.

### 6.1. Clients Must Not Decode Opaque Tokens

Some SDKs assume every access token contains dots and try Base64-decoding a payload. For opaque tokens, this breaks. Clients should rely on:

- `expires_in` and metadata returned by the AS for token lifecycle management.
- Actually granted `scope` (when returned), not just requested scopes.
- Trusted authorized-client storage binding user/client/resource/grant.
- AS APIs (refresh/revoke) per standard and profile.

**Never turn tokens into a client-side permission database.** Resource Servers make the final decision on whether requests are accepted.

### 6.2. Bearer Transport

~~~http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
Authorization: Bearer OPAQUE_ACCESS_TOKEN_EXAMPLE
Accept: application/json
~~~

Never put tokens in query URLs, browser history, logs, or analytics. For browser-facing architectures, consider a BFF holding tokens server-side with CSRF/XSS-hardened session cookies rather than exposing long-lived refresh tokens to JavaScript.

### 6.3. An Expired Access Token Does Not Mean the User Session Expired

`expires_in=600` applies to the **access token**, not the login lifetime of the OP or BFF session. Clients can refresh under the grant (if issued) or reauthorize when needed. User logout may require tearing down the BFF session and tokens/grants per policy; **never equate their lifecycles**.

## 7. RFC 7662: Token Introspection Is How Status Is Queried

**OAuth 2.0 Token Introspection (RFC 7662)** defines an endpoint allowing a protected resource to query the AS for the **status and metadata of a token**, when the caller is authorized.

### 7.1. Standard Request: Form POST

~~~http
POST /oauth2/introspect HTTP/1.1
Host: login.example.com
Authorization: Basic <REGISTERED_RS_INTROSPECTION_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=OPAQUE_ACCESS_TOKEN_EXAMPLE&
token_type_hint=access_token
~~~

- `token` is the credential under check, sent **over TLS**.
- `token_type_hint` is an optional hint; the AS must not rely on it to skip checking the real token type or policy.
- The RS/client calling introspection must be **authenticated and authorized** per AS policy. Examples use Basic, though deployments can use mTLS, private-key JWTs, or other valid methods.
- Avoid introspection via GET with tokens in URLs.
- The AS must not expose sensitive token details to arbitrary callers merely for knowing the introspection URL.

### 7.2. Active Token Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read",
  "client_id": "shop-bff",
  "username": "user-742",
  "token_type": "Bearer",
  "exp": 1795428600,
  "iat": 1795428000,
  "nbf": 1795428000,
  "sub": "user-742",
  "aud": "orders-api",
  "iss": "https://login.example.com",
  "jti": "internal-access-reference-9841"
}
~~~

Timestamps in examples are **date-independent illustrative data**; in real deployments `exp` must lie in the future relative to real clocks. `active` is the **required** field in an introspection response; fields like `scope`, `client_id`, `sub`, `aud`, `iss`, `jti`, and `exp` are generally **optional per AS/profile** and must not be assumed always present.

### 7.3. Response for Revoked, Expired, or Unauthorized Introspection

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": false
}
~~~

Under RFC 7662, `active=false` is returned when a token is inactive, non-existent, or the caller is not permitted to inspect that token; the AS **need not reveal why**. The goal is preventing the endpoint from becoming a token/client/user enumeration tool. **HTTP 200 here merely indicates the introspection request succeeded**, not that the token is accepted.

### 7.4. When Can an RS Trust the Response?

Only when:

1. The RS called the **trusted AS/introspection endpoint**, verified TLS/hostname, and authenticated itself.
2. The HTTP response is well-formed JSON containing a boolean `active`.
3. `active=true` and returned claims/metadata meet the API's **trust contract**.
4. The token has sufficient **audience**, scope, and token purpose for this RS—not merely active.
5. Required subject/client principal mappings and tenant/resource policies pass.
6. If sender-bound, the RS verifies the matching proof.
7. Risk-appropriate caching/timeout/failure policies are applied.

**If `active` is missing, non-boolean, or the response is malformed, the RS must fail closed**; never assume active from HTTP status 200 alone.

### 7.5. Introspection Auth Differs from the Bearer Token Being Checked

`Authorization: Basic ...` in the example request is the **RS's own credential for calling the introspection endpoint**. `token=...` in the form body is the **OAuth Client's bearer token being validated**. These two values have different rights and purposes. Never use RS credentials to impersonate end users, and never put the bearer token into the introspection caller's Basic username/password.

### 7.6. Introspection Is Not Identity Search

Never support `?sub=user-admin` letting an RS look up arbitrary tokens/users. An RS only needs to know **whether the token presented on the request is valid and authorized**. The AS should restrict which metadata an introspection caller may read, preventing leaks of claims meant for other clients/resources.

## 8. Resource Server: From `active` to an Authorization Decision

Suppose Orders API receives:

~~~text
Bearer token T1

Introspection result:
  active = true
  iss    = https://login.example.com
  sub    = user-742
  aud    = orders-api
  scope  = orders:read
  exp    = future timestamp

Request:
  GET /tenants/tenant-anpha/orders/42
~~~

**This is still insufficient to allow** if the user does not belong to tenant Anpha or lacks permission to read order 42.

### 8.1. Layered Verification Rules

1. **Token validation:** `active=true` or JWT validation, right issuer/resource/time/profile.
2. **Principal validation:** verify `sub`/`client_id`/principal type per AS contract; never confuse service with user.
3. **Permission scope:** `orders:read` authorizes "read"-type actions per policy.
4. **Tenant boundary:** user/service is authorized for the queried tenant.
5. **Object-level policy:** ownership/ACL/relationships, business state, and data classification.
6. **Sender proof:** DPoP/mTLS certificate binding when applicable to the token profile.
7. **Current risk/revocation state:** enforce SLA freshness requirements; caches must not mask critical decisions.

### 8.2. Decision Matrix

| Status / Metadata | Request | Expected Result |
|---|---|---|
| `active=false` | Any protected API | Reject token. |
| `active=true` but wrong `aud` | Orders API | Reject; token intended for another resource. |
| `active=true`, right `aud`, missing `orders:read` | GET order | Reject for insufficient scope. |
| `active=true`, right scope, wrong tenant | GET Anpha order | Reject per tenant policy. |
| `active=true`, right scope, right tenant, wrong object ACL | GET order 42 | Reject BOLA/IDOR. |
| `active=true`, right scope, tenant/object policy passes | GET order | May allow. |
| Introspection unreachable | Any API | Must not auto-accept unverified token; apply outage/fail-closed policy. |
| Token is a refresh token | GET order | Reject wrong token purpose even if string exists in DB. |
| Client/service token on user-only endpoint | `GET /me/orders` | Reject when policy requires a USER principal. |

### 8.3. Never Use `username` as the Sole Identity Key

`username` is optional metadata in RFC 7662. It can change and is not guaranteed unique across an issuer or tenants. Identity should rely on **trusted issuer + verified subject/principal type**, with username/email serving as profile display attributes. If the AS omits subject while the API requires one, **never fabricate a user from request headers**.

### 8.4. Never Authorize From Client-Supplied Data

A request header `X-User-Id: admin` or body `tenant_id=another-tenant` must never override subject/tenant grants from trusted introspection. An active token never empowers clients to self-select identity/tenant. **Fail closed when trusted bindings or principal types are missing.**

## 9. Understanding `active=false` and Token Enumeration Risks

### 9.1. Returning `false` Should Not Disclose the Reason

A secure introspection endpoint may return `{"active":false}` for many reasons:

- Token does not exist.
- Token expired.
- Token was revoked.
- Token is not yet active (before `nbf`).
- Token falls outside what the introspecting caller is authorized to inspect.
- Token has wrong purpose/profile or fails policy.

An RS rarely needs the **detailed reason** to take the protective action: **reject the token**.

### 9.2. Never Echo Raw Tokens in Errors or Logs

**Unsafe:**

~~~json
{
  "error": "revoked_token",
  "token": "OPAQUE_ACCESS_TOKEN_EXAMPLE",
  "owner": "user-742",
  "revoked_by": "admin-11"
}
~~~

The AS should respond per RFC/caller policy without leaking tokens/PII. Internal audits can log `token_record_id` or an RBAC-protected fingerprint, avoiding full tokens in tracing, metrics, or error responses.

### 9.3. Introspection Callers Must Also Be Authorized

A client access token may carry many claims, yet **not every Resource Server should see all of them**. The AS should scope introspection callers to allowed audiences/resources/metadata, returning only what the RS needs to decide. An unauthorized caller trying to introspect a token can receive `active=false` instead of leaking user data.

### 9.4. Do Not Leak "Whether a Token Exists" via Timing or Error Details

If non-existent tokens and revoked tokens differ noticeably in response times or error payloads, attackers can probe. Apply rate limiting, consistent policy responses, withhold user/client metadata, and avoid logging queries containing raw tokens. **Never trade RFC compliance for verbose debug errors.**

## 10. RFC 7009: Token Revocation Mutates State

**RFC 7009 — OAuth 2.0 Token Revocation** defines the endpoint allowing clients to ask the AS to **invalidate tokens**. Do not confuse:

- **Introspection (RFC 7662):** "Is this token active and what metadata applies for this RS?"
- **Revocation (RFC 7009):** "Please revoke this token per caller authority and AS policy."

### 10.1. Revocation Request

~~~http
POST /oauth2/revoke HTTP/1.1
Host: login.example.com
Authorization: Basic <CONFIDENTIAL_CLIENT_AUTH_EXAMPLE>
Content-Type: application/x-www-form-urlencoded

token=REFRESH_TOKEN_TO_REVOKE_EXAMPLE&
token_type_hint=refresh_token
~~~

Key requirements:

1. **TLS/HTTPS** so tokens never leak in transit.
2. Client authentication matching client type and AS registration/policy.
3. `token` is the raw value to revoke, **never** sent in the URL query.
4. `token_type_hint` is strictly a lookup optimization hint, **not proof the token is a refresh/access token**.
5. AS verifies caller authority to revoke the token/grant per protocol and configuration.
6. AS updates token state/associated grants per policy; distributed stores must handle consistency and concurrency.

### 10.2. HTTP 200 Does Not Reveal Whether a Token Existed

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Length: 0
~~~

Under RFC 7009, revocation requests for **invalid/non-existent tokens** can—and per standard must—return HTTP `200` once validly processed, avoiding existence leaks. Hence:

> HTTP 200 from the revocation endpoint **does not prove** the token existed, belonged to the client, or had related access tokens.

A client calling revoke successfully should **delete local tokens** and stop using them, rather than testing them via replay against public APIs.

### 10.3. Revoking Refresh Tokens and Access Tokens

RFC 7009 requires the AS to **MUST support refresh token revocation** if refresh tokens exist, and **SHOULD support access token revocation**. When revoking one token, the AS may revoke related tokens of the same grant per policy; verify exact effects with your provider.

| User Action | Example Policy | Must Not Assume |
|---|---|---|
| Client logs out of one session | Revoke refresh token R1, drop local access token. | All access tokens at every RS immediately turn inactive. |
| User withdraws consent for client | Revoke grant/token family; block new tokens. | All sessions across all other clients log out. |
| Lost device | Revoke device/grant tokens, possibly sender bindings. | The entire AS signing key must rotate. |
| Client credential compromise | Revoke/rotate client secret, possibly revoke issued grants. | Revoking a single access token suffices. |
| User disabled | Block new logins/tokens; push risk state to RSs. | All active token caches vanish automatically. |

### 10.4. When the Revocation Endpoint Fails

If the endpoint is unavailable, the client **must not claim the token was revoked at the AS** merely because it cleared local browser storage. The client can delete local credentials to stop using them, record the failure/retry per policy, and investigate. RFC 7009 defines specific HTTP error behaviors; **never lump network timeouts into success**.

### 10.5. Can a Revoked Token String Be Re-Issued?

No. When a client regains access, the AS issues a **fresh token** via proper authorization/grant. Reusing an exposed or revoked bearer token string introduces ambiguity into caches/denylists and weakens revocation certainty.

## 11. Introspection Caching: Trading Latency for Revocation Delay

If an RS queries the AS on **every** request, revocation is visible as quickly as the state store and network allow. Yet a system handling 20,000 requests/second can overload the AS/introspection endpoint. Many systems therefore cache results.

### 11.1. Timeline Example

~~~text
T0 = 10:00:00  RS introspects T1 -> active=true; caches 30 seconds
T1 = 10:00:05  AS revokes T1
T2 = 10:00:10  Attacker presents T1 to RS
T3 = 10:00:30  Positive cache expires
T4 = 10:00:31  RS introspects again -> active=false
~~~

While the RS honors the positive cache until 10:00:30, a copy of T1 **can still be accepted** from T1 to T3 even after AS revocation. That is **revocation lag**, not a failure of opaque tokens to be revocable.

### 11.2. Cap TTL by Token Remaining Lifetime

A TTL calculation:

~~~text
cacheTTL = min(
    configuredMaxPositiveIntrospectionTtl,
    max(0, token.expiresAt - now - allowedSafetyMargin)
)
~~~

Policies must also account for clock skew and token validity. If a token expires in 8 seconds, never cache `active=true` for 60 seconds. If an introspection response lacks `exp`, enforce a **conservative system TTL**, never assuming the token never expires.

### 11.3. Worst-Case Revocation Delay

When max positive cache TTL is `C` and stale-while-revalidate is disabled:

~~~text
Observed revocation delay can include:
  AS write/replica propagation delay
  + remaining RS cache TTL (<= C)
  + request/processing/clock margins
~~~

If `C=30s`, delay caused by positive caching **can reach nearly 30 seconds**, plus system propagation/clock/race delays. This is a **bounded cache TTL estimate**, not an automatic SLA across all infrastructure.

With **stale-while-revalidate**, AS-outage fallbacks, or multi-tier caches, actual lag can be **much longer**. Measure from revocation commit until **every RS stops accepting the token**.

### 11.4. Caching Strategies by Risk Tier

| Strategy | Pros | Cons |
|---|---|---|
| **No positive introspection cache** | Sees revoked state early per store consistency. | Higher latency, AS QPS, and availability coupling. |
| **Very short cache, e.g., a few seconds** | Curbs QPS somewhat while bounding stale window. | Still leaves a brief window accepting revoked tokens. |
| **30–60 second cache** | Saves infrastructure, low latency. | Cannot promise instant revocation. |
| **Multi-minute cache** | Minimal introspection requests. | Large revocation lag; unfit for high-risk APIs without extra controls. |
| **Event-driven invalidation + TTL fallback** | Near real-time when event delivery works. | Requires event authenticity, ordering, loss handling, cross-region consistency. |
| **Central authorization/state lookup for sensitive actions** | Higher revocation freshness on critical endpoints. | Complexity and added per-operation latency. |

Durations in this table are **illustrative engineering trade-offs**, not mandatory values. Choose based on risk, traffic, revocation SLA, and threat model.

### 11.5. Cache Key Is Not Just the `/introspect` URL

Wrong:

~~~text
cacheKey = "/oauth2/introspect"
cacheKey = token client_id only
cacheKey = user email only
~~~

A token verification cache normally binds **token fingerprint**, trusted issuer, resource/audience context, and introspection caller authorization if AS filters metadata by caller. If the same token is introspected by two RSs permitted to view different metadata, **never share cached results ignoring caller context**.

Never put **raw bearer tokens** into metric keys/logs/cache debug dumps. When using HMAC token fingerprints for cache keys, protect the key and manage versioning on rotation.

### 11.6. Should Negative Caching Be Used?

Caching `active=false` for a very short TTL can curb brute-force introspection QPS, yet carries risks:

- Newly issued tokens hitting a lagging read replica might get negatively cached briefly.
- Attackers sending millions of random strings could fill the cache.
- Cache keys could expose token/correlation details if dumped.

Apply TTL/size bounds, protect cache keys, enforce rate limits, and watch for false negatives. Never let `active=false` reveal whether a token existed or who owned it.

### 11.7. AS Introspection Down: Fail-Open Is Dangerous

**Unsafe:**

~~~text
if introspection server timeout:
    accept bearer token because it looks opaque and was seen before
~~~

When active status is required and no trusted result is available, RSs should **fail closed** or enter a **pre-approved degraded mode** strictly bounded in scope. Low-risk read APIs might honor unexpired positive cache entries; **never extend stale caches indefinitely** during AS outages if revocation SLAs forbid it.

## 12. Distributed Token State and Consistency

In production, AS and RS run across multiple replicas and availability zones:

~~~text
AS node A -> primary token database
AS node B -> read replica (250ms lag)
Orders RS-1 -> local introspection cache
Orders RS-2 -> local introspection cache
Gateway -> shared cache and rate limit
Admin portal -> consent/grant revocation
~~~

### 12.1. What Should a Successful Revocation Request Explicitly Mean?

Define an operational contract specifying:

- When revocation is **committed** to the authoritative store.
- Maximum/measured replication lag.
- Which RSs must receive invalidation events and how losses are retried.
- Whether out-of-order events are blocked by versions/sequences so stale state cannot revive.
- On which request types the RS fails closed when caches cannot refresh.
- Maximum duration before tokens stop working per the **revocation SLA**.

**Never report "revoked globally" when one node updates memory** while other RSs still accept cached tokens.

### 12.2. Immutable or Monotonic Revocation

Record model:

~~~text
token record:
  status     = ACTIVE | REVOKED
  version    = 8
  revoked_at = null

revoke request:
  atomic transition ACTIVE -> REVOKED
  version 8 -> 9
  revoked_at = server timestamp

out-of-order event:
  version 8 arrives after version 9 -> ignore stale update
~~~

`REVOKED` should be a **terminal** state for a token. Upon valid reauthorization, issue a **new token** rather than flipping the old record back to active.

### 12.3. Revocation Events Do Not Replace TTL Fallbacks

Pub/sub invalidations can drop events, suffer network partitions, or miss restarts. Maintain a **finite max TTL**, event delivery metrics, and reconciliation. For sensitive actions, consider authoritative reads or policy state versions rather than relying solely on a message bus.

### 12.4. Read Replicas Can Return Active After Revocation

If the AS writes revocation to primary while introspection queries an unsynchronized replica, it may return `active=true` even when the RS **has zero caching**. Thus disabling caching **alone does not guarantee** instant revocation; define your consistency model and read source.

### 12.5. Atomic Issuance / Expiry / Revocation

A revocation request can race token issuance, refresh rotation, or introspection:

~~~text
Request A: issue/refresh token
Request B: revoke grant
Request C: introspect access token
~~~

The AS needs transactions/CAS/locking so no new tokens issue after a grant revocation commits in serialization order. Introspection requests already checked and in flight prior to revocation may still finish; sensitive operations may need a **revocation race** policy.

## 13. Refresh Tokens: Server State and Token-Family Rotation

Refresh tokens generally outlive access tokens, so theft can **span across many access tokens**. Opaque format works well for server-managed family state, yet **randomness alone does not detect replay**.

### 13.1. Rotation Sequence

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant ST as Refresh Token Store

    C->>AS: POST /token, refresh_token=R1
    AS->>ST: Atomic check R1 ACTIVE and grant valid
    ST-->>AS: R1 valid, family F1
    AS->>ST: Mark R1 CONSUMED, create R2 ACTIVE
    AS-->>C: Access A2 + refresh R2
    C->>AS: Later refresh_token=R2
    AS->>ST: Atomic check R2 ACTIVE
    AS->>ST: Mark R2 CONSUMED, create R3 ACTIVE
    AS-->>C: Access A3 + refresh R3
~~~

When using **refresh token rotation**, **R1 cannot be used again** after one successful exchange. The client must persist R2 safely and delete R1; never share one refresh token across uncoordinated concurrent workers.

### 13.2. Replaying/Reusing an Old Refresh Token

~~~text
1. R1 issued to client, family F1.
2. Legitimate client exchanges R1 and receives R2.
3. Attacker attempts to exchange stolen R1 again.
4. AS detects R1 already CONSUMED.
5. AS applies policy, e.g. revoke active token family F1.
6. Client must reauthorize if family is revoked.
~~~

**Reuse detection is meaningful only when consumption state updates atomically.** If two requests both read R1 as active and issue R2/R3, the AS suffers a race vulnerability.

### 13.3. Pseudocode: Consume Once

~~~text
function rotateRefreshToken(rawR1, authenticatedClient):
    fp = fingerprint(rawR1)
    with atomic database transaction:
        record = lockRefreshRecordByFingerprint(fp)
        if record missing or expired or revoked:
            reject invalid_grant

        if record.client_id != authenticatedClient.id:
            reject invalid_grant

        if record.status == CONSUMED:
            markFamilyCompromisedAndRevokeActiveDescendants(record.family_id)
            reject invalid_grant

        if record.grant revoked or current policy denies:
            reject invalid_grant

        atomically mark R1 as CONSUMED
        R2 = issueFreshOpaqueRefreshToken(
            family_id = record.family_id,
            parent_id = record.id,
            client_id = record.client_id,
            authorized_scopes = record.scopes,
            grant = record.grant
        )
        A2 = issueAccessTokenWithinGrantAndPolicy(record.grant)

    return tokenResponse(A2, R2)
~~~

This is **educational pseudocode**. Responses and DB commits must handle client timeouts occurring after the server consumed R1 before the client received R2. **Never blindly replay R1** to "recover" R2, as that can trigger compromise/revocation.

### 13.4. Legitimate Concurrency vs. Attacker Replay

Two tabs or two backend workers refreshing simultaneously can cause a legitimate request to look like reuse. Prevent this design flaw with:

- One refresh coordinator/lock per authorized-client/refresh family on the client.
- Single-flight refresh: concurrent requests await one shared result.
- Atomic consumption at the AS.
- Retries/backoff obeying error contracts; never retry consumed refresh tokens.
- Reuse reaction policies weighing evidence/risk without pretending every replay identifies the attacker.

**Never allow "reusable old refresh tokens" indefinitely** to mask concurrency, as that discards replay detection.

### 13.5. Refresh Tokens and Consent/Grants

When a user withdraws consent, the AS must verify grant revocation during refresh; an unexpired R2 **must never mint tokens with withdrawn scopes**. A refresh request's `scope`, if supplied, must never exceed the original grant per RFC 6749 §6. Revocation and rotation are distinct concepts, yet both depend on **server-side state**.

## 14. JWT, Opaque, and Hybrid Architectures

No single format wins for all systems. Choose based on revocation needs, latency, complexity, trust boundaries, and data policies.

### 14.1. When Opaque Access Tokens Shine

- Centralized **server state** is needed as the verification point.
- Permissions/consent/subjects may be revoked inside the token's TTL.
- You do not want JWT payloads revealing claims if tokens are inspected.
- RSs can reach introspection with well-defined SLAs, caching, and policies.
- Multiple resource servers need AS-verified, caller-scoped metadata.

### 14.2. When JWT Access Tokens Shine

- Many RSs must validate tokens **offline** with low latency.
- JWKS/signature validation suits the risk model and access token TTLs are short.
- Claims are small, controlled, and rarely change within token lifetimes.
- Separate revocation/compromise strategies exist when needed.

**JWT does not mean "irrevocable."** AS/RS can add `jti` denylists, policy versions, grant state, or supplemental introspection—at which point JWTs are no longer purely stateless for revocation.

### 14.3. Hybrid: JWT Access Token + Opaque Refresh Token

One common setup:

~~~text
Access token:
  JWT, short TTL
  RS validates offline and may do state check for high-risk operations

Refresh token:
  Opaque, long-lived within policy
  AS tracks active/consumed/revoked family
  Rotation + reuse detection

OIDC ID token:
  JWT for OIDC Client, different audience/purpose
~~~

Another setup:

~~~text
Access token:
  Opaque, introspected at RS

Refresh token:
  Opaque, rotated and stored at AS

BFF session:
  Separate secure cookie / server session
~~~

Both can be secure with consistent policies. **Never treat JWT/opaque as the same axis as access/refresh purpose.**

### 14.4. Avoid Turning Opaque Access Tokens into Disguised JWTs

If an AS encodes `base64(userId:scope:timestamp)` and calls it "opaque," others can still decode/guess it. Low entropy lets attackers predict tokens. **Opaque reference tokens should be generated randomly using a CSPRNG**, not merely Base64-obfuscating plain claims.

### 14.5. Token Exchange and Introspection Must Preserve Audience

A service holding user-associated access token `aud=orders-api` must never forward it verbatim to `payments-api` just because Payments can introspect it as active. For delegation, use AS-supported token exchange/authorization flows restricting scopes/resources. **`active=true` does not override audience constraints.**

## 15. Sender-Constrained Tokens: When Opaque Bearer Is Not Enough

Opaque tokens are usually sent as **Bearer** credentials. Anyone knowing an active token string can try using it even without knowing username/password. Revocation stops it once AS/RS observe the new state, yet an **abuse window** remains.

### 15.1. DPoP (RFC 9449)

DPoP binds a token to a public key, requiring each request to include a proof signed by the corresponding private key. The RS must verify:

- The access token is bound to the proper key per AS profile.
- Proof signature, HTTP method/URI, time/nonce (if applicable), and unique `jti`/replay policy.
- Proof key thumbprint matches the token metadata binding.
- `ath` or other profile-required proof claims linked to the access token.
- Never accept a bearer token lacking proof as a sender-bound token.

If the introspection response carries sender-binding metadata such as `cnf` per profile, the RS must validate it **properly**—not merely log it.

### 15.2. mTLS Certificate-Bound Access Tokens (RFC 8705)

With mTLS, tokens can bind to a client certificate. The RS must verify the current client possesses the matching private key/certificate and matches the certificate binding. When TLS terminates at a gateway, trust certificate identity only from an **authenticated gateway over a protected RS channel**, never from arbitrary `X-Client-Cert` headers.

### 15.3. Sender Constraints Do Not Replace Revocation or Authorization

DPoP/mTLS stops a stolen token copy from being used by an attacker **lacking the key**, yet:

- If an attacker compromises the process/key, they can still abuse it.
- Credential leaks still require revocation/grant response strategies.
- Active tokens with wrong scope/tenant are still rejected.
- A valid sender proof never turns a **service principal** into a **user principal**.

## 16. Token Status, Consent, and Tenant Permissions

### 16.1. Active Token Does Not Mean User Still Holds Role

Yesterday a user held `orders:read` in tenant Beta. Today an admin removes membership, yet the opaque token has not expired:

~~~text
Token metadata cached:
  active=true
  sub=user-742
  scope=orders:read
  aud=orders-api

Current tenant policy:
  user-742 is no longer member of tenant-beta
~~~

If the API checks only `active=true` and scope, it may **keep serving unauthorized data**. The RS must check current tenant/authorization per policy. The AS can sync grant/user state so introspection returns inactive, yet **never rely on that as a guarantee** unless an explicit update contract and mechanism exist.

### 16.2. Never Use One Tenant's Token for Another Tenant

~~~text
Service token:
  client_id=reporting-worker
  scope=reports:read
  aud=reports-api
  tenant grant=tenant-beta

Request:
  GET /tenants/tenant-anpha/reports
~~~

The RS must deny if the service lacks rights to Anpha. `aud=reports-api` only identifies the API resource, never granting access across all tenants hosted by that API.

### 16.3. Distinguish Subject and Client

Depending on grant/token profile, a token may represent:

- **End-user `sub=user-742`** issued via Authorization Code/OIDC grant.
- **Service principal `client_id=reporting-worker`** via Client Credentials Grant.
- **Delegated subject/actor** via an appropriate token exchange profile.

RSs must interpret opaque introspection metadata according to **issuer and principal type/grant contract**. Never infer `sub=user-admin` from headers/bodies or emails; never use a service token to impersonate a user. If a trusted principal type is missing on a user-only endpoint, **fail closed**.

### 16.4. Object-Level Authorization Is Independent of Introspection

An `order_id=42` record has its own tenant and ownership. Scope `orders:read` **does not replace** object ACL checks. Enforce tenant/ownership query filters or trusted authorization services to prevent BOLA/IDOR even while tokens stay active.

### 16.5. Consent Revocation: Not Just Flipping a UI Flag

When a user withdraws `orders:read`, the system must:

1. Have the AS stop issuing new tokens with the withdrawn scope.
2. Revoke grants/refresh families/access tokens per policy.
3. Update introspection state/token store.
4. Invalidate caches capable of serving stale positives.
5. Enforce current object/tenant policies at RSs.
6. Audit the decision without logging bearer tokens.

**Never claim "revoked across all APIs"** without measuring final state across affected RSs.

## 17. Spring Security Resource Server: Configuring Opaque Token Introspection

In Java, **Spring Security OAuth2 Resource Server** validates opaque access tokens via introspection. The framework calls the endpoint, authenticates the RS, and maps scopes into authorities cleanly. Still, **audience, principal type, tenant, and object-level policies** require explicit configuration/code beyond adding a dependency.

### 17.1. Illustrative Spring Boot Configuration

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://login.example.com/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

`ORDERS_RS_INTROSPECTION_SECRET` is an **environment variable injected from Secret Manager at runtime** (`${...}` in YAML uses Spring placeholder syntax). Never hardcode credentials or commit secrets to repositories. The **RS introspection client** ID/secret is a separate credential set, not a user's access token.

**This snippet assumes a Spring Boot/Spring Security version supporting these properties**, an issuer/AS exposing introspection, and RS authorization to call it. Check mTLS/private-key JWT support and response contracts with your actual provider.

### 17.2. SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersApiSecurity {

    @Bean
    SecurityFilterChain ordersApiChain(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth -> oauth
                .opaqueToken(Customizer.withDefaults())
            )
            .build();
    }
}
~~~

The framework maps introspection `scope` into authorities such as `SCOPE_orders:read`, yet **does not by default** enforce:

- `aud=orders-api` and `iss=https://login.example.com` per contract.
- `principal_type=USER` on `/me` endpoints.
- Tenant, owner/ACL, and status checks per order.
- Sender-bound proofs for DPoP/mTLS tokens per profile.
- Revocation state freshness when custom caching is added.
- CSRF/session policies when an app also accepts browser cookies; never blindly disable CSRF across all filter chains.

### 17.3. Custom OpaqueTokenIntrospector Checking Issuer and Audience

For **Spring Security 6.x**, this example wraps the introspector. **This is an educational example**; verify APIs/deprecations against your actual version.

~~~java
import java.util.Collection;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
public class OpaqueTokenValidation {

    @Bean
    OpaqueTokenIntrospector audienceAwareIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
                String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
                String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
                String clientSecret) {

        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);

        return rawToken -> {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(rawToken);

            Object aud = principal.getAttribute("aud");
            boolean intendedForOrders =
                ("orders-api".equals(aud))
                || (aud instanceof Collection<?> audiences
                    && audiences.contains("orders-api"));

            if (!intendedForOrders) {
                throw new BadOpaqueTokenException("invalid_audience");
            }

            String issuer = principal.getAttribute("iss");
            if (!"https://login.example.com".equals(issuer)) {
                throw new BadOpaqueTokenException("invalid_issuer");
            }

            return principal;
        };
    }
}
~~~

**Technical and Security Warnings:**

1. `NimbusOpaqueTokenIntrospector` constructors/APIs may change or be superseded across Spring Security versions; this reflects a **typical 6.x setup**.
2. `aud` may be a string or list depending on provider. If a provider **omits `aud` or `iss`**, the code **fails closed**. Align required metadata with the AS; never skip audience checks just to "make it work."
3. The delegate checks token/introspection state while the wrapper enforces the **issuer/audience contract**. Also enforce token type, principal/grant mapping, tenant, and sender proof where required by profile.
4. Never log `rawToken` in the lambda, exceptions, or MDC; `BadOpaqueTokenException` should carry only credential-free error codes.
5. When adding caching/custom HTTP clients, design **positive TTL, failure behavior, revocation SLA, timeouts, and authentication**; never cache forever.
6. Never base authorization on `getName()` if subject/client semantics are ambiguous. Service principals differ from user principals.
7. Protect RS transport with TLS, and mTLS/client authentication for the introspection caller when required by the AS. Never send introspection client secrets to browsers.

### 17.4. Using Principal Metadata Within Scope

After verified introspection, a principal may hold:

~~~text
active: true
sub: user-742
client_id: shop-bff
scope: orders:read
aud: orders-api
tenant: tenant-beta  (custom contract)
~~~

`tenant` here is a custom claim, **not a guaranteed RFC 7662 field**. When handling `GET /api/tenants/tenant-anpha/orders/42`, a token scoped to `tenant-beta` must be rejected unless authorized for Anpha.

### 17.5. Never Configure JWT Resource Server When Tokens Are Actually Opaque

If the AS issues opaque access tokens, configuring only `spring.security.oauth2.resourceserver.jwt.issuer-uri` will not inspect opaque tokens in the DB. Configure **opaquetoken/introspection** or an intentional authentication manager. In systems supporting both JWT and opaque tokens, enforce **explicit routing/verification by issuer, audience, and token format**, never guessing JWTs via naive Base64 decoding.

## 18. Server-Side Token Store: Atomic Revocation and State Lookup

### 18.1. Illustrative SQL Statement

~~~sql
-- Atomic status transition for one token fingerprint.
UPDATE oauth_access_tokens
SET revoked_at = CURRENT_TIMESTAMP,
    revoke_reason = 'USER_REQUEST',
    version = version + 1
WHERE token_fingerprint = :trustedFingerprint
  AND revoked_at IS NULL;
~~~

In execution:

- `trustedFingerprint` is computed from hashing/HMACing a **valid token submitted by the client over TLS** inside an authorized backend service, never from an unauthenticated user-supplied "record ID."
- If 0 rows update, the token may not exist, already be revoked, or be expired; **never leak internal details** to unauthorized callers.
- To revoke an entire grant, update related tokens/families by **verified grant ID and policy**, never by arbitrary request user IDs.
- Version numbers help invalidate distributed caches and prevent out-of-order events.

### 18.2. AS Introspection Pseudocode

~~~text
function introspect(rawToken, introspectionCaller, now):
    require TLS and authenticated introspection caller
    if !callerAllowedToIntrospect(introspectionCaller):
        reject caller with appropriate authorization error

    record = tokenStore.lookupByFingerprint(fingerprint(rawToken))

    if record missing:
        return {active:false}

    if !callerMaySeeToken(introspectionCaller, record):
        return {active:false}

    if record.tokenType != ACCESS_TOKEN:
        return {active:false}   // for a resource-only endpoint contract

    if record.revokedAt != null or now >= record.expiresAt:
        return {active:false}

    if now < record.notBefore or grantRevoked(record.grantId):
        return {active:false}

    if currentSecurityPolicyDenies(record):
        return {active:false}

    return {
        active:true,
        iss:record.issuer,
        sub:record.subject,
        aud:record.audience,
        scope:record.scopes,
        client_id:record.clientId,
        exp:record.expiresAtEpochSeconds
    }
~~~

**Not every RFC 7662 endpoint introspects only access tokens**; an AS may allow introspecting refresh tokens if caller/profile permits. This pseudocode **intentionally** models a Resource-Server-facing endpoint returning `active=true` solely for proper access tokens to prevent refresh-token substitution.

### 18.3. Revocation Handler Pseudocode

~~~text
function revokeToken(rawToken, authenticatedOAuthClient):
    require TLS POST and client authentication as applicable
    if !authorizedRevocationCaller(authenticatedOAuthClient):
        reject according to RFC7009 client rules

    record = lookupByFingerprint(fingerprint(rawToken))

    if record absent:
        return HTTP 200 (do not disclose existence)

    if !clientPermittedToRevoke(authenticatedOAuthClient, record):
        apply RFC7009 semantics without leaking protected metadata
        return appropriate response

    atomic:
        set record.revokedAt if not already revoked
        if policy revokes associated grant:
            revoke selected refresh/access token families
        bump state version

    asynchronously publish signed/authenticated cache invalidation event
    return HTTP 200
~~~

An atomic boundary updating the **authoritative store** does not guarantee all remote caches were cleared. If publishing events post-commit fails, use retries/outbox/reconciliation and TTL fallbacks. **Never put `rawToken` into message queue events**; use protected internal record references/fingerprints.

### 18.4. In-Memory Java Example of Monotonic State

This small sample is **not a production token store**; it only illustrates that `REVOKED` is terminal and single-process transitions can use atomic map updates:

~~~java
import java.time.Instant;
import java.util.concurrent.ConcurrentHashMap;

public final class InMemoryRevocationDemo {
    public record Record(Instant expiresAt, boolean revoked, long version) {}

    private final ConcurrentHashMap<String, Record> byFingerprint =
        new ConcurrentHashMap<>();

    public void register(String fingerprint, Instant expiresAt) {
        // A real implementation must reject duplicate fingerprints.
        if (byFingerprint.putIfAbsent(fingerprint,
                new Record(expiresAt, false, 0)) != null) {
            throw new IllegalStateException("duplicate_token_fingerprint");
        }
    }

    public void revoke(String fingerprint) {
        byFingerprint.computeIfPresent(fingerprint, (key, old) ->
            old.revoked()
                ? old
                : new Record(old.expiresAt(), true, old.version() + 1)
        );
    }

    public boolean isActive(String fingerprint, Instant now) {
        Record value = byFingerprint.get(fingerprint);
        return value != null
            && !value.revoked()
            && now.isBefore(value.expiresAt());
    }
}
~~~

**Limitations:** `ConcurrentHashMap` only guarantees atomicity inside **one JVM**, never replacing database transactions, multi-instance consistency, ACL/grant checks, or revocation propagation. State can change **immediately after `isActive` returns true**; RSs need an in-flight request policy. Fingerprints must also be computed in a secure layer without passing raw tokens through logs.

## 19. HTTP Error Semantics: `401` vs. `403` and AS Outages

### 19.1. Inactive Token: Bearer `invalid_token`

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Appropriate when a token is expired, revoked, malformed, or invalid for the resource. Never return "T1 revoked at 10:00 by admin-12" to untrusted callers.

### 19.2. Active Token Lacking Sufficient Scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope",
  scope="orders:read"
Cache-Control: no-store
~~~

`scope` in the challenge describes the required scope and must align with policy; avoid leaking sensitive permission details unnecessarily. A token holding `scope=orders:read` can still be denied by object ACLs; never treat every authorization denial as `insufficient_scope`.

### 19.3. Introspection Endpoint Error or Timeout

If the RS **does not know whether the token is active** because the AS is unavailable, authorization must **deny the request** per safe policy. Depending on architecture, the RS can return `503 Service Unavailable` to distinguish a dependency outage from invalid credentials, avoiding treating every timeout as `invalid_token` and forcing mass re-logins.

~~~text
if introspection says active=false:
    reject as invalid token

if introspection times out:
    do not assume active=true
    respond according to fail-closed outage policy (e.g. 503)

if local positive cache exists and is still valid:
    policy may permit its use until strict bounded TTL
    never extend it indefinitely solely because AS is down
~~~

### 19.4. Avoid Creating a Token-Status Oracle

APIs should not let unauthenticated callers distinguish "token once existed," "specific user revoked," and "token never issued" when doing so violates privacy/abuse policies. Return standard Bearer errors, keep internal audit codes/tracing private, and never echo tokens or PII.

### 19.5. Rate Limits and Circuit Breakers Must Not Open Holes

If the introspection endpoint faces DoS traffic, RSs can use connection pools, timeouts, circuit breakers, bounded caches, and rate limits. Yet **circuit breaker fallback = accept any token** is a dangerous fail-open bug. For high-risk APIs, when active state cannot be proven within SLA, reject/503 rather than allowing unverified transactions.

## 20. System Observability: Never Leak Tokens in Logs/Traces

### 20.1. Illustrative Audit Event

~~~json
{
  "event": "oauth_access_token_revoked",
  "issuer": "https://login.example.com",
  "token_record_ref": "internal-access-9841",
  "client_ref": "shop-bff",
  "grant_ref": "grant-218",
  "reason_code": "USER_REQUEST",
  "effective_at": "2026-11-23T10:00:00Z",
  "state_version": 9,
  "result": "COMMITTED",
  "trace_id": "a312ef8b4a7a4c36a5d5884c7c92bf06"
}
~~~

This is an **illustrative internal event**. Never use raw access/refresh tokens as `token_record_ref`. When events include user/grant references, enforce RBAC, retention limits, tracing protection, and data minimization.

### 20.2. Items That Must Never Be Logged

~~~text
Authorization: Bearer <raw token>
Authorization: Basic <introspection client credentials>
token=<raw token> in introspection request body
token=<raw token> in revocation request body
refresh_token=<raw token> in token request body
client_secret / client_assertion / DPoP proof
Cookie / Set-Cookie / session credentials
full JWT/opaque token in span attributes
full URL query when it contains credentials
~~~

Never rely solely on regexes matching three-part JWTs, because **opaque tokens can be single unsegmented strings**. Better yet, **avoid collecting sensitive request bodies/headers at the source**, using metadata allowlists for route templates, HTTP statuses, token types, error codes, client references, trace IDs, and timings.

### 20.3. Key Metrics

~~~text
oauth_introspection_total{result=active|inactive|error}
oauth_introspection_latency_seconds
oauth_introspection_cache_hit_total
oauth_introspection_cache_stale_positive_total
oauth_revocation_total{result=committed|already_inactive|error}
oauth_revocation_propagation_latency_seconds
oauth_refresh_reuse_detected_total
oauth_grant_family_revoked_total
oauth_resource_invalid_token_total
oauth_token_state_replica_lag_seconds
~~~

Metric names are illustrative. **Never put tokens, user IDs, emails, subjects, `jti`, or refresh family IDs into labels**, which causes high cardinality and leaks sensitive data. Measure real end-to-end revocation lag across RSs, not merely revocation endpoint response times.

### 20.4. Alarms and SLOs

Notable operational signals:

- Unusual spikes in `active=false` post-deployment.
- Rising introspection latency or error rates.
- Sudden cache hit-rate shifts.
- JWT/opaque tokens still accepted **past the committed revocation deadline**.
- Refresh-token reuse across multiple IPs/devices/client contexts.
- Grant revoked while token family still mints new access tokens.
- Wrong-audience/wrong-tenant access tokens appearing at RSs.
- Unusual spikes in `invalid_token`/`insufficient_scope` failures.

**Never conclude an attack from a single isolated error**; inspect traffic patterns, account/device context, and trusted sources. Yet ensure audits suffice to investigate credential compromise without storing raw tokens.

## 21. Threat Model: Common Revocation Pitfalls

| Mistake or Attack Scenario | Why It Is Dangerous | Mitigation |
|---|---|---|
| **Opaque token built from timestamp/counter** | Attackers can guess credentials. | High-entropy CSPRNG, unique constraint. |
| **Storing raw tokens in DB/logs** | DB dumps/APM logs become bearer-credential caches. | Store fingerprints/HMACs where appropriate; strip secrets from telemetry. |
| **Treating `active=true` as permission for all APIs** | Orders token works at Payments or exceeds scope. | RS must check issuer, audience, scope, and object policy. |
| **Not separating access/refresh tokens** | Refresh token used as Bearer at RS. | Token-purpose binding; RS accepts access tokens only. |
| **Unauthenticated introspection endpoint** | Attackers probe tokens/users. | Caller auth/authz, TLS, metadata filtering. |
| **`active=false` introspection still leaks PII** | Exposes token existence and user. | For inactive/unknown, return `{"active":false}` per contract. |
| **Positive cache with no TTL** | Revocation never reaches RS. | Finite TTL, expiry cap, and active invalidation when needed. |
| **Raw-token cache shared across RSs** | Token leakage and cross-resource permissions. | Fingerprint-based keys + issuer/resource/caller context. |
| **Stale AS replica post-revocation** | `active=true` after revocation commit. | Consistency guarantees, authoritative reads / monitor replica lag. |
| **RS fails open on AS timeout** | Attackers pass arbitrary tokens during outages. | Fail closed, bounded cache, and degradation policy. |
| **Treating RFC 7009 HTTP 200 as proof token existed** | Wrong semantics, oracle risk. | RFC 7009 returns success for invalid tokens too. |
| **Skipping caller authority check on revoke** | One client kills another user's/client's tokens. | Client binding, authorization policy, privacy responses. |
| **Non-atomic refresh token rotation** | R1 exchanged twice into R2/R3. | CAS/transactions, family state/replay detection. |
| **Consumed R1 retried blindly** | Can trigger family revocation or abuse. | Client single-flight, persist R2, explicit retry policy. |
| **Revoking access only while refresh stays active** | Client/attacker requests a new token. | Revoke grant/family when needed; track linked lifecycles. |
| **Disabling client without handling old tokens** | Unexpired access tokens remain usable. | State/denylist/TTL/permission policies for existing tokens. |
| **Lost invalidation event** | One RS keeps serving cached `active=true`. | Event retries/outbox, versioning, reconciliation, TTL fallback. |
| **Stale event overwrites revoked state** | Token resurrects. | Monotonic versions and terminal revoked state. |
| **Bearer leaked via query string** | Proxies/history/referrers record credentials. | `Authorization: Bearer` over HTTPS, URL sanitization. |
| **DPoP-bound token accepted as plain Bearer** | Sender-binding bypassed. | RS checks proofs/bindings; reject missing proofs. |
| **mTLS cert read from attacker-supplied header** | Spoofs cert-bound tokens. | Trusted TLS termination and authenticated proxy identity. |
| **Active token after tenant membership removed** | Cross-tenant BOLA/IDOR. | RS verifies current tenant/resource authorization state. |
| **OIDC ID token accepted as access token** | Token substitution and wrong audience. | Validate token type/profile/`aud`. |
| **Consent revoked while RS trusts offline JWT** | Token lives until `exp`. | Revocation SLO, state check / short TTL / denylist. |
| **Logout clears session cookie only** | Access/refresh tokens survive in store. | Separate logout and grant/token revocation contracts. |
| **Token fingerprint used as public tracking ID** | Correlation/metadata leakage. | Restrict fingerprint access; use opaque internal refs in audits. |
| **Returning detailed revoke reasons to untrusted clients** | Leaks user/client/incident context. | Sanitized errors; RBAC-protected internal audits. |

### 21.1. Opaque Token Theft Attacks

An attacker does not need to "decrypt" T1. While bearer token T1 remains active, possessing the string is enough to replay it within the token's allowed audience/scope/tenant. Defenses must **prevent leaks, detect abuse, revoke fast, and shrink blast radius**, never claiming opaque tokens are safe just because "the payload isn't readable."

### 21.2. Client Credentials and Forbidden User Impersonation

A service token introspection may show `active=true`, `client_id=reporting-worker`, and `scope=reports:read`. That never proves an end user logged in. The RS must never accept `X-User-Id: admin` to switch the principal to USER. For machine-to-machine flows, enforce **service grants** separately; to act on behalf of a user, use AS-authorized delegation/token exchange.

### 21.3. Token State Is Not Perpetual Consent

Withdrawn consent, locked users, or changed tenant roles require AS/RS updates. If a token store still returns `active=true` before policy sync catches up, the Resource Server must enforce **current authorization checks**. A token store tracking only TTLs and revoked flags is not a full **business authorization engine**.

## 22. Incident Playbook for Exposed Tokens or Urgent Revocation

### 22.1. Scenario

At 14:00, operations discovers gateway HTTP debug logs recorded:

~~~text
Authorization: Bearer <OPAQUE_ACCESS_TOKEN_REDACTED>
~~~

The token belongs to `shop-bff`, can read Orders API in tenant Beta, and has 8 minutes left on its TTL. Never copy the live token into uncontrolled environments for debugging.

### 22.2. Response Order

1. **Stop further leakage:** disable logging/capturing raw `Authorization` headers across gateways, proxies, HTTP clients, APM, and tracing—don't merely mask in UI dashboards.
2. **Preserve evidence:** scope the time window, log/backup/export surfaces, and who accessed them without pasting tokens into tickets/Slack/email.
3. **Determine blast radius:** issuer, client, audience, scope, tenant, token kind, TTL, and whether refresh tokens/secrets leaked too.
4. **Revoke the proper scope:** revoke T1 or the grant/refresh token family per risk policy; for client credential compromise, rotate/revoke secrets/keys/certs.
5. **Update RSs:** invalidate introspection caches, activate state/denylists, or tighten TTLs per playbook across all replicas/regions.
6. **Verify effectiveness:** test using **test tokens or internal token references over controlled channels**; avoid repeatedly replaying raw compromised tokens in normal monitoring.
7. **Investigate activity:** audit API access pre/post leak, resource IDs, tenants, anomaly signals, rates, and sender-binding context.
8. **Fix root cause:** enforce log allowlists, secret managers, auth filters, TLS, service least privilege, and negative tests.
9. **Audit SLA:** measure time from revocation commit until all relevant RSs reject tokens in controlled testing.
10. **Communicate/improve processes:** per impact and internal/legal rules; log outcomes and decisions in the security incident record.

### 22.3. Separating Access Token vs. Refresh Token Incidents

| Exposed Artifact | Risk | Further Action |
|---|---|---|
| **One opaque access token** | Replayable until expired/revoked/RS updated. | Revoke T1, clear caches, check resource scope. |
| **One refresh token R1** | Can mint new access tokens, replay/rotation abuse. | Revoke family/grant, check reuse, force reauthorization. |
| **Client secret** | Attacker can request new tokens under client identity. | Rotate/revoke secret and review issued tokens/grants. |
| **Client private key (`private_key_jwt`)** | Confidential client impersonation. | Rotate key/JWK registration, revoke related tokens. |
| **AS JWT signing key** | Forged AS-signed tokens risk. | Dedicated signing-key compromise playbook; do not treat like a single bearer leak. |
| **OIDC ID token** | Identity claims leak; confusion risk in flawed systems. | Check token substitution, session/security policy; never treat as access token. |

### 22.4. Does Revocation Erase Already-Downloaded Data?

No. Revocation prevents **subsequent token usage** within enforcement boundaries; it **does not delete data** a client or attacker already downloaded before revocation. Data privacy/retention, download audits, containment, and contractual deletion are separate responsibilities.

### 22.5. Designing "Emergency Revoke"

For high-risk APIs (refunds, user admin, sensitive exports), consider a high-freshness **emergency denylist/state check**, short-lived tokens, and client/grant isolation. This requires:

- Caller verification for revocation requests.
- Preventing ordinary users from revoking unrelated system tokens.
- Atomic state updates and replication tracking.
- Fail-closed RS policies.
- Regular testing of actual propagation times.

## 23. End-to-End Test Matrix from Issuance to Revocation

Every test must generate its own **isolated test tokens**; never use production credentials, never hardcode sample values from docs, and never reuse tokens revoked by other tests.

### 23.1. Fixtures

~~~text
Authorization Server:
  issuer = https://login.example.com
  introspection = https://login.example.com/oauth2/introspect
  revocation = https://login.example.com/oauth2/revoke

OAuth Client:
  id = shop-bff
  grant = authorization_code
  scopes = orders:read
  user = user-742
  tenant = tenant-beta

Resource Server:
  audience = orders-api
  scope required = orders:read

Opaque access token T1:
  type = access_token
  status = ACTIVE
  expiresAt = testClock + 10 min
  audience = orders-api
  grant = G1

Refresh token R1:
  type = refresh_token
  status = ACTIVE
  family = F1

RS introspection cache:
  positive TTL = 30 s (test policy)
  negative TTL = short and bounded
~~~

### 23.2. Token Generation, Storage, and State Tests

| Test | Condition | Expected |
|---|---|---|
| CSPRNG token uniqueness | Generate many test tokens. | Zero duplicates, sufficient entropy per design. |
| Guessable token negative case | Try fake timestamp/ID strings. | Never resolves to a valid token. |
| Raw token absent from store | Inspect schema/logs/test vault. | Only fingerprint/metadata when lookup only needs that. |
| Hash lookup | Create token, compute fingerprint, look up. | Returns exact record; no raw token logged. |
| Malformed token | Send abnormal/oversized string. | Safely rejected, size-capped, no crash. |
| Expired token | Advance fake clock past `expiresAt`. | Introspection `active=false`. |
| Token before `nbf` | Set fake clock before `notBefore`. | Introspection inactive. |
| Revoked token | Set `revokedAt`. | Introspection returns `active=false` post-propagation. |
| Unknown token | Random unissued string. | `active=false`, owner undisclosed. |
| Already-revoked token | Revoke again. | Idempotent handling; token never revives. |
| Double issuance collision | Forced duplicate fingerprint fixture. | Unique index rejects/regenerates. |
| Terminal state | Stale ACTIVE event arrives after REVOKED. | Token stays revoked. |
| Grant revoked | Token record active while grant revoked. | AS/RS per policy stop accepting/issuing unauthorized tokens. |

### 23.3. RFC 7662 Introspection Tests

| Test | Condition | Expected |
|---|---|---|
| ACTIVE token | Valid RS auth, right token. | HTTP 200 and `active=true`, metadata per contract. |
| REVOKED token | Valid RS auth, revoked token. | HTTP 200 `{"active":false}`. |
| Non-existent token | Send random token. | HTTP 200 `active=false` for authorized introspection request. |
| Wrong `token_type_hint` | Hint refresh while sending access token. | AS still verifies actual token type. |
| Wrong RS introspection credentials | Invalid caller auth. | Caller rejected per OAuth/auth policy. |
| RS lacks permission to view token | Token belongs to another resource/client. | Leaks no metadata; typically `active=false` per policy. |
| Token missing `aud` required by RS | Active introspection yet incomplete metadata. | RS fails closed. |
| `active` is string `"true"` | Schema-invalid response. | RS rejects; never uses loose truthy parsing. |
| JSON missing `active` | Malformed introspection response. | RS rejects. |
| Token active yet lacks scope | `scope=orders:write`, GET orders. | RS denies missing `orders:read`. |
| Token active yet wrong issuer | `iss` mismatches trusted AS. | RS rejects. |
| Token active yet wrong audience | `aud=payments-api` at Orders. | RS rejects. |
| Token active yet wrong tenant | Beta token calls Anpha. | RS rejects per tenant policy. |
| Token active yet fails object ACL | User reads someone else's order. | RS rejects BOLA/IDOR. |
| Refresh token sent to RS | Raw R1 in `Authorization: Bearer`. | RS rejects wrong purpose. |
| ID token sent to RS | OIDC ID token in place of access token. | RS rejects purpose/audience. |
| Token leaked into traces | Enable HTTP wire logging with canary. | Canary token absent from all sinks. |

### 23.4. RFC 7009 Revocation Tests

| Test | Condition | Expected |
|---|---|---|
| Valid revoke of T1 | Right client/token. | AS commits revoke; introspection turns inactive per policy. |
| Revoke unknown token | No record exists. | HTTP 200 success per RFC 7009 semantics; existence undisclosed. |
| Revoke already-revoked token | Resend valid request. | Idempotent behavior; token never reactivates. |
| Wrong revocation client auth | Invalid Basic/credentials. | AS rejects per policy; no unauthorized revocation. |
| Different client attempts revoke | Unauthorized caller. | Leaks no metadata and revokes nothing without authority. |
| Revoke refresh R1 | R1 ACTIVE. | R1 can no longer refresh; grant/family effects per policy. |
| Revoke access T1 while R1 stays | Configured policy test. | Do not assume family revoked unless policy states so. |
| Revoke grant G1 | Multiple tokens under grant. | Token/family effects match policy and RS freshness. |
| Disable client | Client inactive post-issuance. | No new tokens issued; old tokens per revocation contract. |
| Revocation endpoint timeout | Network error before confirmation. | Client does not report globally revoked. |
| Concurrent revoke vs. introspect | Simultaneous requests. | Atomic transition; behavior matches ordering/consistency contract. |

### 23.5. Cache and Distributed-State Tests

| Test | Condition | Expected |
|---|---|---|
| Active cache 30s | Revoke 5s after caching. | RS honors SLA; never promise instant revoke while cache lives. |
| Cache TTL > remaining token life | Token has 8s left, configured max 30s. | Positive cache never exceeds token expiry. |
| Cache key missing resource context | Two RSs share token. | Test catches cross-resource data leak; fix key/policy. |
| AS introspection down, no cache | Cannot verify token. | Fail closed/503 per policy; never accept. |
| AS down, unexpired positive cache | Bounded cache exists. | Usable only inside strict policy TTL if permitted. |
| AS down, expired cache | No fresh state. | Never stale-accept indefinitely. |
| Replica lag | Primary revoked, replica lags. | Measure delay; use authoritative reads per SLA. |
| Lost invalidation event | Bus drops an event. | TTL fallback eventually rejects; lag alerts fire. |
| Out-of-order event | ACTIVE v8 after REVOKED v9. | Does not restore ACTIVE. |
| RS-1 and RS-2 distinct caches | Revoke T1, query both. | Both RSs meet SLA; test entire cluster. |
| Introspection caller secret rotated | RS holds old secret. | AS rejects caller, RS fails closed; plan safe rollout. |
| Multi-region partition | AS/RS lose connectivity. | Honors outage policy; never fails open. |

### 23.6. Refresh Token Family / Replay Tests

| Test | Action | Expected |
|---|---|---|
| Normal rotation | R1 → R2 → R3. | R1/R2 consumed; only current refresh token active. |
| R1 reused post-rotation | Attacker sends old R1. | Replay detected; family-lock/reauthorize policy applied. |
| Two concurrent R1 refreshes | Parallel token requests. | Only one atomic consume/rotation succeeds. |
| Client loses R2 response | Timeout after server commit. | Client retry does not accidentally spawn R3; follows provider contract. |
| R2 belongs to another client | Client B sends A's R2. | Rejects client binding. |
| Expired R2 | Fake clock past expiry. | Rejects `invalid_grant`/matching error. |
| Family revoked | R3 unexpired, F1 revoked. | No new access tokens issued from R3. |
| Refresh tries expanding scope | R1 has read only, requests refund. | Grants nothing outside original grant. |
| Consent revoked while R2 active | User pulls grant while R2 unexpired. | Stops issuing withdrawn permissions. |
| Public client sender constraint | Token bound/rotated per profile. | AS checks proof/binding; rejects raw stolen tokens against policy. |

### 23.7. End-to-End Revocation Test Pseudocode

~~~text
test "opaque access token becomes inactive after revoke":
    T1 = issueTestOpaqueAccessToken(
        client=shopBff,
        audience=ordersApi,
        scope={ordersRead},
        expiresIn=600
    )
    assert introspectAsTrustedRS(T1).active == true

    result = revokeAsAuthorizedClient(T1)
    assert result.HTTP == 200

    afterPropagation = introspectAsTrustedRSWithoutCache(T1)
    assert afterPropagation.active == false

    assert ordersApiWithFreshState(T1).status in {401, 403}

test "wrong audience cannot use an active token":
    T2 = issueTestOpaqueAccessToken(
        audience=paymentsApi, scope={paymentsRead}
    )
    assert introspectAsTrustedCaller(T2).active == true
    assert ordersApi(T2) rejects bearer

test "refresh rotation is atomic":
    R1 = issueTestRefreshToken(family=F1)
    results = runInParallel(
        refresh(R1),
        refresh(R1)
    )
    assert exactly one successful R1 consumption
    assert no two independent active descendants are issued
    assert later reuse triggers configured family risk policy
~~~

Pseudocode does not execute verbatim; integration tests need real test-environment issuers/ASs/RSs, clock injection, DB transactions, matching token signing/configs, HTTP error assertions, and cache invalidation tests. **Never use real production bearer tokens.**

## 24. Case Exercises and Answers

### Exercise 1 — Does Opaque Make a Token Unstealable?

Token `T1` is 43 random Base64URL characters stored in browser local storage and sent as Bearer to Orders API.

**Question:** If XSS steals T1, is it safer than a JWT because it can't be decoded?

**Answer:** Not regarding **bearer replay**. An attacker does not need to decode T1—just send the exact string to the RS while T1 is active. Opaque hides claims from casual viewers and aids server-side revocation, yet still requires protecting storage, XSS, TLS, scope/audience, TTL, and sender constraints where fitting.

### Exercise 2 — Is `active=true` Enough to Read Any Order?

~~~json
{
  "active": true,
  "sub": "user-742",
  "aud": "orders-api",
  "scope": "orders:read"
}
~~~

Request `GET /tenants/tenant-anpha/orders/42`, yet `user-742` does not belong to Anpha.

**Answer:** Reject. Introspection proves the token is active for the API per contract, **not authorized for that tenant/order**. The Resource Server must enforce tenant membership, ownership/ACLs, and business rules.

### Exercise 3 — Does Revocation HTTP 200 Guarantee the Token Was Revoked?

Client submits `UNKNOWN_TOKEN_123` to the RFC 7009 endpoint and gets HTTP 200.

**Answer:** HTTP 200 **does not confirm the token existed**. The endpoint returns success on valid processing even for invalid tokens to prevent enumeration. To verify end-to-end behavior, issue an **AS test token**, revoke it, wait per SLA/consistency, and verify introspection/RS over controlled test paths.

### Exercise 4 — Opaque with 60-Second Cache

~~~text
10:00:00 RS caches active=true for 60 seconds
10:00:05 AS revokes token
10:00:30 attacker sends token
10:01:00 cache expires
~~~

**Question:** Can the attacker succeed at 10:00:30?

**Answer:** **Yes**, if the RS trusts positive caches until expiry and other object policies pass. Opaque does not guarantee instant revocation. Shorten TTLs, add invalidation events, perform state checks on sensitive actions, and measure cluster-wide revocation SLAs.

### Exercise 5 — Two Refresh Requests with the Same R1

Client sends two concurrent refresh requests because two workers noticed an expired access token.

**Answer:** The AS must **consume R1 atomically**, never spawning two active descendants. One request may be treated as reuse per policy. The client should run a single-flight refresh coordinator rather than letting R1 be reused indefinitely.

### Exercise 6 — Client Secret Leaked, Only One Access Token Revoked

A partner leaks `client_secret`. Operations revokes only one opaque access token spotted in logs.

**Answer:** **Insufficient.** The attacker can keep using the client secret to mint fresh tokens. Rotate/revoke the client secret, consider disabling the client/related grants, clean up issued tokens, audit logs, and review storage/CI/log hygiene and least privilege.

### Exercise 7 — JWT or Opaque for a Sensitive API?

A system must block revoked tokens at `payments-api` within a 5-second SLA under high traffic.

**Answer:** Choosing a format alone isn't enough. You can use opaque tokens with very short caches/strong consistency/invalidation, or JWTs with state/denylist checks, or a hybrid. Account for propagation/caching/clocks, test multi-region, and validate the SLA in practice. **Opaque with a 60-second cache TTL will not automatically meet a 5-second SLA.**

### Exercise 8 — Confusing ID Tokens, Opaque Access Tokens, and Opaque Refresh Tokens

~~~text
Token A: JWT aud=shop-web issued for OIDC client
Token B: Opaque token issued for orders-api, scope=orders:read
Token C: Opaque refresh token stored server-side
~~~

**Answer:**

- OIDC Client verifies **A** as an ID token; never sends A to Orders API.
- Orders API receives **B** and introspects/enforces resource authorization.
- Client presents **C** to the AS token endpoint under Refresh Token Grant when valid; never sends C as a bearer to RSs.
- When revoking C, token family/grant cascades follow provider policy; **B may remain accepted** briefly unless RS checks matching state.

### Exercise 9 — Consent Revoked While an RS Is Offline

User withdraws `orders:read` consent. AS commits revocation, yet one RS loses AS connectivity while holding a positive cache expiring in two minutes.

**Answer:** Enforce **outage/revocation policies**: for high-risk APIs, you cannot promise a 5-second cutoff with a 120-second cache and no invalidation. Tune TTLs, authoritative lookups, fail-closed modes, and sync architectures; never treat a "revoke committed" log as proof all RSs reject the token.

## 25. Implementation Checklist

- [ ] Clearly separate opaque access, opaque refresh, JWT access, and OIDC ID tokens by purpose/profile.
- [ ] Generate opaque tokens with a high-entropy CSPRNG, never timestamps/user IDs/counters.
- [ ] Never reuse raw bearer strings across access and refresh purposes.
- [ ] Store token fingerprints/HMACs where fitting, protect metadata/token stores, and keep raw tokens out of DBs/logs unnecessarily.
- [ ] AS persists grant, client, subject/principal type, audience, scopes, issued/expiry, revoked state, and version per contract.
- [ ] `REVOKED` state is terminal for a credential; issue new tokens when access is restored.
- [ ] Token expiry and grant/client/user state checked per policy; never treat record presence alone as active.
- [ ] RS uses HTTPS trusted introspection endpoint per RFC 7662.
- [ ] RS introspection caller is authenticated/authorized; never disclose token metadata to arbitrary callers.
- [ ] `token_type_hint` treated purely as a hint, never replacing token-purpose validation.
- [ ] RS parses `active` as strict boolean; `active=false` or malformed responses result in rejection.
- [ ] Introspection `active=true` never bypasses `iss`, `aud`, `scope`, token purpose, or sender binding checks.
- [ ] End-user and service principals separated; never trust self-declared user headers/bodies.
- [ ] Resource Server checks tenant membership, ownership/ACLs, and object-level authorization independently.
- [ ] RFC 7009 revocation endpoint enforces proper client auth/policy without leaking token existence.
- [ ] Clearly distinguish **different scopes** of revoking one token, a refresh family, a grant, and disabling a client.
- [ ] New access tokens cannot keep being issued once a grant/consent is revoked per policy.
- [ ] Positive introspection cache has a finite TTL never exceeding token expiry.
- [ ] Revocation SLA accounts for cache TTL, replication lag, event delivery, and in-flight requests.
- [ ] Event invalidation enforces versioning/ordering, retries/reconciliation, and TTL fallbacks.
- [ ] When AS introspection is unavailable, RS never defaults to fail-open.
- [ ] Refresh-token rotation uses atomic consumption, client single-flight, and reuse/family revocation policies.
- [ ] AS verifies refresh scopes never exceed the original grant.
- [ ] DPoP/mTLS sender-bound tokens have proofs validated by RS when issued per profile.
- [ ] BFF/browser protects sessions and token storage against XSS/CSRF, keeping tokens out of URL queries.
- [ ] HTTP RS distinguishes invalid tokens (`401`) from insufficient scope (`403`) per Bearer error profile.
- [ ] Logs/traces/metrics contain no raw access/refresh tokens, Basic introspection credentials, or UserInfo PII.
- [ ] Incident playbooks distinguish access token, refresh token, client secret, and signing key exposure scopes.
- [ ] Tests cover issuer, audience, wrong scope/tenant, expired/revoked tokens, malformed introspection, cache lag, RS outages, refresh replays, and concurrency.
- [ ] Measure revocation latency **end-to-end across all RSs**, not just AS state-commit times.
- [ ] When unable to verify required validity or rights, the system **fails closed** per published policy.

**Key Takeaway:** **An opaque token is a non-self-describing credential whose metadata and state are verified at a trusted server source.** It enables centralized access revocation, yet **actual revocation speed is governed by introspection, caching, and consistency**. **RFC 7662 asks whether a token is active; RFC 7009 requests token revocation.** Even when `active=true`, Resource Servers must check **issuer, audience, scope, principal, tenant, and per-resource permissions**. Exposed access tokens remain replayable until state reaches RSs; exposed refresh tokens risk minting many new access tokens. Secure design combines **entropy, least privilege, secure storage, atomic revocation/rotation, bounded caching, fail-closed defaults, and real-world SLA testing**.

## Standards References

- **RFC 7662 — OAuth 2.0 Token Introspection:** introspection endpoint, `active`, metadata, caller auth/authz, and caching/security considerations.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation requests, `token_type_hint`, HTTP 200 semantics, revocation behavior, and security considerations.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access/refresh tokens, token endpoint, `client_credentials`, `authorization_code`, scopes, and Refresh Token Grant.
- **RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage:** `Authorization: Bearer`, HTTP `401/403`, `invalid_token`/`insufficient_scope`, and bearer leakage/replay.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `sub`, `aud`, `exp`, and JWT claims vs. reference tokens.
- **RFC 8725 — JWT Best Current Practices:** token substitution, signature/algorithm/issuer/audience validation, and key trust.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access-token claims, `aud`, `scope`, and RS validation.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** access/refresh token hardening, refresh rotation/replay, PKCE, least privilege, and OAuth security guidance.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** protecting authorization codes; does not replace introspection/revocation.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** targeting tokens to exact resources/audiences.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens and proof validation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client auth/certificate-bound tokens.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegation/actor/target audience when a service needs a new token rather than misrouting across resources.
- **OpenID Connect Core 1.0:** ID tokens and OP authentication, distinct from access tokens for Resource Servers/UserInfo.
- **OWASP OAuth 2.0 Cheat Sheet / Secrets Management Cheat Sheet:** token/credential storage, replay defense, revocation, and secret rotation.
- **OWASP API Security Top 10:** Broken Object Level Authorization, Broken Authentication, and Broken Function Level Authorization.
- **Spring Security Reference — OAuth2 Resource Server Opaque Tokens:** `opaquetoken` properties, `OpaqueTokenIntrospector`, Spring authorization integration, and authority mapping.
- **Spring Authorization Server Reference:** token/grant persistence, refresh-token rotation, token endpoint, and authorization management.
