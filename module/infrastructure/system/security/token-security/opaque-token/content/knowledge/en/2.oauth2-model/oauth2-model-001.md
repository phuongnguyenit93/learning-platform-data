# Problems OAuth 2.0 Solves

## 1. The original problem: granting limited access without sharing passwords

Suppose an employee is using a scheduling application and wants that application to read events in their work calendar. Without an appropriate authorization mechanism, the user might be asked to enter the username and password of the calendar service into the scheduling application. This approach creates many problems:

- **Credential exposure:** the third-party application knows the password and can use that password to log in as the user themselves.
- **Overly broad permissions:** even though it only needs to read the calendar, the application may receive all permissions that the account holds.
- **Hard to limit and revoke:** changing the password to cut off the application's access may disrupt other valid login sessions as well.
- **Hard to audit:** it is difficult for the calendar service to distinguish user actions from actions performed on the user's behalf by a specific application.
- **Hard to scale:** each integration has to figure out on its own how to store, transmit, and control login credentials.

**OAuth 2.0** is an *authorization framework*, standardized primarily in RFC 6749, that helps an application obtain **limited access** to a resource via an **access token**, instead of having to receive the resource owner's password. The authorization server can restrict the token by operation scope, target service, and validity period. When needed, granted permissions can be terminated without having to change the user's password.

The goal of OAuth 2.0 is not only for third-party applications. It also provides a shared authorization model for web applications, mobile applications, APIs, and service-to-service communication in distributed systems.

## 2. What does OAuth 2.0 solve — and what does it not solve?

| Need | How OAuth 2.0 supports it | Limitations to understand |
| --- | --- | --- |
| Do not give the user's password to the application calling the API | The application obtains an access token from the Authorization Server through an allowed flow | If the token is leaked, another party can still use it when the token is a *bearer token* |
| Grant least privilege | Use `scope` to limit groups of actions; use `audience`/resource to bind the target API when supported by the system | The API still has to check permissions on each specific resource |
| Limit access duration | Access tokens have a lifetime; refresh tokens can be used when appropriate | Requires renewal procedures, token lifecycle management, and secure revocation |
| Revoke or change permissions | The Authorization Server can invalidate a token or grant; the Resource Server needs a way to detect the new state | Revocation detection latency depends on the verification method and caching mechanism |
| Call APIs between services | `client_credentials` allows an application with its own identity to obtain a token | This case does not represent a user consenting to grant permissions |
| Authenticate a user to log in to an application | Not the goal of OAuth 2.0 | **OpenID Connect (OIDC)** adds the identity authentication layer and `ID token` |

Distinguish three questions:

1. **Authentication:** Who is logging in? For example: verifying a user with a password, passkey, or another method.
2. **Authorization:** What is this application or principal allowed to do? This is the problem OAuth 2.0 focuses on solving.
3. **Access control at the API:** For this specific resource, is the principal allowed to perform the operation? The Resource Server must enforce this policy itself.

An access token that allows calling an API **does not automatically prove the identity of the user logged into the client application**. Do not use an access token in place of an OIDC ID token or infer that every access token is tied to a user.

## 3. Four roles in the OAuth 2.0 model

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource Owner** | Has the capability to grant access to a protected resource | Employee who owns the work calendar |
| **Client** | Wants to make API calls, with its own permissions or delegated permissions | Scheduling application |
| **Authorization Server (AS)** | Authenticates and controls authorization according to the corresponding flow; issues tokens | Centralized token-issuing service |
| **Resource Server (RS)** | Stores/serves resources and checks tokens and policies before returning data | Calendar API |

These roles are **logical roles**: the AS and RS can be deployed across different products or service clusters; they do not have to correspond to four physical servers.

In user-delegated flows, the Resource Owner is usually a user. With `client_credentials`, the application obtains a token for itself so **there is no interactive user or consent step**; the application's permissions are governed by system policy.

## 4. How do tokens change authorization?

After authorization, the Client carries the access token in each request to the RS, commonly via a header:

```http
GET /v1/events HTTP/1.1
Host: calendar-api.example.test
Authorization: Bearer <access-token>
```

The RS needs to decide whether the request is allowed based on **token validity** and **access policy**:

- **Is the token still valid?** Was it issued or recognized by the AS, is it unexpired, unrevoked, and meeting the necessary constraints?
- **Is the token used for the right API?** `audience` (the intended recipient of the token), if provided, must match the current RS. A token for API A must not be used by default at API B.
- **Does the token have sufficient operation permissions?** For example, `calendar.read` allows reading the calendar, not necessarily `calendar.write`.
- **Does the principal have permission on this object?** A token with sufficient `scope` does not necessarily have permission to read an arbitrary colleague's calendar. The RS must also check ownership, organization, role, or business policy.

`scope`, `audience`, and **expiration** answer different aspects:

| Constraint | Question answered | Example |
| --- | --- | --- |
| Scope | What kind of operations are allowed? | `calendar.read`, `calendar.write` |
| Audience/resource | Which API can it be sent to? | `https://calendar-api.example.test` |
| Expiration (`exp`) | Until when is it valid? | Token expires after 10 minutes |
| Subject/Client | Who is using it or being represented? | `sub`, `client_id` if present |
| RS policy | Is the action allowed on the specific record? | Only read one's own calendar |

**Do not equate scope with permission on every record.** An authorization vulnerability can still occur even if the token is verified completely correctly, if the API skips object-level permission checks.

## 5. Complete example: authorizing with Authorization Code + PKCE

For an application with an interactive user, a common choice in modern design is the **Authorization Code Flow combined with PKCE**. Overview of the flow:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant A as Authorization Server
    participant R as Resource Server
    U->>C: Yêu cầu kết nối lịch
    C->>A: Chuyển hướng /authorize (scope, state, PKCE challenge)
    A->>U: Xác thực và xin quyền khi cần
    U-->>A: Đồng ý theo chính sách
    A-->>C: Redirect với authorization code và state
    C->>A: POST /token (code, code_verifier)
    A-->>C: Access token (và refresh token nếu được cấp)
    C->>R: GET /events + Authorization: Bearer token
    R->>A: Introspection nếu access token là opaque và RS dùng introspection
    A-->>R: Trạng thái và thuộc tính token
    R-->>C: Dữ liệu được phép truy cập
```

Step-by-step explanation:

1. The Client requests the necessary permissions, for example `calendar.read`. The application generates `state` to bind the request to the initiated session, while also generating `code_verifier` and `code_challenge` for PKCE.
2. The browser redirects the user to the AS. The AS authenticates the user and checks authorization according to policy, potentially displaying a consent screen. The Client **does not see the user's password**.
3. The AS redirects back to the registered `redirect_uri` with a short-lived **authorization code**. The Client verifies `state` and then exchanges the code for a token at the token endpoint, including `code_verifier` so the AS can verify PKCE.
4. The Client calls the RS using the access token. The RS verifies the token and checks permissions before returning data.

An authorization code is only a code to **exchange for a token**, not an access token to call APIs. PKCE reduces the risk of another party using a stolen authorization code; `state` helps protect the redirect flow against mistakenly binding a response to a request session. `redirect_uri`, Client permissions, and related verification steps must still be strictly configured.

At the protocol level, tokens can be issued in opaque or JWT format depending on the AS and system design. **OAuth 2.0 does not require access tokens to be JWTs.**

### Non-user case: Client Credentials

When an internal sync service calls a reporting API using its own permissions, the `client_credentials` grant can be used:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports.read
```

The AS authenticates the Client and only grants permissions within its allowed scope. A fake user `sub` should not be attached to this type of token; the RS needs to distinguish **service** permissions from **user-delegated** permissions. A token issued from one grant also does not automatically carry every attribute or permission of another grant.

## 6. Why understand opaque access tokens and introspection?

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the goal is to understand how to protect APIs with an **opaque access token**: a string-form token that the RS cannot decode on its own to infer authorization information. With a common reference token type, the AS stores or manages state associated with the token and provides a lookup mechanism. A token string simply "looking random" **is not enough to prove the token has high security**; the issuing system must ensure unpredictability, confidentiality, and proper lifecycle management.

Example illustrative token received by a Client:

```json
{
  "access_token": "otk_M4x7_example_only",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "calendar.read"
}
```

The RS must not split the string itself, guess the user from the `otk_` prefix, or treat a token with syntax like the example as valid. When using **OAuth 2.0 Token Introspection (RFC 7662)**, the RS sends the token to the AS's introspection endpoint over a protected channel, while authenticating the RS itself using the method required by the AS.

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=otk_M4x7_example_only&token_type_hint=access_token
```

*Illustrative* response for an active token:

```json
{
  "active": true,
  "scope": "calendar.read",
  "client_id": "scheduler-app",
  "sub": "user-123",
  "aud": ["https://calendar-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

Attributes other than `active` depend on the token type and AS configuration; **not every token has `sub`, `aud`, or every field in the example**. The AS may return:

```json
{ "active": false }
```

This means the token is **inactive for the introspecting caller**; the RS should not try to distinguish or disclose whether the token never existed, has expired, or has been revoked if the AS does not provide that information.

The decision at the RS can be described in pseudocode:

```text
token = đọc bearer token từ Authorization header
metadata = introspect_or_get_valid_cache_entry(token)

if metadata không thể được xác minh:
    từ chối truy cập (có thể trả 503 nếu AS tạm lỗi)
if metadata.active != true:
    trả 401
if metadata.exp đã hết hạn:
    trả 401
if issuer được cung cấp và khác issuer tin cậy:
    trả 401
if audience được cung cấp và không chứa định danh API hiện tại:
    trả 401
if chính sách yêu cầu ràng buộc audience mà metadata không có:
    trả 401
if "calendar.read" không có trong scope:
    trả 403
if chủ thể không có quyền đọc lịch cụ thể:
    trả 403

trả dữ liệu lịch
```

Key point: **`active: true` is only a necessary condition**. The RS must still check the constraints applied in the security contract between the AS and RS. AS support for `audience` and `resource` can vary by product; *issuance* and *verification* policies must be aligned, and missing attributes must not be assumed valid automatically.

The introspection endpoint must also have caller authentication and authorization; if left public, the endpoint can leak token information. Always use TLS and do not log access tokens or Client secrets.

## 7. How do opaque tokens differ from JWTs?

| Aspect | Opaque access token | JWT access token |
| --- | --- | --- |
| Content visible to Client/RS | String without a reliable public structure to self-interpret | Has header/payload containing claims in Base64URL encoding |
| Common RS verification method | Call introspection or use a trusted state-lookup mechanism | Verify signature and required claims using the issuer's keys |
| Dependency on AS per request | Possible; caching helps reduce lookup count | Usually verified locally when required keys are available |
| Early revocation | Convenient if the AS manages state and the RS sees changes promptly | Often requires short-lived tokens, blocklists, or additional state checks |
| Risk of data exposure from token | Usually exposes fewer claims directly via the token string | Standard signed JWT payloads **are not encrypted** and can be read |
| Operational trade-offs | Latency, introspection availability, cache control | Key/JWKS management, claim checks, harder to reflect immediate revocation |

JWT is a **token format**; OAuth 2.0 is an **authorization model**. They should not be viewed as competing protocols. A JWT can also be used in a system that requires introspection; an opaque token can be used across many OAuth 2.0 grants. Choosing a token format should be based on revocation capability, latency requirements, claim exposure limits, operational capability, and the trust model.

## 8. Expiration, revocation, and caching: the trade-off between security and performance

Verifying opaque tokens over the network gives flexibility to the AS while creating an operational dependency. The entire token lifecycle needs to be designed:

**Issuance and usage:** The AS issues tokens with a lifetime suited to the API's sensitivity level. The Client only sends bearer tokens over HTTPS, limits storage locations, and prevents leaks through logs, URLs, tracing systems, or application errors. A bearer token allows any holder to use it until other constraints stop them; for high requirements, token-binding mechanisms such as mTLS or DPoP can be considered when infrastructure supports them.

**Renewal:** When an access token expires, the Client obtains a new token through the appropriate flow. A refresh token (if issued by the AS) is a high-value secret that must be protected, scoped down, and considered for rotation by Client type; never send refresh tokens to the RS.

**Revocation:** When a user disconnects an application, an administrator locks a Client, or permissions are withdrawn, the AS needs to update the relevant state. RFC 7009 defines a token revocation endpoint, but the level of support and effect on related tokens depend on the AS. An RS caching introspection results may still accept a revoked token **until the cache expires**.

**Introspection caching:** Caching is allowed when aligned with policy, but the retention duration must be treated as part of the security commitment. For example, a system with a maximum stale-data limit of 15 seconds:

```text
cache_ttl = min(
    15 giây,
    thời_gian_còn_lại_trước_exp,
    giới_hạn_khác_theo_chính_sách
)
```

- Only cache verified and authorized introspection results; cache keys must prevent confusion across tokens, issuers/AS, RSs, and tenant contexts where applicable.
- Bound TTL by the token's expiration; caching must not extend validity past `exp`. Short TTLs propagate revocations faster but increase introspection load and latency.
- Invalidate or update the cache upon reliable revocation signals if the system supports it; do not assume that revocation at the AS automatically clears RS caches.
- For `active: false` results, if caching negatively, cache only very briefly and deliberately; consider state changes and the risk of false rejections.
- Avoid storing raw tokens in logs, metrics, traces, or publicly exposed cache keys; protect the cached data itself as well.

**The 15-second figure is only a design example, not an OAuth 2.0 requirement.** APIs operating on financial or sensitive data may require tighter limits; low-risk lookup APIs may choose a different TTL based on system assessment.

## 9. What if the Authorization Server or introspection fails?

"Unable to reach the AS" cannot be treated as "token is valid." When calling introspection, the RS needs an appropriate short timeout, limited retries, connection pooling, error monitoring, and load control. Consider these scenarios:

| Status | Recommended handling at RS |
| --- | --- |
| Introspection returns `active: false` | Reject the token, typically HTTP `401 Unauthorized` |
| Token is valid but lacks scope or permission on the record | Return `403 Forbidden`; for scope, `WWW-Authenticate` with `insufficient_scope` may be used when appropriate |
| Token has wrong audience/issuer or is expired | Reject as an invalid token; do not attempt to let it pass |
| Introspection endpoint times out or returns `5xx`, no valid cached result | **Do not grant unverified access**; return a service error such as `503 Service Unavailable` depending on the API contract |
| Valid positive cache exists and policy permits use | Valid cached entry may be used; do not silently extend TTL during an outage |

Separate **invalid token** errors from **disrupted verification infrastructure** errors so the Client and operations team handle them properly. An outage should not be turned into a flood of "user login failed" messages. When an API requires immediate blocking after revocation, avoid mechanisms that serve expired cache data during an AS outage.

Useful metrics include introspection success/failure rate, latency percentiles, cache hit ratio, rejections due to scope/audience, timeout frequency, and actual delay from revocation until RS rejection. Metrics should only contain safe labels, not tokens or authentication secrets.

## 10. A practical authorization scenario

The `GET /reports/42` API requires scope `reports.read` and audience `https://reports-api.example.test`. Client A receives a token with metadata:

```json
{
  "active": true,
  "client_id": "dashboard-app",
  "sub": "user-123",
  "scope": "reports.read",
  "aud": ["https://reports-api.example.test"],
  "exp": 1893456000
}
```

The RS needs to evaluate all of the following cases:

| Scenario | Decision | Reason |
| --- | --- | --- |
| Token unexpired, right audience, has `reports.read`, user-123 has permission on report 42 | Allow read | Meets token conditions and business policy |
| Token unexpired but only has `reports.write` | Deny | Missing required read scope |
| Token issued for `https://billing-api.example.test` | Deny | Wrong target audience |
| Token has right scope/audience but report 42 belongs to a unit user-123 cannot access | Deny | Scope does not replace object-level authorization |
| AS has revoked token, introspection returns `active: false` | Deny | Token permissions have terminated |
| AS is disrupted and no valid verification data is available | Do not serve report | Cannot safely establish access rights |

This example demonstrates the strength and limit of OAuth 2.0: **the AS grants controllable permissions and the RS enforces those permissions per API and per record**. If the RS only checks whether a token "exists," the model has not finished solving the security problem.

## 11. Common misconceptions

1. **"OAuth 2.0 is a login protocol."** Incorrect: OAuth 2.0 defines authorization; federated login typically uses OIDC on top of OAuth 2.0.
2. **"Access tokens must be JWTs."** No. Opaque access tokens are a completely suitable choice if there is a reliable verification mechanism.
3. **"`active: true` means any API can be called."** No. Audience, scope, and resource policies must be checked.
4. **"Since HTTPS is used, tokens cannot be abused."** TLS protects transport; leaks from logs, storage, or compromised applications can still allow unauthorized use of bearer tokens.
5. **"Revocation at the AS takes effect immediately at every RS."** Not if the RS uses caching or other state-checking mechanisms; an acceptable revocation delay must be designed.
6. **"The AS always returns full metadata in introspection."** RFC 7662 allows optional attributes; the RS must clearly define required conditions and handle missing fields.
7. **"Every Client is an application representing a user."** No. `client_credentials` is an example of permissions belonging to the Client itself.

## 12. Self-check questions

1. Why shouldn't third-party applications be asked to hold a user's password to call an API?
2. In the OAuth 2.0 model, how do the responsibilities of the AS and RS differ?
3. If a token has `scope=calendar.read` but `aud` points to the reporting API, how should the calendar API handle it?
4. Why is `active: true` not enough to allow reading a record containing sensitive data?
5. When an access token is opaque, what mechanism can the RS use to verify its status? What happens if introspection temporarily stops working?
6. How does caching introspection results for 30 seconds affect the ability to detect token revocation?

**Remember:** OAuth 2.0 solves the problem of **granting and using limited access without sharing the user's login credentials with the Client**. With opaque access tokens, introspection helps the Resource Server ask the authoritative source about token status; ultimate security depends on the RS thoroughly checking **validity, scope, audience, expiration, revocation, and resource-level permissions**, while controlling caching and handling infrastructure failures.
