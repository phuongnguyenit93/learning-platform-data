# Resource Server Sends Token for Verification

## 1. Scenario: API Receives an Access Token It Cannot Read Directly

An application `orders-web` calls the Orders API to list orders:

```http
GET /orders HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <opaque_access_token>
Accept: application/json
```

The access token issued by the authorization server (AS) is an **opaque** string — the Orders API cannot decode it into claims on its own and does not know whether the token has been revoked. If the API only checks that "the `Authorization` header has a value" and returns data, any arbitrary string could be accepted.

**OAuth 2.0 Token Introspection (RFC 7662)** provides a standard mechanism: **the resource server (RS) sends the token to a trusted introspection endpoint of the authorization server**, authenticates/is authorized to use that endpoint, and receives JSON indicating whether the token is `active` along with the metadata the RS needs to decide how to handle the request.

Example:

```http
POST /introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource_server_client_authentication>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque_access_token>&token_type_hint=access_token
```

The AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "client_id": "orders-web",
  "aud": "https://orders-api.example.com",
  "scope": "orders:read",
  "token_type": "Bearer",
  "iat": 1900000000,
  "exp": 1900000600
}
```

**Note:** These are illustrative fixtures; timestamps, credentials, and URLs are not production values.

The Orders API should allow the request only after **verifying the source of the introspection response and checking issuer, audience, expiration, scopes, subject/client, tenant, and permissions on each individual order** according to its contract with the AS.

> **Early takeaway:** `active: true` means the AS considers the token **active within the context permitted for introspection**; it **does not mean** "any resource server may accept the token" or "the caller is authorized to read every order."

The lesson **"Resource Server Sends Token for Verification"** belongs to the **Introspection** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It connects the token trust model with JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, scope, audience, token issuance–validation–storage–revocation, and preventing token theft/replay.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Describe when an RS uses introspection instead of local JWT verification.
2. Construct a proper **HTTP POST form-encoded** request to an introspection endpoint per RFC 7662.
3. Distinguish `token`, `token_type_hint`, and **the credential the RS uses to authenticate to the AS**.
4. Understand `active: true`, `active: false`, and `401` errors when the RS is not permitted to call introspection.
5. Validate metadata `iss`, `aud`, `exp`, `nbf`, `scope`, `sub`, `client_id`, and token type per contract.
6. Design introspection that **discloses token information only to authorized RSs**.
7. Handle results missing claims or untrusted data without granting default access.
8. Design **caching, fail closed, retries, latency budgets, and availability** with the AS.
9. Distinguish **being active**, **right API**, **right permissions**, and **proof of token presentation** in DPoP/mTLS.
10. Write tests against replay, cross-audience token use, token-type confusion, AS outages, and token leakage through logs.

## 3. Roles and Trust Boundaries

| Role | Example | Responsibility |
| --- | --- | --- |
| **Authorization server (AS)** | `https://auth.example.com` | Issues tokens, maintains state/grants, provides introspection endpoint |
| **OAuth client** | `orders-web` | Obtains access token via grant, calls Orders API |
| **Resource owner/subject** | `user-123` or workload depending on grant | Subject/permissions tied to the token per policy |
| **Resource server (RS)** | `https://orders-api.example.com` | Verifies tokens and authorizes requests for orders |
| **Introspection caller** | Orders API or trusted gateway acting for Orders API | Authenticates to AS and requests metadata for a specific token |

There are **two distinct communication channels** here:

1. **Client → RS**: sends the access token in the business request.
2. **RS → AS**: sends that same token to the introspection endpoint, using **the RS's own credentials** if required by the AS, to verify status and metadata.

Do not confuse:

- The user/client's `access_token` **is not the credential authenticating the RS to the introspection endpoint**.
- `client_id` inside the token describes the OAuth client that received the token, **not** the identity of the introspecting RS.
- `sub` can be a user or a workload depending on grant/profile; it is **not** always a person.
- The AS may expose multiple token/introspection endpoints; the RS must use the URL from **trusted issuer/configuration**.

### 3.1. Why Shouldn't the Browser Call Introspection Directly?

Introspection is designed for **protected resource servers or parties authorized by the AS** that need to know token state. If public frontend JavaScript could query any token, the endpoint could easily become a service exposing users' status and claims.

The RS normally performs introspection on the **backend**, inside a trust boundary with its own credentials and TLS. The browser only sends the access token to the **intended API**; it must never be given the RS's secret to query introspection.

## 4. End-to-End Diagram of an API Request

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant RS as Orders API / Resource Server
    participant AS as Authorization Server
    participant DB as Orders & Policy

    C->>RS: GET /orders/42 + Bearer AT
    RS->>RS: Extract token safely, check input limits
    RS->>AS: POST /introspect, token=AT + RS authentication
    AS->>AS: Authenticate/authorize introspection caller
    AS->>AS: Look up token, expiry, grant, revocation and metadata
    AS-->>RS: 200 {"active":true,"aud":...,"scope":...}
    RS->>RS: Check active + issuer + audience + exp + scope
    RS->>DB: Check user/client, tenant, permissions on order 42
    DB-->>RS: Policy decision
    RS-->>C: 200 if all checks pass, otherwise 401/403
```

An API gateway may sit along the path, but the gateway does not automatically turn an introspection response into business authorization. If the gateway performs introspection on behalf of the RS, there must be a **contract for passing verified identity/context** and trust boundaries so the backend cannot accept spoofed headers from callers.

### 4.1. When Does the RS Send the Token?

Several designs exist:

- **Every request**: the RS introspects every time, minimizing the stale-state window at the cost of higher latency and AS load.
- **Per-token cache**: the RS introspects on cache miss and uses verified metadata briefly.
- **Hybrid**: the RS verifies JWTs offline, using introspection/lookups where fresher revocation state is required.
- **Gateway central validation**: a trusted component introspects, and downstream services consume protected principal context.

No single choice fits every system. Freshness of permissions/revocation, security, and SLOs depend on the architecture.

## 5. The Introspection Endpoint Is Not Other OAuth Endpoints

| Endpoint | Caller | Purpose |
| --- | --- | --- |
| **Authorization endpoint** | Browser/user agent | User authentication/consent and returning authorization response |
| **Token endpoint** | OAuth client | Exchanges authorization code, refresh token, or processes grants to issue tokens |
| **Introspection endpoint** | Authorized RS/other permitted party | Checks status and metadata of **an existing token** |
| **Revocation endpoint** | Permitted client/party per profile | Asks AS to revoke a token |
| **UserInfo endpoint** (OIDC) | OIDC client with suitable access token | Retrieves user profile claims |
| **Resource endpoint** | OAuth client | Calls business API with access token |

**Introspection does not issue new access tokens.** Nor does it log users in, elevate scopes, exchange a refresh token for an access token, or replace UserInfo.

### 5.1. Obtaining the Endpoint from Trusted Metadata

OAuth 2.0 Authorization Server Metadata (RFC 8414) may publish:

```json
{
  "issuer": "https://auth.example.com",
  "token_endpoint": "https://auth.example.com/token",
  "introspection_endpoint": "https://auth.example.com/introspect",
  "introspection_endpoint_auth_methods_supported": [
    "client_secret_basic"
  ]
}
```

Actual fields and methods depend on the AS, profile, and registration; do not guess paths from hostnames or blindly trust endpoints claimed inside an unverified access token.

**Never accept an `introspection_endpoint` URL from a client's HTTP request and send a bearer token there**: this leads directly to SSRF and credential leakage to an attacker-controlled server.

## 6. Standard HTTP Introspection Request (RFC 7662 §2.1)

The introspection request uses **HTTP POST** to the configured AS endpoint. Parameters go in the **`application/x-www-form-urlencoded` body**.

```http
POST /introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64_of_registered_RS_credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<access_token>&token_type_hint=access_token
```

### 6.1. Parameter `token` — Required

Per RFC 7662, `token` is **REQUIRED**: the token string the caller wants to look up.

Key points:

- Can be an **opaque access token** or another token type supported for lookup by the AS.
- This request must be protected like a credential; a leaked bearer token can still be used at the RS.
- The RS must send the **exact token received** without decoding, truncating, or altering prefixes.
- Never place the token in query strings, URL logs, metric labels, or exception messages.
- Never send the client's `Authorization: Bearer AT` header as the introspection authentication mechanism when the contract requires the RS's own credentials.

### 6.2. Parameter `token_type_hint` — Optional

`token_type_hint` advises the AS on the token type to optimize lookup. Common suggested values are:

```text
access_token
refresh_token
```

This is a **hint, not proof**. The AS **may ignore the hint** and must still look up the token per policy. Even if the hint is wrong, the RS must never conclude "the token was proven to be an access token" merely because the request sent `token_type_hint=access_token`.

**The RS must only accept access tokens at the API**, never refresh tokens or ID tokens even though the AS might recognize them as active in their own contexts.

### 6.3. Form Encoding

JavaScript example illustrating how to build the body:

```javascript
// Illustrates form parameter encoding only; contains no real credentials.
const form = new URLSearchParams();
form.set("token", accessToken);
form.set("token_type_hint", "access_token");
const body = form.toString();
```

If the token contains characters such as `+`, `/`, `=`, or `%`, a form encoder handles them properly. Do not construct the body via unencoded manual string concatenation that causes the AS to misread the token.

### 6.4. Do Not Send HTTP GET with a Token

Wrong:

```http
GET /introspect?token=<secret_access_token> HTTP/1.1
Host: auth.example.com
```

Wrong because query parameters are easily recorded in proxy/server logs and do not follow the standard RFC 7662 request. The AS should enforce input limits and policies for invalid methods.

## 7. The RS Must **Authenticate** Before Calling Introspection

Introspection responses can disclose sensitive metadata:

- User subject identifier.
- Client ID, audience/resource.
- Granted scopes/permissions.
- Username and grant details.
- Issuance/expiration times and revocation status.

Therefore, RFC 7662 requires the introspection endpoint to **be protected by authorization**, and the AS must decide whether the caller is allowed to introspect that **specific token**.

### 7.1. Endpoint Protection Mechanisms

| Mechanism | Meaning | Notes |
| --- | --- | --- |
| **HTTP Basic with RS credentials** | RS proves a shared secret registered with the AS | Secret must stay on backend; Basic Base64 is not encryption |
| **mTLS client authentication** | RS presents a registered certificate/private key | Requires trusting the TLS terminator and binding certificate identity |
| **Dedicated Bearer token for introspection** | RS holds a token authorized to use the introspection endpoint | Do not confuse with the token being introspected |
| **Private-key JWT/client assertion** | RS proves possession of a private key for a registered identity | Validate assertion signature/audience/expiry/replay |
| **Internal mechanism trusted by AS** | Service mesh/gateway auth within the system | Must have clear identity, authorization, and TLS/transport protection |

Not every AS supports all of these. The RS must use the **method configured and permitted by the AS**, rather than putting secrets into query parameters.

### 7.2. Two Credentials in One Request

```text
A. Client's Bearer AT:
   token=<AT> in form body
   -> what the AS needs to inspect

B. RS's introspection credential:
   Authorization: Basic <RS_ID:RS_SECRET>
   -> used by AS to authenticate/authorize the caller

The two credentials serve completely different purposes.
```

Accidentally sending:

```http
Authorization: Bearer <same_client_access_token_being_introspected>
```

is appropriate only if the **AS has an explicit contract** allowing that token as a caller credential — which is rarely the standard RS model. Never assume a client's bearer token grants permission to query introspection.

### 7.3. Scope of Disclosed Information

Even for an authenticated RS, the AS must evaluate **what it is authorized to know about that token**.

Example:

```text
Token X:
  aud = https://payments-api.example.com
  sub = user-123
  scope = payments:refund

Orders API introspects Token X.
```

A secure policy may return `active: false` to the Orders API or withhold metadata for tokens not intended for Orders, depending on the AS contract; even if the response reports active true, the Orders API **must still reject due to audience mismatch**.

Do not configure "every RS shares an admin introspection secret capable of reading every user/tenant's tokens." **Restrict permissions and disclosed data** by RS/resource/tenant whenever possible.

### 7.4. RS Authentication Failure Differs from an Inactive Token

If the RS sends wrong introspection credentials, the AS may return **HTTP 401 Unauthorized** per the endpoint authentication mechanism, not:

```json
{"active":false}
```

The AS rejecting **the caller** does not prove the client's token has expired. The RS should not equate them and tell the user "user token invalid" when the root cause is a bad RS secret or broken AS auth config. This is typically an **infrastructure dependency incident** requiring fail-closed handling and investigation.

## 8. What Does the AS Do Upon Receiving a Token?

An AS may process internally as follows:

1. Authenticate the introspection caller over TLS + registered credentials.
2. Check whether the caller is authorized to introspect the corresponding token type/resource/tenant.
3. Parse the form request, enforce size limits, and prevent duplicate/ambiguous parameters.
4. Look up the token via AS-managed mechanisms (token store, index, JWT validation/state, revocation table).
5. Verify the token exists, was validly issued, is not expired/before `nbf`, and has not been revoked or invalidated by grant/client/subject policy where applicable.
6. Apply policy checks for **which metadata the caller may see**.
7. Return **`active: true` or `active: false`** per the RFC and contract.
8. Minimize data in the response; write audit metadata without logging the token.
9. Apply rate limits and protect the endpoint against token guessing/DoS.

```mermaid
flowchart TD
    A["POST /introspect + RS authentication"] --> B{"RS authenticated and permitted?"}
    B -- "No" --> E401["401/403 per endpoint auth policy"]
    B -- "Yes" --> C{"Valid token parameter?"}
    C -- "No" --> E400["400 invalid_request per OAuth/profile"]
    C -- "Yes" --> D{"Token exists and active per AS?"}
    D -- "No" --> F["200 JSON active:false"]
    D -- "Yes" --> G{"RS permitted to inspect this token?"}
    G -- "No" --> F
    G -- "Yes" --> H["200 JSON active:true + appropriate metadata"]
```

The diagram is an **illustrative policy model**. In real implementations, lookup order, returning inactive for unauthorized tokens, and status codes for unauthorized callers depend on the AS. Never return another party's metadata to an unauthorized caller.

### 8.1. "Active" Is Determined by the AS

RFC 7662 §2.2 states that `active` reflects the token's status at the AS, based on conditions such as having been issued, not revoked, and within its valid time window, alongside any other checks the AS applies.

A token whose `exp` has not passed can still be `active:false` if the token or grant was revoked. Conversely, `active:true` **does not prove** the business request is authorized by the RS.

## 9. Introspection Response: `active:true`

Example response for an access token valid for the Orders API:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read orders:export",
  "client_id": "orders-web",
  "username": "user123",
  "token_type": "Bearer",
  "exp": 1900000600,
  "iat": 1900000000,
  "nbf": 1900000000,
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "iss": "https://auth.example.com",
  "jti": "at-opaque-metadata-42"
}
```

Fields other than `active` **are not automatically present in every implementation**. RFC 7662 defines many common metadata names, but the AS may return a subset depending on token type/profile and caller permissions.

### 9.1. Metadata Fields

| Field | Meaning | What Should the RS Do? |
| --- | --- | --- |
| **`active`** | Boolean: token is active per the AS | Must be `true` to continue |
| `scope` | Granted scopes, usually a space-delimited string | Check scope required for API/action |
| `client_id` | OAuth client issued the token | Can enforce workload/client policy |
| `username` | Resource owner username, if provided by AS | Do not use as an immutable identity key |
| `token_type` | Presentation scheme type, e.g., `Bearer` | Do not infer token purpose from name alone |
| `exp` | Unix `NumericDate`, token expiration | Reject expired tokens; cap cache |
| `iat` | Token issued-at | Check type/value when profile requires |
| `nbf` | Token not-before | Reject before this timestamp |
| `sub` | Token subject | Interpret per issuer/grant; avoid confusing user with workload |
| `aud` | Intended audience/RS | Must match the current resource server per policy |
| `iss` | Token issuer | Match trusted AS/issuer |
| `jti` | Token identifier | Audit/revocation/dedupe per policy; do not treat as a secret |

Some ASs also return extensions such as `cnf` for proof-of-possession, tenant, `token_usage`, or permission metadata. **No extension becomes a universal standard** unless the AS and RS have an explicit contract.

### 9.2. Values Like `exp` May Be Absent

RFC 7662 does not mandate `exp` in every active response. If the RS needs to know how long the token remains valid to cache safely and the AS omits `exp`, there must be a **very short TTL policy, a different response contract, or rejection if mandatory resource evidence is missing**.

Never assume an `active:true` token without `exp` is valid forever. Also do not treat HTTP `Cache-Control` as a guarantee that the grant/ACL will not change.

### 9.3. Data Types

Valid example:

```json
{
  "active": true,
  "scope": "orders:read",
  "exp": 1900000600,
  "aud": ["https://orders-api.example.com"]
}
```

Invalid example that the RS parser/policy must reject:

```json
{
  "active": "true",
  "exp": "1900000600",
  "aud": 123
}
```

Do not rely on language truthiness that turns the string `"false"` into boolean true. Scopes must be parsed into tokens **separated by ASCII spaces** per OAuth scope syntax; do not substring-match `read` against `orders:readwrite`.

## 10. Introspection Response: `active:false`

When a token is not active, the AS returns a protocol-successful introspection response concluding that the token is not valid:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": false
}
```

**Possible** causes include:

- The token does not exist.
- The token has expired.
- The token was revoked.
- The token was invalidated due to grant/AS policy.
- The caller lacks permission to introspect that token and the AS chooses to hide its status.
- The token does not belong to a system/token type recognized by the AS.

**Do not infer the exact reason from `active:false`.** Per RFC 7662, responses for inactive tokens should not disclose additional metadata, reducing token enumeration and information leakage.

### 10.1. Why HTTP 200 Instead of 401?

HTTP 200 indicates **the RS's introspection request was processed successfully**. The field `active:false` indicates **the queried token is not active**.

Two distinct layers:

```text
HTTP 200 + {"active": false}
  -> RS received a valid answer from AS.
  -> Token must not be used by RS to authenticate the request.

HTTP 401 from /introspect
  -> Caller RS was not validly authenticated/authorized.
  -> DO NOT automatically infer the client's token is invalid.
```

The RS typically returns `401 Unauthorized` for the **business request** if `active:false`, but **must not treat HTTP 200 from introspection as a reason to return 200 from the API**.

### 10.2. Do Not Leak Inactive Reasons to External Clients

A response to the user:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

does not need to state "token revoked by admin", "user left the company", "this token is from another tenant", or "client ID does not exist". Such details can aid enumeration or targeted attacks.

## 11. When the AS Returns an Error Instead of an Introspection Result

| Result from AS | Common Meaning | What Should the RS Do? |
| --- | --- | --- |
| `200` + `active:true` | AS recognizes token as active | Continue validation and authorization |
| `200` + `active:false` | Token inactive/not disclosed per policy | Reject token in API request |
| `400 invalid_request` | RS sent malformed introspection request/missing `token` | Fix integration, do not allow through |
| `401 invalid_client` or HTTP auth failure | Introspection caller credentials wrong/missing | Handle RS–AS auth incident |
| `403` | RS not allowed to query endpoint/token per AS policy | Reject, review caller permissions |
| `429` | Rate limiting if enforced by AS | Backoff, avoid increasing load |
| `5xx` | AS infrastructure error | Fail closed; bounded retries |
| Timeout/TLS failure | No trusted answer | Fail closed, alert |
| Malformed JSON response | Cannot validate result | Fail closed, write safe audit log |

Specific HTTP statuses depend on the AS/protocol extension; **do not confuse introspection endpoint errors with Bearer errors at the resource server**.

### 11.1. Why "Fail Closed" Matters So Much

If the AS does not respond, the RS **does not know whether the token is currently valid or revoked**. Never do:

```text
if introspectionEndpointUnavailable:
    allowRequestBecauseAuthenticationServerMayBeDown()
```

This is **fail open**, which can create a window bypassing all token validation precisely when an attacker DoSes the AS.

Appropriate strategy:

- If an **unexpired policy-compliant** cache entry exists, verified cached metadata may be used if risk and SLO allow.
- If no evidence shows the token is still valid, **do not grant access**.
- Return `503 Service Unavailable` or an appropriate dependency error when backend validation is failing, rather than misleading the client into thinking its token is definitely invalid.
- Never fall back automatically to an untrusted endpoint or skip scope/audience checks.

## 12. What Does the RS Check After Receiving `active:true`?

At minimum under the contract for the Orders API:

1. **Response source**: the introspection response comes from the configured AS endpoint, over TLS, with RS authentication and response validation.
2. **`active`**: strict boolean `true`.
3. **Issuer**: `iss` matches a trusted issuer; if absent, the RS must have an equivalent guarantee from the AS endpoint/profile and fail if policy requires the field.
4. **Audience**: `aud` targets the Orders API, or the AS has a contract verifying resource binding for the introspection caller. If sufficient information/assurance is missing, **reject**.
5. **Time**: `exp`/`nbf` when present and expiry contract conditions. Never cache past `exp`.
6. **Scope/permission**: the token carries the exact required scope for the route.
7. **Principal type**: `sub`, `client_id`, and grant context are interpreted properly per user/workload/token profile.
8. **Tenant/resource rights**: server-side policy for the user/client on the specific order.
9. **Sender proof**: DPoP/mTLS proof if the access token is key/certificate-bound.
10. **Current state**: whether user/client/tenant/ACL are still permitted per business requirements.

```mermaid
flowchart TD
    A["RS receives Bearer access token"] --> B["POST introspect to trusted AS"]
    B --> C{"HTTP 200 + valid JSON?"}
    C -- "No" --> E503["Deny access; 503/401 per cause"]
    C -- "Yes" --> D{"active === true?"}
    D -- "No" --> E401["401 invalid_token"]
    D -- "Yes" --> F{"Valid iss/aud/time/token purpose?"}
    F -- "No" --> E401
    F -- "Yes" --> G{"Valid PoP proof if required?"}
    G -- "No" --> E401
    G -- "Yes" --> H{"Sufficient scope?"}
    H -- "No" --> E403["403 insufficient_scope"]
    H -- "Yes" --> I{"Subject/client has permission on resource?"}
    I -- "No" --> E403
    I -- "Yes" --> J["Execute business logic"]
```

**The 401/403 codes in the diagram are typical mapping examples** and do not replace specific Bearer/DPoP/API profile requirements.

### 12.1. Introspection Is Authentication Input, Not a Complete Authorization Engine

If the RS sees:

```json
{
  "active": true,
  "scope": "orders:read",
  "sub": "user-123",
  "aud": "https://orders-api.example.com"
}
```

it must still ask: "Is `user-123` allowed to view **order 42 in tenant Alpha**?"

Scope is a coarse grant boundary, not a per-record ACL. Users/clients can be disabled or moved between tenants after token issuance. When needed, current state must be checked.

## 13. Audience Validation and Token Redirection

Suppose an access token is intended for the Payments API:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "https://payments-api.example.com",
  "scope": "payments:refund",
  "sub": "user-123"
}
```

The Orders API must reject this token even though `active:true` and the user appears valid. Otherwise, a token leaked at a less-trusted API could be replayed at another (**cross-resource token replay / confused deputy**).

### 13.1. Audience Can Be a String or an Array

Per JWT/OAuth profile semantics, `aud` may be a string or a list of audiences depending on the introspection format/contract:

```json
{
  "active": true,
  "aud": [
    "https://orders-api.example.com",
    "https://inventory-api.example.com"
  ]
}
```

The RS must verify that it is among the granted audiences and whether policy permits multi-audience tokens. Never substring-match `orders` inside `https://orders-api.example.com.evil.invalid`.

### 13.2. What If the Response Lacks `aud`?

RFC 7662 defines `aud` as an optional field, not required on every response.

Two safe options:

1. AS/RS have an **AS-side audience verification contract** based on the introspection caller's identity, returning `active:true` only for tokens valid for this resource; the RS may rely on that designed and tested guarantee.
2. The RS **requires `aud` in the response** and rejects when missing or mismatched.

Never choose a third option: "no `aud` means the token works for every API."

### 13.3. Resource Indicators

OAuth 2.0 Resource Indicators (RFC 8707) allow a client to request a token targeting a specific resource, if supported by the AS. Introspection helps the RS verify **which resource the token was issued for**; it does not turn a client's requested `resource` into automatic authorization.

## 14. Scope Validation: Never Use Substrings

RFC 7662 `scope` is typically a space-delimited string of scopes:

```json
{"active":true,"scope":"orders:read orders:export"}
```

An RS route requiring `orders:read` might check:

```text
grantedScopes = split scope according to OAuth scope-token rules
require exact "orders:read" in grantedScopes
```

Wrong:

```java
// WRONG: substring can match a different scope.
if (scopeString.contains("orders:read")) {
    allow();
}
```

A token with only `orders:readall` would pass a substring check despite lacking `orders:read`.

Ensure that:

- The scope parser is consistent with RFC 6749 and the AS contract.
- Case-insensitive comparison is not used if scope identifiers are defined as case-sensitive.
- Missing scopes never default to "allow everything."
- Having an `admin` scope never bypasses tenant ACLs.
- Scopes are checked on **every route/action**, not only during initial authentication.

## 15. Subject, `client_id`, Token Purpose, and Grant

### 15.1. `sub` Is Not Always a User

In a token issued for user-delegated authorization:

```json
{
  "sub": "user-123",
  "client_id": "orders-web"
}
```

In a token issued via client credentials:

```json
{
  "sub": "inventory-sync-prod",
  "client_id": "inventory-sync-prod"
}
```

The semantics of `sub` depend on the issuer/profile/grant. An RS must not see `sub` and assume a corresponding end-user exists. Workload tokens need their own principal type and authorization model.

### 15.2. `client_id` Does Not Prove the Sender Holds a Secret

`client_id` in an introspection response describes **the client to which the token was issued**. When a bearer AT is stolen, an attacker presenting the token string causes the RS to see the same `client_id`.

Therefore:

- `client_id` is useful for policies such as "allow only registered clients X/Y."
- It **does not prove** the current caller possesses a client secret, private key, or mTLS certificate.
- To prevent token replay, sender-constrained tokens and profile-specific proof validation are required.

### 15.3. Access Tokens and Refresh Tokens Serve Different Purposes

An AS may support introspection of **refresh tokens**, yet the Orders API must not accept a refresh token as an access token even if the AS says `active:true` in an RT context.

`token_type_hint=access_token` does not by itself prove token purpose. An **introspection contract and policy/type validation** are required so the RS accepts only access tokens.

If the AS provides an extension such as `token_usage="access_token"`, the RS must recognize it as a **profile-specific field**, not an RFC 7662 required claim.

### 15.4. OIDC ID Tokens Must Not Replace ATs

An ID token is issued to the **OIDC client**; its audience is typically the client ID. A resource server serving an API must verify an **access token with the right resource audience**, never accepting an ID token simply because it shares the issuer or has a valid JWT signature.

**Introspection does not turn an ID token into an access token**, nor does it replace ID-token validation at the OIDC Relying Party.

## 16. JWT Access Tokens vs. Opaque Access Tokens: How to Choose Introspection?

| Criterion | Opaque Access Token | JWT Access Token |
| --- | --- | --- |
| Can RS decode claims itself? | No standard way to self-read | Can read JWS payload, but must verify |
| Common status check method | Introspection or lookup via AS | Offline verify; may introspect for revocation |
| Revocation freshness | Near real-time if uncached, depends on AS | Offline JWTs often remain usable until `exp` without extra state checks |
| Network dependency | Introspection needs AS call/cache | Offline verify needs JWKS cache/rotation |
| Token info exposed to client | Opaque does not expose readable claims | JWS payload is usually readable |
| Per-request cost | May add RTT/AS load | Usually low if verified locally |
| Suitability | Per AS/RS capabilities, TTL, and revocation SLO | Per profile and threat model |

### 16.1. Opaque Does Not Automatically Mean "Must Introspect"

An opaque token can be verified by the RS via a shared database or internal lookup under contract. RFC 7662 is **a standardized protocol**, useful when the RS and AS must interoperate independently; it is not the only possible way to validate opaque tokens.

### 16.2. JWT Introspection Still Has Value

Even for a JWT whose signature, `exp`, `iss`, and `aud` are verified locally, the RS may need to know:

- Has the token been revoked?
- Are the grant, client, and subject still active?
- Has a policy version or token family been blocked?
- Are permissions revoked before `exp` reflected at the AS?

An implementation may introspect JWTs to obtain fresher state. **Not every AS supports introspection for JWTs**, and how `active` is computed and which fields are returned require a concrete contract.

### 16.3. Do Not Confuse Introspection with "Decoding a JWT"

Introspection means **querying the AS for status and metadata**. Decoding a JWT merely turns Base64url into JSON, whereas verifying JWS checks the signature against trusted keys/issuer. These are three distinct operations.

```text
decode JWT:
  view claims (untrusted)

verify signed JWT:
  verify integrity, issuer, audience/time/profile

introspect token:
  ask AS how it regards the token at query time

resource authorization:
  decide whether the principal may perform an action on a resource
```

## 17. Sender-Constrained Tokens: Introspection Does Not Prove Possession

Suppose a token is issued with DPoP or mTLS certificate binding. Introspection may provide `cnf` metadata per AS/profile, such as:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "https://orders-api.example.com",
  "cnf": {
    "jkt": "<base64url_jwk_thumbprint>"
  }
}
```

or:

```json
{
  "active": true,
  "aud": "https://orders-api.example.com",
  "cnf": {
    "x5t#S256": "<base64url_certificate_thumbprint>"
  }
}
```

**This is illustrative metadata**, not mandatory in every RFC 7662 response. For sender-constrained tokens, the RS must have a way to obtain and verify the binding per profile.

### 17.1. DPoP

DPoP (RFC 9449) requires the RS to verify a valid proof JWS, which may include:

- Signature from the matching keypair.
- `htm` matching the HTTP method.
- `htu` matching the normalized HTTP target URI per profile.
- `ath` matching the hash of the access token when sent to a protected resource.
- `iat`/nonce/freshness, `jti` anti-replay per profile.
- Proof key matching the token's `cnf.jkt` binding.

**`active:true` does not mean the current DPoP proof is valid.** The AS cannot prove that the requester at the RS possesses the key for a specific HTTP request solely through an introspection response that does not contain the request's proof.

### 17.2. mTLS Certificate-Bound Tokens

If an AT is bound to a certificate, the RS must verify that the TLS client's actual certificate **matches** the binding, e.g., `cnf["x5t#S256"]` per RFC 8705.

If TLS terminates at an API gateway, the backend must receive the certificate identity over a **trusted internal channel**, never trusting an `X-Client-Cert` header set by an Internet caller.

### 17.3. Caller Auth at `/introspect` Differs from Client PoP at the RS

mTLS between the **RS and AS** lets the AS authenticate the **introspection caller**. It is **not** proof that the client calling the Orders API possesses the key bound to the access token.

These are two separate TLS/request contexts:

```text
Client -> Orders API:
  access token + DPoP/mTLS proof (if token-bound)

Orders API -> AS introspection:
  token string + Orders API's own credential

Never confuse these two proofs.
```

## 18. Token Introspection Caching: Trading Freshness for Performance

Calling the AS on every API request can be expensive. Caching introspection responses is often considered, but brings **stale active status**.

### 18.1. Positive Cache

Example:

```text
t=0:
  RS introspects AT0
  AS: active=true, exp=t+300, scope=orders:read
  RS stores validated metadata for at most 20s

t=5:
  Client asks again
  RS uses positive cache entry if still within TTL

t=8:
  Admin revokes AT0 at AS

t=10:
  RS cache still says active=true
  Request might pass until cache expires, unless separate invalidation exists
```

**Therefore, "the AS revoked immediately" does not mean the RS knows immediately while caching a positive response.** Choose TTLs and invalidation mechanisms according to the security SLO.

### 18.2. Cache Keys Must Preserve Boundaries

A logical cache key might include:

```text
issuer / introspection endpoint identity
hash-of-access-token (do not keep raw token as a label)
introspection caller identity / resource policy context
client or token-type profile if relevant
tenant/policy partition when decision is context-specific
```

Do not use:

```text
cacheKey = token.substring(0, 6)
cacheKey = client_id
cacheKey = user_id
```

because collisions could cause different tokens to share results. An implementation can use an **HMAC of the token** with an internal key to index caches/logs without exposing raw bearer tokens via keys; cache values still require protection.

### 18.3. TTL Must Be Capped by `exp`

An illustrative policy:

```text
ttl = min(
    local_positive_cache_max_age,
    max(0, token_exp - current_time - clock_skew_margin)
)
```

If the introspection response lacks `exp`, use only a very short bounded TTL per contract or do not cache when evidence is insufficient. Never cache past expiry.

In addition to `exp`, consider:

- Unexpected authorization grant revocation.
- Client/user disabling.
- Tenant ACL changes.
- Sender proofs/nonces **must not be cached as proven for other requests**.
- High-risk operations may require fresh introspection or immediate policy lookup.
- Propagation/invalidation lag across multiple AS nodes.

### 18.4. Negative Cache

`active:false` can be cached briefly to mitigate token-guessing DoS. However:

- Do not cache forever, as a token could become active after other operations in certain AS lifecycles/token models; policy must match the AS contract.
- Cache keys must reflect exact token/context without mixing users/tenants.
- A long negative cache can cause errors during abnormal state transitions.
- Rate limiting at the RS/AS remains essential.

### 18.5. Caching API Authorization vs. Caching Token State

Do not equate:

```text
Cache introspection:
  AT active, iss, aud, scope, exp...

Cache authorization:
  user/client has permission to view order 42 in tenant Alpha
```

Caching token state may be safe within a given TTL, but it **does not guarantee record-level permissions remain valid**. If authorization decisions are cached, keys must incorporate subject/client/tenant/resource/action/policy version with appropriate invalidation.

## 19. Revocation: How Long Does It Take from AS to RS?

Suppose a token is issued with `exp=t+10 minutes`. The user logs out or an admin revokes the grant at `t+1 minute`.

### 19.1. No Cache

If the RS queries the AS on every request and the AS has consistent revocation state, the next call can receive:

```json
{"active":false}
```

This enables quick cutoff, but increases availability/latency dependencies and requires the AS to maintain state.

### 19.2. 60-Second Cache

If the RS caches `active:true` for 60 seconds, the token may continue to be accepted until the cache expires, unless **push invalidation, a denylist, or an additional policy lookup** exists.

### 19.3. Offline JWT

If the RS verifies only signature/`exp` locally, revoking the grant at the AS **does not alter the already-signed token**. The RS needs short TTLs or an extra state check if early revocation is a goal.

### 19.4. Defining a Revocation SLO

Illustrative description:

```text
Security requirement:
  "When an admin revokes a token, the Orders API must stop accepting
   the token within at most 30 seconds under SLO conditions."

Design consequences:
  - positive introspection cache <= 30 seconds (minus propagation delay)
  - appropriate AS revocation state consistency
  - monitor end-to-end revoke-to-deny latency
  - high-risk operations may bypass cache
```

**30 seconds is only an example**, not an RFC 7662 requirement. Cache TTLs must be chosen based on risk, availability, and business commitments.

## 20. Availability: What Happens When the Introspection Endpoint Is Slow or Down?

### 20.1. "Cascading Failure" Risk During an AS Incident

If every request across 20 APIs introspects through a shared AS, an AS outage can cause the entire API ecosystem to time out. Design needs:

- HTTP client connection pooling.
- Short, explicit timeouts for connect/read/overall.
- Retries **only when justified**, with exponential backoff + jitter.
- Circuit breakers and concurrency limits.
- Short risk-appropriate positive caching, or a distributed state service.
- AS replication and safe regional routing.
- Rate limits, quotas, and monitoring.

**Never use "AS down, temporarily skip auth."** Infrastructure dependency failures must **fail closed**, even if the API returns 503 to clients.

### 20.2. Retries Must Not Forward Tokens to Unknown Hosts

If the introspection endpoint returns `302 Location: https://unexpected.example/introspect`, the HTTP client must not send tokens or RS credentials to the new domain. Configure **no redirect following** or strictly constrained endpoint trust logic.

Never disable TLS certificate validation on CA errors. Fix the trust store/PKI and certificate lifecycle.

### 20.3. 401 or 503 When the AS Does Not Respond?

Distinction guidelines:

- **Token determined `active:false` by AS** → RS may return `401 invalid_token`.
- **Valid token but insufficient scope** → RS may return `403 insufficient_scope`.
- **AS timeout/5xx/lost TLS trust** → RS **has no trusted validation result**; normally return `503` or an appropriate dependency error rather than assuming the token is definitely invalid.
- **RS not allowed by AS to introspect (401/403 from AS)** → endpoint configuration/credential error; do not treat the client token as invalid without proof.

All error branches **grant no access** when no sufficiently trusted authentication decision exists.

## 21. Protecting Tokens When Sent from RS to AS

### 21.1. TLS Is Mandatory in Practice

Introspection requests carry the **raw token** in the body and usually include **RS credentials**. Use HTTPS/TLS, verifying server certificates and hostnames against the configured issuer.

Never send tokens over plaintext HTTP or through unprotected debug proxies. An internal VPC/service mesh does not eliminate the need for transport/trust protection.

### 21.2. Avoiding Token Leaks Across Observability Points

Commonly dangerous places:

- HTTP request/response logging at gateways, proxies, AS, RS.
- Distributed tracing instrumentation capturing form bodies or `Authorization` headers.
- APM/Sentry/crash dumps.
- Debug screenshots, HAR files, or developer chat.
- Metric labels using the token string as an identifier.
- Redis cache keys observable by operators.
- Retry middleware printing the full request on error.

Policy:

- Mask `token` and credentials in forms/headers.
- Log issuer/caller/resource/decision/error code and correlation ID.
- Never log raw `access_token`, `refresh_token`, or client secrets.
- If token correlation is needed for investigation, consider an **HMAC digest** with a separate key, strict retention, and access control.
- Avoid sending raw introspection responses containing PII to logs.

### 21.3. AS Returns Minimal Metadata

Return only the claims the RS needs:

```json
{
  "active": true,
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "scope": "orders:read",
  "exp": 1900000600,
  "iss": "https://auth.example.com"
}
```

If the Orders API does not need email, home address, or full group memberships, the AS should not return them simply because they exist in the token store. **Data minimization** shrinks the PII footprint and blast radius if an RS is compromised.

## 22. Java 17 Example: RS Calling Introspection via HttpClient

Illustrative example using Java 17 `java.net.http.HttpClient` and Jackson Databind to call the AS. It assumes:

- The RS has its own credentials authorized to introspect.
- The AS uses HTTP Basic per a specific registration.
- The introspection URL is **trusted by configuration**, never taken from a client request.
- The token response must contain boolean `active`, `iss`, `aud`, `exp`, and `scope` per the **Orders API's specific contract**.
- This is **educational code**, not a replacement for proven OAuth/JWT security middleware.

### 22.1. Calling HTTP Introspection and Parsing the Response

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.HashSet;
import java.util.Set;

public final class OrdersTokenIntrospector {
    private static final URI INTROSPECTION_ENDPOINT =
            URI.create("https://auth.example.com/introspect");

    private static final String EXPECTED_ISSUER =
            "https://auth.example.com";
    private static final String EXPECTED_AUDIENCE =
            "https://orders-api.example.com";

    private final ObjectMapper mapper = new ObjectMapper();
    private final HttpClient http;
    private final String introspectionClientId;
    private final String introspectionClientSecret;

    public OrdersTokenIntrospector(
            String introspectionClientId,
            String introspectionClientSecret) {

        this.introspectionClientId = introspectionClientId;
        this.introspectionClientSecret = introspectionClientSecret;
        this.http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    private static String form(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    private String basicAuthentication() {
        // RFC 6749 client password auth encoding, when AS uses this method.
        String credentials = form(introspectionClientId)
                + ":" + form(introspectionClientSecret);

        String encoded = Base64.getEncoder().encodeToString(
                credentials.getBytes(StandardCharsets.UTF_8));

        return "Basic " + encoded;
    }

    public VerifiedPrincipal introspect(String rawAccessToken)
            throws Exception {
        if (rawAccessToken == null || rawAccessToken.isBlank()
                || rawAccessToken.length() > 8192) {
            throw new SecurityException("Invalid token input");
        }

        String body = "token=" + form(rawAccessToken)
                + "&token_type_hint=access_token";

        HttpRequest request = HttpRequest.newBuilder(INTROSPECTION_ENDPOINT)
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "application/x-www-form-urlencoded")
                .header("Accept", "application/json")
                .header("Authorization", basicAuthentication())
                .POST(HttpRequest.BodyPublishers.ofString(
                        body, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        if (response.statusCode() != 200) {
            // Do not treat AS 401 as an inactive token.
            // Translate into appropriate exception/service dependency handling.
            throw new IllegalStateException(
                    "Trusted introspection unavailable; HTTP status="
                    + response.statusCode());
        }

        JsonNode json = mapper.readTree(response.body());

        // Strict boolean; do not coerce String "true" to boolean.
        JsonNode active = json.get("active");
        if (active == null || !active.isBoolean()) {
            throw new SecurityException("Invalid introspection schema");
        }
        if (!active.booleanValue()) {
            throw new SecurityException("Access token inactive");
        }

        if (!EXPECTED_ISSUER.equals(json.path("iss").asText())) {
            throw new SecurityException("Wrong token issuer");
        }

        if (!containsExactAudience(json.get("aud"), EXPECTED_AUDIENCE)) {
            throw new SecurityException("Wrong token audience");
        }

        JsonNode exp = json.get("exp");
        if (exp == null || !exp.isIntegralNumber()) {
            throw new SecurityException("Missing numeric expiration");
        }
        if (exp.longValue() <= Instant.now().getEpochSecond()) {
            throw new SecurityException("Access token expired");
        }

        String scope = json.path("scope").asText("");
        Set<String> scopes = parseScopes(scope);
        if (!scopes.contains("orders:read")) {
            throw new SecurityException("Insufficient scope");
        }

        String subject = json.path("sub").asText("");
        if (subject.isBlank()) {
            throw new SecurityException("Missing required subject");
        }

        String oauthClientId = json.path("client_id").asText("");
        if (oauthClientId.isBlank()) {
            throw new SecurityException("Missing token client_id");
        }

        // Pass only verified context into the authorization layer.
        // Per-order/tenant permissions and PoP proof are not yet checked.
        return new VerifiedPrincipal(
                EXPECTED_ISSUER, subject, oauthClientId, Set.copyOf(scopes));
    }

    private static boolean containsExactAudience(
            JsonNode aud, String expected) {
        if (aud == null) {
            return false;
        }
        if (aud.isTextual()) {
            return expected.equals(aud.textValue());
        }
        if (aud.isArray()) {
            for (JsonNode value : aud) {
                if (value.isTextual() && expected.equals(value.textValue())) {
                    return true;
                }
            }
        }
        return false;
    }

    private static Set<String> parseScopes(String scopeString) {
        Set<String> parsed = new HashSet<>();
        for (String scope : scopeString.split(" ")) {
            if (!scope.isEmpty()) {
                parsed.add(scope);
            }
        }
        return parsed;
    }

    public record VerifiedPrincipal(
            String issuer,
            String subject,
            String clientId,
            Set<String> scopes) {}
}
```

### 22.2. Calling from the Resource Server

```java
OrdersTokenIntrospector validator = new OrdersTokenIntrospector(
        System.getenv("INTROSPECTION_CLIENT_ID"),
        System.getenv("INTROSPECTION_CLIENT_SECRET"));

// rawToken = bearer value safely extracted by security middleware.
OrdersTokenIntrospector.VerifiedPrincipal principal =
        validator.introspect(rawToken);

// Then controller/service proceeds:
boolean canRead = orderAuthorizationPolicy.canRead(
        principal.issuer(), principal.subject(), principal.clientId(),
        "tenant-alpha", "order-42");

if (!canRead) {
    throw new SecurityException("Not allowed for this order");
}
```

This snippet also only illustrates the call flow, not a standalone top-level runnable Java file. `orderAuthorizationPolicy` must be designed and implemented separately against trusted data.

### 22.3. Important Limitations of the Example

1. **Does not handle DPoP/mTLS sender proofs**; sender-constrained tokens require suitable middleware verifying the proof on each API request.
2. **Does not verify token purpose** from an explicit profile/extension; the RS must ensure the introspection endpoint is for access tokens and does not accept RTs/ID tokens as ATs.
3. The example **requires `iss`, `aud`, `exp`, `sub`, `client_id` per internal contract**. RFC 7662 does not force the AS to return all fields; if the AS does not support them, redesign the contract rather than relaxing validation arbitrarily.
4. The example does not bound response body size/JSON nesting, nor check duplicate fields, strict Content-Type, or full format validation.
5. Does not check `nbf`, skew, token issuance policy, token type, or issuer-specific custom fields; production needs complete checks.
6. Lacks caching, circuit breaker, retry/backoff, metrics, and async cancellation.
7. Secrets in `String`/env vars are illustrative; production should use a secret manager/workload identity to avoid memory dumps/logs.
8. HTTP Basic is **one** introspection authentication method; mTLS/`private_key_jwt`/dedicated Bearer require different client policies and code.
9. Token size limit 8192 and 3/5-second timeouts are **example configurations**, not RFC requirements.
10. `System.getenv` can return null; production must fail startup on missing credentials rather than sending `"null"` via Basic.
11. Scope parser `split(" ")` is illustrative only; production libraries must enforce RFC scope syntax, limits, and handle Unicode/control chars/duplicate scopes.
12. Exceptions here do not distinguish inactive/insufficient scope/service outage in HTTP API mapping; applications must map 401/403/503 appropriately without exposing exception contents to callers.
13. Because this is opaque-token introspection, the RS **does not verify a signature on the JSON response itself**; trust rests on TLS endpoint/caller auth/contract. With signed introspection response extensions, verify JOSE per profile.
14. Never place raw tokens into exceptions, logs, or publicly accessible cache keys.

**Prefer an OAuth 2.0 Resource Server framework with opaque token introspection support**, audited for issuer/audience/authorities configuration, rather than writing an entire production validator from scratch.

## 23. Middleware and Cache Design Pseudocode

To avoid confusing protocol validation with business authorization:

```text
function authenticateApiRequest(request):
    rawToken = extractExactlyOneBearerToken(request)
    if rawToken missing or malformed or tooLarge:
        return 401 invalid_token

    cacheKey = HMAC(secretCacheKey,
                    trustedIssuer + "|" + resourcePolicy + "|" + rawToken)
    cached = secureTokenStateCache.get(cacheKey)

    if cached exists and cached.notExpiredByLocalPolicy:
        metadata = cached
    else:
        try:
            response = POST configuredIntrospectionEndpoint(
                token = rawToken,
                token_type_hint = "access_token",
                authenticatedAs = thisResourceServer
            )
        catch timeout/TLS/serviceError:
            return 503 dependency_unavailable  # fail closed

        if response is not valid JSON/introspection schema:
            return 503 dependency_unavailable

        if response.active !== true:
            boundedNegativeCache(cacheKey)
            return 401 invalid_token

        metadata = validateIntrospectionMetadata(
            response,
            requiredIssuer = trustedIssuer,
            requiredAudience = thisResourceServerAudience,
            requiredTokenPurpose = access_token,
            expirationAndNotBeforePolicy = policy
        )

        if metadata invalid:
            return 401 invalid_token

        secureShortPositiveCache(
            cacheKey, metadata,
            ttl = boundedByExpRevocationSLOAndPolicy
        )

    if metadata is senderConstrained:
        requireValidProofForThisExactHttpRequest(metadata, request)
        # DO NOT cache PoP decision as a token attribute.

    action = mapEndpointToAction(request.path, request.method)
    if !metadata.scopes containsExact requiredScope(action):
        return 403 insufficient_scope

    principal = mapVerifiedClaimsToUserOrWorkload(metadata)
    if !currentResourcePolicy.allows(
          principal, action, request.tenant, request.resourceId):
        return 403 forbidden

    return nextMiddlewareWithVerifiedPrincipal(principal)
```

**This is pseudocode**, not ready-to-deploy code. `extractExactlyOneBearerToken` must follow the Bearer scheme, handle duplicate headers, limit token length, and reject tokens in query/body unless policy explicitly allows them.

### 23.1. Caching Introspection Results Does Not Mean Caching PoP

If a DPoP token is active and its metadata is cached, each HTTP request must still verify a **fresh DPoP proof** with method, URI, token hash, and replay/nonce checks. Never mark "key already proven once, skip subsequent requests."

### 23.2. Internal Authentication Through a Gateway

If a gateway introspects and forwards info to a backend, ensure:

- Internet requests cannot spoof `X-User-Id`, `X-Scope`, or `X-Client-Id` headers.
- The gateway strips/overwrites caller identity headers before forwarding.
- Proper mTLS/signatures/trust boundaries exist between gateway and backend.
- The backend knows which policies were verified by the gateway and which it must still enforce.
- Avoid forwarding raw bearer tokens across excessive microservices unnecessarily.
- Bind audiences/use downstream token exchange when traversing multiple RSs.

## 24. Multi-Tenant and APIs Sharing an Authorization Server

One AS issues tokens for:

```text
Tenant Alpha -> Orders API
Tenant Beta  -> Orders API
Tenant Gamma -> Payments API
```

A token with `active:true` and `scope=orders:read` does not by itself prove `user-123` may read tenant Beta.

### 24.1. Checking Tenant Outside Introspection

A policy:

```text
verified identity = (iss, sub)
verified client_id = orders-web
verified scope = orders:read
requested tenant = tenant-beta
requested order = order-42

ALLOW iff:
  token active, correct audience/issuer
  scope allows read
  current identity/client belongs to tenant-beta
  order-42 belongs to tenant-beta
  resource ACL permits read
```

Never treat a caller-supplied `X-Tenant-ID` header as authorization proof.

### 24.2. Introspection Callers Can Be Tenant-Scoped

In many systems, the AS only reveals metadata to an RS for tokens belonging to that RS's tenant/resource. Never share a single admin introspection credential across multi-tenant applications without authorization boundaries.

Audit:

- Which RS queried the token?
- Which resource/tenant was requested?
- Did the AS block introspection of out-of-scope tokens?
- Do logs leak identities or permissions of other tenants?

## 25. Common Anti-Patterns

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Only checking that `Authorization` header has a string | Accepts forged tokens | Introspect/verify token |
| Only checking HTTP `200` from AS | Inactive tokens still accepted | Strictly parse boolean `active` |
| Treating `active:"false"` as true | Authentication bypass via runtime truthiness | Enforce JSON type check |
| Treating `active:true` as access to all APIs | Cross-audience access | Check `aud` |
| Treating `active:true` as valid for all resource ACLs | Broken object-level authorization | Enforce per-record policy |
| Using `scope.contains("read")` | Falsely matches `bread` or broader scopes | Exact scope token matching |
| Using `token_type_hint` as proof of access token | May accept refresh/ID tokens | Token purpose/profile binding |
| RS sending client's token as introspection credential | Breaks credential/authorization boundary | Dedicated RS authentication |
| Unauthenticated introspection endpoint | Token enumeration, privacy leak | Require authorization for introspection |
| All RSs share one master introspection secret | Large blast radius | Separate credentials and least privilege |
| Logging `token=<raw AT>` | Bearer token theft | Redaction / HMAC correlation |
| Using GET query containing access token | Token leaked via logs/URLs | POST form body |
| Following redirects to unknown URLs | Token/RS secret exfiltration | Trusted fixed endpoint, no auto redirect |
| Taking endpoint from untrusted `iss` string | SSRF/key substitution | Trusted issuer config/discovery |
| Falling back to HTTP when HTTPS fails | MITM | Fail closed, fix TLS trust |
| Allowing requests when AS times out | Auth bypass during AS downtime | Fail closed |
| Treating AS 401 caller error as inactive AT | Misdiagnosis, user login loops | Distinguish dependency auth failure |
| Caching `active` all day | Revoked tokens remain usable long-term | Bounded cache TTL and invalidation |
| Caching tokens by prefix | Cache collision/token confusion | HMAC/exact token key |
| Caching positive results past `exp` | Expired tokens used | `TTL <= exp` and policy |
| Caching DPoP proof as active token | Skips per-request PoP | Verify proof per request |
| Treating opaque tokens as JWTs | Broken parsing/unverified | Use matching format/profile |
| Skipping revocation because JWT signature is valid | Stale grants/permissions | Introspection/state checks per SLO |
| RS trusts `sub` as user in `client_credentials` token | Principal confusion | Check grant/profile |
| RS accepts ID token instead of AT | Cross-token confusion | Audience/type checks |
| RS accepts RT because introspection says active true | Credential misuse | Token purpose policy |
| Unbounded response body/JSON nesting | DoS/parser attack | Size/type/duplicate limits |
| Introspection returns unneeded email, phone, groups | PII exposure | Minimal metadata |
| Gateway passes unprotected `X-User-Id` | Header spoofing | Trusted gateway boundary |
| Token revoked at AS with no cache SLO | Uncontrolled slow revocation | Define/test revocation latency |

## 26. Introspection Test Matrix

Assumptions:

- Trusted AS: `https://auth.example.com`.
- Introspection endpoint: `https://auth.example.com/introspect`.
- RS: Orders API with audience `https://orders-api.example.com`.
- Caller credential `orders-rs` is authorized by AS to introspect Orders access tokens.
- Orders route `GET /orders/42` requires scope `orders:read` and tenant ACL.
- AS supports opaque tokens; JWT introspection used only where profile allows.

| # | Test Case | Expected Result |
| --- | --- | --- |
| 1 | Valid RS POST introspection, active token | HTTP 200 + valid metadata |
| 2 | Nonexistent token | HTTP 200 + `active:false` |
| 3 | Expired token | HTTP 200 + `active:false` |
| 4 | Revoked token | HTTP 200 + `active:false` |
| 5 | Token belonging to disabled grant | Inactive per AS policy |
| 6 | Token RS is not permitted to introspect per policy | No metadata leaked; inactive/denied per AS policy |
| 7 | RS omits caller credential | AS denies endpoint access |
| 8 | RS sends wrong caller secret | HTTP auth failure, do not assume AT invalid |
| 9 | RS caller has different tenant permissions | No leakage of out-of-scope token info |
| 10 | RS credential revoked | AS stops returning metadata to that caller |
| 11 | Introspection request missing `token` | Invalid request |
| 12 | `token` is empty string/oversized | Rejected per parser/limits |
| 13 | Valid `token_type_hint=access_token` | AS uses hint if supported |
| 14 | Wrong `token_type_hint` | AS still decides based on real token, does not trust hint |
| 15 | RS uses HTTP GET with token in query | Rejected as non-standard request, log risk detected |
| 16 | Duplicate `token` form params | Reject ambiguous request |
| 17 | Form body containing `+/%` encoded properly | AS receives exact raw token value |
| 18 | RS sends token and Basic credential in proper places | AS distinguishes the two credentials |
| 19 | HTTP 200 + `active:false` | Orders API rejects AT |
| 20 | HTTP 200 + `active:"false"` | RS rejects schema |
| 21 | HTTP 200 without `active` | RS rejects schema |
| 22 | HTTP 200 + `active:null` | RS rejects schema |
| 23 | `active:true` + valid issuer/audience/scope | Proceed to resource authorization |
| 24 | `active:true` + wrong `iss` | RS rejects |
| 25 | `active:true` + `aud=Payments API` | Orders API rejects |
| 26 | `active:true` + `aud` array containing Orders | Checked against exact audience/policy |
| 27 | `aud` containing host suffix resembling Orders | No substring match |
| 28 | `aud` missing under requiring profile | RS rejects or relies on explicit AS audience contract |
| 29 | `exp` passed yet `active:true` due to AS bug | RS rejects per local time check |
| 30 | `exp` as string instead of `NumericDate` | RS rejects strict type |
| 31 | `nbf` in the future | RS rejects before valid time |
| 32 | `scope="orders:read"` | Scope check passes |
| 33 | `scope="orders:readall"` | Does not grant `orders:read` |
| 34 | Empty/missing `scope` when route requires one | RS rejects |
| 35 | Scope with unusual control characters | Parser/policy rejects |
| 36 | `client_credentials` token yet RS assumes `sub` is user | Security test catches principal confusion |
| 37 | Active token is a refresh token sent to Orders API | RS rejects token purpose |
| 38 | OIDC ID token presented as Orders Bearer | RS rejects type/audience |
| 39 | Valid signed JWT yet AS returns `active:false` due to revocation | RS rejects per introspection contract |
| 40 | Valid `active:true` opaque AT introspection | RS permits after business policy |
| 41 | User-123 lacks permission on order-42 | RS rejects despite active token |
| 42 | User may read tenant A but requests tenant B | RS rejects |
| 43 | DPoP-bound AT missing DPoP proof | RS rejects |
| 44 | DPoP proof wrong `htm`/`htu`/`ath` | RS rejects |
| 45 | DPoP proof replays `jti` | RS rejects per replay policy |
| 46 | mTLS-bound AT uses wrong certificate | RS rejects |
| 47 | Valid RS→AS mTLS yet client→RS lacks PoP | Do not confuse RS auth with sender-binding |
| 48 | AS timeout with no RS cache | Fail closed; dependency error |
| 49 | AS HTTP 500 | Fail closed; bounded retries |
| 50 | AS HTTP 401 due to bad RS secret | Fail closed; configuration alert |
| 51 | AS returns 302 to external domain | RS does not forward token to redirect |
| 52 | Invalid TLS server cert | RS drops connection |
| 53 | Client tries to control introspection endpoint URL | RS prevents SSRF |
| 54 | AS returns malformed JSON/duplicate fields | RS rejects |
| 55 | AS returns huge response body | RS bounds parse/size |
| 56 | Active positive cache entry when token is revoked | Check stale window and revocation SLO |
| 57 | Positive cache past `exp` | Must not be accepted |
| 58 | Cache keys of two tokens share prefix | No collision |
| 59 | Shared cache holds another tenant's token data | Reject/enforce proper trust partition |
| 60 | Cached DPoP status with invalid new proof | RS still rejects |
| 61 | 1,000 concurrent requests with same token | No AS stampede; single-flight/rate limit |
| 62 | AS rate limit 429 | RS backs off, no retry storm |
| 63 | AS down with expired cache TTL | Fail closed |
| 64 | Token in access logs, traces, or metric labels | Security test fails |
| 65 | Introspection returns PII beyond Orders' needs | Privacy review flags |
| 66 | Gateway receives forged `X-User-Id` header | Not converted into verified principal |
| 67 | Client-credentials token sent to wrong RS | Audience check rejects |
| 68 | Token `active:true` yet client disabled per RS policy | RS rejects if policy requires |
| 69 | AS revocation state changes after caching | Test actual invalidation/TTL |
| 70 | OIDC UserInfo token used as Orders API token | Reject per type/audience contract |
| 71 | Introspection authentication method violates registration | AS rejects |
| 72 | Introspection caller key/secret rotation | Safe transition, old credential revoked |
| 73 | AS returns `active:false` with extra PII | Privacy test catches disclosure |
| 74 | Unknown token yet response leaks username/tenant | Test fails |
| 75 | RS status mapping 401 vs 403 vs 503 | Accurate cause, no fail-open |

### 26.1. End-to-End Integration Testing Across the Entire Path

```text
OAuth client requests access token at AS
  -> AS issues AT with audience/scope
  -> Client sends AT to Orders API
  -> RS extracts Bearer token, validates input
  -> RS authenticates at /introspect
  -> AS returns active + appropriate metadata
  -> RS checks issuer/audience/time/purpose/scope
  -> RS verifies PoP if token-bound
  -> RS checks resource/tenant ACL
  -> Response + audit
  -> Revoke/grant change
  -> Measure time from revoke until RS rejects token
```

This constitutes true end-to-end security testing; testing only that a `/introspect` controller returns `200` does not prove the API is secure.

## 27. Case Study A: Opaque Token Revoked Mid-Session

**Context:** A user is calling the Orders API with an opaque access token. The token has 10 minutes left before expiry; an admin detects account compromise and revokes the grant immediately.

### 27.1. Old Design

RS cache:

```text
token -> active=true
ttl = 10 minutes (equal to exp)
```

Even though the AS returns `active:false` immediately after revocation, the RS does not re-query until the cache expires. The attacker can continue using the bearer token over a wide window.

### 27.2. Improved Design

1. Determine the maximum acceptable cutoff time for the Orders API.
2. Cache `active:true` for a shorter period, with a safety margin and capped by `exp`.
3. For very sensitive endpoints, require fresh introspection or a state lookup.
4. If supported by the AS, use event-driven invalidation/denylists to reduce revocation lag.
5. Measure **revoke-to-deny latency** across regions/pods.
6. Retain audience/scope/resource ACL checks on every request, even on cache hits.

**Lesson:** Introspection provides the state-checking path, but **cache policy determines actual freshness**.

## 28. Case Study B: AS Reports Active, Wrong Audience

**Context:** A company shares one authorization server between Orders API and Payments API. An access token with audience Payments is leaked. An attacker sends it to the Orders API.

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "https://payments-api.example.com",
  "scope": "payments:read",
  "sub": "user-123"
}
```

### 28.1. Faulty Validator

```text
if response.active:
    user = response.sub
    allow()
```

If the Orders API only checks `active`, a token meant for Payments works at Orders — breaking resource boundaries.

### 28.2. Correct Validator

```text
require active == true
require issuer == trusted issuer
require audience includes Orders API
require scope includes route permission
require token is OAuth access token
require time valid
require current user/client/tenant/order rights
```

The Orders API returns `401 invalid_token` or the appropriate profile error because the token is not for that resource. Do not reveal details such as "this token belongs to Payments API" to the caller.

**Lesson:** An **active** token is not necessarily a token **for the right recipient**.

## 29. Case Study C: Introspection Endpoint Abused as a Token Oracle

**Context:** An AS exposes `/introspect` publicly and returns:

```json
{
  "active": false,
  "username": "alice",
  "client_id": "finance-app",
  "reason": "user_disabled"
}
```

for any token string submitted by an attacker.

### 29.1. Risks

- Attackers use the endpoint to enumerate accounts/tokens/grants.
- Leaks usernames, clients, tenants, and account statuses.
- Attackers can overload the AS with millions of token guesses.
- Real credentials may leak through endpoint logs.

### 29.2. Design Fix

1. **Require authentication/authorization of the introspection caller.**
2. Restrict which token types/resources each RS may query.
3. For inactive/unknown tokens, return minimally `{"active":false}`.
4. Rate limits, quotas, anomaly detection, and safe logging.
5. Never return raw tokens, secrets, or unnecessary PII.
6. Test from an **unauthorized RS identity** and from the public Internet.

**Lesson:** The introspection endpoint is itself **a security-sensitive API**, not a "public JWT decoder" service.

## 30. Production Deployment Checklist

1. **Issuer:** Does the RS use the right trusted AS/issuer and introspection endpoint?
2. **Transport:** HTTPS/TLS, hostname/certificate validation, no untrusted redirects?
3. **Caller auth:** Does the AS require and verify the RS's own credentials?
4. **Caller authorization:** Is the RS permitted to introspect only tokens/resources/tenants within its authority?
5. **Request:** Form-encoded POST with required `token` and optional `token_type_hint`?
6. **No leaks:** Are raw tokens absent from URLs/queries/logs/metrics/traces?
7. **Schema:** Boolean `active` enforced; response fields parsed with strict types?
8. **Inactive:** Does `active:false` disclose no metadata, and does RS reject the token?
9. **HTTP errors:** Does the RS distinguish AS 401/5xx/timeouts from inactive tokens?
10. **Audience:** Does `aud` match the RS, or is there a trusted AS-side audience contract?
11. **Issuer:** Does `iss` match the issuer if the field is used/profile-required?
12. **Time:** Are `exp`/`nbf`/`iat` and clock skew/TTL checked per contract?
13. **Token purpose:** Accept only OAuth access tokens, rejecting RTs/ID tokens?
14. **Scopes:** Exact scope-token parsing, route-level scope policies?
15. **Subjects:** Distinguish user vs. workload/`client_id`, without assuming `sub` is an email?
16. **Resource rights:** Are tenant/row-level ACLs and current state checked?
17. **PoP:** Do DPoP/mTLS-bound tokens undergo proof verification on **every request**?
18. **Cache:** Is positive TTL bounded by `exp`/revocation SLO; negative TTL short?
19. **Cache key:** Raw tokens protected; partitioned by issuer/resource/caller context where needed?
20. **Outages:** Are AS timeouts/5xx handled fail-closed with backoff/circuit breakers?
21. **Performance:** Connection pooling, single-flight, rate limiting, and latency measurement?
22. **Rotation:** Do RS introspection credentials have secret/cert/key rotation and revocation?
23. **Gateway:** Internal identity headers anti-spoofed; backend aware of which policies were verified?
24. **PII:** Does the AS return only needed metadata to the RS without exporting excess profile data?
25. **Revocation:** Is revoke-to-deny latency measured across nodes/regions?
26. **Tests:** Tests cover active/inactive/error/status, audience, scope, type, PoP, cache, AS outage, and token leakage?
27. **Monitoring:** Audits include caller/resource/decision/request ID without raw credentials?
28. **Ownership:** Have the AS team and RS team agreed on the introspection contract, required metadata, and SLOs?

## 31. Summary

**Resource server sending a token for verification** is the core pattern of OAuth 2.0 Token Introspection (RFC 7662). A client presents an access token to an API; **the API sends that token** to the authorization server's introspection endpoint via **form-encoded HTTP POST**, while proving its identity/authority to use the endpoint with **the RS's own credentials**. The AS returns JSON `active` and metadata matching the caller's permissions.

Distinctions you cannot ignore:

- **`active:false` + HTTP 200**: the token is not accepted; distinct from **HTTP 401 from the AS** caused by an unauthorized RS caller.
- **`active:true`**: the AS regards the token as active, **not yet proving audience, scope, resource permissions, or sender proof**.
- **Opaque and JWT**: both can use introspection per AS profile; offline JWT validation does not automatically synchronize revocations.
- **`token_type_hint`**: only a lookup hint, **never confirming token purpose**.
- **PoP and caller authentication**: an RS authenticating to the AS does not replace the client's DPoP/mTLS proof at the API.
- **Caching**: reduces latency/AS load but introduces a stale-status window on revocation; requires clear TTLs, SLOs, and fail-closed behavior.

A trustworthy system combines **introspection caller authorization, issuer/audience/time/token-type validation, exact scope matching, current resource authorization, safe caching, revocation, and defenses against token theft/replay**. This ensures an `active:true` result is never misread as "allowed to do anything."

## Standards and Further Reading

- **RFC 7662 — OAuth 2.0 Token Introspection:** introspection request, response, `active`, caller authorization, and security considerations.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, client authentication, access/refresh tokens, and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** presenting tokens to resource servers, `WWW-Authenticate`, `invalid_token`, and `insufficient_scope`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** mechanisms for revoking tokens/authorization grants.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** issuer and `introspection_endpoint` discovery.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource-targeted tokens and audience restriction.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token claims/profile and RS validation.
- **RFC 7519 — JSON Web Token (JWT):** issuer, subject, audience, `NumericDate`, and token metadata.
- **RFC 8725 — JSON Web Token Best Current Practices:** preventing algorithm confusion and cross-token substitution.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token misuse, least privilege, credential replay, and refresh-token protection.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens, proof validation, and anti-replay.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate binding and mTLS.
- **OpenID Connect Core:** ID token/UserInfo are separate identity artifacts, not replacements for access-token introspection.
- **OWASP OAuth2 Cheat Sheet / API Security Top 10:** protecting OAuth tokens, API authorization, and avoiding broken object-level authorization.
