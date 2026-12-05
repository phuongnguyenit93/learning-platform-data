# Diagnosing Filter Failures

## 1. When does a request fail at the Bearer token filter?

Suppose a Client calls a **Resource Server (RS)** protecting the Tasks API with **Spring Security** and using an **opaque access token**:

```http
GET /api/tasks/42 HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_DEMO_ACCESS_TOKEN
```

From the caller's perspective, the system may return **401**, **403**, **400**, **503**, or another error response. However, those responses do not always originate at the same step. A request can fail because:

- No Bearer token is present on an endpoint requiring authentication.
- The `Authorization` header is malformed or has multiple conflicting credential sources.
- `BearerTokenAuthenticationFilter` extracted the token yet **`AuthenticationManager`** did not authenticate successfully.
- `OpaqueTokenIntrospector` queried the Authorization Server (AS) and received `{"active":false}`.
- The AS could not return a trustworthy response due to network errors, TLS, HTTP 5xx, or wrong RS introspection credentials.
- The token is active yet **issuer, audience, token type, or expiration** fails the RS's policy.
- The token authenticated yet lacks `SCOPE_tasks:read` or permission on `task-42`.
- The request matched the **wrong `SecurityFilterChain`**, e.g., entering a form-login chain instead of the opaque Resource Server.
- Reverse proxy infrastructure stripped the `Authorization` header or overrode path routing.

Therefore, **"filter failure" does not mean "bad token"**. You must identify the failing step, the evidence at that step, and the appropriate remediation.

This lesson belongs to the **Bearer token filter** chapter, topic **Diagnosing Filter Failures**, in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module scope covers understanding opaque access tokens in OAuth 2.0, distinguishing them from JWTs, verifying validity via introspection, managing scopes, audiences, lifetimes, revocation, caching, and fault tolerance to build secure token authentication.

> **Core rule:** Never fix a failure by disabling authentication or dropping authorization. **Classify the error accurately**, stay **fail closed**, and verify no request lacking valid evidence enters the business API.

## 2. Learning objectives and scope

After this lesson, learners can:

1. Describe the request path through `FilterChainProxy`, `SecurityFilterChain`, `BearerTokenAuthenticationFilter`, authentication provider, and authorization layer.
2. Distinguish **missing token**, **malformed token transport**, **invalid/inactive token**, **AS dependency failure**, **insufficient scope**, and **object-level denial**.
3. Understand where `DefaultBearerTokenResolver` reads credentials from and parse failure scenarios.
4. Explain the difference between `AuthenticationEntryPoint` and `AccessDeniedHandler` and the role of `ExceptionTranslationFilter`.
5. Explain HTTP `400`, `401`, `403`, and controlled `503` options per RFC 6750 and application contracts.
6. Analyze `active=false` in introspection without concluding for certain whether it was expired or revoked.
7. Never equate an AS HTTP 401 when RS introspection credentials are wrong with an HTTP 401 the Resource Server returns to an OAuth Client.
8. Analyze missing/wrong `aud`, `iss`, `scope`, `exp`, sender proof, tenant, and object permissions.
9. Configure Spring Boot 3.x / Spring Security 6.x for an opaque Resource Server and perform diagnostics without exposing raw tokens.
10. Design timeouts, limited retries, caches, revocation SLOs, and telemetry.
11. Write MockMvc tests, integration tests with a stubbed AS, and negative tests for chain matching.
12. Operate a filter failure investigation runbook without turning an incident into a security bypass.

**Version scope:** Java examples target **Spring Boot 3.x / Spring Security 6.x, Servlet/MVC**, Java 17+. APIs, overloads, and exception names may change or become deprecated in newer Spring Security versions. **Reactive WebFlux** uses `SecurityWebFilterChain` and a different reactive filter chain; do not copy `HttpSecurity` verbatim.

## 3. Overview model: where does a filter failure occur?

```mermaid
flowchart TD
    REQ[HTTP request] --> PROXY[Servlet container / reverse proxy]
    PROXY --> DFP[DelegatingFilterProxy]
    DFP --> FCP[FilterChainProxy]
    FCP --> CHAIN{Chọn SecurityFilterChain đầu tiên match}
    CHAIN -->|Không match chain nào| GAP[Nguy cơ endpoint không được Spring Security bảo vệ]
    CHAIN -->|API chain| BF[BearerTokenAuthenticationFilter]
    BF --> RESOLVE{Resolve Bearer token}
    RESOLVE -->|Lỗi cú pháp / nguồn xung đột| MAL[Authentication failure / invalid_request]
    RESOLVE -->|Không có token| AUTHZ[AuthorizationFilter]
    RESOLVE -->|Có token| MGR[AuthenticationManager]
    MGR --> PROVIDER[OpaqueTokenAuthenticationProvider]
    PROVIDER --> INT[OpaqueTokenIntrospector]
    INT --> AS[Authorization Server]
    AS -->|active=false| INACTIVE[Invalid token authentication failure]
    AS -->|Timeout / TLS / 5xx| DEP[Verification unavailable]
    AS -->|active=true| PRINC[Authenticated principal + authorities]
    PRINC --> AUTHZ
    AUTHZ -->|Missing authentication| E401[AuthenticationEntryPoint / 401]
    AUTHZ -->|Authenticated nhưng thiếu quyền| E403[AccessDeniedHandler / 403]
    AUTHZ -->|Rule đạt| API[Controller / business authorization]
    API -->|Sai tenant/object| BOLA[403 hoặc safe 404]
    API -->|Được phép| OK[Response nghiệp vụ]
```

The diagram is a **logical flow** for classification. The exact ordering of all Spring filters, exception mapping, and security context processing depends on framework version, chains, and application configuration.

### 3.1. Authentication and authorization are not the same

- **Authentication:** proving credentials/tokens are trusted per contract.
- **HTTP authorization:** determining which authority a request/method/path requires.
- **Business authorization:** determining which object in which tenant the principal may read/modify/delete.

A successfully authenticated token can still get **403** because it lacks permission for the operation. That is **not a Bearer parsing failure**.

### 3.2. Conventions when recording failures

In this lesson, use the outcome groups:

```text
NO_TOKEN
MALFORMED_BEARER_REQUEST
INACTIVE_TOKEN
INTROSPECTION_CALLER_AUTH_FAILURE
INTROSPECTION_TRANSPORT_FAILURE
INTROSPECTION_PROTOCOL_FAILURE
WRONG_AUDIENCE_OR_ISSUER
INSUFFICIENT_SCOPE
OBJECT_AUTHORIZATION_DENIED
CHAIN_SELECTION_OR_CONFIGURATION_ERROR
```

These are **suggested internal codes**, not a list of standard Spring Security or OAuth error codes.

## 4. First: what is the Resource Server doing with the Bearer token?

Three OAuth 2.0 roles:

| Role | Responsibility |
|---|---|
| **OAuth Client** | Obtains an access token from the AS via a grant and presents the token when calling the API. |
| **Authorization Server** | Issues tokens, manages state, scope/audience/grant, introspection, and revocation. |
| **Resource Server** | Receives Bearer tokens, verifies tokens, then enforces authorization over its data/APIs. |

A typical **opaque access token** contains no claims for the RS to read directly. Spring Security RS uses `OpaqueTokenIntrospector` to query the AS or an authoritative source per contract:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-client-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_DEMO_ACCESS_TOKEN&token_type_hint=access_token
```

If the response succeeds:

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "tasks-web",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

The AS may return fewer/optional metadata fields per RFC 7662. **The RS must have a contract** ensuring the necessary evidence for trust, audience, token type, expiry, and authorization; if required evidence is missing, deny pass-through.

## 5. Four failure layers to separate during investigation

| Layer | Point of origin | Symptoms | Where to look |
|---|---|---|---|
| **Transport/resolution** | Proxy and `BearerTokenResolver`. | Token not seen; malformed header; `invalid_request`. | Check request/headers/proxy config without logging credentials. |
| **Token authentication** | `AuthenticationManager` and introspector. | `active=false`, invalid token, wrong type/trust. | Compare AS status/verified metadata/Client flow. |
| **Dependency/protocol** | RS calling AS over HTTPS. | AS 401/403 caller, 5xx, timeout, TLS, invalid JSON. | Check RS credentials, endpoint, network, AS health. |
| **Authorization** | `AuthorizationFilter`/method/business policy. | Token authenticated yet 403/safe 404. | Check authorities, scope, audience, tenant/object. |

**Do not deduce the failure layer solely from the HTTP status seen by the Client** because custom error handlers, gateways, and default chains can alter the response.

## 6. `SecurityFilterChain` and wrong chain selection

`FilterChainProxy` selects the **first `SecurityFilterChain` matching the request**. When multiple chains overlap, `@Order` ordering is part of the security contract.

Example API with `/api/**` using Bearer tokens, and a fallback chain permitting only GET health and denying the rest:

```java
@Configuration
class SecurityChains {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http.securityMatcher("/api/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS
            ))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:read")
                .requestMatchers(HttpMethod.DELETE, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:delete")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallback(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/actuator/health")
                .permitAll()
            .anyRequest().denyAll()
        );
        return http.build();
    }
}
```

The corresponding imports come from `org.springframework.security.*`, `org.springframework.context.annotation.*`, `org.springframework.core.annotation.Order`, and `org.springframework.http.HttpMethod`. This is a **snippet of an illustrative class**. If the application uses cookies/sessions or multiple authentication modes, design CSRF/chains differently.

### 6.1. `securityMatcher` differs from `requestMatchers`

- `securityMatcher("/api/**")`: selects the chain containing the Bearer filter.
- `requestMatchers(GET, "/api/tasks/**")`: authorization rule within the selected chain.

If `/v2/tasks` fails to match `/api/**` and there is **no fallback**, it may fall outside Spring Security. That is a **selection/bypass** failure, not an AS introspection error.

### 6.2. Fallback matching too early

If a `/**` fallback gets `@Order(1)`, the API chain after it may never run. If the fallback enables form login, the Client might see an HTML redirect instead of Bearer `401`; if the fallback uses `permitAll`, dangerous routes could become public.

### 6.3. How to debug chain selection?

- Inspect the list of chains and `@Order`.
- Send synthetic requests without Bearer to all protected routes.
- Try different methods, trailing slashes, and versioned API paths.
- Ensure a new route does not fall outside every chain.
- Use Spring Security DEBUG **in a controlled environment** after verifying redaction; never log raw Authorization headers.

## 7. What is `BearerTokenAuthenticationFilter`?

In a Servlet Resource Server, `BearerTokenAuthenticationFilter` handles authentication based on Bearer credentials. Logically it:

1. Uses a `BearerTokenResolver` to look for a Bearer token in the HTTP request.
2. If **no token is found**, typically forwards down the filter chain, letting the authorization layer decide whether the route requires authentication.
3. If a token is present, creates an authentication request and calls `AuthenticationManager`.
4. If authentication succeeds, places the authenticated `Authentication` into the security context and continues.
5. If parsing/authentication fails, invokes authentication failure handling/entry point and stops the request from proceeding as authenticated.

Do not write controllers that extract `Authorization` manually and set `SecurityContextHolder` by hand to dodge filters or accept tokens unverified by the AS.

### 7.1. Missing Bearer token is not necessarily a parse error

Request:

```http
GET /api/tasks/42 HTTP/1.1
Host: tasks-api.example.com
```

The Bearer filter has no token to authenticate. Protected routes with `authenticated()`/`hasAuthority(...)` are denied by authorization, and the entry point can emit a **401 Bearer challenge**.

### 7.2. A public route can still hit the Bearer filter

`permitAll` in an authorization rule **does not remove the Bearer filter from the chain**. If a public-path request carries an invalid Bearer header, the filter may still attempt authentication and return an error. If public health must skip Bearer processing, split out a chain with its own matcher/path.

### 7.3. Not every 403 goes through a Bearer filter failure

With a valid token missing a scope, the Bearer filter **completed** authentication. `AuthorizationFilter` or method authorization is what decides 403. Misclassifying it corrupts metrics and root-cause analysis.

## 8. `DefaultBearerTokenResolver`: where does it get the token?

In typical configuration, `DefaultBearerTokenResolver` looks for the bearer credential in the `Authorization` header:

```http
Authorization: Bearer opq_DEMO_TOKEN
```

**RFC 6750** describes Bearer tokens in the Authorization header, form-encoded body, and URI query under conditions; the recommended transport is the **Authorization header**. New APIs should not accept tokens in URL queries/paths.

Some Spring Security versions support customizing the resolver, e.g., permitting form parameters or URI query parameters. **Do not enable query support** just to fix CORS errors, browser APIs, or proxies stripping headers.

### 8.1. Non-Bearer header

```http
Authorization: Basic dXNlcjpwYXNz
```

If the API only enables Bearer Resource Server authentication, the resolver may treat this request as having no Bearer token; the protected route's authorization rules will deny it. Do not assume every non-Bearer header immediately produces `invalid_token`.

### 8.2. Malformed Bearer header syntax

Examples:

```http
Authorization: Bearer
```

```http
Authorization: Bearer "quoted-token"
```

```http
Authorization: Bearer token with spaces
```

Check how your actual resolver/library version handles each form. Token parsing must conform to Bearer token syntax and transport policy, never letting Clients pass arbitrary strings and self-mark as authenticated.

### 8.3. Multiple credential methods

If a request carries multiple token sources (e.g., Authorization header and `access_token` query/form when the server enabled support), RFC 6750 warns against using multiple methods in one request; the server must have an explicit error policy. Never pick whichever token "looks nicer" and grant access.

### 8.4. Must check the actual request reaching the RS

A proxy may strip `Authorization` or move the header to another backend field. The Client believes it sent a token, yet the RS sees a missing token. Trace **header presence/transport hops** using safe data, never printing raw tokens.

## 9. Failure group A — Missing Bearer token

Example:

```http
GET /api/tasks/42 HTTP/1.1
Host: tasks-api.example.com
Accept: application/json
```

Expectation on a protected route:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Cache-Control: no-store
```

However, **the actual response depends on the entry point/selected chain**. If the app returns a 302 login HTML redirect, the request likely matched a form-login chain. If the app returns 200, the route may be unprotected or a test injected fake authentication.

### 9.1. Cause checklist

- Did the frontend actually attach the Bearer header?
- Did the API gateway forward `Authorization`?
- Was the header misunderstood during CORS preflight?
- Is the client sending cookies while the API only configures Bearer?
- Is the route in the right chain?
- Does the authorization rule require permissions or is it set to `permitAll`?
- Did a test use `@WithMockUser`/`opaqueToken()` making the request authenticated?

### 9.2. Do not use query tokens to fix missing headers

`GET /api/tasks?access_token=T` risks URL leaks in logs/history/Referer/analytics. Fix upstream header forwarding/CORS or choose a fitting architecture instead of opening an unsafe side door.

## 10. Failure group B — Invalid Bearer request

Example:

```http
GET /api/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer token with spaces
```

This may be **malformed transport**, not a token verified inactive by the AS. If the resolver rejects before calling the AS, no introspection request occurs.

### 10.1. `invalid_request` differs from `invalid_token`

Per RFC 6750:

- `invalid_request`: request violates Bearer credential usage, e.g., malformed or using multiple token transmission methods.
- `invalid_token`: access token is invalid, expired, revoked, or otherwise unacceptable.
- `insufficient_scope`: request carries valid credentials yet lacks permissions.

Suggested RFC statuses:

| Bearer error | Common HTTP | Meaning |
|---|---|---|
| `invalid_request` | **400 Bad Request** | Request syntax/token transmission error. |
| `invalid_token` | **401 Unauthorized** | Token presented yet unacceptable. |
| `insufficient_scope` | **403 Forbidden** | Valid token yet insufficient scope. |

Not every request requires `error` in the challenge. When **no credential is present**, the entry point may return simply `WWW-Authenticate: Bearer`.

### 10.2. Header has a token yet is too long

Bearer tokens can be long; API gateways/web servers have header size limits. Seeing **431 Request Header Fields Too Large**, 400, 413, or proxy blocking before Spring is an HTTP edge failure, not necessarily a Spring introspector bug.

Set sensible token-size/header-size policies, align proxy/RS, and never record verbatim tokens while investigating.

### 10.3. Duplicate headers or proxy merging

Some infrastructure may accept multiple `Authorization` headers or merge them. Test against servlet container/proxy behavior and policies rejecting ambiguity, rather than assuming one header is safely prioritized.

## 11. Failure group C — Token parsed yet AS returns inactive

Introspection response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

The AS received and processed the introspection request. The RS **must not authenticate this token**.

`active=false` does not prove a single specific cause:

- The token never existed or did not match a reference.
- The token is expired or before `nbf`.
- The token was revoked or the grant/session/Client was invalidated.
- The token is of another type or the AS withholds metadata.
- The introspection caller is not permitted to view that token per policy.

### 11.1. Severe mistake

```java
// PHẢN VÍ DỤ: đừng làm thế này
if (introspectionHttpStatus == 200) {
    return createAuthenticatedPrincipal();
}
```

An HTTP success status for the **introspection request** is not a Boolean for **token validity**.

### 11.2. How does Spring Security handle inactive?

An `OpaqueTokenIntrospector` implementation seeing an inactive token must **not return an authenticated principal**; depending on implementation/version, it may throw `BadOpaqueTokenException` or the corresponding authentication/introspection exception.

Do not return `null` or a principal with "guest permissions" for an invalid token letting protected routes keep running.

### 11.3. Inactive differs from wrong audience

The AS may return `active=true` yet `aud` Billing. Tasks RS must reject per **audience policy**, even without `active=false`. Do not lump "token cannot be used here" into "AS token revoked" in audits.

## 12. Failure group D — AS unable to verify token

Common scenarios:

```text
AS HTTP 401: RS introspection client-id/secret sai hoặc bị revoke
AS HTTP 403: RS caller không được phép introspect
AS HTTP 500: AS internal error
AS HTTP 502: Proxy đến AS lỗi
TLS handshake: certificate/hostname/truststore không hợp lệ
Connect timeout: không thiết lập kết nối kịp
Read timeout: không nhận response đúng hạn
Malformed JSON: AS/proxy trả dữ liệu sai contract
```

**These are dependency/protocol/caller-authentication errors**, not `active=false` properly returned by the AS.

### 12.1. Two distinct HTTP 401s

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: Bearer access token T
    RS->>AS: POST /introspect(T), Basic RS credential
    AS-->>RS: 401 (RS introspection credential sai)
    Note over RS: Không có token-state result đáng tin
    RS-->>C: Authentication unavailable / fail closed
```

The AS returned **401 to the RS** because the RS itself was not authenticated to the introspection endpoint. The RS must not say "T is definitely expired"; alert on credential configuration/rotation instead.

### 12.2. TLS errors must not be fixed with `trustAll`

If the AS certificate expired or hostname mismatches, fix the truststore/certificate/deployment. Disabling hostname verification to force introspection through can send raw tokens and RS secrets to an untrusted endpoint.

### 12.3. Timeouts must not fail open

```text
BAD:
    if (AS_TIMEOUT) return PERMIT;

GOOD:
    if (verified_cache_entry_still_valid) use per explicit policy;
    else fail closed without authentication.
```

### 12.4. Final HTTP status is not a universal default

Spring and custom exception handling can map infrastructure errors differently (even 500 if unhandled). If the API wants **503 Service Unavailable** for AS outages, design explicit **exception classification and handlers**, stay fail closed, and test integration.

Do not claim "Spring returns 503 by default for all introspection timeouts".

## 13. Failure group E — Active token yet wrong issuer/audience/type/expiry

Example:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "https://billing-api.example.com",
  "scope": "tasks:read",
  "sub": "user-42",
  "exp": 1893456000
}
```

Tasks RS only accepts access tokens with audience `https://tasks-api.example.com` and the right trust context. Skipping `aud` comparison risks **cross-resource token substitution/confused deputy**.

### 13.1. Exact audience comparison

```text
Expected = https://tasks-api.example.com

Actual = https://tasks-api.example.com
  -> match

Actual = https://tasks-api.example.com.attacker.test
  -> no match

Actual = https://billing-api.example.com
  -> no match
```

Do not use prefix/substring checks.

### 13.2. Issuer trust

For opaque tokens, issuer trust usually comes from the **trusted configured RS introspection endpoint**; some ASs also return `iss`. The RS must have a contract for issuer/trust context, especially with multiple ASs/tenants. Never pick the AS URI from an unverified header.

### 13.3. Token type confusion

Refresh tokens and ID tokens are not automatically OAuth access tokens for RS use. AS/RS must enforce token type per profile and ensure an active token of another type is never accepted by mistake.

### 13.4. Expiration/nbf

The AS may check lifetime when computing `active`; RS caching and policy must still ensure tokens are never extended past `exp`. If the contract requires `exp` and the response lacks it or has the wrong type, do not default the token to infinite lifetime.

### 13.5. Sender-constrained tokens

If a token is DPoP/mTLS-bound, the token string **is not enough**. The RS must verify proof/key/certificate per profile. **Basic Spring opaque Bearer filters must not be assumed to automatically implement full DPoP/mTLS proof validation** just because metadata contains `cnf`.

## 14. Failure group F — Authenticated token yet missing scope

If the AS returns:

```json
{
  "active": true,
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "sub": "user-42"
}
```

And the request is:

```http
DELETE /api/tasks/42 HTTP/1.1
Authorization: Bearer opq_DEMO_ACCESS_TOKEN
```

With rule `hasAuthority("SCOPE_tasks:delete")`, the request is denied, usually with **403**. The Bearer filter **did not fail** at authentication; `AuthorizationFilter` failed due to missing authority.

### 14.1. Exact scope name matching

`tasks:read-all` does not equal `tasks:read`. Never check via `String.contains` or prefixes.

### 14.2. `SCOPE_` is a GrantedAuthority

Under default opaque Resource Server support, scope `tasks:read` may be mapped to `SCOPE_tasks:read`. That is a **Spring authority name**, not part of the original scope string.

### 14.3. Authenticated does not mean sufficient object permissions

`GET /api/tasks/42` must still verify the subject/user/tenant has permission on task 42, even when the token is active and holds `SCOPE_tasks:read`.

## 15. `AuthenticationEntryPoint` and `AccessDeniedHandler`

Two components commonly confused during diagnostics:

| Component | Goal | Situation |
|---|---|---|
| `AuthenticationEntryPoint` | Initiates an appropriate authentication-required response. | Missing credential, invalid Bearer token, unauthenticated access. |
| `AccessDeniedHandler` | Handles requests that have valid authentication yet lack authorization. | Valid token missing scope/role/permission. |
| `ExceptionTranslationFilter` | Catches matching security exceptions in the downstream chain and selects entry point/denied handler. | Authorization failures from subsequent filters. |
| `BearerTokenAuthenticationFilter` | Handles credentials and authentication; has its own failure handler/entry point for errors within itself. | Bearer parsing/token validation failures. |

### 15.1. Not every exception passes through `ExceptionTranslationFilter`

`BearerTokenAuthenticationFilter` can handle `AuthenticationException` within the filter itself and invoke its failure handler; unrelated network/runtime exceptions may propagate differently. Do not set a `@ControllerAdvice` assuming it catches every exception before the MVC controller.

### 15.2. Why does 401 not always come from the Bearer filter?

If a request **has no token**, the Bearer filter may simply pass through. The downstream authorization layer rejects the protected route, and `ExceptionTranslationFilter` routes to the entry point. Therefore, looking at stacktraces/metrics solely for the Bearer filter name is insufficient to describe the whole failure path.

### 15.3. Why is 403 not always token-related?

The CSRF filter, method security, business permissions, or a network gateway can return 403 per policy. If the token actually authenticated, verify the stage and origin of the 403 before debugging introspection.

## 16. `BearerTokenAuthenticationEntryPoint` and Bearer challenges

For an OAuth 2.0 Bearer Resource Server, Spring Security provides `BearerTokenAuthenticationEntryPoint` and `BearerTokenAccessDeniedHandler` to maintain RFC 6750 semantics.

Missing authentication example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Cache-Control: no-store
```

Rejected token example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Insufficient scope example:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="tasks:delete"
```

`Cache-Control` in the illustrative snippets is a safe choice for error bodies that should not be cached; **do not claim every default Spring response automatically adds this exact header**.

### 16.1. Do not expose details in error descriptions

Avoid:

```json
{
  "error": "invalid_token",
  "subject_email": "person@example.com",
  "revoked_by": "security-admin@example.com",
  "client_secret": "secret-value"
}
```

Public responses should contain only data the Client needs to act, while internal reasons belong in protected audits.

### 16.2. Do not convert everything into 200 JSON

`HTTP 200 {"success":false}` on authentication failure confuses gateways/clients/alerts and can break OAuth semantics. Preserve appropriate statuses and challenges.

### 16.3. Gateway responses differ from Spring responses

If ingress/WAF returns 401/403 before the request reaches the Servlet app, Spring filters **do not run**. Use correlation IDs/hop logging to tell which side produced the response.

## 17. Minimal configuration in `application.yml`

```yaml
spring:
  application:
    name: tasks-resource-server
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

Illustrative environment variables:

```text
OAUTH2_INTROSPECTION_URI=https://auth.example.com/oauth2/introspect
OAUTH2_INTROSPECTION_CLIENT_ID=tasks-rs
OAUTH2_INTROSPECTION_CLIENT_SECRET=<secret-in-secure-store>
```

This configuration specifies the **AS introspection URL and RS credentials**. It does not turn Spring Security into an Authorization Server, does not issue access tokens, and does not enforce object-level permissions.

### 17.1. Wrong URI/secret creates a dependency failure

If the RS accidentally uses a staging URI or old credential, all valid tokens can be rejected. Safely inspect **effective configuration**, including ConfigData/profiles/environment precedence, not just the packaged `application.yml` file.

### 17.2. Do not print secrets in logs

Do not dump `Environment`/`@ConfigurationProperties` intact because it may contain `client-secret`. Actuator env/configprops endpoints must be protected with limited exposure.

## 18. Example `SecurityFilterChain` applying Bearer challenges

Complete wiring concept example:

```java
package example.tasks.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.access.BearerTokenAccessDeniedHandler;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ResourceServerSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS
            ))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/actuator/health")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:read")
                .requestMatchers(HttpMethod.DELETE, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:delete")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
                .authenticationEntryPoint(
                    new BearerTokenAuthenticationEntryPoint()
                )
                .accessDeniedHandler(
                    new BearerTokenAccessDeniedHandler()
                )
            );

        return http.build();
    }
}
```

**Only use `csrf.disable()` with pure Bearer APIs matching the threat model.** If the frontend uses browser session cookies/BFF, CSRF must be configured per chain. Import/API method availability depends on exact Spring Security version and must be compile-tested in the project.

### 18.1. Why explicitly set entry point/denied handler?

To illustrate the 401/403 Bearer boundary when applications customize chains. In many Spring Security Resource Server configurations, the framework already wires equivalent default handlers. No need to add redundant custom handlers when defaults already fit.

### 18.2. Do not use `hasRole("tasks:read")` instead of scope

`hasRole` typically adds the `ROLE_` prefix. Scope mapping using the `SCOPE_` convention requires `hasAuthority("SCOPE_tasks:read")` when the app uses default mapping.

### 18.3. Do not open access with `anyRequest().permitAll()`

The final rule should deny or enforce an explicit authenticated policy paired with deep-layer authorization. When adding a new endpoint, missing a rule must never make the API public.

## 19. Custom `OpaqueTokenIntrospector` and validation failures

A decorator can preserve the contract: **AS authenticates first, RS checks audience next**. Spring Security 6.x example using a common implementation:

```java
package example.tasks.security;

import java.util.Collection;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
public class OpaqueValidationConfig {

    private static final String EXPECTED_AUD =
        "https://tasks-api.example.com";

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret
    ) {
        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);

        return token -> {
            // Nếu AS trả inactive hoặc xảy ra authentication failure,
            // delegate phải không tạo principal thành công.
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

            if (!audienceMatches(
                principal.getAttribute("aud"),
                EXPECTED_AUD
            )) {
                throw new BadOpaqueTokenException(
                    "Token is not accepted for this resource"
                );
            }

            return principal;
        };
    }

    private static boolean audienceMatches(
        Object aud, String expected
    ) {
        if (aud instanceof String value) {
            return expected.equals(value);
        }
        if (aud instanceof Collection<?> values) {
            return values.contains(expected);
        }
        return false;
    }
}
```

### 19.1. Conditions the code above enforces

- Only processes metadata from the **already-introspected delegate**.
- Never treats `active=false` as a valid principal.
- Never accepts a Billing audience as a Tasks token.
- Never logs raw tokens in errors.
- Never creates fake principals when the AS errors.

### 19.2. Limitations of the example

It only demonstrates the **audience check** and inactive propagation, lacking full issuer/trust policy, expiration, token type, sender constraints, method/object authorization, and retry/timeout/cache. Real apps must address all of them.

`NimbusOpaqueTokenIntrospector` and constructor overloads may be deprecated or replaced in newer Spring Security versions. On different versions, swap the delegate per that version's API while keeping the security invariants.

### 19.3. Never catch `Exception` to auto-allow

```java
// NGUY HIỂM: tuyệt đối không sử dụng
catch (Exception ignored) {
    return authenticatedPrincipalWith("SCOPE_tasks:delete");
}
```

A revoked token or AS outage would be granted permissions, constituting a security bypass.

## 20. Diagnostic decision tree — before touching the AS

```mermaid
flowchart TD
    S[API không trả expected response] --> A{Response do Spring hay edge phát?}
    A -->|Edge / WAF| EDGE[Kiểm edge rules, header forwarding, TLS]
    A -->|Spring| B{Request match chain nào?}
    B -->|Sai chain| MATCH[Sửa securityMatcher/@Order/fallback]
    B -->|Đúng API chain| C{Bearer token có được resolver tìm thấy?}
    C -->|Không có| NO[Kiểm Client Authorization header / proxy]
    C -->|Malformed| BAD[Kiểm syntax/multiple token methods]
    C -->|Có| D{Introspection được gọi?}
    D -->|Không| WIRE[Kiểm AuthenticationManager/wiring/cache]
    D -->|Có| E{AS trả gì?}
    E -->|active=false| INV[Confirmed inactive; Client/grant/token state]
    E -->|401/403/5xx/timeout| DEP[RS credential/TLS/network/AS incident]
    E -->|active=true| F{Audience/issuer/expiry đúng?}
    F -->|Không| AUD[Token policy mismatch]
    F -->|Có| G{Scope và object policy đủ?}
    G -->|Không| AUTHZ[HTTP 403/safe 404]
    G -->|Có| APP[Kiểm Controller/business error]
```

A **valid cache hit** can cause the RS not to call the AS for a specific request; that is not itself an error. Verify whether a cache actually exists and obeys expiration/revocation policies.

### 20.1. First questions to ask

- What is the HTTP status? Is `WWW-Authenticate` present?
- Was the response generated by the gateway or the RS?
- Was the matched route `/api/**` or a fallback/form-login chain?
- Was a Bearer token present **at the backend**, checked via a presence flag without logging its value?
- Was AS introspection called, or was it a cache hit?
- Was the AS outcome confirmed inactive, active, caller-auth error, or dependency error?
- If active, does the denial reason lie in aud, scope, or business object?

### 20.2. Evidence that must not be collected

Do not copy raw access/refresh tokens, Basic introspection credentials, or full Authorization headers into Slack/tickets/AI logging/dashboards. Use synthetic tokens in tests or keyed/authorized HMAC fingerprints when forensics require it.

## 21. Separating information for developers, operators, and OAuth Clients

| Audience | Should receive | Should not receive |
|---|---|---|
| OAuth Client | HTTP status/challenge, correlation ID, safe error class. | Full introspection JSON, denied user identity, internal stacktrace. |
| Operations developer | Selected filter chain, stage, sanitized exception class, request ID. | Raw bearer/client secrets in logs. |
| SRE | AS status/latency, circuit breaker, cache hit ratio, dependency failures. | Any token values or individual user IDs as metric labels. |
| Authorized security operator | Incident-scoped audit/traceability, protected fingerprints. | Unlimited default access to all secrets. |
| AS team | Caller ID, endpoint response class, issuer/tenant partition, controlled audit. | Broad raw token logging just for debugging. |

**Token privacy and security still matter even when a request fails.** An `active=false` token still must not appear in logs: the inactive cause might be an AS policy/replica mismatch, and logged credentials can be abused in other contexts.

## 22. Exception taxonomy in Spring Security: do not match on message strings

Several class names commonly appearing in Spring Security 6.x releases:

| Type | Typical role | What to verify |
|---|---|---|
| `OAuth2AuthenticationException` | Authentication failure per OAuth security contract. | Error code/context produced by a trusted source. |
| `InvalidBearerTokenException` | Invalid Bearer token per resource-server authentication path. | May be used by Spring provider/filter, depending on version. |
| `BadOpaqueTokenException` | Opaque token rejected during introspection. | Do not treat as an AS transport failure. |
| `OAuth2IntrospectionException` | Introspection error per implementation. | Distinguish protocol/dependency from inactive when reliable data exists. |
| `AuthenticationException` | General Spring authentication failure. | Entry point/failure handler may handle it. |
| `AccessDeniedException` | Authorization denied. | May originate from route/method policy, distinct from authentication. |
| `ServletException`/`IOException`/runtime errors | Request-processing or other dependency error. | Never default-map to invalid token or permit. |

**Version note:** Do not assume every exception in the table appears identically across all Spring Boot 3.x/Security 6.x deployments. An implementation may wrap causes or translate into another exception. Pin dependency versions and write integration tests for **observable behavior**, rather than building logic on `ex.getMessage().contains("inactive")`.

### 22.1. Why not rely on message strings?

Messages are not a stable machine-readable protocol. They can change across framework versions, AS vendors, or languages, and can accidentally embed URIs/tokens if mislogged. Structured error codes and sanitized causal chains are more reliable.

### 22.2. `BadOpaqueTokenException` and outages are not alike

If the delegate determines a token is invalid/inactive, authentication must fail per Bearer semantics. If the AS is unreachable, **there is no token-state evidence**. Every branch fails closed, yet metrics, retry policy, and HTTP mapping should differ.

### 22.3. Do not interpret every `AuthenticationException` as 401 by default

Many authentication failures lead to 401; however, malformed Bearer requests can be 400, and unhandled network errors can turn into 500. What matters is checking **exception source + configured handler** and asserting status in tests. Never claim from an exception's name alone that the response is guaranteed to be 401.

## 23. HTTP semantics matrix by layer

| Error source | Expected response in typical APIs | How to verify |
|---|---|---|
| Missing token on protected endpoint. | 401 with Bearer challenge. | Check selected chain and header presence. |
| Malformed Bearer request or multiple methods used. | 400 `invalid_request` per RFC 6750 when applicable. | Check resolver/error path. |
| Token confirmed inactive by AS. | 401 `invalid_token`. | Check AS response, do not guess revoked. |
| Active token rejected by RS policy due to wrong aud/issuer/type. | 401 `invalid_token` or defined contract. | Check trusted metadata and policy. |
| Active token right resource yet missing scope. | 403 `insufficient_scope`. | Check authority mapping. |
| Active token sufficient scope yet wrong tenant/object. | 403 or safe 404 per domain policy. | Check business authorization. |
| CSRF validation failure. | Usually 403 per CSRF filter policy. | Check cookie-based auth/CSRF config; do not blame introspection. |
| AS introspection caller credential rejected. | Fail closed; custom error contract may use 503. | Check RS credentials/AS policy; default HTTP depends on handler. |
| AS timeout/5xx/TLS. | Fail closed; 503 possible if explicitly mapped. | Check dependency logs, circuit breaker, verified cache. |
| Edge/WAF blocks before Spring. | Depends on edge (400/401/403/429/431/5xx). | Correlation IDs and gateway access metadata. |
| Controller throws business exception after authentication. | Per business contract. | Do not blame as a Bearer filter failure. |

### 23.1. A single flow has multiple layers of "status"

In an introspected request:

```text
OAuth Client  -> RS   GET /api/tasks Bearer T
RS            -> AS   POST /introspect T
AS            -> RS   HTTP 200 {"active":false}
RS            -> Client HTTP 401 invalid_token
```

`AS HTTP 200` does **not** contradict `RS HTTP 401`. Those are two different HTTP requests serving different purposes.

### 23.2. There are also two layers of 401

```text
OAuth Client -> RS  Authorization: Bearer T
RS           -> AS  Authorization: Basic <bad-RS-credential>
AS           -> RS  HTTP 401 (introspection caller unauthorized)
RS           -> Client  fail-closed response according to safe error mapping
```

If telemetry only shows "status=401", operators will not know whether the **401 came from the RS or the AS**, leading them to mistake token state for secret rotation.

## 24. Configuring handlers: how to preserve Bearer semantics?

For OAuth 2.0 Resource Servers, Spring Security provides handlers such as:

```java
new BearerTokenAuthenticationEntryPoint()
new BearerTokenAccessDeniedHandler()
```

They help maintain `WWW-Authenticate` and `invalid_token`/`insufficient_scope` semantics when properly wired.

### 24.1. Where should custom error bodies be added?

Customization can be applied at:

- `AuthenticationEntryPoint` for authentication failures.
- `AccessDeniedHandler` for appropriate authorization denials.
- A dedicated HTTP error mapping for dependency/runtime errors **that are not invalid tokens**.
- A common error response format at the API gateway, while preserving internal status/challenge semantics.

Do not treat Spring MVC `@ControllerAdvice` as covering all security filter failures: requests can be rejected **before ever entering a Controller**.

### 24.2. Do not lose `WWW-Authenticate`

A custom handler returning JSON while omitting the Bearer challenge can make it hard for OAuth Clients to distinguish missing/invalid tokens from insufficient scope. If standardized JSON is needed, keep appropriate headers/safe error semantics.

### 24.3. Do not echo raw tokens in error bodies

```json
{
  "error": "invalid_token",
  "message": "Access token is not accepted",
  "request_id": "req-demo-29"
}
```

This is an **illustrative internal error body**, not a mandatory JSON schema from RFC 6750. Never add `token`, subject email, internal secrets, or raw `Exception.getMessage()` without sanitization.

### 24.4. Returning 503 for AS outages requires strict verification

If mapping unavailable verification dependency to 503, ensure:

1. Never grant a successful authenticated principal during an outage.
2. Never equate confirmed `active=false` with an outage.
3. Never let exceptions leak raw tokens/Client secrets.
4. Never cause Clients to retry/refresh infinitely.
5. Check timeouts, safe bodies, optional `Retry-After`, and correlation IDs.
6. Test both when a valid unexpired cached entry exists and when it does not.

**No generic YAML snippet automatically guarantees all six.**

## 25. Connection timeouts: failures can be caused by network configuration

Introspection sits on the critical path when an opaque RS does not cache. If the AS is slow, Spring may hold connections/threads waiting too long unless the HTTP client has appropriate timeouts.

Custom configuration example:

```yaml
app:
  security:
    opaque:
      expected-audience: "https://tasks-api.example.com"
      connect-timeout: 2s
      read-timeout: 3s
      max-verified-cache-ttl: 5s
```

**The fields under `app.security.opaque` are custom**, not built-in properties that automatically enable timeouts/caching/audience validation. They only take effect when consumed by `@ConfigurationProperties`/HTTP client/decorator code.

### 25.1. Timeout levels to distinguish

| Limit | Meaning |
|---|---|
| Connect timeout | Max time attempting to establish a connection to the AS. |
| Read/response timeout | Time waiting for a response after connecting. |
| Connection acquisition timeout | Waiting for a connection from the pool. |
| Overall request budget | Total time the RS is permitted to spend across authentication + business logic. |
| Retry budget | Controlled number/duration of retries. |
| Circuit breaker/open interval | Caps extra traffic to a failing dependency; **never grants access**. |

### 25.2. Safe retry principles

- Do not retry `active=false`: that is confirmed inactive, not a transient failure.
- Do not infinitely retry HTTP 401 of the introspection caller: secret/permissions may be wrong.
- For transient 5xx/timeouts, retry only if policy/latency budget allows, with backoff/jitter and bounded attempts.
- Never try another Client-supplied AS URL.
- Never skip TLS verification.
- If unable to verify and no valid cache exists, fail closed.

### 25.3. AS dependencies and multi-region systems

An AS may return 200 slowly from region A while region B is expiring/disconnected. Routing to trusted AS instances can be optimized, yet metadata/authn must remain consistent; failover **must never drop raw tokens into another issuer/trust domain**.

## 26. Classifying errors with metrics, without logging credentials

Suggested metrics:

| Metric | Safe, cardinality-bounded labels | Indicates |
|---|---|---|
| `bearer_authn_requests_total` | `service, outcome_class` | Authentication success/failure. |
| `bearer_resolver_failures_total` | `reason_class` | Malformed/ambiguous headers. |
| `opaque_introspection_total` | `issuer_partition, result` | AS active/inactive/infra outcome. |
| `opaque_introspection_latency_seconds` | `issuer_partition` | p50/p95/p99 latency. |
| `introspection_caller_auth_failure_total` | `issuer_partition` | Wrong client secret/registration. |
| `bearer_authz_denied_total` | `route_template, permission_class` | Scope/method denials. |
| `business_object_denied_total` | `service, action` | Ownership/tenant denials. |
| `security_chain_mismatch_total` | `route_group` | Request matching wrong chain/fallback. |
| `positive_introspection_cache_hit_total` | `issuer_partition` | Caching behavior. |
| `revocation_effective_delay_seconds` | `region` | AS commit to RS deny. |
| `oauth_response_status_total` | `emitter=RS/AS/edge, status_class` | Separates AS 401 from RS/edge. |

Do not place **raw tokens, fingerprints, subject IDs, emails, IPs, or full paths containing user IDs** in metric labels. They carry high cardinality and can expose sensitive data.

### 26.1. Safe logging example

```json
{
  "event": "oauth.resource_server_authentication",
  "request_id": "req-demo-29",
  "route_template": "/api/tasks/{taskId}",
  "http_method": "GET",
  "selected_chain": "api-chain",
  "bearer_present": true,
  "introspection_outcome": "CALLER_AUTH_FAILURE",
  "http_status_from_as": 401,
  "resource_server_decision": "DENY",
  "issuer_partition": "auth-main",
  "latency_ms": 38
}
```

**Contains no** tokens, `Authorization` headers, AS Basic credentials, introspection response bodies, or emails. In practice, many fields may be absent if the request failed early; never fabricate `introspection_outcome` if introspection was never called.

### 26.2. Separate metrics by stage

A request lacking a token does not need to call the AS, so it does not increment `introspection_total{result="inactive"}`. An active request lacking a scope increments authorization denials, not necessarily introspection failures.

### 26.3. HMAC fingerprints for forensics

If correlating tokens across logs is genuinely needed, keyed HMAC fingerprints can be stored in protected audits:

```text
token_fingerprint = HMAC_SHA256(
    auditKey,
    tokenKind + "|" + trustedIssuerPartition + "|" + rawToken
)
```

Fingerprints remain **linkable identifiers**, requiring access control, retention, and exclusion from public metrics. Never log the leading/trailing characters of a raw token just because "opaque cannot be decoded".

## 27. Caching and filter failures: a request may skip calling the AS

Some deployments use cached introspection. Do not assume **Spring Security opaque resource server automatically includes a positive/negative cache with suitable TTL** unless explicitly installed.

### 27.1. Positive cache

```text
10:00:00 RS introspect T: active=true, exp=10:05.
10:00:01 RS cache verified metadata TTL=5s.
10:00:04 RS có thể dùng cache khi T được trình lại.
10:00:06 RS cần re-introspect nếu không có invalidation/sự kiện khác.
```

The benefit is latency and reduced AS load; the risk is **revocation lag** and token metadata exposure inside the cache.

### 27.2. Negative cache

```text
AS HTTP 200 {"active":false}
  -> có thể negative-cache bounded ngắn theo policy

AS timeout / AS HTTP 401 caller / malformed response
  -> KHÔNG coi là confirmed inactive để negative-cache
```

If an AS timeout is cached as "invalid token" for 15 minutes, legitimate users will keep getting 401s even after the AS recovers; monitoring becomes wrong too.

### 27.3. Cache key partitioning

Do not use raw tokens as Redis keys. HMAC with a protected key, combined with trusted issuer/recipient/tenant policy context. If Tasks and Billing have different metadata views, do not share keys solely because the token string matches.

### 27.4. TTL and token lifetime

```text
effectivePositiveTTL <= min(
    configuredCacheTTL,
    remainingTokenLifetime,
    revocationStalenessBudget
)
```

This is a **design guardrail**. If the AS omits `exp`, a reliable maximum validity contract and bounded TTL are needed; never retain `active=true` indefinitely.

### 27.5. Revocation races and stale writes

```text
T0: RS bắt đầu introspection T.
T1: AS commit revoke(T).
T2: Invalidation event xóa RS cache(T).
T3: Kết quả cũ từ T0 (active=true) đến.
T4: RS ghi active=true vào cache sau invalidation.
```

Simply running `DEL` on cache keys can be insufficient. Use versioning/tombstones/CAS or equivalent fencing per architecture. **Never issue principals from stale data outside policy.**

## 28. Difference between expired and revoked tokens

The AS may return the exact same `{"active":false}` for both:

| Cause | Meaning | RS handling |
|---|---|---|
| Expired | Token expired by time. | Reject and Client refreshes/reauthorizes per grant. |
| Revoked | Token/grant invalidated before expiry. | Reject; incident/revocation policy determines action. |
| Unknown | AS did not find token or declines to disclose. | Reject, do not expose an existence oracle. |
| Wrong recipient/unauthorized introspection caller | Metadata may be withheld by AS. | Reject at RS; distinguish if AS caller endpoint auth failed. |

The RS does not need the full reason to **deny**. Authorized security operators can consult AS audits when investigation is genuinely needed.

### 28.1. Logout does not prove the token was revoked

If the browser clears the token from memory while the AS keeps it active, a stolen copy can still work. Logout/grant revocation state must be committed by the AS and observed by the RS via proper introspection/caching.

### 28.2. Valid refresh tokens can still issue new tokens

If only one access token is revoked while a stolen refresh token remains alive, an attacker can refresh. Incident response must evaluate the token family/grant, not just Bearer filter 401s.

### 28.3. Must measure the revocation SLO

An example SLO like "all RSs reject a revoked token within 5 seconds" is a **hypothetical product requirement**, not an RFC/Spring default. Measure from authoritative AS revoke commit to actual RS denial, covering caches/replicas/invalidation/network.

## 29. AS outage: why availability must not defeat authentication?

If AS introspection relies on the network with no cache, every protected request may wait on the AS. During an AS outage, operators are tempted to temporarily let requests through to keep uptime. That is dangerous:

```text
BAD:
    if introspection fails:
        treat all bearer tokens as authenticated

GOOD:
    if verified positive entry still valid according to policy:
        may use bounded entry
    else:
        fail closed and surface dependency failure safely
```

### 29.1. Safe failure path

- Never grant `OAuth2AuthenticatedPrincipal` without verified evidence.
- Never allow "anonymous" into protected routes.
- Never turn AS HTTP 5xx into `active=false` in a negative cache.
- Never fall back to untrusted issuers/ASs.
- Never skip scope/audience/object checks when using cached entries.
- Never turn on `permitAll` because SREs are mitigating an incident.

### 29.2. Measuring cascade risk

With a 3-second AS timeout and 500 concurrent requests, the RS can exhaust servlet threads. Configure connection pools, max in-flight limits, circuit breakers, timeouts, bounded retries, rate limiting, and load shedding **while remaining fail closed**.

### 29.3. Are public health routes still permitted?

A genuinely public health endpoint can continue per chain policy. That does not mean the whole API is open. Liveness often should not depend on an AS call, while readiness or traffic management must consider the ability to serve authenticated requests.

## 30. Reverse proxies, WAFs, and Kubernetes ingress

A failure outside Spring code can start **before the Servlet container**:

### 30.1. Stripped headers

```text
Client: Authorization: Bearer T
Gateway: không forward Authorization
RS: BearerTokenResolver không thấy token
RS: protected request -> 401
```

Do not fix by allowing `?access_token=T`; fix gateway header forwarding/trust boundaries.

### 30.2. WAF blocking token patterns

A WAF may block overly long headers or patterns resembling malicious payloads, returning `403` before the RS. RS introspection metrics do not increment because the request never reaches Spring. Check `X-Request-ID`/traces at edge and sanitized WAF rule names.

### 30.3. Path rewriting

Ingress rewrites `/api/v1/tasks` to `/tasks` or vice versa. If `securityMatcher("/api/**")` inspects the post-rewrite path and fails to match, it may hit the wrong fallback or bypass Spring Security if misconfigured.

### 30.4. Forwarded identity headers

If the gateway introspects and attaches `X-Verified-Subject`, the RS may trust the header only over an authenticated trusted hop with header sanitization. An Internet Client must never self-declare itself authenticated via this header.

### 30.5. TLS termination

TLS at the edge protects the external network hop, yet the edge can see the Authorization header and request path/query after decryption. Never log raw bearer tokens and protect the edge→RS path.

## 31. CORS and CSRF create errors easily confused with the Bearer filter

### 31.1. CORS preflight usually carries no Bearer

Browser sends:

```http
OPTIONS /api/tasks HTTP/1.1
Host: tasks-api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

The `OPTIONS` preflight does not contain the Bearer token like the real GET request. If CORS is not handled properly in the security chain, the Client may see a "CORS error" or OPTIONS 401/403; **that does not mean the GET access token is inactive**.

### 31.2. Configure CORS properly

Requires a `CorsConfigurationSource` or matching integration and `http.cors(Customizer.withDefaults())` per Servlet app. Allowlist origins, methods, request headers, and credential policies; never use `anyRequest().permitAll()` to make preflight pass.

### 31.3. CSRF is not itself a Bearer token failure

For REST APIs **strictly using the Authorization Bearer header without browser-auto-sent cookie credentials**, disabling CSRF on that API chain alone is usually appropriate. For BFFs/session cookies, CSRF protection remains critical. A POST hitting a 403 from the CSRF filter may never invoke introspection along the path you are watching.

### 31.4. CORS does not protect raw tokens from cURL

CORS is a browser cross-origin policy; anyone holding a Bearer token can still make server-to-server requests. Never treat CORS as proof a token cannot be abused.

## 32. Multi-tenant, multiple issuers, and audience

An AS may serve multiple tenants; an RS may trust multiple issuers. Filter failures commonly happen when configurations **mix trust contexts**:

```text
issuer A: https://auth-a.example.com
issuer B: https://auth-b.example.com

Tasks RS tenant A
Billing RS tenant B
```

### 32.1. Opaque tokens do not give the RS a trusted issuer on their own

Never take the `/introspect` URL from an opaque token body, an unverified request `iss` header, or a `tenant_id` query parameter. An attacker-controlled request can trick the RS into sending raw access tokens to an attacker host (**SSRF/exfiltration**).

### 32.2. Need an issuer registry

- Trusted issuer/AS endpoints managed by deployment/admin.
- Separate client authentication credentials per RS/issuer.
- Routing to AS based on sufficiently trusted context.
- Cache keys namespaced by issuer/recipient/tenant.
- Never broadcast the same raw token to every AS "to see who accepts it".
- Validate response issuer/audience policies and token types.

### 32.3. Tenant permission after the filter

A token with `tenant=A` and `scope=tasks:read` cannot read tenant B's `task` just because the HTTP rule passed. Business authorization must verify subject/tenant/object ownership.

### 32.4. Global subject ID is not permission

`sub` is a principal identifier per contract, not proof the user owns every object. With the Client Credentials grant, `sub` might even represent a service or be absent.

## 33. Sender constraints: DPoP/mTLS are not automatically in the basic Bearer filter

If the AS issues DPoP-bound/mTLS-bound tokens, the Resource Server must verify **presenter binding**, not just the token string.

### 33.1. DPoP

When using DPoP, proofs include checks for signature, method, URI, issue time, unique `jti`, token hash `ath`, nonce if required, and key thumbprint binding per profile. If missing/mismatched, the request must be rejected.

**Do not assume Spring Security's `.opaqueToken()` enables full DPoP verification** merely because the introspection response contains `cnf.jkt`.

### 33.2. mTLS

If an access token is certificate-bound, the RS must verify TLS client certificate binding within a trust context. A gateway terminating mTLS must forward verified identity over a trusted authenticated hop; never trust client-supplied certificate headers.

### 33.3. Failure classification

An active token with an invalid sender proof is a **resource validation/authentication failure**; never log "AS returned `active=false`" if the AS actually returned active true.

## 34. Opaque and JWT: different failure pipelines

| Step | Opaque access token | JWT access token |
|---|---|---|
| Token representation | Does not infer claims from the string. | JWT typically holds readable claims if JWS is unencrypted. |
| Verification | Introspection via trusted AS/source. | Local signature/claims verification via JWT decoder/validator. |
| AS unavailable | May be unverifiable on cache miss. | Local JWT verify can continue with valid keys/claims; key rotation/status policies apply. |
| Invalid token | `active=false` or introspector error. | Signature/format/issuer/aud/exp invalid. |
| Revocation before `exp` | Fresh AS state; cache lag may occur. | Offline JWT needs blocklist/epoch/online check or waiting until expiry. |
| Authorization | Needs scope/audience/object/tenant. | Same requirements apply. |
| Bearer leakage | Leaked token remains dangerous. | Leaked token remains dangerous. |

**Do not select verification mode by trying to parse the token as a JWT and falling back to introspection on parse failure**, unless under a reviewed, explicit protocol/issuer routing design; ad-hoc fallback risks token confusion or leaking credentials to the wrong place.

## 35. How should Clients handle 401/403/503?

Not all filter failures trigger the same Client action.

```mermaid
flowchart TD
    A[Client gọi protected API] --> B{HTTP response}
    B -->|2xx| OK[Hoàn thành]
    B -->|401 invalid_token| C{Có refresh grant phù hợp?}
    C -->|Có| RF[Refresh một lần có điều phối]
    C -->|Không| LOGIN[Reauthorization / sign-in]
    RF --> D{AS cấp access token mới?}
    D -->|Có| RETRY[Retry theo budget & idempotency]
    D -->|Không| LOGIN
    B -->|403 insufficient_scope| SCOPE[Không tự refresh để nâng quyền; kiểm consent/policy]
    B -->|503 dependency outage| BACKOFF[Backoff; không refresh storm]
    B -->|400 invalid_request| FIX[Chữa transport/header syntax]
    RETRY --> A
```

### 35.1. 401 does not always mean refresh

If a token has the wrong audience/issuer because the Client called the wrong API, refreshing the same grant will not fix it. If a token was revoked due to a security incident, the refresh token may be revoked too. Never retry infinitely.

### 35.2. 403 does not always mean expired token

An authenticated token lacking `tasks:delete` does not gain new scopes upon refresh; new authorization or domain role changes may be needed.

### 35.3. 503 should not trigger a refresh storm

An AS outage can break both RS introspection and the Client token endpoint simultaneously. Clients need retry budgets, backoff/jitter, honoring `Retry-After` if contracted, and avoiding request spam.

### 35.4. Refresh rotation concurrency

If 20 API calls get 401 simultaneously and all refresh, refresh token rotation can hit reuse/concurrency races. Use single-flight refresh/central coordination rather than blaming every reuse on an attacker.

### 35.5. Retrying mutation requests can cause side effects

For POST/DELETE, retry only per idempotency contracts and request state; do not resend dozens of times on authentication failure.

## 36. Unit testing `BearerTokenAuthenticationFilter` and HTTP authorization

`spring-security-test` with MockMvc can verify HTTP authorization rules without a real AS.

### 36.1. Checking scope mapping with a simulated opaque token

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class TasksRouteAuthorizationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void readScopeAllowsGet() throws Exception {
        mvc.perform(get("/api/tasks/me")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_tasks:read")
                )))
            .andExpect(status().isOk());
    }

    @Test
    void writeOnlyScopeDoesNotAllowGet() throws Exception {
        mvc.perform(get("/api/tasks/me")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_tasks:write")
                )))
            .andExpect(status().isForbidden());
    }

    @Test
    void protectedRouteWithoutTokenReturns401() throws Exception {
        mvc.perform(get("/api/tasks/me"))
            .andExpect(status().isUnauthorized());
    }
}
```

The snippet requires a matching `GET /api/tasks/me` endpoint in the test application, no business exceptions on the route, a configured security chain, and Spring Security Test dependencies.

**Important:** `opaqueToken()` **injects a simulated principal into MockMvc** to test authorization. It **does not prove the Bearer token parser or HTTP introspection was called**.

### 36.2. Why `@WithMockUser` is not enough

`@WithMockUser` can help for method security, yet does not represent Bearer token extraction from an HTTP request and does not test AS integration. Use the appropriate test for each layer.

## 37. Integration testing with a mock AS: verifying the real filter

To test filter failures, send **raw synthetic Bearer tokens** to the RS and use a mock HTTP introspection endpoint (WireMock, MockWebServer, or equivalent).

### 37.1. Test case: `active=false`

```text
Given:
    RS introspection endpoint = test mock AS URL
    RS configured with test introspection client credential
    Mock AS returns HTTP 200 {"active":false}

When:
    GET /api/tasks/me
    Authorization: Bearer synthetic-bearer-T

Then:
    RS denies request (typically 401)
    Controller method is NOT called
    AS received authenticated POST introspection
    No raw token appears in application/AS test logs
```

### 37.2. Test case: active true, wrong audience

```text
Mock AS response:
    HTTP 200
    {"active":true,"aud":"https://billing-api.example.com",
     "scope":"tasks:read","sub":"user-test"}

Expected:
    Tasks RS denies because exact expected audience is absent
```

This test matters because AS `active=true` **does not replace** resource binding.

### 37.3. Test case: wrong AS caller credentials

```text
Mock AS returns HTTP 401 (Basic RS credentials rejected)

Expected:
    no authenticated principal
    controller NOT invoked
    outcome classified as introspection caller auth failure
    no raw secret/token in logs
    outward HTTP status according to explicit safe mapping
```

Do not mandatorily assert "AS 401 → RS 401" because those are two distinct error layers. Depending on handlers, infra error mapping may be 500/503; design an explicit contract and verify per requirements.

### 37.4. Test case: AS timeout

```text
Mock AS delays response beyond configured read timeout.

Expected:
    bounded wait
    no authentication on cache miss
    circuit breaker/retry policy behaves as configured
    safe dependency failure response
    no negative-cache entry incorrectly marked confirmed inactive
```

### 37.5. Testing real header syntax errors

Send raw malformed `Authorization` headers to check the resolver. Do not use the `opaqueToken()` test post-processor because that helper bypasses the parsing under test.

## 38. Filter failure test matrix: 72 cases

The matrix is grouped by **stage**, so tests do not confuse AS token state with HTTP transport/authorization.

| # | Stage | Scenario | Expectation |
|---|---|---|---|
| 1 | Chain | Protected route matches the right API chain. | Bearer processing/authorization active. |
| 2 | Chain | `/**` fallback has `@Order` before API chain. | Test detects wrong selection. |
| 3 | Chain | Route `/v2/tasks` does not match `/api/**`. | Fallback denies, not public. |
| 4 | Chain | Broad `permitAll("/api/**")` before scope rule. | Negative test fails if request is permitted. |
| 5 | Chain | Undeclared HTTP method requested. | Default deny. |
| 6 | Chain | Trailing slash/path normalization differs from expected. | Does not bypass security matcher. |
| 7 | Chain | Reverse proxy rewrites route. | Policy enforced on right path at RS. |
| 8 | Chain | Public health with absent token. | Permitted per route/method. |
| 9 | Chain | Public health with invalid Bearer header. | Verifies actual Bearer filter behavior in chain. |
| 10 | Chain | Direct backend bypasses gateway. | Network/auth boundaries block bypass. |
| 11 | Resolver | Missing Authorization header. | Protected route 401, no introspection. |
| 12 | Resolver | Header `Authorization: Basic ...`. | Does not treat Basic as Bearer. |
| 13 | Resolver | Empty `Authorization: Bearer` header. | Rejected per parser/entrypoint. |
| 14 | Resolver | Bearer header containing invalid whitespace. | Reject malformed request/token. |
| 15 | Resolver | Duplicate Authorization headers. | Never pick an ambiguous credential arbitrarily. |
| 16 | Resolver | Bearer header with very long token. | Bounded size; edge/RS safely reject. |
| 17 | Resolver | Client sends token in URL query. | Query fallback off; logs contain no secrets. |
| 18 | Resolver | Bearer header and query `access_token` coexist. | Transport policy handles clearly, no silent override. |
| 19 | Resolver | Proxy strips Authorization. | RS denies; never fail open. |
| 20 | Resolver | CORS preflight OPTIONS without token. | CORS handled properly, not opening all methods. |
| 21 | AS | AS HTTP 200 `active=false`. | Invalid token, protected route denied. |
| 22 | AS | AS HTTP 200 `active=true`, valid metadata. | Proceeds to resource authorization. |
| 23 | AS | AS HTTP 200 `"active":"true"`. | Reject malformed schema. |
| 24 | AS | AS HTTP 200 missing `active`. | Reject, never default true. |
| 25 | AS | AS returns HTML login page with HTTP 200. | No authenticated principal. |
| 26 | AS | AS HTTP 401 due to wrong RS secret. | Caller-auth dependency failure; fail closed. |
| 27 | AS | AS HTTP 403 as RS is unauthorized. | Fail closed, never mark token definitively inactive. |
| 28 | AS | AS HTTP 500. | Fail closed, classify dependency. |
| 29 | AS | AS HTTP 502 from gateway. | Fail closed, classify dependency/protocol. |
| 30 | AS | TCP connect refused. | Fail closed, bounded timeout/retries. |
| 31 | AS | TLS cert expired. | Fail closed, never trust-all. |
| 32 | AS | TLS hostname mismatch. | Fail closed, never disable verification. |
| 33 | AS | AS connection/read timeout. | Fail closed, never negative-cache outage as inactive. |
| 34 | AS | AS returns malformed JSON. | Fail closed, protocol error. |
| 35 | AS | AS active false due to unknown token. | Never leak token existence details. |
| 36 | AS | AS active false due to revoked token. | 401; monitor revocation SLO. |
| 37 | AS | AS active false due to expired token. | 401; Client lifecycle handling. |
| 38 | AS | AS active false due to caller policy. | Never return user metadata. |
| 39 | Trust | Active token aud Billing sent to Tasks. | Reject wrong audience. |
| 40 | Trust | Audience with spoofed `.attacker.test` suffix. | Exact match rejects. |
| 41 | Trust | Audience missing when contract requires it. | Reject or equivalent verified binding. |
| 42 | Trust | Issuer outside trusted AS policy. | Reject. |
| 43 | Trust | Introspection endpoint taken from request header. | Block SSRF/exfiltration. |
| 44 | Trust | Access token from issuer B tried against AS-A. | Never send tokens arbitrarily/to wrong trust domain. |
| 45 | Trust | Refresh token used as access token at RS. | Reject token-type confusion. |
| 46 | Trust | ID token presented to Resource Server. | Never treat as access token. |
| 47 | Trust | Token exp passed while cached active. | Reject expired. |
| 48 | Trust | DPoP-bound token missing key proof. | Reject per sender constraint. |
| 49 | Trust | mTLS-bound token missing certificate binding. | Reject per profile. |
| 50 | Scope | Token with `tasks:read` calls GET. | Authz can permit after object policy. |
| 51 | Scope | Token with only `tasks:read` calls DELETE. | 403 insufficient_scope. |
| 52 | Scope | Scope `tasks:read-all` is not `tasks:read`. | No substring matching. |
| 53 | Scope | Spring rule mistakenly uses `hasRole` instead of authority. | Test catches wrong mapping. |
| 54 | Object | Right scope yet task belongs to another tenant. | 403/safe 404, no data leak. |
| 55 | Object | Client Credentials token mistaken for a user. | Domain policy rejects. |
| 56 | Cache | Verified positive entry within TTL. | Can be used if metadata/context policy matches. |
| 57 | Cache | Expired positive entry during AS outage. | Never permit stale entry. |
| 58 | Cache | Positive TTL exceeds token exp. | Test catches validity extension. |
| 59 | Cache | Positive TTL exceeds revocation SLO. | SLO test fails. |
| 60 | Cache | Negative cache confirmed active false. | Bounded TTL/cardinality. |
| 61 | Cache | AS timeout negative-cached as false. | Test fails; must separate dependency outcome. |
| 62 | Cache | Stale write active true after revoke event. | Versioning/tombstones/fencing prevent. |
| 63 | Cache | Cache key missing issuer/recipient. | Isolation test fails, never share metadata. |
| 64 | Cache | Flood of random bearer tokens. | Rate limits/cache admission prevent memory DoS. |
| 65 | Client | Client refreshes 20 requests concurrently. | Single-flight / no reuse storm. |
| 66 | Client | Client retries same inactive token infinitely. | Bounded retries or reauthorization. |
| 67 | Client | Client refreshes after 403 insufficient_scope. | Does not elevate scope / no refresh storm. |
| 68 | Client | Client refreshes after RS 503 AS outage. | Backoff, never spam AS. |
| 69 | Observability | Logs contain raw Authorization/Basic credentials. | Redaction/security test fails. |
| 70 | Observability | Error body leaks token owner/revocation reason. | Public response sanitized. |
| 71 | Test | MockMvc `opaqueToken()` passes while AS returns inactive. | Mandate real Bearer/introspection integration tests. |
| 72 | E2E | Issue → active → revoke → RS rejects multi-region. | Meets expiration/revocation SLO, zero bypass. |

### 38.1. Assertions more important than HTTP status

A proper test should also check:

- Whether the controller was invoked or produced side effects.
- Which chain matched first.
- Whether the resolver actually saw the Bearer header.
- Whether introspection was called, or a real cache hit occurred.
- Whether the AS response/status class was accurately classified.
- Whether principal and authorities were created from verified metadata.
- Whether audience/tenant/object permissions were bypassed.
- Whether tokens and secrets appeared in logs.

Asserting `401` alone is insufficient: a 401 can come from the gateway, wrong caller credentials, or an invalid Bearer token.

### 38.2. Synthetic tokens to avoid test incidents

Use dummy tokens:

```text
SYNTHETIC_BEARER_TOKEN_FOR_TEST_ONLY_001
```

Mock test ASs can accept this string, while production ASs must never issue permissions for it. Never put live tokens into CI artifacts or debugging screenshots.

## 39. Case study A — "All tokens invalid" after secret rotation

### 39.1. Context

An AS rotates credentials for `tasks-rs`. Old Kubernetes pods still use the revoked secret when calling introspection.

### 39.2. Symptoms

- RS protected APIs fail.
- AS logs show HTTP 401 for caller `tasks-rs`.
- Application metrics mislabel everything as `INVALID_TOKEN`.
- Users are prompted to log in again, yet real tokens are not necessarily invalid.

### 39.3. Root cause

**RS introspection caller authentication failure**, not `active=false` from the token.

### 39.4. Remediation

- Check secret source/rotation/rollout and AS switchover timing.
- Never disable filters or grant temporary guest access.
- Run a synthetic introspection smoke test after rollout.
- Separate `CALLER_AUTH_FAILURE` metrics from confirmed inactive.
- Verify backups/logs contain neither old nor new Client secrets.

### 39.5. Lesson

**An AS HTTP 401** and **an RS HTTP 401** can be two completely different problems.

## 40. Case study B — Gateway fails to forward Bearer header

### 40.1. Context

Clients hold valid tokens, yet a new ingress fails to forward `Authorization`.

### 40.2. Symptoms

- Client traces show `Authorization: Bearer T` was sent.
- RS metrics show zero introspection calls.
- Backend sees header presence flag false.
- Protected routes return 401.

### 40.3. Root cause

**Credential transport lost** before reaching the Bearer filter.

### 40.4. Design fix

- Fix ingress/proxy allowlists and auth header forwarding.
- Use HTTPS and avoid logging raw headers.
- Test direct vs. ingress paths with synthetic tokens.
- Never switch to `?access_token=T` as URLs/access logs easily leak it.

### 40.5. Lesson

Do not debug AS token issuance when **the AS was never called by the RS**.

## 41. Case study C — Wrong filter chain order returns 302 login

### 41.1. Context

An application has both browser login and a REST API. A `/**` fallback form-login chain sits before the API chain.

### 41.2. Symptoms

Clients calling `/api/tasks` without a token receive `302 Location: /login` instead of `401 Bearer`; when a token is present, opaque introspection is not called.

### 41.3. Cause

`FilterChainProxy` selects the first matching chain; the API chain never gets a turn.

### 41.4. Remediation

Fix `securityMatcher`/`@Order` and use a default-deny fallback; separate session/CSRF for browser routes. Add tests confirming the API's selected chain and `WWW-Authenticate` challenge.

## 42. Case study D — Introspection active yet wrong audience

### 42.1. Context

A Client sends a Billing token to the Tasks API. The AS returns active true because the token is valid for Billing.

### 42.2. Vulnerability

The RS only checked `active=true` and a generic `authenticated()` rule, without checking audience.

### 42.3. Consequence

If business authorization is weak, a bearer token from one resource can be abused at another resource.

### 42.4. Fix

Check **exact audience** using trusted metadata in the introspector/authorization policy, along with scope and object/tenant. Each resource must have an explicit expected audience; never use prefix comparisons.

### 42.5. Lesson

A token can be **active at the AS** yet **invalid for this API**.

## 43. Case study E — Timeout negative-cached as revoked token

### 43.1. Context

A custom introspector has logic:

```text
catch all exceptions:
    negativeCache.put(token, "inactive", ttl=15min)
    return invalid_token
```

A 25-second AS outage occurs, yet even after recovery, many Clients continue getting 401s for 15 minutes.

### 43.2. Impact

- Failures persist after the AS recovers.
- Dashboards falsely conclude a "revocation spike".
- Client refresh storms increase load on the AS.
- Operators may be tempted to set `permitAll` to keep uptime.

### 43.3. Fix

Only negative-cache **confirmed inactive** from the AS for a bounded TTL; never negative-cache timeouts/5xx/RS caller auth failures. Classify dependency events and add bounded retries/backoff.

## 44. Case study F — Token revoked yet stale cache re-writes active

### 44.1. Context

Token T leaked. The AS revokes T at 10:00:04. An RS was already introspecting beforehand, and an old `active=true` result returns after invalidation.

### 44.2. Consequence

An RS node re-caches `active=true`, continuing to accept the revoked token and violating the revocation SLO.

### 44.3. Fix

Use CAS/versioning/tombstones or fencing on cache writes, bounded TTLs, and authoritative AS state/replica consistency. Test across nodes/regions and measure **commit → last RS denial**.

### 44.4. Lesson

Fixing filter bugs is not just swapping handlers; **cached verification state** is also a security boundary.

## 45. Runbook — Investigating a spike in 401/403 at the Resource Server

### Step 1 — Gather minimal information

Record time, region, route template, request ID, HTTP status, and issuer partition; **never ask users to paste raw tokens into tickets**.

### Step 2 — Identify the response emitter

Check whether edge/WAF/gateway returned the response before Spring. Use correlation IDs to stitch gateway→RS→AS.

### Step 3 — Check filter chain selection

Verify the API route matches the right `SecurityFilterChain`, `@Order`, `securityMatcher`, and `authorizeHttpRequests` rules. Check fallback deny.

### Step 4 — Check bearer presence/parser

Verify whether the RS saw the header via boolean presence flags; pinpoint malformed/multiple methods/header-size issues without logging tokens.

### Step 5 — Check introspection status

If the AS was called, distinguish precisely:

```text
HTTP 200, active=false  -> confirmed inactive
HTTP 200, active=true   -> kiểm metadata/authorization tiếp
AS HTTP 401/403          -> caller authentication/authorization issue
AS 5xx/timeout/TLS       -> dependency/transport failure
JSON malformed           -> protocol/integration failure
```

### Step 6 — Check resource policy

If the token is active, check exact audience/issuer/token type/expiration, `SCOPE_` mapping, and ownership/tenant authorization. Never blame all 403s on Bearer parsing.

### Step 7 — Check cache and revocation lag

Determine cache hit/miss, TTL, exp, invalidation, issuer/recipient isolation, and the AS revocation timeline. Test for stale write races/replication delays if suspected.

### Step 8 — Check recent changes

Review deployment revisions, AS endpoint/secret rotations, ConfigData/profiles/env overrides, gateway header forwarding, security chain order, and domain role changes.

### Step 9 — Safe containment

If the AS cannot verify and no unexpired verified cache exists, **fail closed**. Never disable TLS verification, never switch to query tokens, and never change to `anyRequest().permitAll()`. Apply rate limits/circuit breakers/rollbacks per procedure.

### Step 10 — Verify recovery

Run synthetic requests: no token, inactive, active right scope/aud, wrong aud, missing scope, AS error. Check controller side effects, metrics, and Bearer challenges.

### Step 11 — Privacy/incident assessment

If tokens/secrets leaked into logs or URLs, apply incident policy: restrict access, revoke/rotate exposed credentials, inspect RS caches and vendor retention. Never claim complete deletion from backups without verification.

### Step 12 — Postmortem

Record root cause by **stage**, impact, timeline, failed controls, revocation SLO, regression tests, and owner. Never conflate HTTP 401 symptoms with AS-revoked tokens without evidence.

## 46. Review checklist dedicated to the Bearer token filter

1. Do all protected routes match the right Spring `SecurityFilterChain`?
2. Is there a fallback deny for requests outside `securityMatcher`?
3. Does `@Order` across multiple chains accidentally block/shadow the API chain?
4. Is `BearerTokenAuthenticationFilter` properly configured via the resource-server DSL?
5. Does the RS accept Bearer tokens in the **Authorization header** per policy?
6. Are arbitrary token transports in paths/queries prevented?
7. Are malformed/multiple Bearer methods rejected rather than chosen arbitrarily?
8. Does the gateway forward headers accurately over TLS without logging raw values?
9. Do missing-token protected routes return appropriate 401s/challenges?
10. Are `active=false` tokens always rejected without creating principals?
11. Are AS HTTP 401 caller-auth errors classified separately from inactive tokens?
12. Do AS timeouts/TLS/5xx fail closed with bounded retries?
13. Is malformed introspection JSON rejected?
14. Does exception mapping avoid `catch(Exception) → allow`?
15. Do entry points and access-denied handlers preserve 401/403 semantics?
16. Is exact `aud` validation or equivalent resource binding enforced?
17. Are issuer/trust domain, type, `exp`, and sender binding checked per contract?
18. Are scopes mapped to `SCOPE_` and checked against exact authorities?
19. Is business object/tenant authorization still active?
20. Is CORS preflight handled properly without opening all routes?
21. Is CSRF designed appropriately for Bearer-only vs. cookie-based BFFs?
22. Do positive cache TTLs obey token expiry and revocation SLOs?
23. Does negative caching store only confirmed inactive with bounded cardinality?
24. Do cache keys have protected digests and issuer/recipient/tenant isolation?
25. Does invalidation prevent in-flight stale writes after revocation?
26. Are logs/metrics free of raw tokens, secrets, PII, and high-cardinality identifiers?
27. Can responses from AS, RS, and edge be distinguished?
28. Are there both MockMvc authorization tests **and** integration tests through a mock AS?
29. Are multi-region AS revoke → RS reject tests meeting SLOs?
30. Is there a runbook to fix dependency/config issues without turning on fail-open?

## 47. Common mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| "Every 401 is a revoked token." | Misses missing headers, wrong chains, and AS secret errors. | Separate stages and status sources. |
| "HTTP 200 introspection means the token is active." | Can grant permissions for `active=false`. | Check Boolean `active`. |
| "AS timeout = active=false." | Wrong logs/cache; useless Client retries. | Classify dependency failure. |
| "An active token has permissions for every API." | Audience/scope/object bypasses. | Issuer/aud/scope/object checks. |
| "No token is a Bearer filter parse error." | Debugging the wrong stack. | Understand absence vs. malformed. |
| "403 is always the Bearer token parser." | Misses CSRF, method/domain authorization. | Pinpoint actual stage. |
| "`permitAll` removes the Bearer filter." | Invalid tokens on public routes may still fail auth. | Separate chains if needed. |
| "Custom `@ControllerAdvice` catches all security exceptions." | Filter failures may terminate before MVC. | Custom entrypoint/handler at the right point. |
| "Using `hasRole` for OAuth scopes." | Wrong authority mapping. | `hasAuthority("SCOPE_...")`. |
| "Adding YAML cache TTL makes caching work." | No implementation or wrong TTL. | Bind/wire/test cache decorator. |
| "Cache AS timeouts as invalid to cut load." | Valid tokens keep getting 401s after outages. | Only confirmed inactive for negative caching. |
| "AS revocations are instant at every RS." | Cache/replica staleness keeps tokens alive longer. | TTL/invalidation/SLO tests. |
| "Deleting a Redis key on revocation is enough." | Stale in-flight writes can resurrect tokens. | Versioning/tombstones/CAS. |
| "Query Bearer fixes CORS/header forwarding." | URL token leakage and credential theft. | Fix transport/architecture. |
| "Enabling DEBUG/TRACE has no risks." | Secrets/tokens leak in logs/collectors. | Redaction, allowlists, restricted access. |
| "DPoP-bound tokens only need `active=true`." | Missing proof/key binding. | Validate sender constraints. |
| "MockMvc `opaqueToken()` proves AS introspection." | Tests skip network/AS responses. | Integration tests with raw Bearer. |
| "Still safe without a fallback chain." | Routes outside matchers may go unprotected. | Default deny/fallback. |
| "`sub` or `client_id` suffices for object checks." | BOLA/tenant leakage. | Domain authorization. |
| "Deleting access tokens from the browser revokes them." | May still be active at the AS. | AS revoke + RS propagation policy. |

## 48. Self-check questions

**1.** A Client sends a GET to a protected API without a Bearer token. Must `BearerTokenAuthenticationFilter` throw `invalid_token` immediately?  
**Answer:** No. When no Bearer token is found, the filter typically passes through; authorization on the protected route triggers the authentication entry point/401.

**2.** What error category can `Authorization: Bearer token with spaces` be?  
**Answer:** Malformed Bearer transport; it can become `invalid_request` or a token parsing/authentication failure depending on resolver/config. Check the resolver before debugging the AS.

**3.** The AS returns HTTP 200, body `{"active":false}`. Is the token valid?  
**Answer:** Not confirmed active by the AS; the RS must reject it and not create an authenticated principal.

**4.** Does `active=false` prove the token was revoked by an admin?  
**Answer:** No. It could be unknown, expired, inactive per grant/policy, or not disclosed.

**5.** The AS returns HTTP 401 to the RS introspection client. Does that prove the access token is invalid?  
**Answer:** No. The RS client-id/secret/permission may be wrong; there is no reliable token-state evidence.

**6.** An active token has `scope=tasks:read`, yet DELETE requires `tasks:delete`. Where did it fail?  
**Answer:** The authorization layer, usually HTTP 403, not Bearer token parsing.

**7.** An active token with the right scope yet Billing audience is sent to Tasks. Is it accepted?  
**Answer:** No. Tasks requires the exact expected audience or equivalent trusted resource binding.

**8.** When a gateway drops the Authorization header, what does the RS typically see?  
**Answer:** No Bearer token; protected routes may return 401 even though the Client originally sent the header.

**9.** How do `securityMatcher` and `requestMatchers` differ?  
**Answer:** The first selects the filter chain; the second sets authorization rules within the selected chain.

**10.** If a `/**` fallback chain is ordered before the API chain, what happens?  
**Answer:** The API chain may never be selected; requests run under the wrong authentication policy or are wrongly redirected/denied.

**11.** Why does `AuthenticationEntryPoint` differ from `AccessDeniedHandler`?  
**Answer:** The entry point handles authentication requirements/failures; the access denied handler handles authenticated requests lacking authorization per policy.

**12.** Are all Spring filter exceptions caught by `ExceptionTranslationFilter`?  
**Answer:** No. The Bearer filter has its own failure handling; some runtime/dependency errors follow other paths.

**13.** When the AS times out and no cached verified token state exists, can the RS let requests proceed to maintain uptime?  
**Answer:** No. It must fail closed.

**14.** Should AS HTTP 500 be negative-cached as `active=false` for 10 minutes?  
**Answer:** No. That is a dependency error, not a confirmed inactive token.

**15.** What factors must bound a positive cache?  
**Answer:** Remaining `exp`, policy TTL, and revocation staleness budget; invalidation races must also be handled.

**16.** Why is simply deleting a cache key on revocation not enough?  
**Answer:** Old in-flight introspection can re-write `active=true` after deletion; use versioning/tombstones/fencing.

**17.** Should the raw `Authorization` header be logged to see what is wrong with a token?  
**Answer:** No. Raw Bearer tokens are credentials; use outcome classes, request IDs, and protected forensic fingerprints if genuinely needed.

**18.** Does a CORS preflight OPTIONS getting 401 prove the GET access token is invalid?  
**Answer:** No. Preflight usually carries no Bearer token; check CORS/filter order.

**19.** Is a CSRF 403 in a browser app necessarily insufficient scope?  
**Answer:** No. CSRF is a request-forgery policy, separate from OAuth scope authorization.

**20.** If a DPoP-bound access token introspects as active true at the AS, is proof still required?  
**Answer:** Yes. The RS must verify DPoP proof/key binding per profile; same for mTLS-bound tokens.

**21.** Does MockMvc `opaqueToken()` prove real HTTP introspection?  
**Answer:** No. The helper injects a simulated authentication. Use integration tests with raw Bearer headers and an AS stub.

**22.** If a Client sees 403 `insufficient_scope`, should it refresh 100 times to obtain a higher scope?  
**Answer:** No. Refreshing the same grant will not elevate scopes; proper authorization/policy is needed.

**23.** If a Client sees 503 due to an AS outage, should it keep refreshing continuously?  
**Answer:** No. Use backoff/retry budgets to avoid adding load to the AS.

**24.** During a 401 spike, what signals distinguish "missing header" from "AS returned inactive"?  
**Answer:** Bearer-present flags, filter stage, and introspection call counts. Missing headers typically do not call the AS; inactive has formal AS responses.

**25.** What is the most important thing when diagnosing Bearer filter failures?  
**Answer:** **Pinpoint whether the error arose at transport/filter, AS token state, dependency, resource authorization, or business policy; stay fail closed and never conclude from HTTP status alone.**

## 49. Group practical exercises

### 49.1. Exercise A — Investigating a tokenless 401

Given an RS with protected `GET /api/tasks/me`. Send a request with no header and one whose header was stripped by a proxy. Verify the AS is not called, the Bearer challenge is right, and logs record only presence flags.

### 49.2. Exercise B — Malformed header vs. inactive token

Send header `Bearer token with spaces`, comparing with a valid header holding a synthetic token for which the mock AS returns `active=false`. Check the two failure stages, AS request counts, and HTTP responses.

### 49.3. Exercise C — AS caller-auth failure

Have the mock AS return HTTP 401 due to wrong RS credentials. Assert the controller does not run, metrics group under `CALLER_AUTH_FAILURE`, and nobody labels the outage "all tokens revoked".

### 49.4. Exercise D — 403 Authorization after successful authentication

Mock AS returns `active=true`, Tasks aud, `tasks:read` scope. Send DELETE requiring `tasks:delete`. Assert 403 and zero controller side effects.

### 49.5. Exercise E — Fail-closed AS outage

Trigger AS timeout/HTTP 500 on a cache miss; verify bounded latency, no principal, and no `permitAll` fallback. If the design has positive caching, test exact TTL/expiry.

### 49.6. Exercise F — Revocation and stale writes

Issue a synthetic token, introspect as active, revoke at the AS, and deliver an in-flight old active response after invalidation. Prove cache versioning/tombstones prevent stale resurrection.

### 49.7. Exercise G — Multi-chain matchers

Intentionally place fallback `/**` before the API chain and observe unexpected HTTP 302/403/401. Fix `@Order` and add regression tests.

### 49.8. Exercise H — Privacy-safe incident triage

Produce security logs with request ID, route, selected chain, AS status, outcome class, and latency. Verify zero raw tokens/Client secrets appear in logs, traces, shared HARs, or dashboards.

## 50. References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization header, Bearer `invalid_request`/`invalid_token`/`insufficient_scope`, status/challenges, and URI token risks.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, caller authentication/authorization, and privacy/token-existence considerations.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client/AS/RS, access/refresh tokens, grants, and Client authentication.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token/grant revocation and relation to active state.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): bearer leakage, sender constraints, refresh rotation, and modern security considerations.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience scoping helping prevent token substitution.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT validation and differences from opaque introspection.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-bound access tokens and proof/replay validation.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS Client authentication/sender binding.
- [Spring Security Reference — Servlet OAuth2 Resource Server / Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): bearer token extraction and customization.
- [Spring Security Reference — Servlet OAuth2 Resource Server / Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, principals, authorities, and custom introspectors.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `DelegatingFilterProxy`, `FilterChainProxy`, `SecurityFilterChain`, and filter selection.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): authorization matchers, fallback/default-deny.
- [Spring Security Reference — Exception Handling](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `ExceptionTranslationFilter` and authentication/authorization relationships.
- [Spring Security Reference — Servlet Security Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): MockMvc security tests and resource-server helpers.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): resource-server auto-configuration and version-corresponding external configuration.

**Conclusion:** **Diagnosing filter failures** in opaque OAuth 2.0 systems does not stop at looking at HTTP `401`/`403`. Trace **proxy → SecurityFilterChain → BearerTokenResolver → AuthenticationManager/OpaqueTokenIntrospector → AS → authorities → object authorization** to pinpoint the true error source. `active=false` means **the AS confirmed the token is inactive**; AS HTTP 401 due to wrong RS credentials, timeout/5xx, or malformed responses means **unverifiable**; an active token with wrong audience/scope/tenant is a **validation/authorization denial**. Safe design means **failing closed**, preserving Bearer error semantics, preventing chain/matcher bypasses, stopping token leakage, bounding caching/revocation staleness, and having **integration tests checking raw Bearers + real introspection** alongside access-controlled observability. Then a rejected request both protects data and provides enough evidence to find the root cause without opening new vulnerabilities.
