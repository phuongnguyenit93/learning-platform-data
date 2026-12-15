# Active and Inactive Responses

In **OAuth 2.0 Token Introspection (RFC 7662)**, a **Resource Server (RS)** sends a token to an **Authorization Server (AS)** via the introspection endpoint to ask whether that token is **currently active** and, if permitted, receive metadata to inform the API access decision. The returned result is JSON containing a **boolean `active` field**: `true` or `false`.

These two outcomes look simple, yet are easily misunderstood. **`active: true` does not mean every API must accept the token**; **`active: false` does not necessarily mean only that the token expired**. The AS may return `false` when a token has been revoked, is no longer/not yet valid, does not exist, or when the querying party is **not permitted to know that token's state**. Meanwhile, when the AS cannot answer due to network errors, HTTP 500, or invalid RS credentials, that is an **introspection error**, not a valid `active:false` response.

The lesson **"Active and Inactive Responses"** belongs to the **Introspection** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its content connects trust models, JWT/opaque tokens, access/refresh tokens, claims, scopes, audience, issuance, storage, revocation, and preventing stolen/replayed tokens in OAuth 2.0/OIDC.

> **Core principle:** trust an introspection response only when received **directly from a trusted AS over a protected channel with an authenticated RS**; `active:true` merely begins the checks for **token type/usage, issuer, audience, expiry, scope, and object-level authorization**. `active:false` means denying access; introspection errors must also **fail closed**, never silently turning into `active:true`.

## 1. What Problem Does Introspection Solve?

An access token can be:

- **Opaque token:** an unpredictable string containing no claims the API can self-verify. The RS typically must query the AS via introspection or a trusted state store.
- **JWT access token:** carries a signature and claims, allowing local verification by the RS under a matching profile. However, if **near-real-time revocation/grant state** is needed, introspection or a dedicated state mechanism can supplement it.
- **Sender-constrained token:** a token bound to a DPoP key/mTLS certificate, requiring both token state **and per-request proof-of-possession**.

`active` is the **result of a state check** in the context of the AS and introspection request; it **does not describe the token format**. The same endpoint may support checking opaque tokens, JWTs, or other token types per AS policy; an RS must never infer from the JSON or token string alone that it is valid for the API by default.

### Three Distinct Questions

| Question | Primarily Responsible | Example |
|---|---|---|
| **Is the token currently active?** | AS via introspection | `"active": true` |
| **Is this token meant for this API/action?** | RS, combined with AS policy | `aud=orders-api`, scope `orders:read` |
| **Does the caller have permission for the specific resource?** | RS/application policy | User belongs to tenant and has permission to read order `123` |

Never collapse all three questions into a single `if (active) allow();` statement.

## 2. Trust Model and Request Path

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User/Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant DATA as Orders service/data

    U->>RS: GET /orders/123 + Authorization: Bearer AT
    RS->>AS: POST /introspect + AT, RS authentication
    AS->>AS: Check token state, expiry, revoke, RS permission
    alt Token inactive or hidden from RS
        AS-->>RS: HTTP 200 {"active":false}
        RS-->>U: 401 or deny per profile
    else Token active and RS permitted metadata
        AS-->>RS: HTTP 200 {"active":true,...claims}
        RS->>RS: Check type/usage, iss, aud, exp, scope, proof
        alt Policy/token context fails
            RS-->>U: 401 or 403 per reason
        else Policy passes
            RS->>DATA: Check owner, tenant, object permission
            DATA-->>RS: Permitted data
            RS-->>U: 200 OK
        end
    else AS unavailable / auth error
        AS-->>RS: 401 / 5xx / timeout
        RS-->>U: Deny/fail closed per availability policy
    end
~~~

**Note:** The HTTP response of the introspection endpoint is **not** the HTTP response the API is required to send to the end caller. The RS interprets it internally and returns an appropriate API error without leaking introspection details.

### Who Is the RS at the Introspection Endpoint?

The RS typically has its **own credentials** to authenticate when calling the AS, such as client authentication, mTLS, or another registered mechanism. It should never take the user's access token as the **sole proof that the RS is permitted to introspect arbitrary tokens**.

The AS must protect the endpoint so outsiders cannot turn introspection into an oracle to **probe whether tokens exist, which user they belong to, and how long they remain valid**.

## 3. Standard HTTP Request per RFC 7662

The introspection endpoint supports **HTTP POST** with an `application/x-www-form-urlencoded` body. Example when the RS authenticates via HTTP Basic per its provisioned configuration:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <ENCODED_RS_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<ACCESS_TOKEN_TO_CHECK>&token_type_hint=access_token
~~~

This is a **synthetic** example; do not use production values. `Authorization: Basic` only Base64-encodes the RS identity/password; **Base64 does not encrypt secrets**. TLS is mandatory to protect both RS credentials and the token in the request.

| Component | Meaning | Notes |
|---|---|---|
| **`token`** | Credential the RS wants to inspect | **REQUIRED**; secret, do not log/dump body |
| **`token_type_hint`** | Hint about token type, e.g., `access_token` | **OPTIONAL**; only optimizes lookup, not proof of token type |
| **RS authentication** | Identifies who is authorized to call introspection | Per AS policy; never embed secret in frontend |
| **Introspection URL** | Endpoint from trusted issuer/metadata/config | Never read from JWT header or untrusted input |
| **TLS + timeout** | Protects credentials, bounds wait time | Never downgrade to HTTP or disable cert verification |

RFC 7662 requires servers to support POST; some implementations may also support GET, but **tokens should never be sent in query strings** because they easily leak into logs, browser history, proxy analytics, and `Referer` headers.

**`token_type_hint` does not force the AS to check only one token type.** RFC 7662 allows the AS to use the hint for fast lookup; if not found under the hinted type, the AS may look elsewhere. Thus, **never** write: "sending `token_type_hint=access_token` guarantees the response only covers access tokens."

## 4. JSON Response: The Mandatory `active` Field

RFC 7662 defines the introspection response as a JSON object in which **`active` is a REQUIRED boolean field**.

~~~json
{
  "active": true
}
~~~

~~~json
{
  "active": false
}
~~~

**Three things not to confuse:**

1. `"active": true` is a JSON boolean, **not** `"active": "true"` (string), `"active": 1` (number), or a missing `active` field.
2. HTTP **`200 OK` does not equate to `active:true`**. Even when a token does not exist, the AS normally returns **200 with `{"active":false}`**.
3. If the AS returns broken JSON, omits `active`, or returns the boolean as a string, the RS must treat the response as **invalid under the contract**, never silently coercing types to grant access.

`active` describes whether the AS considers the token currently active in the request's context. Other metadata fields are optional and meaningful only when the AS decides to provide them to the caller.

## 5. Active Response: Example with Extended Metadata

When a token is active and the RS is permitted to receive metadata, the AS may return standard additional fields:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
~~~

~~~json
{
  "active": true,
  "scope": "orders:read profile",
  "client_id": "orders-web",
  "username": "user-demo",
  "token_type": "Bearer",
  "exp": 1800003600,
  "iat": 1800000000,
  "nbf": 1800000000,
  "sub": "user-pseudonym-42",
  "aud": "https://orders-api.example.test",
  "iss": "https://auth.example.test",
  "jti": "opaque-token-reference-001"
}
~~~

All tokens, users, issuers, and timestamps here are **illustrative values**. Never treat `exp=1800003600` as unexpired at arbitrary runtime; `exp` must be checked against the real clock.

### Meaning of Common Fields

| Field | Meaning | Safe RS Usage |
|---|---|---|
| **`active`** | Token is still active per AS | **Necessary**, but **insufficient** to allow API access |
| `scope` | Scopes actually bound to the token, typically space-delimited | Match scope tokens **exactly**, never substring-check |
| `client_id` | Client that received the token | Client/tenant policy and principal classification |
| `username` | Human-readable username if provided by AS | Do not use as a stable authorization key |
| `token_type` | Token presentation scheme, e.g., `Bearer` | Does not prove token is an **access token** vs. refresh/ID |
| `exp` | Expiration time, typically `NumericDate`/Unix seconds | Reject at and after deadline |
| `iat` | Issuance time | Analyze TTL and timestamp anomalies |
| `nbf` | Not valid before this timestamp | Reject before validity starts |
| `sub` | Subject associated with the token | Distinguish user/service client and issuer/tenant |
| `aud` | Audience/token recipient | Required per API policy; reject tokens for other APIs |
| `iss` | Token issuer | Match exact trusted AS |
| `jti` | Token identifier | For correlation/revocation per profile; **not a credential** |

**Not every field is mandatory under RFC 7662.** An AS might return only `active` and a few fields; the RS needs a clear **introspection contract** to enforce permissions. If the API requires `aud`/`scope` and the response omits them without an equivalent trusted AS guarantee elsewhere, **do not guess that it is permitted**.

`scope` typically takes the form of a **space-delimited scope string**, not a JSON array. A provider may define other extensions, but the RS must parse strictly according to a verified contract.

## 6. What `active=true` Says — and Does Not Say

When the AS returns `"active": true`, the RS knows the AS currently treats the token as **active within that introspection context**. An AS typically checks that the token exists, was issued, is unexpired, and has not been revoked; it may also consider the client, grant, audience, RS query permissions, or policy status.

**You cannot infer from `active:true` alone that:**

- The token is an **access token** intended for this API.
- The token carries the right **`aud`** or audience/resource indicator.
- The token has the endpoint's required scope, e.g., `orders:read`.
- The subject owns the requested object/tenant.
- The Bearer token was not stolen or is being presented by its rightful recipient.
- The DPoP proof or mTLS certificate binding was verified on the HTTP request.
- The token was issued by the **same issuer/tenant** the API trusts.
- The user still holds business permissions if roles/ACLs changed since issuance.

**Wrong example:**

~~~java
// Anti-pattern: "active" alone is not enough to authorize.
if (introspection.active()) {
    return orderRepository.findById(orderId);
}
~~~

**Correct decision flow example (pseudocode):**

~~~text
introspectionResponse = authenticatedIntrospection(accessToken)
require introspectionResponse.active is strictly JSON true
require token purpose/usage is access_token according to AS-RS contract
require issuer == configured issuer
require audience includes this Resource Server
require not expired and not before nbf
require granted scopes contain required scope (exact scope match)
require sender proof matches cnf binding, if sender constrained
require subject/client/tenant allowed to act on requested object
ONLY THEN return authorized resource
~~~

The introspection result is **input data for making a decision**, not the final authorization decision.

## 7. Inactive Response: A Single Field Is Valid

An inactive token normally receives a minimal response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
~~~

~~~json
{
  "active": false
}
~~~

The AS **does not need to explain** why it is inactive. Under RFC 7662, the AS returns inactive when:

- The token **does not exist** on that AS or cannot be recognized.
- The token has **expired**, been invalidated, or been revoked.
- The token may not yet be valid or fails AS status checks.
- **The protected resource is not allowed to introspect that specific token**, so the AS intentionally withholds its status.

### Why Not Return the User or Reason?

If the AS returned:

~~~json
{
  "active": false,
  "sub": "sensitive-user",
  "reason": "token_revoked_at_10_05",
  "client_id": "another-company-client"
}
~~~

an attacker controlling RS credentials or accessing the endpoint could use it to **enumerate tokens, users, clients, revocation states, or active lifetimes**. Therefore, RFC 7662 recommends that the AS **omit other information about inactive tokens**.

**Inactive responses should be uniform and minimal** across nonexistent, expired, revoked, and unauthorized-to-view tokens. The system may still record a reason code in **protected internal audits** without exposing that reason to every introspection client.

## 8. `active=false` Does Not Always Mean Expired

Consider four cases:

| Token | Actual State | AS Returns to RS A | Correct Interpretation |
|---|---|---|---|
| **K1** | Expired | `active:false` | Do not use, possibly due to expiry |
| **K2** | Revoked by user/AS | `active:false` | Do not use, possibly due to revocation |
| **K3** | Never issued by AS | `active:false` | Do not use, possibly nonexistent |
| **K4** | Active for API B, RS A not permitted to view | `active:false` | RS A has no authority to trust token; does not prove token is dead globally |

**K4 is the subtlest point.** An AS implementing **protected-resource-scoped introspection** may hide resource B's tokens from resource A. Seeing `false`, A knows only that it **cannot accept the token in this context**, not that the token has been globally revoked across the entire system.

Therefore, never build admin UX like "RS queries `active:false` and tells the user their token expired everywhere." The API returns a generic `invalid_token`; support/monitoring tools query trusted AS administration channels when root causes are needed.

## 9. Distinguishing HTTP 200 Inactive from HTTP/Authentication Errors

One of the most common implementation bugs is lumping all failed responses into `active:false`, or worse, **allowing access when introspection is unreachable**.

| Result from AS/Introspection Endpoint | Is It an Introspection Verdict? | What Should the RS Do? |
|---|---|---|
| **HTTP 200, `{"active":true,...}`** | Yes, token active | Continue checking purpose/audience/scope/authorization |
| **HTTP 200, `{"active":false}`** | Yes, token inactive/hidden | Reject token |
| **HTTP 200, missing `active`** | **Invalid** | Fail closed, log protocol error safely |
| **HTTP 200, `"active":"true"`** | **Invalid** | Do not coerce string to boolean and grant access |
| **HTTP 400, `invalid_request`** | Request error | Fix request; deny access |
| **HTTP 401, wrong/missing RS credentials** | RS authentication failure at AS | Stop/fail closed, alert ops; do not strip client auth |
| **HTTP 403, AS denies RS endpoint usage** | Caller authorization error | Fail closed, check registration/policy |
| **HTTP 429, rate limited** | Availability/policy error | Backoff and fail closed |
| **HTTP 500/503, timeout, TLS failure** | **No verdict** | Do not infer active or reuse stale allow |
| **HTTP 302 to unknown site** | Untrusted redirect | Block/validate per policy; never send token to unknown host |

**HTTP 200 does not automatically make a response valid**; it still requires valid JSON schema, trusted transport, RS authentication, and token-policy checks.

**Audit distinction:** `TOKEN_INACTIVE` differs from `INTROSPECTION_UNAVAILABLE` and `RS_CREDENTIAL_INVALID`. End users may see a simple error, but operations engineers must recognize an **auth dependency outage** rather than telling users to log in again.

## 10. Resource Server Decision State Machine

~~~mermaid
flowchart TD
    A["API request with Bearer access token"] --> B{"Valid transport syntax for token?"}
    B -->|"No"| DENY1["401 invalid_token"]
    B -->|"Yes"| C["POST introspection + RS client auth"]
    C --> D{"Trusted AS response, HTTP 200, valid JSON?"}
    D -->|"No"| FAIL["Fail closed, report dependency/policy error"]
    D -->|"Yes"| E{"active is boolean true?"}
    E -->|"No: false"| DENY2["401 invalid_token"]
    E -->|"No: missing/wrong type"| FAIL
    E -->|"Yes"| F{"Access token usage + iss/aud/time valid?"}
    F -->|"No"| DENY1
    F -->|"Yes"| G{"Scope matches endpoint?"}
    G -->|"No"| DENY3["403 insufficient_scope"]
    G -->|"Yes"| H{"Sender proof and object/tenant ACL valid?"}
    H -->|"No"| DENY4["403 or 401 per error type"]
    H -->|"Yes"| OK["Allow resource access"]
~~~

**API response codes depend on the failure class**:

- Invalid/inactive token: typically **401 Unauthorized** with Bearer challenge per RFC 6750.
- Valid token lacking scope: typically **403 Forbidden**, possibly using `insufficient_scope`.
- API loses connectivity to AS introspection: must **fail closed**; some systems return **503 Service Unavailable** instead of 401 to distinguish a dependency outage, without leaking secrets or accepting tokens.
- When proof-of-possession fails, handle per **DPoP/mTLS profile** with the appropriate status/challenge, rather than returning 403 for every error.

These are architectural recommendations; exact codes/responses depend on the Resource Server stack and authorization profile.

## 11. `active=true` with the Wrong Audience

An API calls introspection and receives:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": "https://billing-api.example.test",
  "scope": "billing:read",
  "exp": 1800003600,
  "token_type": "Bearer"
}
~~~

This token **may be active at the AS**, yet **it is not meant for the Orders API**. If the Orders API only checks `active` and serves the order, the system suffers from **cross-resource token substitution**.

Correct policy for the Orders API:

~~~text
expected_issuer   = "https://auth.example.test"
expected_audience = "https://orders-api.example.test"
required_scope    = "orders:read"

Introspection:
    active = true
    aud = "https://billing-api.example.test"

Decision:
    REJECT — wrong audience
~~~

**Audience is not the UI name or `client_id`.** Client `orders-web` may obtain access tokens targeting several different RSs; each RS must accept only tokens issued for itself. If `aud` is absent from the introspection response, a pre-defined policy is required: e.g., the AS guarantees it **returns `active:true` only to the authorized RS** or uses an explicit contract—never treat absence as a wildcard audience.

## 12. `active=true` with Insufficient Scope or Data Permissions

Example:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": "https://orders-api.example.test",
  "scope": "orders:read",
  "sub": "user-42",
  "exp": 1800003600
}
~~~

| API Endpoint | Required Permission | Decision |
|---|---|---|
| `GET /orders/123` | `orders:read` + ownership/tenant | **Allow only** if object policy passes |
| `POST /orders` | `orders:write` | **403**, missing scope |
| `DELETE /orders/123` | `orders:delete` or matching role/policy | **403**, missing permission |
| `GET /admin/orders` | Admin role + permission | **Do not infer** from `orders:read` |

**Never use substring search**:

~~~java
// Wrong: "orders:read:any" also contains the string "orders:read".
boolean hasRead = scopeString.contains("orders:read");
~~~

Split scopes on spaces and match **exact tokens**. Scope also does not replace **object-level authorization**: `user-42` may hold a scope to read orders yet remain forbidden from reading `user-99`'s orders.

## 13. Token Type Confusion: An Active Refresh Token Is Not an Access Token

**Introspection may be implemented by the AS for multiple OAuth token types.** A refresh token that is valid at the AS **does not become an API access token** merely because the AS can evaluate it as active.

| Credential | Valid for Which Operation? | Should Orders API Accept It? |
|---|---|---|
| **Access token for Orders API** | HTTP requests to Orders API within scope/audience | Yes, **after all checks** |
| **Access token for Billing API** | Calling Billing API | **No** |
| **Refresh token** | `grant_type=refresh_token` at AS token endpoint | **No** |
| **OIDC ID token** | RP verifying user authentication | **No** |
| **Authorization code** | AS token endpoint (PKCE) | **No** |
| **Device code** | AS token endpoint during RFC 8628 polling | **No** |

**`token_type_hint=access_token` is only a lookup hint.** `token_type=Bearer` if present in the response describes the presentation type, **not "proof that this is an access token."** An AS may support introspecting refresh tokens per policy; the RS must identify **token usage** through a trusted contract with the AS.

### Designing Against Type Confusion

One of the following must be **explicitly specified by the AS and RS**:

1. The AS **returns `active:true` only for access tokens valid for this specific RS**, returning `false` for other types when this RS introspects.
2. The AS returns an **extended purpose/usage field**, such as `"token_use": "access_token"`, which the RS verifies strictly. **`token_use` is not a REQUIRED RFC 7662 field**; its name and semantics must follow the provider profile.
3. For JWT access tokens, the RS applies a dedicated profile such as **RFC 9068 `typ=at+jwt`**, issuer/audience/signature, never confusing it with an ID token; if introspection is added, purpose constraints remain enforced.

**Never take a missing or non-standard field and guess its meaning.** If the AS lacks a way to distinguish purpose, do not deploy an `if(active)` policy; coordinate with the AS to establish a safe contract.

## 14. Optional Fields: Handling Missing Data

RFC 7662 **only requires `active`**; other metadata is optional. Thus, a response like:

~~~json
{
  "active": true,
  "client_id": "orders-web"
}
~~~

is **syntactically possible**, yet not necessarily **sufficient for the Orders API** if the RS needs audience/scope/expiry. This is the gap between **"RFC-valid JSON"** and **"enough information to authorize."**

| Missing Field | Risk If RS Defaults to Allow | Mitigation |
|---|---|---|
| `aud` | Allows tokens from other APIs | Require `aud` or a resource-bound introspection contract |
| `scope` | Grants endpoint access without proving scope | Reject for protected endpoints, or rely on AS-enforced policy outside response |
| `exp` | Caches active forever, uses expired tokens | Require AS expiry assurance and ultra-short/no cache TTL |
| `iss` | Confuses issuers in multi-tenant setups | Pin endpoint/issuer + issuer-bound contract; require field if needed |
| `sub` | Misassigns user or loses identity | Never arbitrarily pick a user from `username`/`client_id` |
| Purpose/token usage | Accepts refresh/ID tokens as API tokens | RS-specific AS contract or clear-semantics field |
| `cnf` when sender-constrained | Bypasses proof binding | Provider/profile must supply binding for RS to check |

There is no rule in **RFC 7662** saying "always reject when optional fields are missing." However, **the RS's security policy** can and normally should make those fields **mandatory in the integration contract**.

## 15. `NumericDate`, `expires_at`, and Clock Skew

Fields like `exp`, `iat`, `nbf` normally use **`NumericDate`** (Unix seconds) in JSON. Never mistake `exp` for a duration like `expires_in` or confuse milliseconds with seconds.

~~~text
exp = 1800003600     // epoch seconds, example
now = current_utc_epoch_seconds

if now >= exp:
    deny

if nbf exists and now < nbf:
    deny

if exp missing:
    rely only on explicit AS-RS agreement and bounded cache,
    otherwise do not assume infinite validity.
~~~

### Distinguishing `exp` from `expires_in`

- **`exp`** in introspection is an **absolute point in time**.
- **`expires_in`** in standard OAuth token responses is the **number of remaining seconds at response time**.
- **`iat`** is the issued-at timestamp and **does not by itself make a token active**.
- **`nbf`** can block a token from being used before its effective time.

Use a synchronized system clock. If skew tolerance is needed, set a **small policy-bounded limit**, never an arbitrary "10-minute grace period" for expired tokens. The AS remains the source of `active` state; the RS adds timestamp checks to prevent accepting cached results after expiry.

## 16. Sender-Constrained Tokens: `active=true` Does Not Verify Proof

When the AS issues a **DPoP-bound access token** or a token bound to an **mTLS certificate**, the RS must verify the binding information (usually in the `cnf` claim/metadata per profile) along with proof on the **current request**.

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": "https://orders-api.example.test",
  "iss": "https://auth.example.test",
  "exp": 1800003600,
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT_PLACEHOLDER"
  }
}
~~~

`cnf.jkt` illustrates a DPoP key thumbprint, not a usable signature or credential. For DPoP, the RS must also validate the proof JWT on the HTTP request, such as `htm`/`htu`/`iat`/`jti`/`ath` and key binding per RFC 9449. For mTLS, verify the TLS certificate and `cnf` thumbprint per RFC 8705.

**Do not**:

- See `active:true` and skip DPoP/mTLS proof validation.
- Treat `token_type=DPoP` or `Bearer` in JSON as sufficient proof of key possession.
- Accept a `cnf` added to the HTTP request by the client rather than from the AS/verified token.

Proof-of-possession is a **separate layer** alongside active state, audience, and scope.

## 17. Protecting the Introspection Endpoint from Secret/Oracle Leaks

The introspection endpoint receives **sensitive credentials** and may return **metadata identifying users/clients**. Therefore, it must be operated as a security-sensitive service.

### AS-Side Controls

- **Authenticate the RS/introspection client** via a registered method (e.g., `client_secret_basic`, `private_key_jwt`, mTLS), authorizing introspection only for tokens the RS needs to know.
- **Authorization per RS/audience**: return inactive for tokens not belonging to the querying resource to reduce disclosure.
- **TLS and valid certificates**; never expose credentials in URLs.
- **Rate limiting**, quotas, and DoS protection for token lookups.
- **Generic inactive response** for nonexistent/expired/revoked/unauthorized tokens; avoid exposing direct reasons.
- **Minimize response fields** to RS requirements; do not leak emails/PII or unneeded grant metadata.
- **Secure internal auditing**, distinguishing reasons without logging raw tokens.
- **Control cache headers**: use `no-store` when policy prohibits caching sensitive metadata.

### RS-Side Controls

- Endpoint comes strictly from **trusted issuer/configuration**, never trusting URLs inside tokens/requests.
- RS credentials come from a **secret manager/OS-protected store**, never hardcoded in SPAs/mobile apps.
- **Never log** introspection tokens, responses containing PII, HTTP `Authorization` headers, or Basic credentials.
- Bound HTTP timeouts, redirects, and response sizes; validate JSON schema and status.
- Classify AS outages separately from inactive tokens; fail closed.
- Never return raw introspection responses to the browser/calling API client; return only the required status and application data.

**A leaked RS credential can turn introspection into a token-probing endpoint.** Least privilege and rotation of RS credentials are as important as protecting API tokens.

## 18. Caching Active Responses and Revocation Lag

Introspecting on every request keeps the RS closer to AS state, at the cost of network/latency overhead. RFC 7662 allows RSs to apply **caching** as a security decision; the key is the **trade-off between performance and revocation visibility delay**.

~~~mermaid
sequenceDiagram
    autonumber
    participant Client
    participant RS as Resource Server + cache
    participant AS as Authorization Server

    Client->>RS: Request with token T
    RS->>AS: Introspect T
    AS-->>RS: active=true, exp=...
    RS->>RS: Cache verdict with short TTL per policy
    RS-->>Client: Allow if aud/scope/object policy pass
    Client->>AS: User/admin revokes token T
    AS->>AS: Mark T revoked
    Client->>RS: Resend token T within cache TTL
    RS->>RS: May use stale cached active=true
    RS-->>Client: May still allow during TTL lag
    Note over RS,AS: Cache expires or revocation signal arrives
    Client->>RS: Resend T
    RS->>AS: Re-introspect
    AS-->>RS: active=false
    RS-->>Client: 401 / reject
~~~

### Safe Caching Rules

- If the AS returns `Cache-Control: no-store` or the contract prohibits caching, **do not cache**.
- If caching is permitted, use a **short bounded TTL** matching security/revocation SLA needs.
- Given a trusted `exp`, never cache an active result **past `exp - now`**.
- If `exp` is missing, enforce a stricter TTL policy or do not cache; never assume "infinite active."
- Cache keys must separate **issuer, token reference/HMAC, RS identity/audience, and policy context**. Never use raw bearer tokens as keys that can be logged or extracted.
- **Negative caching** for inactive, if used, also needs a short TTL and explicit policy; avoid leaking status or blocking recognition of replication updates.
- For urgent logout/revocation, consider **push invalidation/events/denylists**, re-introspection, or disabling caching on sensitive endpoints.
- Introspection caching **must never cache object ACL decisions** if data permissions change per order/tenant/request.

**Never promise "instant token revocation" if the RS caches `active:true`.** Publish and test the **revocation visibility SLA**: e.g., "at most 30 seconds" only when architecture/caches have real enforcement mechanisms; this is an **example SLA**, not an RFC requirement.

## 19. Failing Closed When the AS Is Unreachable

When AS connectivity fails, the RS may face availability pressure. However, **never turn an unverified token into active** just to keep the API running.

### Wrong Pattern

~~~text
try:
    result = introspect(token)
catch timeout:
    result.active = true    # DANGEROUS: fail-open
~~~

### Safe Pattern

~~~text
try:
    result = introspectViaTrustedEndpoint(token)
catch timeout / TLS failure / 5xx / malformed response:
    log SECURE_DEPENDENCY_FAILURE without raw token
    deny this request (service error as appropriate)
    do not create a new active token decision

if result.active == false:
    deny as invalid token (generic)
else:
    validate token purpose + issuer + aud + time + scope + proof
    enforce object-level access policy
~~~

**Carefully designed operational exception:** some systems consider using **policy-unexpired cached `active:true`** during an outage to reduce downtime. This creates a window accepting revoked tokens; it is acceptable only with an **explicit risk decision, small TTL, `exp` respected, and monitoring**. Never treat this as an OAuth/RFC 7662 default.

If the system requires immediate revocation on ultra-sensitive endpoints, you may need **no active caching**, or an event-driven token state/revocation architecture rather than relying on long caches.

## 20. Java 17 + Jackson: Strict `active` Evaluation

The Java code below illustrates **only the decision layer over introspection JSON already received from a trusted AS**; it does not perform network calls or RS authentication itself. It uses Jackson Databind to parse JSON, **never coerces `active`**, and checks `iss`, `aud`, `scope`, `exp`, and `nbf` per policy.

This represents a **specific RS policy**: the Orders API requires issuer, audience, scope, `exp`, and an AS contract guaranteeing that introspection for this RS returns **`active:true` only for access tokens with the right usage**. If a provider lacks that guarantee, add a **token purpose check** (e.g., an extension field) before allowing.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.time.Clock;
import java.time.Instant;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;

public final class IntrospectionDecision {
    private static final ObjectMapper JSON = new ObjectMapper();

    // Configured from trusted issuer/client registration.
    private static final String EXPECTED_ISSUER =
            "https://auth.example.test";
    private static final String EXPECTED_AUDIENCE =
            "https://orders-api.example.test";
    private static final String REQUIRED_SCOPE = "orders:read";

    public enum Result {
        ACTIVE_AUTHORIZED_BY_TOKEN_POLICY,
        INACTIVE,
        WRONG_CONTEXT_OR_SCOPE,
        MALFORMED_RESPONSE
    }

    public static Result assess(String responseBody, Clock clock)
            throws IOException {
        JsonNode root = JSON.readTree(responseBody);
        if (root == null || !root.isObject()) {
            return Result.MALFORMED_RESPONSE;
        }

        JsonNode active = root.get("active");
        if (active == null || !active.isBoolean()) {
            return Result.MALFORMED_RESPONSE;
        }
        if (!active.booleanValue()) {
            return Result.INACTIVE;
        }

        if (!EXPECTED_ISSUER.equals(textField(root, "iss"))
                || !hasAudience(root.path("aud"), EXPECTED_AUDIENCE)
                || !hasExactScope(root.path("scope"), REQUIRED_SCOPE)) {
            return Result.WRONG_CONTEXT_OR_SCOPE;
        }

        JsonNode exp = root.path("exp");
        if (!exp.isIntegralNumber() || !exp.canConvertToLong()) {
            return Result.WRONG_CONTEXT_OR_SCOPE;
        }

        long now = clock.instant().getEpochSecond();
        if (now >= exp.longValue()) {
            return Result.WRONG_CONTEXT_OR_SCOPE;
        }

        JsonNode nbf = root.get("nbf");
        if (nbf != null) {
            if (!nbf.isIntegralNumber()
                    || !nbf.canConvertToLong()
                    || now < nbf.longValue()) {
                return Result.WRONG_CONTEXT_OR_SCOPE;
            }
        }

        // MUST add token usage verification contract:
        // AS-RS contract grants active=true only to Orders API access tokens,
        // or check extension purpose = access_token.
        // PoP proof + object-level authorization are also required.
        return Result.ACTIVE_AUTHORIZED_BY_TOKEN_POLICY;
    }

    private static String textField(JsonNode root, String key) {
        JsonNode v = root.get(key);
        return v != null && v.isTextual() ? v.asText() : "";
    }

    private static boolean hasAudience(
            JsonNode audience, String expected
    ) {
        if (audience.isTextual()) {
            return expected.equals(audience.asText());
        }
        if (audience.isArray()) {
            for (JsonNode item : audience) {
                if (item.isTextual()
                        && expected.equals(item.asText())) {
                    return true;
                }
            }
        }
        return false;
    }

    private static boolean hasExactScope(
            JsonNode value, String required
    ) {
        if (!value.isTextual()) {
            return false;
        }
        String scopeString = value.asText().trim();
        if (scopeString.isEmpty()) {
            return false;
        }
        Set<String> scopes =
                new HashSet<>(Arrays.asList(
                        scopeString.split("\\s+")
                ));
        return scopes.contains(required);
    }

    public static void main(String[] args) throws IOException {
        String activeResponse = """
                {
                  "active": true,
                  "iss": "https://auth.example.test",
                  "aud": "https://orders-api.example.test",
                  "scope": "orders:read",
                  "exp": 1800003600
                }
                """;
        Clock exampleClock = Clock.fixed(
                Instant.ofEpochSecond(1800000000),
                java.time.ZoneOffset.UTC
        );
        System.out.println(assess(activeResponse, exampleClock));
        System.out.println(assess(
                "{\"active\": false}", exampleClock
        ));
        // ACTIVE_AUTHORIZED_BY_TOKEN_POLICY
        // INACTIVE
    }

    private IntrospectionDecision() {}
}
~~~

### Boundaries of the Java Example

1. **`assess` receives JSON already retrieved from the AS by a trusted adapter.** It omits HTTP POST, RS client authentication, TLS, retries, size limits, and endpoint verification.
2. **`Result.ACTIVE_AUTHORIZED_BY_TOKEN_POLICY` means only that the token checks inside the function passed**; it does not authorize a specific order. The enum name intentionally emphasizes its scope.
3. **Token usage** requires an **AS–RS contract** (or a checked extension field). `token_type=Bearer` **cannot** replace token-purpose validation.
4. The code requires `exp`, `iss`, `aud`, and `scope` per Orders API policy even though RFC 7662 only REQUIRES `active`. This is a reasonable conservative policy for the example.
5. `aud` may appear as a string or an array per provider contract; the library must check according to the profile. Never treat a missing audience as a match.
6. `JsonNode` parsing does not replace JSON size/depth/duplicate-key validation in the HTTP adapter. Production requires bounded parsing, timeouts, and telemetry privacy.
7. If `assess` returns `MALFORMED_RESPONSE`, the HTTP adapter must classify it as an **introspection protocol failure**, never turning it into `inactive` or `active`.
8. DPoP/mTLS proof checks (if sender-constrained), object/tenant permissions, and per-request policy changes are still required.

## 21. Spring Security: Configuring Opaque Token Introspection

In a Spring Boot/Spring Security application with Resource Server support, opaque token introspection can be configured via a **confirmed** issuer/endpoint. Illustrative `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-introspector
          client-secret: "INJECT_FROM_SECRET_MANAGER_AT_DEPLOYMENT"
~~~

**The `client-secret` value here is only a placeholder, not a real password.** In deployment, inject it from a secret manager/env injection/OS secret store per policy; never commit real credentials into source control.

Illustrative Java/Spring Security 6 security rule, assuming the introspector creates `SCOPE_...` authorities from `scope`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

public class ApiSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(requests -> requests
                .requestMatchers("/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().authenticated()
        );
        http.oauth2ResourceServer(oauth -> oauth
                .opaqueToken(withDefaults())
        );
        return http.build();
    }
}
~~~

**Additional custom policies are required:**

- Verify **issuer, audience, token usage, and `exp`** per the AS contract; the default framework introspector typically does not know all system-specific audiences/usages.
- Check **order/tenant permissions** in service/method security, not only `SCOPE_orders:read`.
- Protect introspection client credentials and avoid logging bodies.
- Design timeouts/retries/fail-closed/caching according to revocation needs and the Spring version in use.
- If tokens are DPoP/mTLS-bound, verify the corresponding **proof/certificate**; do not simply call `opaqueToken()`.

**Spring Resource Server supporting introspection does not mean the OP/AS automatically enforces token purpose.** Test negative cases of refresh-token/ID-token substitution in your own system.

## 22. Case Study: Three Tokens from the Same AS with Different States and Purposes

Suppose AS `https://auth.example.test` issues tokens for the Orders API and Billing API. RS `orders-api` calls introspection with its own credentials; the required scope for `GET /orders/123` is `orders:read`.

### Three Core Requests

**Scenario 1 — Token K1 has been revoked.**

~~~json
{
  "active": false
}
~~~

The RS rejects the token. The AS need not reveal whether K1 was revoked or expired.

**Scenario 2 — Token K2 is still active, but meant for the Billing API.**

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": "https://billing-api.example.test",
  "scope": "billing:read",
  "exp": 1800003600
}
~~~

The Orders API **rejects despite `active:true`** because both audience and scope are wrong.

**Scenario 3 — Token K3 is active with the right Orders audience and scope.**

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": "https://orders-api.example.test",
  "scope": "orders:read",
  "sub": "user-42",
  "exp": 1800003600
}
~~~

The RS must still check timestamps, access-token usage, proof if applicable, and **whether `user-42` is truly permitted to read order 123**. If the order belongs to `user-99` or another tenant, return `403` or a status matching privacy policy.

### Important Variant: Refresh Token

If the RS accidentally sends a refresh token and the AS returns `active:true` because the token is still valid for refreshing, **the Orders API must not treat it as a bearer access token**. A contract is required ensuring refresh tokens receive `active:false` in this introspection context, or that token purpose is explicitly returned and checked.

### Operational Variant: AS Timeout

If the AS fails to respond, that is not `active:false`. The RS **fails closed**, possibly returning `503` and alerting ops. Do not tell the user "token expired" merely due to an AS outage — the user cannot fix the issue by logging in again.

## 23. Auditing and Telemetry Without Leaking Credentials

Introspection can leak tokens if the app/gateway logs the **request body**:

~~~text
POST /introspect
token=<RAW_BEARER_TOKEN>    // DO NOT LOG
Authorization: Basic ...   // DO NOT LOG
~~~

Instead, emit events containing only pseudonymized identifiers and minimal metadata:

~~~json
{
  "event_type": "security.introspection.checked",
  "occurred_at": "2026-11-23T10:15:00Z",
  "issuer": "https://auth.example.test",
  "resource_server": "orders-api",
  "token_ref": "hmac-reference-not-bearer-token",
  "result_category": "ACTIVE_POLICY_DENIED",
  "reason_category": "AUDIENCE_MISMATCH",
  "latency_ms": 18,
  "raw_token_logged": false
}
~~~

`raw_token_logged=false` in this example does not prove the entire logging pipeline is clean; test CDNs, reverse proxies, APMs, tracing, exception handlers, and HTTP debug libraries.

### Metrics to Measure

- Rates of **`active:true`**, **`active:false`**, protocol failures, and 401/403 introspection auth errors.
- Latency p50/p95/p99 and AS timeouts.
- Cache hit ratio, remaining TTL, and revocation visibility lag.
- Wrong audience/issuer/scope/purpose denials (without logging raw tokens).
- Frequency of invalid RS credentials or unauthorized introspection calls.
- Abnormal spikes in introspection QPS/`kid`/token probing.

**Never send raw introspection responses containing user PII to analytics** just to compute active rates. Restrict audit access, retention, encryption, and deletion per policy.

## 24. Test Matrix for Active and Inactive Responses

| Test | Input / Behavior | Expected Result |
|---|---|---|
| **T1 — Active boolean** | `{"active":true}` | Proceed only to policy validation step |
| **T2 — Inactive boolean** | `{"active":false}` | Reject token |
| **T3 — Active string** | `{"active":"true"}` | Reject malformed response |
| **T4 — Active number** | `{"active":1}` | Reject malformed response |
| **T5 — Missing active** | JSON has `scope` but lacks `active` | Reject malformed response |
| **T6 — Null active** | `{"active":null}` | Reject malformed response |
| **T7 — Invalid JSON** | AS returns HTML/broken JSON | Fail closed, protocol failure |
| **T8 — Unknown token** | AS does not recognize token | `active:false`, return no user metadata |
| **T9 — Expired token** | Token expired | `active:false` or reject per policy; RS denies |
| **T10 — Revoked token** | AS revoked token | `active:false` in matching context |
| **T11 — Unauthorized RS** | RS queries token outside its permission | AS hides status/claims; `active:false` per RFC 7662 |
| **T12 — Invalid RS credential** | Wrong Basic/mTLS credential | Appropriate 401/403, **not** treated as `active:false` verdict |
| **T13 — AS 503** | Introspection unavailable | Fail closed, report dependency outage |
| **T14 — Timeout** | AS fails to respond in time | Fail closed, do not auto-allow |
| **T15 — Wrong issuer** | `active:true` yet wrong `iss` | Reject |
| **T16 — Wrong audience** | `active:true` for Billing API at Orders API | Reject |
| **T17 — Missing audience** | Response omits `aud`, policy requires `aud` | Reject or explicit alternative AS contract |
| **T18 — Scope mismatch** | Token has only `orders:read`, POST needs `orders:write` | `403 insufficient_scope` |
| **T19 — Scope substring** | `orders:read:any` instead of `orders:read` | Must not count as scope match |
| **T20 — Object ACL** | Valid scope but order belongs to another user | Reject |
| **T21 — Refresh token substitution** | RS introspects active RT | Do not accept RT at API |
| **T22 — ID token substitution** | OIDC ID token with valid signature | Do not use as API access token |
| **T23 — Token type hint** | `token_type_hint=access_token` for different token type | Do not trust as access token; AS/RS validate purpose |
| **T24 — `exp` boundary** | `now==exp` | Reject |
| **T25 — `nbf` in future** | `nbf > now` | Reject |
| **T26 — Missing DPoP/mTLS proof** | Active token has `cnf` but no valid proof | Reject |
| **T27 — Cached active after revoke** | AS revokes while RS cache TTL active | Observe revoke SLA bounds; do not claim instant revocation |
| **T28 — Cache past `exp`** | Cached active verdict, token `exp` passed | Reject, never cache past `exp` |
| **T29 — Cache context confusion** | Two RSs or issuers share token ref/key | Do not reuse cached verdict across contexts |
| **T30 — Introspection log privacy** | Canary token through staging/proxy/APM | No raw tokens/credentials/PII in logs |
| **T31 — HTTP GET leak** | Client attempts to send token in query | Design prohibits GET for bearer tokens |
| **T32 — Untrusted introspection URL** | JWT/header/user input has external endpoint | Do not fetch, do not leak token to attacker |
| **T33 — Duplicate claim/type** | Response has duplicate `active` or wrong schema | Parser policy rejects ambiguous response |
| **T34 — `no-store`** | AS returns `Cache-Control: no-store` | RS does not cache response |
| **T35 — Provider-specific purpose** | `token_use` extension missing/wrong under required profile | Reject, do not guess token type |
| **T36 — Client credential expiry** | RS auth secret expired/rotated | Alert and fail closed, never accept tokens "temporarily" |

Execute tests using **mock/staging ASs and synthetic tokens**; never place raw production credentials into HAR files, bug reports, CI logs, or screenshots.

## 25. Active and Inactive Response Implementation Checklist

1. **Use RFC 7662 introspection** against a trusted AS/issuer endpoint with **POST form-urlencoded**, never sending tokens in URLs.
2. **Authenticate the Resource Server/introspection client** with the AS, scope permissions per RS/audience, and store credentials in a secret store.
3. **Use TLS/HTTPS**, verify certificates, block unexpected redirects, enforce timeouts, and limit response body/JSON parser depth.
4. **Evaluate HTTP status independently of `active`**: `200` JSON verdict differs from `401` RS credentials, `400` malformed, and `5xx`/timeout.
5. **Require `active` as a strict boolean**; missing, string, number, null, or invalid JSON all fail closed.
6. **On `active:false`, deny**; do not demand reasons, do not let the AS leak token metadata.
7. **On `active:true`, continue validating** issuer, audience, expiry/nbf, scope, token purpose, and context.
8. **Prevent refresh/ID/code/device token substitution**; `token_type_hint` and `token_type=Bearer` do not prove usage.
9. **Match scopes exactly**, never using substrings; never infer missing scopes.
10. **Check audience/resource** per RS policy; active tokens for other APIs must still be rejected.
11. **Enforce object/tenant/user permissions** per request; active + scope do not grant access to all objects.
12. **Sender-constrained tokens require PoP proof** (DPoP/mTLS) and `cnf` binding; `active` does not replace proof.
13. **Never log raw tokens, Basic/mTLS credentials, introspection bodies, or unnecessary PII**.
14. **If response caching is allowed**, use short TTLs, partition by issuer/RS context, honor `exp` and `no-store`, and stay within revocation SLAs.
15. **Fail closed when AS is unavailable**, separating outages from inactive tokens in telemetry and UX.
16. **Monitor audits**: active/denied/error rates, latency, cache hits, revocation visibility, audience/purpose mismatches.
17. **Test negative cases**: revoked/expired/unknown tokens, unauthorized RS, bad JSON, wrong issuer/audience/scope, RT substitution, DPoP proof, stale caches.
18. **Follow an explicit AS–RS contract** for RFC optional fields and purpose extensions; never invent permissive defaults.
19. **Do not confuse JWT and opaque access tokens**: either may be introspected depending on the AS; JWTs still need signature/profile validation when verified locally.
20. **Keep responsibilities separated**: the AS determines token/grant status; the RS determines whether the access token has the right audience/scope/usage and resource permissions.

**Conclusion:** In Token Introspection, **`{"active":true}` means the AS considers the token active**, not the entire authorization decision; **`{"active":false}` means the RS must not rely on the token**, without disclosing specific causes. Only when **endpoint/RS authentication, JSON schema, type/usage, issuer, audience, lifetime, scope, sender proof, and data permissions** all hold should a request be permitted. Every network error, AS outage, invalid response, and expired cache entry must **fail closed** rather than inadvertently becoming access.

### Standards and References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` request/response, metadata, endpoint protection, and caching.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token/client/grant semantics and token endpoint errors.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token transport, `invalid_token`, `insufficient_scope`, and `WWW-Authenticate`.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token misuse, revocation/replay, and OAuth security.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): AS token/grant revocation and related effects.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): `introspection_endpoint` and discovery metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource targeting.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token, `typ`, and claims.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and proof binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS/certificate-bound tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens verified at client, not used in place of API access tokens.
- [Spring Security — OAuth2 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): configuring introspection client and API authorization.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): token validation, security boundaries, and best practices.
