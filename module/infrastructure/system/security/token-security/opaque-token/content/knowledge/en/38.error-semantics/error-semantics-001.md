# 401 Unauthorized

**HTTP 401 Unauthorized** is one of the most important responses in an API authentication system. Although the status name contains the word *Unauthorized*, according to **RFC 9110, Section 15.5.2**, the core meaning of 401 is that **the request lacks valid authentication credentials for the target resource**, not a conclusion that all business permissions have been denied. For APIs using **OAuth 2.0 Bearer tokens**, RFC 6750 further specifies how to represent the authentication challenge using the `WWW-Authenticate` header and distinguishes `invalid_token` from `invalid_request` and `insufficient_scope`.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the access token is an **opaque** string: the client and Resource Server (RS) should not infer security content from the token structure. The RS typically verifies the token using **RFC 7662 Token Introspection** at the **Authorization Server (AS)**. Distinguishing a 401 on the **Client → RS path** from a 401 on the **RS → AS path** is critical: **an AS HTTP 401 caused by incorrect RS introspection credentials does not prove that the access token sent by the client has been revoked**.

This lesson belongs to the **Error semantics** chapter, directly covering **401 Unauthorized**, with a focus on: HTTP and Bearer challenge semantics, how Spring Security handles invalid tokens, distinguishing 400/401/403/503, writing an `AuthenticationEntryPoint`, testing with an AS stub, and scenarios involving networking/caching/revocation/DPoP/mTLS. The Java code examples target **Spring Security Servlet/MVC** and should be tested against the project's specific Spring Security/Spring Boot version.

> **Security rule:** Only return `401 invalid_token` when **the Bearer credential is not recognized for the resource** based on verification evidence/policy. **Do not turn an AS timeout, TLS error, or the RS's own introspection credential failure into the conclusion "the user's token has expired."** Even though the public responses differ, when there is no proof of a valid token, **do not create an `Authentication` and do not allow access to the API**.

## 1. What does HTTP 401 actually mean?

RFC 9110 distinguishes:

- **`401 Unauthorized`**: the request lacks valid authentication credentials for the target resource; a server generating 401 **MUST send `WWW-Authenticate`** containing at least one challenge applicable to the target resource.
- **`403 Forbidden`**: the server understood the request but refuses to fulfill it; if credentials were provided, they may lack sufficient **permissions**. Repeating the exact same credentials usually will not resolve it.
- **`400 Bad Request`**: the request has malformed syntax/format or is rejected due to a client-side error.
- **`407 Proxy Authentication Required`**: requires credentials to **authenticate with a proxy**, using `Proxy-Authenticate`, not authenticating the user with the RS.

Basic 401 example:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Accept: application/json

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
Content-Length: 0
```

**"Unauthorized" does not mean "the user is logged in but lacks a role."** When authentication succeeds and `orders.read` is missing, the right response is usually **403**, not 401. An API receiving an **opaque token** still uses the same HTTP/Bearer semantics as a JWT API; the difference lies in **how the token is verified**.

## 2. Bearer authentication challenge: the role of `WWW-Authenticate`

According to **RFC 6750, Section 3**, the Resource Server uses the **Bearer authentication scheme** in `WWW-Authenticate` when a request lacks or cannot use an appropriate Bearer credential.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

Here:

| Component | Meaning | Is it an access token? |
| --- | --- | --- |
| `401` | Requires valid authentication credentials | No |
| `WWW-Authenticate` | The server announces an authentication challenge | No |
| `Bearer` | Scheme for bearer access tokens | No |
| `realm="orders-api"` | Protection scope so clients/readers can identify the resource | No |
| `error="invalid_token"` | Error type per RFC 6750 when the token is invalid | No |
| `error_description` | Optional explanation, should not expose sensitive information | No |
| `error_uri` | Public documentation URI if used | No |

**`realm` is not an OAuth `aud` or `scope`.** It cannot replace audience validation. An RS may use one stable realm across many routes; one must not assume "the token has the right audience" just because the realm is displayed correctly.

A **401 with proper HTTP semantics** requires `WWW-Authenticate`. A JSON body with `{"error":"unauthorized"}` **does not replace the challenge**; clients/gateways may rely on this header to interpret the authentication state.

## 3. Missing Bearer token: 401 without attaching `invalid_token`

Request missing authentication information:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

**RFC 6750 Section 3.1: if the request lacks any authentication information**, or uses an unsupported method, the RS **SHOULD NOT include an error code or other error information**. Therefore, you **should not** return `error="invalid_token"` for a simple request that has not sent any token.

This provides three benefits:

1. **Semantics:** a token cannot be called "invalid" if no token was provided to check.
2. **Compatibility:** clients can distinguish between needing to attach a Bearer credential and needing to replace the token that was sent.
3. **Privacy:** avoids leaking internal policies/decisions when unauthenticated.

**Business exception:** public routes such as `/health/liveness` configured with `permitAll()` may return 200 without a token. This is not "skipping 401" for protected APIs; security matchers per route must be clearly separated.

## 4. Bearer token sent but invalid: `401 invalid_token`

Common reasons why the RS **does not recognize** a token for a resource:

- The AS confirms `active:false` via introspection.
- The token is expired or not yet valid per the token validity policy.
- The token has been revoked and the revocation state is reflected by the AS.
- The token does not exist, was destroyed, or is not accepted by the issuer/RS.
- The token's `aud` does not contain the target Resource Server; the RS enforces an audience policy.
- The token fails a required binding/profile check, which is treated as an invalid credential by the architecture.

Example:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_test_expired_T1

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

RFC 6750 specifies `invalid_token` for an access token that is expired, revoked, malformed, or invalid for the context; the RS **SHOULD** use HTTP 401. There is **no need** to disclose specific reasons such as the token ID, subject, grant state, or revocation timestamp.

**`invalid_token` is an error value inside the Bearer challenge, not a separate HTTP status.** The `WWW-Authenticate` header and status 401 are two complementary layers.

## 5. Status matrix: 400, 401, 403, 404, 407, 429, and 503

| Scenario | Suggested HTTP | Bearer error / handling | Why |
| --- | --- | --- | --- |
| No credential on protected endpoint | **401** | `WWW-Authenticate: Bearer`, usually no `error` | Missing authentication |
| Token returned `active:false` by AS | **401** | `invalid_token` | Credential is not recognized |
| Token has wrong `aud` for resource | **401** commonly used | `invalid_token` per RS admission policy | Credential not intended for RS |
| Access token expired/revoked | **401** | `invalid_token` | Token is not active |
| Request has two token presentation mechanisms | **400** commonly used | `invalid_request` | Malformed/ambiguous request |
| Duplicate `Authorization` with multiple credentials | **400** under strict resolver | `invalid_request` | Do not pick first/last token |
| Authenticated, missing `orders.read` | **403** | `insufficient_scope` when Bearer challenge is used | Lacks OAuth operation permission |
| Authenticated, right scope, but order belongs to another tenant | **403/404** | Domain policy, do not pretend token is invalid | Business resource authorization |
| Proxy requires separate credentials | **407** | `Proxy-Authenticate` | Different from target RS |
| RS quota/rate limit | **429** | App rate limiting, `Retry-After` when valid | Not necessarily a bad token |
| AS introspection HTTP 401 due to wrong RS secret | **5xx/503** at RS via custom mapping | Do not use `invalid_token` for user token | RS cannot verify |
| AS timeout/TLS/503 and no valid cache | **503** per custom policy | `verification_unavailable` is an application code | No conclusion on token |
| Programming bug in custom converter | **500** appropriate | Alert/redact, do not mask as `invalid_token` | System bug |

**These HTTP statuses are not generated identically by default in every Spring Security version.** This is a **decision model that must be implemented and tested**, especially for 503 and distinguishing 400 `invalid_request` from 401 `invalid_token`.

## 6. Decision flow: authentication vs. authorization

```mermaid
flowchart TD
    R["Request vào protected endpoint"] --> C{"Bearer credential hiện diện và rõ ràng?"}
    C -- "Không có" --> E1["401 Bearer challenge\nthường không error code"]
    C -- "Malformed/ambiguous" --> E2["400 invalid_request\nstrict resolver policy"]
    C -- "Có" --> AS{"AS introspection có kết luận tin cậy?"}
    AS -- "AS unavailable" --> E3["Không tạo Authentication\n503 theo dependency error handler"]
    AS -- "active=false" --> E4["401 invalid_token"]
    AS -- "active=true" --> V{"aud/issuer/exp/binding hợp lệ?"}
    V -- "Không" --> E4
    V -- "Có" --> AU{"Có scope/authority cần thiết?"}
    AU -- "Không" --> E5["403 insufficient_scope"]
    AU -- "Có" --> O{"Được phép truy cập object/tenant?"}
    O -- "Không" --> E6["403 hoặc 404 theo domain policy"]
    O -- "Có" --> OK["Business handler thực thi"]
```

**401 generally belongs to the authentication/token admission phase; 403 belongs to authorization.** Do not turn every `AccessDeniedException` into a 401 just so the client tries refreshing the token. Do not turn an AS outage into `active:false` to "reduce the number of 503s."

## 7. 401 in the opaque-token flow: from HTTP header to introspection

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    C->>F: GET /orders; Authorization Bearer T
    F->>P: BearerTokenAuthenticationToken(T)
    P->>I: introspect(T)
    I->>AS: POST /introspect; RS caller credential
    alt AS công nhận T
        AS-->>I: 200 active=true, aud, scope, exp
        I-->>P: OAuth2AuthenticatedPrincipal
        P-->>F: BearerTokenAuthentication
        F->>F: SecurityContext, tiếp tục authorization
    else T không active
        AS-->>I: 200 {"active":false}
        I--xP: BadOpaqueTokenException
        P--xF: InvalidBearerTokenException
        F-->>C: 401 + Bearer invalid_token
    else Không xác minh được vì AS hạ tầng lỗi
        AS--xI: timeout/5xx/TLS/RS-caller-auth failure
        I--xP: OAuth2IntrospectionException
        P--xF: AuthenticationServiceException
        F-->>C: 503 nếu custom error mapping đã cấu hình
    end
```

**Note:** the diagram depicts the Spring Security Servlet pipeline **by typical behavior**; each version/filter chain may wrap exceptions differently. **A `401` observed by the client cannot by itself tell exactly which line caused the error** — a redacted correlation ID/metrics are needed to identify it.

## 8. RFC 7662: `active:false` is not "AS returns HTTP 401"

The RS introspects token T over HTTP:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_test_T1&token_type_hint=access_token
```

The AS may return for an **active** token:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":true,"sub":"user-42","aud":"orders-api","scope":"orders.read"}
```

The AS may return for an **inactive** token:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**RFC 7662 Section 2.2 requires** a valid, authenticated introspection query to return `active:false` when the token is inactive, does not exist at that AS, or the caller is not allowed to introspect that specific token. The AS **SHOULD NOT** disclose additional reasons.

Therefore:

- **AS HTTP 200 does not prove the token is active.** The **Boolean `active`** in the response must be checked.
- **AS `active:false` leads the RS to reject the credential**, typically **RS HTTP 401 `invalid_token`**.
- **AS HTTP 401** is a different situation: usually the credentials **the RS uses to call introspection** were rejected, not a verdict on the user's token.

**Do not use `if (asHttpStatus == 200) allow()`**, nor `if (asHttpStatus != 200) invalid_user_token()`.

## 9. AS HTTP 401 and RS HTTP 401: two completely different sides

Comparison:

| Path | Credential in header | Why might 401 be received? | True meaning |
| --- | --- | --- | --- |
| **Client → Orders RS** | `Authorization: Bearer T_USER` | T_USER is rejected or missing | The OAuth client needs valid credentials for Orders |
| **Orders RS → AS /introspect** | `Authorization: Basic ...` or bearer/mTLS per AS contract | **Wrong RS caller secret/cert/permissions** | RS cannot verify T_USER |

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    C->>RS: Bearer T_USER (chưa rõ có active?)
    RS->>AS: POST introspect T_USER; Basic RS_SECRET
    AS-->>RS: HTTP 401 (RS credential invalid)
    Note over RS: Không có bằng chứng rằng T_USER invalid
    RS-->>C: 503 verification_unavailable (custom mapping)
```

RFC 7662 Section 2.3 describes **the AS returning HTTP 401** if the RS uses invalid OAuth client credentials; if Bearer is used to call introspection and that token is wrong/lacks permission, 401 can also occur. **Do not force the OAuth client to log in again just because the RS introspection secret was just rotated incorrectly.**

**Operations** should check the secret manager, client registration, mTLS certificate, AS introspection permission, and configuration rollout. **The client** cannot fix this error by refreshing the user's access token.

## 10. Expired, revoked, unknown, and out-of-scope: same public `invalid_token`

An opaque token may not be recognized by the AS for several reasons:

| Internal condition | AS introspection typically returns | RS → client |
| --- | --- | --- |
| Access token has expired | `active:false` | 401 `invalid_token` |
| Token was revoked | `active:false` | 401 `invalid_token` |
| Token does not exist | `active:false` | 401 `invalid_token` |
| RS caller is not allowed to introspect that token | `active:false` per RFC 7662 when query is valid | 401 `invalid_token` |
| Grant/refresh family revoked and AS makes access token inactive | `active:false` | 401 `invalid_token` |
| Token valid but not intended for RS (audience) | `active:false` per AS policy **or** active=true + different aud | RS rejects, usually 401 |

**Do not provide `error_description="revoked user-42 at 10:05"` to the client.** This leaks token state/identity and enables enumeration. When the client only needs to know "whether the token is usable," **`invalid_token` is sufficient**.

**The RFC 7009 revocation endpoint is not like introspection**: a revocation request can return HTTP 200 even if the token does not exist, to avoid leaking state. Do not infer "revoke 200 means the token was previously active."

## 11. Wrong audience and wrong issuer: why 401 is commonly returned

Example AS response:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "billing-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

**Orders RS must not accept** this token, even though `active:true` and the scope contains `orders.read`: `aud` states the token is intended for **Billing**. Under RS token-level admission policy, rejecting with `BadOpaqueTokenException`/`InvalidBearerTokenException` and **401 `invalid_token`** is a common design.

**Distinction:**

- **Wrong audience:** the credential is **not valid for the target resource** → typically 401.
- **Missing scope:** the credential is **valid for the target resource**, but lacks operation permission → typically 403.
- **Wrong object ownership:** credential and scope are right, but lacks permission on the object → 403 or 404 per policy.

**Issuer:** an opaque token does not provide a self-verifiable issuer by reading a payload. AS routing must come from **trusted configuration/namespace**, not an `X-Issuer` sent by the client. If the authoritative AS cannot be determined, **do not try the token across every AS**, and do not conclude that any arbitrary AS returning `active:false` means the token is revoked system-wide.

## 12. Authenticated but missing scope: `403 insufficient_scope`, not 401

A token has:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "sub": "user-42"
}
```

Request:

```http
POST /api/orders/42/approve HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_test_order_read_T1
Content-Type: application/json

{"approved":true}
```

If the operation requires `orders.approve`, the credential is still **authenticated** but **not permitted** to perform the operation:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.approve"
Cache-Control: no-store
```

Per RFC 6750 Section 3.1, `insufficient_scope` applies when the token lacks the required privilege level; the RS **SHOULD** return **403** and **MAY** include the required `scope`. Do not make the client refresh the same token and retry endlessly: the client may need a **new authorization grant** with scopes approved by the AS/owner.

**`hasRole` and `hasAuthority` are application rules**, not the `active` status of a token. If scope mapping is wrong or a route only checks `authenticated()`, the API may allow missing scopes; verify with negative tests.

## 13. Malformed request: when is `400 invalid_request` more appropriate than 401?

**RFC 6750 Section 3.1: `invalid_request`** applies to requests missing a required parameter, containing an unsupported parameter, repeating a parameter, using multiple methods to send the access token, or otherwise malformed per the protocol. `invalid_request` **SHOULD** correspond to HTTP **400 Bad Request**.

Example of multiple token sources:

```http
GET /api/orders/42?access_token=opq_test_B HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_test_A
```

Or two fields:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_test_A
Authorization: Bearer opq_test_B
```

**Recommended security policy:** reject any request with **multiple `Authorization` fields**, even with duplicate values, and do not pick "first wins," "last wins," or comma-split. Some proxies may fold fields before the Servlet receives them, so check both gateway and HTTP server. **Whether the status is 400 or another Bearer error depends on the implemented strict resolver**; do not treat this as immutable default behavior across all Spring versions.

**Do not send access tokens in URI query parameters**: RFC 6750 Section 2.3 notes the risks and states **SHOULD NOT** be used unless no other method is available; RFC 9700 recommends avoiding bearer tokens in query parameters due to logging/history/referrer leakage. For modern APIs, use the `Authorization` header over HTTPS.

## 14. Challenge parameters must be escaped and limit disclosure

RFC 6750 defines the attributes:

| Attribute | Characteristics | Security note |
| --- | --- | --- |
| `realm` | String identifying the protection space | Do not build from untrusted Host |
| `scope` | Required scopes string (usually with `insufficient_scope`) | Do not disclose unauthorized internal role/tenant policies |
| `error` | `invalid_request`, `invalid_token`, `insufficient_scope` | Do not use exception class name as error |
| `error_description` | Optional short explanation | Do not include raw token, `sub`, AS response |
| `error_uri` | Optional public documentation URL | Use fixed HTTPS URI, no input reflection |

**Stable and minimal-information** example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_token","request_id":"req-demo-123"}
```

This is an **illustrative API contract**: the JSON body is optional and must be consistent with the header, not a mandatory field in RFC 6750.

### Avoiding header injection

- **Do not** concatenate exception `getMessage()`, user input, host header, or token string directly into `WWW-Authenticate`.
- **Do not** send CR/LF or unescaped quotes from external data.
- `realm`, `error`, and `error_description` must adhere to RFC 6750's **allowed characters/quoted-string grammar**; use framework APIs or fixed values rather than hand-rolled parsers/strings.
- Do not let public errors describe reasons such as "token belongs to tenant-B" or "grant revoked by admin-A."
- Requests with no Bearer token **should not contain error information** per RFC 6750's `SHOULD NOT`.

## 15. 401 across proxies, gateways, CDNs, and CORS: things easily missed

A request may travel through:

```mermaid
flowchart LR
    BROWSER["Browser/mobile client"] --> CDN["CDN/Edge proxy"]
    CDN --> GW["API gateway"]
    GW --> RS["Spring Resource Server"]
    RS --> AS["Authorization Server"]
    RS -- "401 + WWW-Authenticate" --> GW
    GW --> CDN
    CDN --> BROWSER
```

**Testing per hop:**

1. Gateway/CDN must not strip `WWW-Authenticate` on 401, nor turn 401 into a 302 login redirect when the API contract is Bearer.
2. If a cross-origin API needs JavaScript to **read `WWW-Authenticate`**, CORS `Access-Control-Expose-Headers: WWW-Authenticate` may be needed per browser/credential policy; a 401 challenge **does not** mean it is automatically readable by JS.
3. Do not cache a 401 for a wrong user/token in a shared CDN and return it to another client. `Cache-Control: no-store` is a prudent choice for authentication errors that might contain metadata.
4. Reverse proxies must not select one of duplicate `Authorization` headers differently from the backend.
5. Cookie-based browser sessions/CSRF and Bearer-only APIs have different semantics; do not use Bearer 401 as an excuse to disable CSRF arbitrarily.
6. When a gateway authenticates and forwards an identity assertion, the backend needs a trusted **channel/signature/audience**, never accepting a self-asserted `X-Authenticated-User`.

**401 and 407 are not interchangeable.** Proxy auth uses `407 + Proxy-Authenticate` and `Proxy-Authorization`. Target RS uses `401 + WWW-Authenticate` and `Authorization`. Swapping them can cause the client to send credentials to the wrong hop.

## 16. Spring Security Servlet: the classes that actually handle 401

Typical pipeline:

```text
HTTP Authorization: Bearer T
     |
     v
BearerTokenAuthenticationFilter
     |
     +-> BearerTokenResolver (parse token / invalid_request)
     |
     v
BearerTokenAuthenticationToken
     |
     v
OpaqueTokenAuthenticationProvider
     |
     v
OpaqueTokenIntrospector -> AS RFC 7662
     |
     +-> BadOpaqueTokenException -> InvalidBearerTokenException
     +-> OAuth2IntrospectionException khác -> AuthenticationServiceException
     |
     v
BearerTokenAuthentication, OAuth2AuthenticatedPrincipal, SCOPE_...
     |
     v
SecurityContext + authorizeHttpRequests / Method Security
     |
     +-> AuthenticationEntryPoint: authentication chưa đạt
     +-> AccessDeniedHandler: đã authenticated nhưng thiếu quyền
```

| Class/interface | Role |
| --- | --- |
| `BearerTokenAuthenticationFilter` | Extracts Bearer credential and invokes AuthenticationManager |
| `DefaultBearerTokenResolver` | Reads header and enforces Bearer token transport rules |
| `OpaqueTokenAuthenticationProvider` | Calls introspector and builds Authentication when verified |
| `OpaqueTokenIntrospector` | Verifies token via AS or trusted source |
| `OAuth2AuthenticatedPrincipal` | Verified attributes/authorities |
| `BadOpaqueTokenException` | Opaque token rejected by introspector/policy |
| `InvalidBearerTokenException` | Authentication failure for invalid bearer credential |
| `AuthenticationServiceException` | Verification system encountered an error, not an invalid-token verdict |
| `BearerTokenAuthenticationEntryPoint` | Produces Bearer authentication challenge |
| `BearerTokenAccessDeniedHandler` | Supports Bearer insufficient-scope response when authorization denies |

**Do not assume the controller handles 401.** Security filters run before the controller, so `@ControllerAdvice` usually **does not directly catch** errors from the authentication filter. Entry points/failure handlers are the place to customize HTTP failure semantics.

## 17. Exception hierarchy: invalid token vs. verification unavailable

In Spring Security, `BadOpaqueTokenException` is a **subclass** of `OAuth2IntrospectionException`. `OpaqueTokenAuthenticationProvider` in modern versions translates:

```java
// Pseudocode diễn giải logic của provider, không phải bản sao source.
try {
    OAuth2AuthenticatedPrincipal p = introspector.introspect(token);
    return buildBearerAuthentication(p, token);
} catch (BadOpaqueTokenException invalid) {
    throw new InvalidBearerTokenException("Invalid bearer token", invalid);
} catch (OAuth2IntrospectionException unavailable) {
    throw new AuthenticationServiceException(
        "Access token verification unavailable", unavailable);
}
```

**Correct catch order:** catch `BadOpaqueTokenException` **before** `OAuth2IntrospectionException` because the parent includes the subclass.

| Exception thrown by custom introspector | Interpreted as | Response to design |
| --- | --- | --- |
| `BadOpaqueTokenException` | Token is not recognized **for the current RS** | Authentication failure → usually 401 `invalid_token` |
| Other `OAuth2IntrospectionException` | Cannot verify due to AS/HTTP/schema | Deny access; can customize 503 |
| `CallNotPermittedException` from circuit breaker | Dependency is tripped by breaker | Wrap as verification unavailable, do not mark token invalid |
| `DataAccessException` from Redis cache | Cache unavailable | Call AS directly if cache is only optimization; if unable to verify, fail closed |
| `AccessDeniedException` after authentication | Missing operation permission | Usually 403, do not convert to 401 |
| `NullPointerException` from custom converter | Software bug | Deny access; alert 5xx, do not fabricate token state |

**Do not write the following code**:

```java
// SAI: timeout của AS biến thành invalid user token.
try {
    return delegate.introspect(token);
} catch (Exception anyFailure) {
    throw new BadOpaqueTokenException("token expired");
}
```

It causes unwarranted client logouts/refreshes, hides AS incidents, and can create wrong negative cache entries. **The opposite is also wrong**: catching `BadOpaqueTokenException` and fabricating a default principal to "keep the service running."

## 18. Minimal Spring Boot Resource Server opaque token configuration

Example `application.yml` for `orders-api`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
app:
  security:
    expected-audience: orders-api
```

**Must distinguish:**

- `Authorization: Bearer T_USER` on **client → Orders RS**.
- `client-id`/`client-secret` in YAML are credentials for **Orders RS → AS introspection**.
- `client_id=sales-portal` in the token's AS metadata is the **OAuth client issued the token**, not automatically equal to the RS caller ID.

Spring Boot/Spring Security can configure `SpringOpaqueTokenIntrospector` from these properties to call the AS over HTTPS. It checks `active`, then maps scopes to `SCOPE_...` by default behavior. **Do not assume the basic configuration automatically checks exact audience per application policy**; a corresponding guard or validation must be added.

**Protect the secret:** inject from environment/secret manager, support rotation, verify TLS hostname/truststore, do not log Basic header/tokens in debug logs. An AS client-authentication failure should not become a Bearer 401 for the user.

## 19. SecurityFilterChain: protected routes, default deny, and scope checks

Spring Security Servlet example:

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        http
            // Chỉ phù hợp với Bearer-only API không dùng browser cookie auth.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
```

### Expectations when testing

1. GET `/api/orders/42` without Bearer → **401 + Bearer challenge**.
2. GET with `active:false` token → **401 `invalid_token`**.
3. GET with `active:true` token, right `aud`, but missing `orders.read` → **403**.
4. POST with token having only `orders.read` → **403**.
5. GET/POST with right scope but different owner/tenant → **403/404** per service policy.
6. `/health/liveness` is not a protected endpoint → does not require a Bearer token.
7. Path without explicit policy → **deny all**, not `permitAll()` by default.

**Note:** `csrf.disable()` is a **Bearer-only architectural choice**. BFF/session-cookie authentication still requires CSRF checks. `anyRequest().denyAll()` helps prevent new routes from accidentally leaking data, but full authorization still requires checking object/tenant in the service/database.

## 20. Custom introspector: turning wrong audience into a rejected credential

Spring Security may accept `active:true` by default without enforcing a dedicated audience policy. To ensure a Billing token cannot be used at Orders, add a decorator:

```java
package example.security;

import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("expected audience required");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate tự xác minh active/token qua AS.
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
        if (verified == null || !matches(verified.getAttribute("aud"))) {
            throw new BadOpaqueTokenException("Invalid token for resource");
        }
        return verified;
    }

    private boolean matches(Object rawAudience) {
        if (rawAudience instanceof String value) {
            return expectedAudience.equals(value);
        }
        if (rawAudience instanceof Collection<?> values && !values.isEmpty()) {
            // Không chấp nhận collection chứa object/number/null không hợp lệ.
            for (Object value : values) {
                if (!(value instanceof String s) || s.isBlank()) {
                    return false;
                }
            }
            return values.contains(expectedAudience);
        }
        return false;
    }
}
```

**Intent of `BadOpaqueTokenException` here**: the token passed introspection but **is not accepted as a credential for the Orders API**, so it fits the 401 invalid-token-for-resource category.

**Points to check:**

- `aud` missing/unknown schema → **fail closed**, do not infer from HTTP Host/request header.
- Compare with **exact match**, not `contains("orders-api")` on a string.
- AS timeout from `delegate` must **propagate the original verification error type**, not be turned into wrong-audience 401.
- If the AS restricts metadata by introspection caller, expected audience must have a clear **contract**; do not go asking other AS instances to find a matching `aud`.
- If the RS needs `cnf`, issuer, `exp`, or principal type, check them in appropriate layers; audience does not replace those checks.

## 21. Bean wiring: keeping the right AS delegate and audience policy

An illustrative configuration on **Spring Security 6.5+/7.x** (verify builder APIs against the project's version):

```java
package example.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            @Value("${app.security.expected-audience}")
            String expectedAudience) {

        OpaqueTokenIntrospector asDelegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(clientId)
            .clientSecret(clientSecret)
            .build();
        return new AudienceCheckingIntrospector(
            asDelegate, expectedAudience);
    }
}
```

**Do not create another `OpaqueTokenIntrospector` bean** and let Spring accidentally use the delegate without audience checking. If `SecurityFilterChain` uses `opaqueToken(... introspector(other))` or has multiple chains, the default bean may not be used. **Integration testing with real Bearer HTTP** is the way to verify wiring.

Some older Spring Security versions use different constructors/clients instead of `withIntrospectionUri(...)`; do not upgrade versions just to make example code compile when the project's BOM does not permit it. Spring WebFlux uses a different reactive pipeline.

## 22. AuthenticationEntryPoint: safe 401 and routing 503

In Spring Security, `BearerTokenAuthenticationEntryPoint` can build `WWW-Authenticate` based on `AuthenticationException`/`OAuth2Error`. When you want an AS outage to return **503** instead of being misinterpreted as an invalid token, use an entry point that separates errors:

```java
package example.security;

import jakarta.servlet.http.HttpServletResponse;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;
import org.springframework.security.web.AuthenticationEntryPoint;

@Configuration
class AuthenticationErrorConfiguration {

    @Bean
    AuthenticationEntryPoint apiAuthenticationEntryPoint() {
        AuthenticationEntryPoint bearer =
            new BearerTokenAuthenticationEntryPoint();

        return (request, response, failure) -> {
            if (failure instanceof AuthenticationServiceException) {
                // Có AS/caller/network failure, không có verdict user token.
                response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
                response.setContentType("application/json");
                response.setCharacterEncoding("UTF-8");
                response.setHeader("Cache-Control", "no-store");
                response.getWriter().write(
                    "{\"error\":\"verification_unavailable\"}");
                return;
            }
            // Missing credentials hoặc InvalidBearerTokenException:
            // để Spring Security tạo Bearer challenge phù hợp.
            bearer.commence(request, response, failure);
        };
    }
}
```

Attach it to the **right Resource Server filter chain**:

```java
@Bean
SecurityFilterChain apiWithErrors(
        HttpSecurity http, AuthenticationEntryPoint apiAuthenticationEntryPoint)
        throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .authenticationEntryPoint(apiAuthenticationEntryPoint)
            .opaqueToken(Customizer.withDefaults()));
    return http.build();
}
```

**The two `SecurityFilterChain` examples in Section 19 and this section are *alternatives*; do not copy both verbatim as competing chains for the same paths.** Choose one complete chain, combining security matchers, CSRF/session management, and the custom entry point.

**Important:** the custom error handler above only handles `AuthenticationServiceException` when it actually reaches the entry point. Spring Security version, filter-order, failure handlers, and certain exception types can take different paths. **Fault-test** AS timeout/401 caller/5xx: never assume every error will automatically return 503. Do not echo `failure.getMessage()`, stack traces, or AS responses into the body.

## 23. AccessDeniedHandler: when to use 403 instead of a 401 entry point?

`AuthenticationEntryPoint` and `AccessDeniedHandler` are **two different parts**:

| Component | Called when | Example |
| --- | --- | --- |
| **AuthenticationEntryPoint** | Request lacks valid authentication or authentication failure is routed to it | Missing token, `invalid_token`, or custom dependency error |
| **AccessDeniedHandler** | Caller is authenticated but authorization denies | Missing `SCOPE_orders.read` |
| **Domain authorization** | Business object/tenant policy denies | Valid token not allowed to view another order |

Spring Security provides `BearerTokenAccessDeniedHandler` to support Bearer RFC 6750 `insufficient_scope` under appropriate conditions.

```java
import org.springframework.security.oauth2.server.resource.web.access.BearerTokenAccessDeniedHandler;
import org.springframework.security.web.access.AccessDeniedHandler;

AccessDeniedHandler denied = new BearerTokenAccessDeniedHandler();
```

```java
http.exceptionHandling(errors ->
    errors.accessDeniedHandler(denied));
```

**Do not assume** the handler knows which exact scope is missing to fill in `scope="orders.read"`; depending on context and exception, the framework may only return `insufficient_scope` or 403. If the contract wants to disclose the required scope, there must be a reliable mechanism mapping route→scope and verification that it does not leak internal policies.

**A 403 response does not necessarily carry a Bearer error**: object/tenant-denied is not the same error as `insufficient_scope`, even though both return 403.

## 24. Why do re-login, token refresh, and retry after 401 require separate policies?

When the client receives:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

It **may** try acquiring a new access token via a refresh-token grant or authorization flow **if permitted**. However:

1. **Do not retry endlessly** with the rejected token; retry only with a different/refreshed credential.
2. Ensure **single-flight refresh** across multiple requests of the same client to avoid rotation races and `invalid_grant`.
3. Do not assume 401 is always due to an **expired token**: the token may have wrong audience, be revoked, have wrong issuer, or the client called the wrong API.
4. If the AS has revoked the grant/refresh-token family, the refresh token may also be unusable; handle via the official flow, do not "restore" an old cached refresh token.
5. If the token has the wrong audience, **request a token for the right target resource** (e.g., RFC 8707 Resource Indicators) per AS policy, rather than repeating refresh with the same wrong audience.
6. If 403 `insufficient_scope`, **new permission approved by AS/user** is usually needed, not automatic retry refreshing the same grant.
7. If 503 `verification_unavailable`, **do not** force the user to log in again; apply bounded retry/backoff and report an incident.
8. For POST/PUT/payment, do not auto-retry unsafe operations without an idempotency contract and without knowing whether the request was already executed.

### Suggested client state machine

```mermaid
stateDiagram-v2
    [*] --> REQUEST
    REQUEST --> SUCCESS: 2xx
    REQUEST --> GET_TOKEN: 401 missing credential
    REQUEST --> MAY_REFRESH: 401 invalid_token
    REQUEST --> NEED_SCOPE: 403 insufficient_scope
    REQUEST --> BACKOFF: 503 verification_unavailable
    MAY_REFRESH --> REQUEST: new token acquired; retry at most once
    MAY_REFRESH --> AUTH_FLOW: refresh rejected / grant revoked
    NEED_SCOPE --> AUTH_FLOW: request authorization if permitted
    BACKOFF --> REQUEST: only bounded retry with deadline
    GET_TOKEN --> AUTH_FLOW: no usable credentials
    AUTH_FLOW --> REQUEST: new authorized token
    SUCCESS --> [*]
```

**Do not put raw tokens/refresh tokens in error reports or redirect URLs.** Browser SPAs/BFFs should separate cookie session errors from Bearer challenges and protect against CSRF according to the architecture.

## 25. Introspection caching, revocation, and delayed 401

The AS may revoke a token at time `t0`, yet the RS still holds **cached active:true** within the TTL. Scenario:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders RS
    participant CACHE as Introspection cache
    participant AS as Authorization Server
    C->>RS: Bearer T1
    RS->>AS: introspect T1
    AS-->>RS: active=true, exp, scope, aud
    RS->>CACHE: store positive TTL theo policy
    RS-->>C: Response được phép sau authorization
    AS->>AS: Revoke T1 (commit)
    C->>RS: Bearer T1 trong TTL
    RS->>CACHE: positive hit cũ
    CACHE-->>RS: active=true còn TTL
    RS-->>C: Có thể còn được phép trong revocation SLO
    C->>RS: Bearer T1 sau TTL/invalidation
    RS->>AS: introspect lại
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

**What to understand:**

- **401 only appears when the RS has grounds to reject**; a policy-valid positive cache can delay the RS's awareness of revocation.
- **RFC 7662 requires not caching an introspection response past `exp` when the `exp` field is present.**
- TTL and revocation SLO are not synonymous; you must also account for propagation lag, AS replica lag, L1/L2 cache, and in-flight requests.
- **Do not extend TTL automatically** when the AS times out or the breaker is OPEN.
- **Do not cache timeout/TLS errors as `active:false`**, because subsequent requests will receive false 401s and mask the outage.
- **Do not key the cache by user ID**; two tokens with the same `sub` can have different audience/scope/binding/expiry.
- A positive cache across multiple RSs must isolate **issuer, authenticated introspection caller, expected RS resource/policy projection, and token fingerprint HMAC**.

If business requires near-instant revocation, caching must be reduced/removed or backed by strong invalidation/ledgers tested multi-region; it cannot be solved by making all tokens fail with `401`.

## 26. Circuit breaker and AS outage: 503 is not 401

When the AS is slow/failing, the RS may use **timeouts, connection pooling, bulkheads, circuit breakers, and tightly bounded retries** to avoid cascading failures.

| What happens | Is token concluded `active`? | Can Authentication be created? |
| --- | --- | --- |
| AS returns `200 active:true` | Yes, after checking metadata | Possibly, if audience/scope/binding match |
| AS returns `200 active:false` | Yes: token not recognized | No; 401 invalid_token |
| AS timeout | **No** | No, unless cached positive **still within valid TTL per policy** |
| Circuit breaker OPEN | **No new AS call** | No, unless cached positive still within TTL |
| AS returns HTTP 401 due to wrong RS secret | **No** verdict on user token | No; configuration/dependency error |
| Redis cache down, AS healthy | Can call AS directly if cache is only optimization | Yes if AS verifies successfully |
| Both cache and AS down | No | No; fail-closed |

**An OPEN circuit breaker does not prove the token is invalid.** If you want to return 503, map `AuthenticationServiceException`/dependency error via an appropriate handler; do not throw `BadOpaqueTokenException` to "conveniently produce 401."

When an AS failure spreads, **do not** switch protected routes to `permitAll()`, do not accept arbitrary tokens when `Redis GET` times out, do not try opaque tokens against other AS instances outside the issuer trust mapping, and do not decode opaque tokens as JWTs.

## 27. DPoP and mTLS: sender proof failure does not replace `invalid_token` from AS

Opaque tokens can be issued under two profiles:

| Profile | Token state proof | Sender proof |
| --- | --- | --- |
| **Bearer** | AS introspection (or unexpired cache) | No PoP; whoever holds the token can present it |
| **DPoP-bound** | AS introspection, `cnf.jkt` metadata | Proof JWT signed with private key on **every request** |
| **mTLS certificate-bound** | AS introspection, `cnf["x5t#S256"]` | Verified Client TLS certificate on the request |

**RFC 9449 DPoP** checks `htm`, `htu`, `iat`, `jti`, `ath`, nonce per profile, public JWK signature, and `cnf.jkt` binding. **RFC 8705 mTLS** matches the trusted certificate thumbprint against the token binding.

| Case | Correct handling |
| --- | --- |
| T_DPOP active but missing proof | Reject; do not accept as plain Bearer |
| DPoP proof `htu` points to Billing but request is to Orders | Reject request-level proof |
| DPoP `ath` does not match access token | Reject; do not use proof to legitimize another T |
| DPoP `jti` replayed | Reject per replay store and DPoP error semantics |
| mTLS-bound token with fake `X-Client-Cert` | Do not trust headers not verified by a trusted gateway |
| DPoP proof valid but AS introspection times out | Cannot infer token is active, fail-closed |
| AS returns active:false for sender-bound token | Reject token; no need to "try another proof" to bypass |

**Do not equate all DPoP errors with `invalid_token`**: RFC 9449 has Bearer/DPoP-specific challenges and error semantics (e.g., `invalid_dpop_proof`/`use_dpop_nonce` depending on location/profile). Depending on the stack, token-state failure is `invalid_token` while proof failure has a different code/challenge. **Test sender proof contracts against RFC 9449**, rather than forcing a generic Bearer handler to return DPoP errors if the validator is not integrated.

**For mTLS**, a reverse proxy may only pass verified certificate metadata over a **trusted channel**; never treat client-supplied headers as an authenticated certificate.

## 28. Threat model: what consequences can misusing 401 cause?

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Returning 200 on AS timeout | **Fail-open**, fake/revoked tokens enter API | Fail-closed, dependency error |
| Returning 401 `invalid_token` on AS HTTP 401 (wrong RS credential) | Mass client logouts/refreshes, hides incident | Map dependency/caller-auth error |
| Returning 401 on missing scope | Client refreshes token infinitely | 403 `insufficient_scope` |
| Returning 403 on inactive token | Confuses authentication with authorization | 401 + Bearer challenge |
| Returning 401 without `WWW-Authenticate` | Violates HTTP challenge semantics | EntryPoint produces Bearer challenge |
| Adding `invalid_token` on requests with no token | Discloses unnecessary error info | Bare Bearer challenge |
| `error_description` containing raw token or `sub` | Credential/PII leakage | Fixed public message, internal audit |
| `realm` built from attacker-supplied `Host` | Header manipulation/injection | Trusted static config realm |
| Proxy rewrites 401 to 302 login | Breaks API clients, may leak URL | Preserve Bearer contract |
| Caching 401 by URL in shared CDN | User A's response affects B | No-store, per-credential isolation |
| Duplicate Authorization first/last wins | Credential ambiguity/smuggling | Reject ambiguous header |
| Wrong audience but matching scope allowed through | Cross-RS token replay | Exact audience validation |
| DPoP token missing proof still takes Bearer path | Sender-constraint downgrade | Request-level proof enforcement |
| Multiple chains configured, 1 chain `permitAll()` | Route auth bypass | Test all matchers and chain order |

**A correct system does not merely return a status that "looks reasonable"**; it must preserve the **security outcome**. A 401 with the right header where the controller still executes, or a 503 where code already read user data before failing, is a security failure.

## 29. Unit test: 401 Bearer challenge with MockMvc

Spring Boot + MockMvc example with a **real `SecurityFilterChain`** and an `OpaqueTokenIntrospector` test double. The goal is to test **HTTP requests passing through filters**, without using `with(opaqueToken())`.

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class BearerUnauthorizedHttpTest {

    @Autowired MockMvc mvc;

    @Test
    void missingTokenReturns401AndBearerChallenge() throws Exception {
        mvc.perform(get("/api/orders/42"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE, containsString("Bearer")));
    }

    @Test
    void inactiveTokenReturnsInvalidTokenChallenge() throws Exception {
        // Test app config: test-only introspector trả BadOpaqueTokenException
        // khi nhận T_INACTIVE. Không dùng production AS.
        mvc.perform(get("/api/orders/42")
                .header(HttpHeaders.AUTHORIZATION, "Bearer T_INACTIVE"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                containsString("invalid_token")));
    }
}
```

**Run conditions:** requires a test configuration wiring an `OpaqueTokenIntrospector` that handles `T_INACTIVE`, or the AS stub in Section 31. `@SpringBootTest` alone **does not automatically create test fixtures**; tests must have an appropriate controller/domain and must not connect to a production AS. If the route exists in the main app, the 401 assertion is decided by the security filter before the controller.

**Do not use**:

```java
// Chỉ giả Authentication, không test 401 do introspection.
mvc.perform(get("/api/orders/42").with(opaqueToken()))
    .andExpect(status().isOk());
```

`with(opaqueToken())` is suitable for testing authorization once a principal exists, but **does not prove that `BearerTokenAuthenticationFilter`, AS/introspection, audience policy, or entry point mapping actually ran**.

## 30. Unit testing exception mapping and audience guard

A fake introspector clearly shows why errors must retain their proper type:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.InvalidBearerTokenException;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class IntrospectionErrorMappingTest {

    @Test
    void inactiveMapsToInvalidBearerToken() {
        OpaqueTokenIntrospector fake = token -> {
            throw new BadOpaqueTokenException("Inactive");
        };
        var provider = new OpaqueTokenAuthenticationProvider(fake);
        assertThrows(InvalidBearerTokenException.class,
            () -> provider.authenticate(new BearerTokenAuthenticationToken("T")));
    }

    @Test
    void asOutageMapsToAuthenticationServiceException() {
        OpaqueTokenIntrospector fake = token -> {
            throw new OAuth2IntrospectionException("Unavailable");
        };
        var provider = new OpaqueTokenAuthenticationProvider(fake);
        assertThrows(AuthenticationServiceException.class,
            () -> provider.authenticate(new BearerTokenAuthenticationToken("T")));
    }

    @Test
    void wrongAudienceIsRejectedEvenIfAsSaysActive() {
        OpaqueTokenIntrospector fake = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                Map.of("sub", "user-42", "aud", "billing-api",
                       "scope", List.of("orders.read")),
                List.of());
        var guarded = new AudienceCheckingIntrospector(fake, "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guarded.introspect("T_BILLING"));
    }
}
```

**Additional tests needed:** missing aud, wrong-type aud list, AS delegate throwing exceptions, null principal, missing scope, AS client credentials HTTP 401, expiry, and custom header mapping without leaking tokens. **Do not run a Java build in STEP 4**; the code is an example explaining behavior and needs to be built/QA'd in the project's pipeline in a separate step.

## 31. AS stub integration test: two different HTTP 401s

An AS stub (WireMock/MockWebServer) should simulate:

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP Integration Test
    participant RS as Orders Spring Boot RS
    participant AS as Introspection Stub
    T->>RS: Bearer T_INACTIVE
    RS->>AS: POST introspect T_INACTIVE + RS Basic test credential
    AS-->>RS: HTTP 200 {"active":false}
    RS-->>T: HTTP 401 invalid_token
    T->>RS: Bearer T_ACTIVE khi RS secret bị AS từ chối
    RS->>AS: POST introspect T_ACTIVE + wrong RS credential
    AS-->>RS: HTTP 401 Unauthorized
    Note over RS: Không có verdict token T_ACTIVE
    RS-->>T: HTTP 503 nếu custom verification handler
```

### SpringBootTest + WireMock (fragment)

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersUnauthorizedIntegrationTest {
    static final WireMockServer AS = new WireMockServer(options().dynamicPort());
    static { AS.start(); }

    @Autowired MockMvc mvc;

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-introspection");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret");
        registry.add("app.security.expected-audience", () -> "orders-api");
    }

    @BeforeEach
    void reset() { AS.resetAll(); }

    @AfterAll
    static void shutdown() { AS.stop(); }

    @Test
    void inactiveTokenProduces401AtResourceServer() throws Exception {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_INACTIVE"))
            .willReturn(okJson("{\"active\":false}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_INACTIVE"))
            .andExpect(status().isUnauthorized());

        AS.verify(1, postRequestedFor(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_INACTIVE"))
            .withHeader("Authorization", matching("Basic .+")));
    }

    @Test
    void asRejectingRsCredentialsDoesNotMeanUserTokenInvalid()
            throws Exception {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .willReturn(aResponse().withStatus(401)));

        // Giả định custom AuthenticationEntryPoint ở mục 22
        // thật sự được đăng ký trên test SecurityFilterChain.
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_ACTIVE"))
            .andExpect(status().isServiceUnavailable());
    }
}
```

**Example limitation:** the second test **depends on the custom entry point being integrated**; if the app has not configured it, the 503 expectation may fail, which is precisely the contract bug to detect. Tests should verify that the RS credential is configured with the **right test identity**, AS stub responses do not rely on production data, and WireMock lifecycle does not cause test flakiness.

**Additional critical cases:** AS timeout, TLS failure, 429/503, invalid JSON, missing `active`, active true with wrong audience, active true missing scope, duplicate Authorization, ingress/gateway preserving `WWW-Authenticate`.

## 32. Negative test matrix for HTTP 401 and opaque tokens

| ID | Scenario | Security/HTTP expectation |
| --- | --- | --- |
| **E401-01** | Protected endpoint missing Authorization | 401 + `WWW-Authenticate: Bearer`; no `invalid_token` when no token present |
| **E401-02** | Public health endpoint missing token | Per public policy, not forced to 401 |
| **E401-03** | Header `Authorization: Bearer T_ACTIVE` | AS verifies, proceeds to aud/scope/object checks |
| **E401-04** | Unknown token, AS `200 active:false` | 401 `invalid_token` |
| **E401-05** | Expired token, AS `active:false` | 401 `invalid_token` |
| **E401-06** | Revoked token, AS `active:false` | 401 `invalid_token`; do not leak reason |
| **E401-07** | AS HTTP 200 but body `active:false` | Do not misinterpret HTTP 200 as success |
| **E401-08** | AS HTTP 200, missing `active` | Do not create principal; protocol error |
| **E401-09** | AS HTTP 200, `active` is string `"true"` | Reject malformed metadata |
| **E401-10** | AS active=true, aud=Billing at Orders | Reject token, usually 401 |
| **E401-11** | AS active=true, missing `aud` when RS requires it | Fail-closed |
| **E401-12** | `aud` contains `orders-api-extra` | Does not match `orders-api` |
| **E401-13** | AS active=true, right aud, missing scope | 403, not 401 |
| **E401-14** | AS active=true, right scope, different tenant | 403/404, do not treat token as revoked |
| **E401-15** | Client sends Bearer token in query + header | Reject invalid_request policy |
| **E401-16** | Two Authorization fields with two different tokens | Reject; no first/last wins |
| **E401-17** | Two Authorization fields with same token | Reject duplicate ambiguity policy |
| **E401-18** | Proxy folds `Authorization` with comma | Reject invalid format |
| **E401-19** | Unsupported auth method and no Bearer | 401 Bearer challenge, usually no error |
| **E401-20** | HTTP 401 without `WWW-Authenticate` | Test fails: RFC 9110 challenge required |
| **E401-21** | Custom error description contains user ID/token | Test fails: privacy leak |
| **E401-22** | Error description contains CR/LF / unescaped quote | Test fails: header injection |
| **E401-23** | Realm taken directly from untrusted Host | Test fails: host reflection |
| **E401-24** | CDN caches client A's 401 for client B | Test fails: isolation/cache policy |
| **E401-25** | Gateway rewrites 401 to 302 login redirect violating API contract | Test fails: challenge preservation |
| **E401-26** | Browser CORS does not expose readable challenge | Client integration test detects |
| **E401-27** | Proxy requires separate auth | 407/Proxy-Authenticate, do not pretend RS 401 |
| **E401-28** | AS HTTP 401 due to wrong RS Basic secret | Do not conclude user token is invalid |
| **E401-29** | AS HTTP 401 due to wrong introspection Bearer credential | Dependency/caller authentication error |
| **E401-30** | AS HTTP 429 | Do not create principal/fake `invalid_token`; bounded retry |
| **E401-31** | AS HTTP 500/503 | Do not create principal; custom dependency error |
| **E401-32** | AS TLS hostname mismatch | Fail closed, do not disable TLS verification |
| **E401-33** | AS timeout, no valid cache | Do not create Authentication; 503 if custom mapping |
| **E401-34** | Circuit breaker OPEN | Do not call AS again, do not fabricate `active:false` |
| **E401-35** | Positive cache within TTL per revoke SLO | Only use within policy, still check aud/scope/object |
| **E401-36** | Positive cache past `exp` | Do not use, do not extend TTL |
| **E401-37** | AS timeout stored in negative cache | Test fails: infra error differs from `active:false` |
| **E401-38** | Cached principal mixes two tokens with same `sub` | Test fails: must key by token/context |
| **E401-39** | Spring filter chain skips custom audience guard | AS-stub integration test detects |
| **E401-40** | Controller executes even though 401 was sent | Test fails: authorization bypass |
| **E401-41** | `with(opaqueToken())` test green while introspection broken | Do not treat as AS integration pass |
| **E401-42** | 401 invalid_token makes client retry same token infinitely | Client test fails: bounded retry |
| **E401-43** | 403 insufficient_scope makes client auto-refresh infinitely | Client test fails: requires new scope grant |
| **E401-44** | 503 verification unavailable makes client log out completely | Client behavior test fails |
| **E401-45** | Token wrong audience refreshed with same old audience | Must request token for right resource |
| **E401-46** | DPoP proof wrong/missing, token active | Reject request; do not downgrade to Bearer |
| **E401-47** | DPoP proof `jti` replay | Reject, check request-level semantics |
| **E401-48** | mTLS-bound token without verified certificate | Reject; do not trust spoofed headers |
| **E401-49** | Multi-RS shares introspection cache across wrong contexts | Disallow cross-resource principal reuse |
| **E401-50** | Raw Bearer token/client secret present in access/error logs | Test fails: redact |
| **E401-51** | 401 metrics contain token hash or user ID as labels | Test fails: privacy/cardinality |
| **E401-52** | 401 uses `{"error":"invalid_token"}` body but lacks challenge | Test fails: body does not replace `WWW-Authenticate` |

**Every important test should verify all three layers**: HTTP status/challenge, **security outcome** (controller/domain data is not accessed without authorization), and **AS/cache interaction** (right issuer/caller, no token leakage). A request getting 401 because the AS stub returned inactive **does not prove** the wrong-audience guard is running; you need a separate test where the AS returns **active=true + wrong aud**.

## 33. Observability and runbook when 401 spikes

### Metrics to separate

| Metric/event | Used to know | Must not attach as label |
| --- | --- | --- |
| `http_authentication_failure_total{category}` | Missing vs invalid token vs unsupported scheme | Raw token, user ID |
| `bearer_invalid_token_total` | Token rejected at RS | Stable token fingerprint |
| `audience_mismatch_total` | Cross-resource token requests | Client-supplied issuer URL |
| `insufficient_scope_total` | Authenticated but missing scope | Full scope list if sensitive |
| `introspection_active_false_total` | AS verified token inactive | Subject, client secret |
| `introspection_dependency_failure_total` | Timeout/AS credential error/5xx | HTTP body containing token |
| `introspection_client_auth_error_total` | Wrong RS secret/credential rotation | Basic Authorization |
| `cache_stale_rejection_total` | Cache expired/invalidated | Raw cache key |
| `revocation_propagation_seconds` | AS revoke to RS denial | Public token ID |
| `bearer_challenge_missing_total` | HTTP 401 missing challenge | Full URL query |

**No single `401_total` metric is sufficient for incident analysis.** 401s can spike because a client uses an expired token or due to **audience mismatch** after a route change; an AS outage may show up as **503** if handled properly. Track rates by **route template, RS, AS cluster, and fixed outcome category**.

### Six-step runbook

1. **Pinpoint scope:** Is the 401 from the gateway, backend RS, or AS introspection? Read status at the **right hop**, do not rely on an aggregated dashboard.
2. **Check challenge:** Does the 401 have `WWW-Authenticate`? Does it have `error="invalid_token"` or just a Bearer challenge? Does the body/error leak secrets?
3. **Check AS outcome:** Is the AS returning `200 active:false`, or AS `401` to the RS caller? Or timeout/503/TLS? Do not confuse token state with dependency health.
4. **Check audience/scope:** Did a deployment change the expected audience, AS resource indicator, scope mapping, or filter chain matcher? Separate 401 wrong audience from 403 insufficient permissions.
5. **Check cache/revoke:** positive TTL, `exp`, invalidation, replica lag, and AS revoke commit time. Do not stale-extend to reduce 401s.
6. **Recover and regression-test:** fix config/secret/AS/caller, run AS-stub tests for the exact case, verify cross-RS denial, audit redaction, and client retry behavior. Do not switch protected endpoints to `permitAll()`.

If you detect a **token being used on the wrong resource**, prioritize blocking audience confusion and checking what data was read; if you detect a **wrong AS client secret**, fix rotation/trust without forcing all OAuth clients to acquire new tokens. During incident handling, never paste raw bearer/refresh tokens, secrets, or full user identities into tickets.

## 34. Pre-production checklist and self-check questions

### Checklist

- [ ] 401 is understood as lacking valid authentication credentials, not used in place of every 403.
- [ ] Every HTTP 401 produced by the RS includes a **`WWW-Authenticate` challenge** per RFC 9110.
- [ ] Requests without credentials receive a Bearer challenge, **without gratuitously adding `invalid_token`**.
- [ ] Tokens returned as `active:false` by the AS are rejected with Bearer `invalid_token`.
- [ ] Introspection HTTP 200 is not mistaken for an active token if JSON has `active:false`.
- [ ] Introspection AS HTTP 401 due to **RS credentials** is not turned into user token `invalid_token`.
- [ ] AS timeout, TLS/5xx/429, and circuit breaker OPEN **do not grant access**.
- [ ] Dependency verification unavailable has an HTTP response matching **tested policy**, such as custom 503.
- [ ] Audience/issuer/expiration/binding policy blocks tokens not intended for the resource.
- [ ] Missing scope after authentication returns 403, without forcing the client into futile token refreshes.
- [ ] Object/tenant access denied is checked in service/database and returns 403/404 per policy.
- [ ] Malformed requests, duplicate Authorization, or multiple Bearer token sources are rejected; no first/last wins.
- [ ] Realm/challenge parameters are defined from trusted config and properly escaped per syntax.
- [ ] Do not log/echo tokens, client secrets, `sub`, or raw AS error payloads in 401 body/headers.
- [ ] Gateway/CDN does not drop `WWW-Authenticate` or cache 401s for the wrong user.
- [ ] CORS exposes Bearer challenges if frontend clients need to read the header.
- [ ] Client refresh/retry is **bounded**, uses single-flight, and does not blindly retry unsafe operations.
- [ ] Caching does not exceed `exp` or revocation SLO, and does not extend on cache hit/AS outage.
- [ ] DPoP/mTLS sender proof is verified on every request if the token is sender-constrained.
- [ ] Spring Security entry point/`AccessDeniedHandler` are wired on the right filter chain.
- [ ] Unit tests, real Bearer HTTP + AS-stub integration, cross-RS/gateway tests, fault injection, and privacy regressions exist.

### Self-check questions

1. Why does the name **401 Unauthorized** easily make learners confuse it with lacking permissions?
2. Which response header does RFC 9110 require a server issuing 401 to include?
3. Why should a request **with no token** not include `error="invalid_token"` per RFC 6750?
4. How does 401 `invalid_token` differ from 403 `insufficient_scope`?
5. Can a token with `active:true`, the right scope, but wrong `aud` be used at Orders?
6. How does the RS interpret an AS HTTP 200 with `{"active":false}`?
7. Does an AS HTTP 401 caused by an incorrect RS introspection client secret mean the user's access token was revoked?
8. How do `BadOpaqueTokenException` and `OAuth2IntrospectionException` differ in security meaning?
9. How does `AuthenticationEntryPoint` differ from `AccessDeniedHandler`?
10. Why is using `@ControllerAdvice` alone insufficient to map authentication errors?
11. If the AS times out and the RS returns 401 `invalid_token` for every request, how might clients and SREs react wrongly?
12. Why are tokens in query parameters or duplicate Authorization headers dangerous?
13. When refreshing a token after `invalid_token`, how must the client bound retries?
14. Why might the same token still be briefly accepted by an RS after AS revocation when positive caching is enabled?
15. Why does a valid DPoP proof not prove the token is still `active` when the AS is unavailable?
16. Does a MockMvc test using `with(opaqueToken())` prove AS introspection or `WWW-Authenticate` error mapping?
17. Which two forms of HTTP 401 must be tested when distinguishing Client → RS from RS → AS?
18. Why should a 401 not put raw exception `getMessage()` into `error_description`?
19. Does a sudden spike in 401s always prove the AS is down?
20. What check layers still need to run after a token has been introspected as `active:true`?

**Remember:** **401 Unauthorized means the request lacks valid authentication credentials for the target resource**; the server must send **`WWW-Authenticate`**. With opaque Bearer tokens, **AS `active:false`** causes the RS to reject the token and typically return **401 `invalid_token`**, whereas **an AS HTTP 401 due to the RS's own introspection credentials failing** is a **dependency/caller authentication incident**, not proof that the user's token is wrong. Separate **400 malformed request**, **403 insufficient scope/object policy**, and **503 verification unavailable**, and maintain proper audience/scope/exp/revocation/binding metadata checks. **Fail-closed does not mean swapping every error into 401.**

**Standards and Spring Security references:**

- RFC 9110 — *HTTP Semantics*, Sections 15.5.2 (401), 15.5.3 (403), 11.6 (WWW-Authenticate): https://www.rfc-editor.org/rfc/rfc9110.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*, Sections 2–3.1: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 6749 — *The OAuth 2.0 Authorization Framework*, Section 5.2: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*, Sections 2.2/2.3/4/5: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Bearer Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Security — *BearerTokenAuthenticationEntryPoint API*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html
- Spring Security — *BearerTokenAccessDeniedHandler API*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/access/BearerTokenAccessDeniedHandler.html
- Spring Security — *DefaultBearerTokenResolver API*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/DefaultBearerTokenResolver.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- WireMock — *Request Matching*: https://wiremock.org/docs/request-matching/
