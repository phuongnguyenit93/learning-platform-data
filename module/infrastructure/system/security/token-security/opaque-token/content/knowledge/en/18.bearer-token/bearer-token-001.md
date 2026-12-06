# What a Bearer Token Is

## 1. Concept of a Bearer Token in OAuth 2.0

A **Bearer token** is a credential where **the party holding the token can present it to access a resource**, without needing additional proof that it possesses a separate cryptographic key bound to the token. In OAuth 2.0, **RFC 6750 — OAuth 2.0 Bearer Token Usage** describes how a client uses a Bearer access token to call a **Resource Server (RS)**.

The name *Bearer* emphasizes the **possession-based** principle: *anyone who holds a valid token can attempt to use it*. This is a security property of **how the token is used**, not a guarantee that the request is always allowed. The RS must still verify that the token is active, has the right audience, has the required scope, and that the caller is authorized for the specific resource.

Example:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_7N9...opaque-example
Accept: application/json
~~~

In the request above:

- `Authorization` is the HTTP request header carrying the credential.
- `Bearer` is the **authentication scheme** telling the RS how to process the credential.
- `ot_7N9...opaque-example` is an **illustrative token value**, not a mandatory standard format.
- The RS must verify the token **according to the AS–RS contract** and enforce policy before returning the order.

**Most important point:** if an attacker obtains a valid Bearer access token, they can send `Authorization: Bearer <token>` just like a legitimate client and **have the opportunity to be accepted at the API for which the token was issued**, while the token remains unexpired and unrevoked. Therefore, a Bearer token must be protected **like a short-lived password**.

This lesson belongs to the **Bearer token** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The content connects Bearer usage with **opaque access tokens**, JWT, RFC 7662 introspection, scope, audience, lifetime, revocation, caching, and fault tolerance when designing a secure token verification system.

## 2. Bearer Is a Usage Method, Not a Token Format

A common misconception is treating *Bearer token* as synonymous with *JWT*, or viewing *opaque token* as a type of authentication opposite to Bearer. In fact, these are **two different axes**:

| Axis | Question | Example |
| --- | --- | --- |
| **Usage method / token type** | What must the sender prove when presenting the token? | Bearer: possession of the token; sender-constrained: also requires key/certificate proof |
| **Format / verification method** | What information does the token string contain and how does the RS verify it? | Opaque reference token: typically introspection; JWT JWS: typically signature + claims verification |

Example of three configurations:

| Token | Token on the wire | What does the RS need to do? |
| --- | --- | --- |
| **Opaque Bearer** | `Authorization: Bearer <random-reference>` | Introspect via trusted AS, check `active` and policy |
| **JWT Bearer** | `Authorization: Bearer <signed-jwt>` | Verify signature, issuer, audience, time, scope, and policy |
| **Sender-constrained access token** | Protocol according to binding type, e.g., DPoP or mTLS | Must also check the proof or certificate bound to the token |

A JWT can be used under the Bearer scheme if it is issued to be used as a Bearer access token. A random opaque string can also be a Bearer access token. **Do not infer the token type from whether the string contains dots**; rely on the token response, API rules, and issuance contract.

### Comparison with Proof-of-Possession

A Bearer token **does not require** proof of a caller's separate private key when used at the RS. Conversely, with a **sender-constrained token**, the sender must present proof that someone who only holds the token string cannot forge on their own:

- **mTLS certificate-bound access token** (RFC 8705): the RS verifies certificate binding according to the protocol.
- **DPoP-bound access token** (RFC 9449): the request includes a DPoP proof signed with the corresponding key; token type and usage scheme follow DPoP rules, and **a Bearer header alone must not be considered sufficient**.

Sender-constraining can reduce damage if **only the token string** is leaked, but scope, audience, expiration, revocation, and business authorization checks are still required. If both the token and the corresponding key/certificate are stolen, the risk still remains.

## 3. Which OAuth Roles Does a Bearer Token Participate In?

OAuth 2.0 typically has four roles:

1. **Resource Owner:** the entity that has rights over the data; usually the user in a delegated authorization flow.
2. **Client:** the application that wants to access resources under a grant approved by the AS.
3. **Authorization Server (AS):** verifies the grant, issues access tokens, and may manage token state.
4. **Resource Server (RS):** the API that receives the token, verifies it, and enforces access rights.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Resource Owner
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Yêu cầu cấp token theo grant hợp lệ
    opt Grant có sự tham gia người dùng
        AS->>U: Xác thực và consent theo policy
        U-->>AS: Quyết định ủy quyền
    end
    AS->>AS: Xác minh grant, client, scope, audience
    AS-->>C: access_token + token_type=Bearer
    C->>RS: Authorization: Bearer <access_token>
    RS->>RS: Xác minh token và áp dụng authorization
    RS-->>C: API response hoặc Bearer challenge
~~~

**A Bearer access token is different from a user's login session.** The AS may authenticate the user at the Authorization Code step, but the RS does not necessarily re-perform login; the RS verifies **a token representing a grant**. With `client_credentials`, a Bearer token may represent a **service**, with no end user.

An access token is also **not a refresh token**. An access token is used at the RS; a refresh token (if issued) is used with the AS to request new tokens according to policy and must be protected by separate mechanisms. **Do not send a refresh token to a Resource Server** as an access token.

## 4. How Does a Client Receive a Bearer Access Token?

A simple example with a **confidential client** using `client_credentials`:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports.read
~~~

The AS checks client authentication, client registry, allowed grant, scope, and resource/audience according to policy. Example response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ot_q4S...illustrative-reference",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports.read"
}
~~~

Here:

- `access_token` is the credential the RS will receive; **the client does not generate this value itself**.
- `token_type: "Bearer"` indicates how the token is used.
- `expires_in: 900` illustrates a 900-second lifetime from the time of response in the protocol context.
- `scope` is the actual permission granted when the AS needs to disclose it; it is not automatically identical to the requested scope.
- `Cache-Control: no-store` and `Pragma: no-cache` help prevent unintentional HTTP caching of responses containing credentials.

**Do not confuse HTTP Basic at the token endpoint with Bearer at the resource endpoint.** Basic in the example is used to authenticate **the client to the AS**; Bearer uses the **access token to call the RS**. The two credentials differ in role, storage location, and access rights.

### Authorization Code + PKCE

In user-facing applications, a common flow is **Authorization Code + PKCE**. The client requests a code with `scope` and `code_challenge`; after the AS checks the grant and `code_verifier`, the client receives an access token that may carry `token_type=Bearer`.

PKCE protects exchanging the authorization code. It **does not** turn the subsequent Bearer access token into a sender-constrained token. If the access token string is stolen, another party can still try using the token at the RS without needing the `code_verifier`.

With a public client, do not treat a secret embedded in browser/mobile code as a secret that can be kept. With a confidential client, the AS still authenticates the client according to the registered method; PKCE and client authentication solve two different problems.

## 5. Three Ways to Present a Bearer Token According to RFC 6750

RFC 6750 defines ways to carry a Bearer token in HTTP. **The Authorization header is the preferred method** in most modern APIs.

### 5.1. Authorization Header — Recommended Method

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_q4S...illustrative-reference
Accept: application/json
~~~

Advantages:

- HTTP has a dedicated credential mechanism in `Authorization`.
- Lower risk of being recorded in URLs, browser history, or referrers than query parameters.
- Fits common middleware/frameworks, gateways, and HTTP tools.

It is still necessary to **mask `Authorization` in logs, traces, HTTP errors, proxies, and APM**, rather than assuming every system does so automatically.

### 5.2. Form-Encoded Body — Only When Meeting Standard Conditions

RFC 6750 also describes sending a Bearer token in a body with `Content-Type: application/x-www-form-urlencoded`, subject to conditions such as proper encoding, a single-part body, and an appropriate HTTP context. Example for syntax illustration only:

~~~http
POST /legacy-resource HTTP/1.1
Host: api.example.com
Content-Type: application/x-www-form-urlencoded

access_token=<opaque-access-token>&operation=read
~~~

Do not use this arbitrarily for JSON, multipart, or the GET method just for ease of implementation. This method is discouraged when the Authorization header can be used, as it may leak tokens into application logs or body-processing mechanisms.

### 5.3. URI Query Parameter — Should Not Be Used

One form described by RFC 6750 for compatibility is:

~~~http
GET /api/orders/123?access_token=<opaque-access-token> HTTP/1.1
Host: api.example.com
~~~

**Do not design new APIs using this method.** URLs can appear in:

- Browser history, bookmarks, copy/paste, and screenshots.
- Reverse proxy/access logs, CDNs, and monitoring.
- Referrer when redirecting/accessing other resources.
- Analytics, cache keys, or systems that store URLs long-term.

If a legacy product must maintain compatibility, specific risk assessment and safeguards are required, with a plan to migrate to the Authorization header. A Bearer token in a URL is still a **reusable credential**.

### Do Not Send Multiple Credential Sources in the Same Request

The client **must not** use multiple Bearer token transmission methods in the same request (for example, both header and query/body). The RS should reject requests with multiple conflicting token sources, rather than "preferring the first one" without a clear contract; avoid token confusion between proxies, gateways, and applications.

## 6. `Authorization: Bearer` Syntax and What Must Not Be Inferred

When using the Authorization header, the scheme is `Bearer` under the HTTP authentication framework. The token value can be an unpredictable string conforming to the RFC 6750 bearer credential syntax; **it does not have to be a JWT, structured Base64url, or have a specific prefix**.

Input checks that can be performed:

- Whether a credential is present in the agreed channel.
- Whether the header is valid in syntax, size, and count.
- Whether tokens are present in multiple sources simultaneously.
- Whether the request goes over HTTPS/TLS and proxy layers do not leak the credential.

Checks that are **insufficient for authentication**:

~~~text
if token.startsWith("ot_"):
    trust_token()                 # Sai

if token.length > 32:
    assume_valid()               # Sai

if token contains two dots:
    assume_jwt_is_valid()        # Sai

if header["X-User"] == "admin":
    grant_admin_authority()      # Sai
~~~

An opaque token has no claim structure that the RS is permitted to read. With a JWT, simply decoding the payload is also insufficient; the signature and all required claims must be verified. **The Bearer header syntax is only a way to present a credential**, not an authentication result.

## 7. How Bearer Access Tokens Differ from Session Cookies, API Keys, and ID Tokens

| Mechanism | Common use | Points to note |
| --- | --- | --- |
| **OAuth Bearer access token** | Client calls RS within grant scope | Holding the token allows use; requires scope, audience, expiry, revocation |
| **API key** | Identifies application or controls API per custom contract | Does not by default carry OAuth's user delegation/consent model |
| **Session cookie** | Browser presents session to web application | Cookies are sent automatically per browser rules; must assess CSRF, SameSite, HttpOnly, Secure |
| **OIDC ID token** | Client confirms user authentication event info in OpenID Connect | Not by default an access token to present at an RS |
| **Refresh token** | Client requests new access token from AS | Not sent to RS, requires anti-replay/rotation and storage protection |

A Bearer access token can be used in a cookieless system. A website can also use a **Backend For Frontend (BFF)** that keeps tokens on the backend and only returns a session cookie to the browser to reduce the likelihood of browser-side JavaScript reading the access token. Even then, the BFF must still design appropriate CSRF/session policies.

**Do not equate "having a JWT" with "being logged in"** and do not use an ID token as an access token just because both have JWT-like strings. The ID token's audience is typically aimed at the client; the access token must be aimed at the appropriate RS.

## 8. Bearer Access Token Lifecycle: Issuance, Usage, Expiration, Revocation

A Bearer token is issued by the AS for a **specific lifetime and scope of permissions**. With an opaque reference token, the AS may store:

~~~text
token = BASE64URL(CSPRNG(32 bytes))
lookup_index = HMAC_SHA256(as_lookup_key, token)

TokenStore[lookup_index] = {
    client_id: "shop-web",
    subject_id: "user-42",
    issuer: "https://auth.example.com",
    audiences: ["https://api.example.com/orders"],
    granted_scopes: ["orders.read"],
    issued_at: now,
    expires_at: now + 900 seconds,
    revoked_at: null
}
~~~

This is an **illustrative internal model**, not a mandatory OAuth schema. Using a CSPRNG to generate a sufficiently random reference token and an HMAC index is one implementation option; the HMAC key, Token Store, backups, and query permissions must be protected.

~~~mermaid
stateDiagram-v2
    [*] --> Active: AS cấp Bearer token
    Active --> Expired: Đạt thời điểm hết hạn
    Active --> Revoked: Token/grant bị thu hồi
    Active --> Disabled: Client/grant không còn hiệu lực
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

**Distinguishing states:**

- **Expired:** the token has passed its expiration time per AS/RS policy.
- **Revoked:** the AS or an authorized party invalidated the token before expiration.
- **Disabled:** the AS no longer allows using the token due to the associated grant/client or policy.

At the RS, a revoked or expired token must be rejected, **even if the Bearer token string remains in client memory**. If the RS has a cache, there may be a short window where the RS has not yet seen the new revocation state; this delay must be bounded and measured.

## 9. Resource Server Verifies Opaque Bearer Token via Introspection

With an **opaque token**, the RS does not need to read metadata from the token string. According to **RFC 7662**, the RS can send the token to the introspection endpoint of a trusted AS.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant ST as Token Store
    C->>RS: GET /api/orders/123 + Authorization: Bearer opaque
    RS->>RS: Trích Bearer credential đúng quy tắc
    RS->>AS: POST introspection qua HTTPS + xác thực RS
    AS->>ST: Tìm token, kiểm tra active/expiry/revocation
    ST-->>AS: Trạng thái + granted scopes + audiences
    AS-->>RS: active + scope + aud + iss + exp ...
    RS->>RS: Token policy + scope + ACL
    RS-->>C: 200 / 401 / 403 / lỗi hạ tầng
~~~

Illustrative introspection request:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

This HTTP Basic credential belongs to the **RS authorized by the AS to introspect**, not the token or secret of a browser client. The AS must **authenticate and authorize the introspection caller**; otherwise, the endpoint can be abused to probe for token existence and harvest sensitive metadata. `token_type_hint` is only an optional hint.

Example response when the token is active:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

**RFC 7662 notes:**

- `active` is a **required Boolean** in a successful introspection response.
- `scope`, if present, is a space-separated string of scopes.
- `aud`, if present, is a string or list of strings.
- `iss`, `aud`, `scope`, `exp`, and other metadata are **optional per the RFC**, but may be **required data under the AS–RS contract**.
- `exp`, `iat`, `nbf`, if provided, use Unix timestamps in seconds.

For an inactive token:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

**HTTP 200 with `active:false` is not successful authentication.** Network errors, TLS errors, timeouts, HTTP 5xx, or the AS rejecting the RS's introspection credentials are **verification/infrastructure errors**, and must not be turned into `active:true`.

## 10. `active:true` Is Not Enough: Scope, Audience, Issuer, and Business Authorization

A Bearer token is only presented evidence. Before creating a successful authentication and processing the resource, the RS must check the **token acceptance policy**.

| Condition | Question to answer | Risk if omitted |
| --- | --- | --- |
| **Trusted source** | Does the metadata come from the right AS/introspection endpoint over a verified channel? | Trusting a fake AS or wrong tenant |
| **State** | Is `active` strictly Boolean `true`? | Accepting fake/expired/revoked tokens |
| **Audience** | Was the token issued for the current RS? | Token substitution across APIs |
| **Issuer** | Does the token belong to an issuer/tenant the RS is allowed to trust? | Trust domain confusion |
| **Lifetime** | Has the token not reached `exp`, has it reached `nbf` if contracted, are clocks managed? | Continued use outside validity period |
| **Scope** | Was the token granted the scope required by the endpoint? | Allowing operations outside the grant |
| **Sender constraint** | For key/certificate-bound tokens, is the proof valid? | Bypassing token theft binding |
| **ACL/Business authorization** | Is the caller allowed on this specific record? | IDOR/BOLA, data privilege escalation |

Example:

~~~text
Expected issuer:  https://auth.example.com
Expected audience: https://api.example.com/orders
Required scope:   orders.read

Introspection:
  active = true
  iss = https://auth.example.com
  aud = [https://api.example.com/payments]
  scope = "orders.read"

Decision: REJECT, vì token không dành cho Orders API.
~~~

Even if the `orders.read` scope matches, the Payments audience is still wrong. If the token has the right audience and scope but `user-42` does not own order `999`, the RS continues to **deny business authorization**.

### When Introspection Does Not Return Audience or Issuer

RFC 7662 allows omitting `aud`/`iss`. If the RS needs these two attributes, there must be a **clear contract**:

- The AS returns the metadata and the RS checks an exact match; **or**
- The AS commits to audience-aware introspection: only returning `active:true` for tokens intended for the authenticated RS caller; the issuer is bound by the trusted endpoint/tenant.

**RFC 7662 does not guarantee the second condition by default.** When metadata is missing and there is no equivalent guarantee, the RS must reject the token instead of guessing the audience from scope or username.

## 11. Creating Authentication from a Verified Bearer Token

At the application layer, an **Authentication** typically describes the principal and authorities accepted by the RS. Logical steps:

~~~text
function authenticate_and_authorize(request):
    token = extract_single_bearer_credential(request)
    if token is missing_or_malformed:
        return 401

    info = introspect_trusted_as_or_use_fresh_context_cache(token)
    if info is timeout_or_protocol_failure:
        return verification_unavailable()  # ví dụ HTTP 503
    if info.active is not Boolean true:
        return 401

    if not expected_issuer_audience_and_time_policy(info):
        return 401
    if not required_sender_proof_valid_if_applicable(info, request):
        return 401

    principal = map_verified_user_or_service_identity(info)
    authorities = exact_scopes(info.scope).map(scope => "SCOPE_" + scope)
    authentication = AuthenticatedPrincipal(principal, authorities)

    if "SCOPE_orders.read" not in authorities:
        return 403
    if not order_acl_allows(principal, request.order_id):
        return 403
    return handle_order_request(authentication)
~~~

This is **pseudocode**. With pure Bearer tokens, there is no separate sender proof; the proof branch applies only when the system **actually supports sender-constrained tokens**. Do not add a fake DPoP check and assume ordinary Bearer tokens are protected.

A serious bug:

~~~text
if request.header("Authorization").startsWith("Bearer "):
    authentication = authenticated(true)   # SAI: mới chỉ thấy header
~~~

The system must not create a successful authentication just because the header looks like Bearer. Verify the token **first**, then authorize the endpoint and data **afterward**.

## 12. HTTP 401, HTTP 403, and WWW-Authenticate

RFC 6750 describes the **Bearer challenge** and error codes for the RS to respond to requests.

| Case | Classification | Typically appropriate response |
| --- | --- | --- |
| Missing credential at endpoint requiring access token | No token provided | 401 with `WWW-Authenticate: Bearer`; usually omit `error` when no authentication was attempted |
| Bearer header violates protocol usage or multiple token methods used | `invalid_request` | Usually 400, with appropriate Bearer challenge |
| Fake, expired, revoked token, or not intended for RS | `invalid_token` | Usually 401 |
| Valid token but missing scope | `insufficient_scope` | Usually 403 |
| Valid token, sufficient scope, but no permission on record | Business authorization failure | 403 or 404 per policy against disclosing data existence |
| AS introspection timeout/5xx, no valid cache | System error, **unverified** | Fail closed; may return 503 |
| AS returns 401 due to wrong RS introspection credential | Authentication error **RS with AS** | Do not conclude client's token is invalid; report appropriate operational error |

Example when no Bearer credential is present:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

Example when the token is no longer valid:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Example of insufficient scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
~~~

**Do not let error messages expose raw tokens, usernames, sensitive introspection contents, or internal verification details.** The `error_description` field, if used, must have a disclosure level appropriate for the recipient.

## 13. Protecting Bearer Tokens from Theft and Abuse

A Bearer token relies on the **secrecy of the token string itself**: no separate private key is needed to present it. Therefore, everywhere the token travels or is stored is an attack surface.

| Risk | How it happens | Mitigation |
| --- | --- | --- |
| **Network eavesdropping** | Plain HTTP or misconfigured TLS | Enforce HTTPS, verify certificates, protect internal connections |
| **Log token leakage** | Reverse proxy/access log, APM, debug log records Authorization | Redact headers/credentials, audit log access |
| **Token in URL** | `?access_token=` enters referrer/history | Use Authorization header, avoid query tokens |
| **XSS in browser** | Malicious script reads JS-accessible token | Prevent XSS, CSP, consider BFF keeping tokens on backend |
| **Insecure device storage** | Token stored plaintext in config or file | Appropriate secret storage, restrict access and lifecycle |
| **Overly broad scope/audience** | One token usable across many APIs and operations | Least privilege, separate tokens per audience, suitable TTL |
| **Token replay** | Another party resends captured Bearer token | Reduce lifetime and privileges, revoke, sender-constraining when needed |
| **Unrevoked token after incident** | Leaked token remains active | Monitoring, anomaly detection, and revocation mechanisms |
| **Excessive data operation** | Right scope but modifies another user's object | Check ownership/tenant/ACL on every request |

**Do not pass Bearer tokens to the frontend if the backend can hold credentials more securely** under an appropriate architecture, such as BFF. When the client is a browser or mobile app, storage depends on the threat model; there is no single local storage/cookie option safe for every model.

### BFF, Cookies, and CSRF

A BFF can hold the Bearer access token on the backend and issue a protected session cookie to the browser. This approach reduces exposing the access token to JavaScript, but **cookies are automatically sent by the browser** per policy, so appropriate CSRF protection/SameSite, Secure, HttpOnly, session fixation defenses, and origin controls are required.

**A Bearer header does not automatically solve XSS; a cookie does not automatically solve CSRF.** Choose a model based on real attack surfaces and accompanying controls.

## 14. Token Entropy, Storage, and Least Privilege

An opaque reference Bearer token should be **unpredictable**. If the AS uses sequential numbers, timestamps, or usernames as tokens, attackers can try guessing valid tokens.

Design example:

~~~text
random_bytes = CSPRNG(32)
opaque_token = BASE64URL_NO_PADDING(random_bytes)
token_id = HMAC_SHA256(as_lookup_secret, opaque_token)
~~~

Generating a true **32 random bytes** provides roughly **256 bits of entropy** before encoding. Base64url is only a byte-representation encoding, **not encryption that keeps secrets**. Do not hardcode tokens in source code, public unit test snapshots, CI logs, or dashboards.

**The AS does not necessarily need to store the plaintext token** if it can look up a secure digest/HMAC. Distinguish:

- **Token value:** credential the client must keep secret.
- **Token index/digest:** internal lookup detail at the AS.
- **Metadata:** client, subject, granted scope, audience, expiry, revocation state.

Do not expose the Token Store directly to the RS so the RS can "do quick self-checks." The introspection contract keeps token state access centralized and can manage metadata limits by RS identity.

### Least Privilege for Bearer Tokens

The AS should issue:

1. **Narrow audience**: a token intended for one API or clear resource boundary.
2. **Minimal scope**: only the required set of operations.
3. **Risk-appropriate lifetime**: do not default to the longest possible token lifetime.
4. **Binding to grant/client**: do not let clients alter granted permissions by arbitrarily resending requests.
5. **Revocation and monitoring policy**: handle compromised tokens or client credentials.

## 15. Introspection Caching: Trading Off Latency and Revocation

If the RS introspects an opaque Bearer token on **every request**, the AS and Token Store may experience high load, increased latency, or availability dependencies. The RS can cache **positive verification results** for a finite TTL.

Suppose an example policy:

~~~text
max_positive_cache_ttl = 20 seconds
clock_safety_margin = 2 seconds

if exp exists:
    ttl = max(0, min(
        20,
        exp - current_unix_seconds - 2
    ))
else:
    ttl = policy_defined_short_ttl_or_zero

cache_key = (
    trusted_issuer,
    introspection_caller_identity,
    expected_audience,
    HMAC_SHA256(local_cache_key, bearer_token)
)
~~~

If a token has **11 seconds** left before expiration, the example TTL is at most **9 seconds**. The values 20 and 2 seconds are illustrative only; **RFC 7662 does not mandate a fixed TTL**.

Requirements:

- Do not cache past `exp` or past contract limits.
- Do not share cache across different issuers/tenants/RSs/audiences, especially if the AS returns metadata per caller.
- Do not use an expired `active:true` cache entry to "rescue" the system when the AS fails.
- Caching `active:false`, if done, must be brief and per policy; **timeout/5xx is not an inactive token result**.
- Avoid raw tokens in visible cache keys, logs, and metrics; protect `sub`/scope/audience metadata in cache.
- **Data ownership** must still be checked at the RS, not inferred from token cache.

### Revocation Lag Window

If the AS revokes a token at **10:05:00** while the RS has just cached `active:true` until **10:05:15**, the RS may still accept the token for 15 seconds per cache design, unless an additional invalidation mechanism exists. **Revocation does not automatically take effect instantaneously across all RSs.**

The system needs to set SLOs, measure revocation latency, and consider short TTLs, push invalidation, or fresh verification policies for sensitive endpoints. Do not promise "instant revocation" if RSs still use cache until TTL expiration.

## 16. Fault Tolerance: Do Not Fail Open When Introspection Is Disrupted

Opaque reference tokens typically make the RS dependent on AS/introspection or valid cache. When the AS experiences timeouts, 5xx errors, DNS/TLS failures, or Token Store unavailability, the RS cannot obtain a fresh verification result.

| Situation | Trust state at RS | Behavior |
| --- | --- | --- |
| AS returns `active:true` and metadata satisfies policy | Verified | Proceed to authorization |
| AS returns `active:false` | Valid negative result | Reject token |
| AS fails, positive cache in right context still within TTL | Prior decision still valid per policy | May use cache, check expiry/scope/ACL |
| AS fails, cache empty or TTL expired | **Unverified** | **Fail closed**, may return 503 |
| AS returns 401 due to wrong RS introspection credential | RS authentication error | Do not assume client token is invalid; alert operations |
| AS just issued token but replica has not seen it | Possible replication lag | Measure and fix state consistency; do not bypass by guessing token |

Implementation recommendations:

- Clear timeouts and deadlines for every introspection call.
- **Bounded** retries with backoff when appropriate, avoiding amplifying an overloaded AS.
- Connection pooling, rate limits, circuit breakers, and HA for AS/Token Store.
- Monitor p95/p99 latency, `active:false` rate, RS authentication errors, cache hit/miss, revocation lag, and 401/403/503.
- Do not let an AS failure push the application into a state of "temporarily skipping authentication."

**Fail closed** protects data by denying access when evidence is missing. At the same time, **distinguish infrastructure errors from invalid tokens**, so clients do not endlessly refresh tokens fruitlessly and operators see the real cause.

## 17. Spring Security Resource Server Example with Opaque Bearer Token

Spring Security provides Bearer token authentication and OAuth 2.0 Resource Server support. With opaque tokens, an RS can use **OpaqueTokenIntrospector** to verify via the AS.

Example `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}
~~~

The secret in the example is an **environment variable or runtime configuration source**, not a hardcoded value. This credential exists only on the RS backend. If the AS requires mTLS or another method, the HTTP client/introspector must be configured per the contract.

### Endpoint Scope Check Configuration

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Types/imports and dependencies must be added according to the actual Spring Boot/Security version. Spring Security typically maps scopes from introspection to `GrantedAuthority` with the `SCOPE_` prefix.

**Scope configuration alone does not prove audience and issuer were verified.** The RS must enforce a full token acceptance policy, for example using a wrapper around `OpaqueTokenIntrospector`:

~~~text
function introspect_and_validate(raw_bearer_token):
    principal = trusted_delegate.introspect(raw_bearer_token)
    require principal is active according to trusted delegate
    require principal attributes satisfy expected issuer binding
    require principal attributes contain expected audience
    require principal attributes satisfy time/sender contract
    return principal
~~~

This is **pseudocode**, not compilable Java. Mandatory checks must run **before authentication is considered successful**, not only in a controller that could easily be bypassed.

### Controller Must Still Check Data Permissions

~~~java
@GetMapping("/api/orders/{orderId}")
public OrderDto getOrder(
        @PathVariable String orderId,
        Authentication authentication) {
    return orderService.getVisibleOrderForVerifiedCaller(
        authentication, orderId);
}
~~~

`getVisibleOrderForVerifiedCaller` must check the subject/tenant and order ACL; it must not simply load the order by ID. If the token came from `client_credentials`, the principal may be a service, requiring a separate policy rather than fabricating an end user.

## 18. Opaque Bearer and JWT Bearer: Same Presentation, Different Verification

| Aspect | Opaque Bearer token | JWT Bearer access token |
| --- | --- | --- |
| String form | Usually random reference, RS does not know contents | JWT JWS with header/payload/signature |
| API transmission | `Authorization: Bearer <token>` | `Authorization: Bearer <token>` |
| How RS verifies | Usually RFC 7662 introspection or trusted state mechanism | Usually signature + verified `iss`/`aud`/`exp`/scope |
| Early revocation | AS adjusts state; RS sees via introspection/cache | Offline verification needs extra mechanism to know revocation before `exp` |
| Network dependency | Present when no valid cache exists | Can be lower if trusted verification keys are cached |
| Privacy | Client/RS do not read claims directly from handle | JWS payload is usually readable; signing does not encrypt |
| Risk if leaked | Anyone holding token can present at valid audience while unrevoked | Similar if JWT uses Bearer and has no sender constraint |

JWT JWS **does not encrypt the payload**. Simply Base64url-decoding does not make a JWT trustworthy; the RS must verify the signature, allowed algorithms, keys of the right issuer, audience, timestamps, and claims. Do not switch modes "opaque or JWT depending on whether the string has dots" if the AS–RS lacks a clear classification protocol and trust policy.

A JWT access token **can also be introspected** if the system is designed that way. Token representation and Bearer usage are two independent architectural decisions.

## 19. Case Study: Shop Web, Orders API, and Reports Worker

Assume:

- AS: `https://auth.example.com`, issuing opaque Bearer access tokens.
- Orders API: audience `https://api.example.com/orders`, scopes `orders.read`/`orders.write`.
- Reports API: audience `https://api.example.com/reports`, scope `reports.read`.
- `shop-web`: Authorization Code + PKCE, representing user `user-42`.
- `nightly-report-worker`: Client Credentials, representing a service.

### A. Valid Order Read Request

1. AS issues `T1` to `shop-web`, audience Orders, scope `orders.read`, unexpired.
2. Client sends `Authorization: Bearer T1` to Orders API over HTTPS.
3. RS introspects, receives `active:true`, matching issuer/audience/exp and scope.
4. RS checks that `user-42` has permission to read order `123` and returns HTTP 200.

### B. Valid Token Missing Write Permission

Client uses `T1` to send `PATCH /orders/123`. Token is still `active:true` but lacks `orders.write`; RS returns HTTP 403. There is no way to "escalate privileges" simply by changing the HTTP method or modifying an `X-Scope` header.

### C. Orders Token Sent to Reports API

Reports API receives `T1`. Although the AS might return `active:true`, the token has audience Orders, so Reports must reject it. **Audience prevents token substitution between two APIs**, even when issued by the same AS.

### D. Leaked Bearer Token

An attacker obtains `T1` from a log containing the Authorization header. They can send the token to Orders API and attempt to read orders that the token's subject is allowed to access. They do not need `shop-web`'s password or private key. Operations must handle the credential leak, revoke the token/grant as appropriate, eliminate the log leak path, and investigate what occurred.

### E. Service Using Client Credentials

`nightly-report-worker` requests token `T2` for Reports API with `reports.read`. AS issues a Bearer token for the service. RS creates a **service principal** from verified client/grant metadata, without assuming an end user. Token `T2` must not be used at Orders API merely because the service runs internally.

### F. AS Unavailable

Orders API receives no introspection response for `T1`. If a cache entry matching issuer/audience is still within TTL and allowed by policy, RS may use it; if cache is empty/expired, RS **fails closed**. A syntactically valid Bearer header **is not enough to grant access**.

## 20. Bearer Token Test Matrix

| Test | Scenario | Expected result |
| --- | --- | --- |
| Valid Authorization Bearer | Active token, meets policy | Create authentication then check scope/ACL |
| Missing header | No token | 401 + Bearer challenge |
| Wrong scheme | `Authorization: Basic` on Bearer-only endpoint | Do not treat as Bearer authentication |
| Bearer header missing value | `Authorization: Bearer` without token | Reject |
| Overly long or malformed header | Abnormal input | Reject safely, bound resources |
| Header with query token | Two credential transport methods | Reject `invalid_request` per policy |
| Token only mimics valid prefix | Fake token with `ot_` | Introspection `active:false`, reject |
| Dotted JWT text | Token of unknown origin | Do not accept automatically without verification |
| Introspection `active:false` with HTTP 200 | Inactive token | 401, do not create successful authentication |
| Expired token | `exp` has passed | Reject |
| Revoked token | AS returns `active:false` | Reject |
| Right scope but wrong audience | Orders token at Reports | Reject |
| Right audience but wrong issuer | Untrusted AS/tenant | Reject |
| Valid token missing scope | GET requires `orders.read` | 403 `insufficient_scope` |
| Has scope but does not own data | Caller differs from order owner | Deny business authorization |
| Client Credentials with no user | Service principal | Do not fabricate user ID |
| AS omits `aud`, RS requires field | No caller-bound guarantee | Fail closed/reject |
| Introspection response wrong `active` type | `"active":"true"` | Do not coerce to Boolean |
| AS timeout/5xx and empty cache | Unverified | Do not fail open, may return 503 |
| AS timeout, right-context cache within TTL | Valid trusted result still fresh | May use per policy, check expiry/ACL |
| Cache TTL expired | AS not yet recovered | Do not silently extend cache |
| Orders cache used at Reports | Wrong audience/RS | Do not reuse |
| Revoked while RS has positive cache | Revocation lag window | Must not exceed committed TTL/SLO |
| Token leaked via URL | `?access_token=` | Detect, block/remove by design |
| Token leaked via logs | Raw Authorization present | Test redaction mechanism, do not log credential |
| Sender-constrained token string only | Missing required proof/certificate | RS rejects |
| Retry write operation with Bearer token | Same business request | Authorization still checked; idempotency if needed |

**Testing priority:** stolen token, malformed Bearer header, `active:false`, wrong audience, missing scope, data authorization, stale cache, and AS outage. These are the scenarios that distinguish an API that merely "has an Authorization header" from a truly secure Resource Server.

## 21. Production Bearer Token Deployment Checklist

1. **Correct definitions:** Does the team distinguish Bearer token type from opaque/JWT format and grant type?
2. **Token endpoint:** Does the AS issue tokens via valid grants, return the right `token_type`, and avoid caching credentials over HTTP?
3. **Bearer transport:** Does the client use `Authorization: Bearer` over HTTPS; never send tokens in URLs or multiple sources simultaneously?
4. **Client token protection:** Are credentials stored per threat model, not written to source, logs, or unnecessary third-party systems?
5. **Resource Server:** Does the RS verify tokens via a trusted AS/introspection or proper JWT mechanism before creating authentication?
6. **Audience/issuer:** Does the RS reject tokens for the wrong API or wrong AS/tenant even when `active:true`?
7. **Scope:** Does the RS use verified granted scopes rather than trusting requested scope/client-asserted headers?
8. **Business authorization:** After sufficient scope, does the RS also check ACL/tenant/ownership for the specific resource?
9. **TTL:** Do tokens have appropriate lifetimes, controlled clocks and `exp`, and cache never exceeding expiration?
10. **Revocation:** Is there a revocation endpoint/policy and an SLO measuring time until RS stops accepting?
11. **Cache:** Are keys partitioned by issuer/audience/RS caller, never using expired cache on AS failure?
12. **Fail closed:** Do introspection timeouts/5xx/TLS failures or wrong RS credentials never turn into successful authentication?
13. **HTTP errors:** Are 401, 403, `invalid_token`, and `insufficient_scope` properly classified per RFC 6750?
14. **Credential leakage:** Do proxies, APM, analytics, crash reports, and tracing redact `Authorization` and query credentials?
15. **Sender constraints:** For high-risk endpoints, are mTLS/DPoP evaluated per protocol instead of assuming Bearer prevents replay?
16. **Gateway/microservices:** Do downstream calls avoid forwarding raw Bearer tokens to RSs with different audiences without proper delegation/token exchange?
17. **Testing:** Are there negative tests for malformed credentials, revoked/expired, wrong audience, missing scope, cross-tenant, cache, and AS outage?

**Conclusion:** A **Bearer token** in OAuth 2.0 is a **credential used by presenting that token itself**, not a data format like JWT or opaque. With an **opaque Bearer access token**, the Resource Server typically verifies validity via **introspection**, then checks issuer, audience, scope, lifetime, revocation, and business permissions. Because anyone holding an active token can attempt to use it, a secure design must **protect the token from leakage, grant least privilege, bound lifetimes, control caching, and fail closed when verification is not possible**.

## Standard Reference Documents

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): defines Bearer tokens, HTTP transmission methods, WWW-Authenticate, errors, and security risks.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, token responses, scopes, grants, and OAuth roles.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking `active`, scope, issuer/audience, and opaque token state.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): invalidating tokens before expiration.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting the Authorization Code grant.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding tokens to target Resource Servers.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): preventing token use without proof of key possession.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile, signature and claims verification.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security recommendations.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): Bearer token and introspection pipeline.
