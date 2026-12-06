# Handling Inactive Tokens

## 1. Scenario: an opaque access token is rejected

Suppose the **Tasks API** application is running with Spring Boot and Spring Security, configured as an **OAuth 2.0 Resource Server (RS)**. A Client calls the API:

```http
GET /api/tasks/42 HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_DEMO_ACCESS_TOKEN
```

RS cannot read permissions directly from the opaque token string. It sends the token to the **Authorization Server (AS)** via the **introspection endpoint** per RFC 7662:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-client-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_DEMO_ACCESS_TOKEN&token_type_hint=access_token
```

AS responds:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

This means **AS does not confirm that the token is active for the introspecting party**, per AS policy. RS must **not grant an authenticated principal** for the request based on that token and must **not let the request enter the business API**. With Spring Security, `OpaqueTokenIntrospector` is the boundary that translates the verification result into a principal or an authentication error.

This case is easily mishandled in three ways:

1. Seeing HTTP 200 from `/introspect` and treating it as successful authentication, even though the JSON states `active=false`.
2. Seeing `active=false` and concluding with certainty that “the token was revoked”, when it may be expired, nonexistent, of the wrong type, or AS may not disclose information to the caller.
3. Lumping **AS timeout/HTTP 5xx or wrong RS introspection credentials** into “token inactive”, causing operations to miss AS failures — or worse, bypassing authentication when AS is unavailable.

**This is a lesson on handling tokens not confirmed active by AS**, not a guide on “changing false to true”.

This lesson belongs to the chapter **OpaqueTokenIntrospector**, topic **Handling Inactive Tokens**, in the module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. The module studies OAuth 2.0 opaque access tokens, comparing with JWT, verification via introspection, managing scope/audience/expiration/revocation, caching, and fault tolerance.

> **Security principle:** Only grant permissions from **valid and sufficient token evidence**. `active=false` → deny; unable to verify due to AS failure → also do not grant permissions, but record it as a **dependency/verification failure**, not a conclusion that the token was revoked.

## 2. Learning Objectives

After studying this lesson, the reader can:

1. Explain the exact meaning of `active` in RFC 7662.
2. Distinguish **inactive**, **active with wrong audience/scope**, and **unable to verify due to infrastructure errors**.
3. Understand the position of `OpaqueTokenIntrospector` in Spring Security Servlet Resource Server.
4. Configure Spring Boot 3.x / Spring Security 6.x to reject inactive opaque tokens.
5. Distinguish token errors like `BadOpaqueTokenException` from errors where introspection cannot be completed at the design level.
6. Know when to return `401`, `403`, or consider `503` via custom error handling.
7. Design a custom introspector/decorator that **does not grant a fake principal** when AS returns `active=false`.
8. Manage positive/negative caches, revocation SLO, and prevent stale data.
9. Ensure validation of issuer, audience, token type, expiration, scope, tenant, and object permissions.
10. Test scenarios for inactive tokens, malformed responses, RS credential errors, AS outages, and revoked tokens.
11. Record telemetry/forensics safely, avoiding bearer token exposure.
12. Have a runbook for handling introspection-related authentication incidents.

**Illustrative version scope:** Spring Boot 3.x, Spring Security 6.x, **Servlet/MVC** applications. Class/constructor names may be replaced or deprecated in newer versions; always check the documentation of your project's exact version before copying code. For WebFlux, use the reactive counterpart and `SecurityWebFilterChain` instead of the `HttpSecurity` configuration.

## 3. Distinguishing four independent questions

An API protection decision typically must answer **four different questions**:

| Question | Example | Mechanism |
|---|---|---|
| **Is there a credential?** | Does the `Authorization: Bearer T` header exist? | Bearer token resolver/filter. |
| **Is the token valid in status?** | Does AS return `active=true`? | `OpaqueTokenIntrospector`/AS. |
| **Does the token have permissions for this API?** | Correct issuer, audience, scope, token type, expiry? | Verified metadata + resource policy. |
| **Does the subject have permission for this object?** | Is User 42 allowed to view `task-88` of tenant A? | Domain authorization/BOLA protection. |

**`active=true`** only partially answers the second question, per AS and caller policy. **`active=false`** prevents the request from passing the authentication step. Furthermore, `active=true` does **not** allow skipping audience, scope, and object-level authorization.

### 3.1. Example of an active but unauthorized token

```json
{
  "active": true,
  "aud": "https://billing-api.example.com",
  "scope": "billing:read",
  "sub": "user-42"
}
```

If Tasks API receives this token, **Tasks must still reject it** due to wrong audience. That rejection does not necessarily mean AS marks the token inactive.

### 3.2. Example of an active token with right audience but insufficient scope

```json
{
  "active": true,
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "sub": "user-42"
}
```

If calling `DELETE /api/tasks/42` which requires `tasks:delete`, the request typically receives **403 insufficient_scope**. Do not fix the code by overriding `active=false` for every authorization error.

## 4. What does `active` in RFC 7662 mean?

According to **RFC 7662**, the introspection response has a **Boolean** field `active`, indicating whether AS considers the token currently active.

Active example:

```json
{
  "active": true,
  "scope": "tasks:read",
  "client_id": "tasks-web",
  "sub": "user-42",
  "token_type": "Bearer",
  "exp": 1893456000,
  "iss": "https://auth.example.com",
  "aud": "https://tasks-api.example.com"
}
```

Inactive example:

```json
{
  "active": false
}
```

**Do not infer from HTTP status 200 that the token is active.** HTTP 200 only means AS successfully processed the **introspection request** at the HTTP/protocol level; the token verification result lies in the **JSON field**.

### 4.1. Why does AS often only return `active=false`?

To avoid over-disclosing information about the token or subject, AS may avoid telling the caller whether the token:

- Never existed.
- Has expired.
- Has been revoked.
- Is not yet valid.
- Was not issued for the relevant Client/issuer/resource.
- Does not have a matching token type or grant.
- Falls outside the introspection information scope the caller is permitted to view.

Therefore, **`active=false` does not carry a standard `reason` that AS is required to return to RS**. Systems may maintain internal audits containing reason codes based on permissions, but should not return sensitive details to every caller.

### 4.2. Inactive differs from "insufficient scope"

A token can still be `active=true` yet lack the required scope. In that case, the token state **is not inactive**; the error is in **authorization**.

### 4.3. Inactive differs from "AS does not respond"

HTTP 500, timeout, TLS failure, or malformed response does not prove the token is inactive. RS has no trustworthy verification result and must **fail closed** if there is no verified cache still valid per policy.

### 4.4. Token type hint does not determine validity

`token_type_hint=access_token` in the request is only a **hint** to help AS look up the token; it is not proof that the token is actually an access token. AS/RS must prevent refresh tokens or ID tokens from being used to call APIs for the wrong purpose.

## 5. Core decision table

| Introspection/validation result | Authenticated principal? | Protected request allowed? | Outcome class |
|---|---|---|---|
| AS 200, JSON `{"active":false}` | **No**. | **No**. | `INACTIVE_TOKEN` |
| AS 200, `active=true`, valid metadata. | Yes, after necessary checks. | Still depends on scope/audience/object. | `ACTIVE_VALIDATED` |
| AS 200, `active=true` but audience differs from RS. | Should not be accepted for this RS. | **No**. | `WRONG_AUDIENCE` |
| AS 200, active true, right audience but missing scope. | Can be authenticated. | **No** for the operation. | `INSUFFICIENT_SCOPE` |
| AS 200, `active` missing or string `"false"`. | **No** if contract/schema is not met. | **No**. | `MALFORMED_RESPONSE` |
| AS HTTP 401 due to wrong RS client credentials. | **Cannot verify**. | **No**, unless a verified cache is still valid per policy. | `INTROSPECTION_CALLER_AUTH_ERROR` |
| AS HTTP 403 because RS lacks introspection permission. | **Cannot verify**. | **No**. | `INTROSPECTION_CALLER_FORBIDDEN` |
| AS HTTP 500/timeout. | **Cannot verify**. | **No**, unless a verified cache is still valid. | `INTROSPECTION_DEPENDENCY_ERROR` |
| TLS certificate/hostname failure. | **Cannot verify**. | **No**. | `INTROSPECTION_TRANSPORT_UNTRUSTED` |
| Cached `active=true` past `exp`. | No longer valid evidence. | **No**. | `EXPIRED_CACHE_ENTRY` |
| Token active but principal lacks object permission. | Can be authenticated. | **No**. | `OBJECT_PERMISSION_DENIED` |

In telemetry, groups may be combined to reduce cardinality, but the distinction between **invalid token** and **verification service error** must be preserved.

## 6. Spring Security mechanism for handling bearer tokens

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant BF as BearerTokenAuthenticationFilter
    participant AP as OpaqueTokenAuthenticationProvider
    participant INT as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant AUTHZ as AuthorizationFilter
    participant API as Tasks API
    C->>BF: GET /api/tasks/42, Authorization: Bearer T
    BF->>AP: Authentication request(T)
    AP->>INT: introspect(T)
    INT->>AS: POST /introspect(T), authenticated RS
    alt AS returns active=false
        AS-->>INT: HTTP 200 {"active":false}
        INT-->>AP: Authentication failure / invalid token
        AP-->>BF: Authentication unsuccessful
        BF-->>C: 401 / Bearer challenge
    else AS returns active=true
        AS-->>INT: active + allowed metadata
        INT-->>AP: OAuth2AuthenticatedPrincipal
        AP-->>BF: Authenticated OAuth2 token
        BF->>AUTHZ: Principal + authorities
        alt Enough scopes / route permission
            AUTHZ->>API: Forward request
        else Insufficient scopes
            AUTHZ-->>C: 403
        end
    else AS unavailable / protocol error
        AS-->>INT: Timeout / 5xx / malformed
        INT-->>BF: Verification failure
        BF-->>C: Fail closed (HTTP mapping configurable)
    end
```

This is a **logical flow diagram**; Spring Security also has filters for context, exception translation, header handling, and many other functions. Exception names and final status mappings depend on version/configuration. **Do not assume default 503** or default negative cache.

### 6.1. `BearerTokenAuthenticationFilter`

Extracts the Bearer credential from the request via a resolver and sends it to the authentication manager. It does not interpret opaque tokens itself or decide permissions on individual tasks.

### 6.2. `OpaqueTokenAuthenticationProvider`

Integrates the opaque introspector, converting `OAuth2AuthenticatedPrincipal` into an authenticated token and authorities. When the introspector rejects a token, the provider must not create an "anonymous but authenticated" principal.

### 6.3. `OpaqueTokenIntrospector`

Main contract:

```java
OAuth2AuthenticatedPrincipal introspect(String token);
```

The caller receives an **authenticated principal** or an **authentication/introspection exception**. It does not have a contract where "returning `null` means pass" or "returning an empty principal for `active=false`".

### 6.4. `SecurityFilterChain` and `AuthorizationFilter`

`SecurityFilterChain` determines filters and request authorization. Requests must be matched by a chain with `oauth2ResourceServer().opaqueToken()`. The filter chain must not be bypassed when the app adds routes outside `/api/**` without a fallback.

## 7. Configuring Spring Boot to handle inactive safely

Example `application.yml`:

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

Example environment (values are illustrative):

```text
OAUTH2_INTROSPECTION_URI=https://auth.example.com/oauth2/introspect
OAUTH2_INTROSPECTION_CLIENT_ID=tasks-rs
OAUTH2_INTROSPECTION_CLIENT_SECRET=<secret-from-secure-store>
```

These are **Spring Boot built-in opaque resource-server properties** commonly used in Boot 3.x. They configure introspection, not a complete authorization policy.

### 7.1. Dependencies

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

**Resource Server** differs from **Authorization Server**: this app does not issue opaque tokens; AS does.

### 7.2. Introspection URI must be fixed per trust policy

Do not obtain `introspection-uri` from unverified request headers/queries/claims. If a Client can pick an arbitrary host, RS could send the **raw bearer token** to an attacker's server (token exfiltration/SSRF).

### 7.3. RS credentials differ from Client tokens

`client-id`/`client-secret` under `opaquetoken` are credentials for **RS calling AS introspection**, not the Bearer access token being checked. AS HTTP 401 may be caused by these credentials being wrong and does not prove the access token is inactive.

### 7.4. Secrets must not live in Git

Use a secret manager, Kubernetes Secret/configtree, or a controlled secret injection mechanism. When rotating credentials, roll out/reload properly; do not enable `permitAll` to avoid 401.

## 8. SecurityFilterChain: protecting routes with introspection

An illustrative Servlet API configuration:

```java
package example.tasks.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Phù hợp API thuần Bearer và không dùng browser cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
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
            );
        return http.build();
    }
}
```

This example intentionally has **default deny**. If a request sends `active=false`, authentication fails before scope/ownership can allow the request.

**Limitation:** Only disable CSRF when the API uses Bearer-only authentication and does not rely on browser-auto-attached cookies; with BFF/session cookies, a separate CSRF policy is required. `permitAll` is an authorization rule; it does not always prevent the Bearer filter from processing an invalid token header when that header is sent to a public route.

### 8.1. Why not use `anyRequest().permitAll()` to fix inactive errors?

Because that disables the security boundary of the API. Expired/revoked tokens must be rejected, not used as a reason to open access.

### 8.2. Why might `anyRequest().authenticated()` not be enough?

This rule only requires an authenticated principal; it does not prove sufficient **scope**, correct audience, and object permissions for each operation. It can serve as a general layer if other fine-grained authorization exists, but should not be treated as a complete policy.

### 8.3. Multiple filter chains

If an API chain only matches `/api/**`, there should be a fallback chain that **denies** remaining routes to prevent new endpoints from being unprotected. `@Order` orders chains; the first matching chain is selected, rather than combining rules from multiple chains.

## 9. Inactive response in Spring: do not create a successful principal

Spring Security's standard `OpaqueTokenIntrospector`, upon receiving an introspection response for an inactive token, is expected to **reject the token** via the resource-server authentication exception mechanism. It must not return an authenticated `OAuth2AuthenticatedPrincipal` for `active=false`.

In Spring Security 6.x versions, you may encounter classes such as:

- `NimbusOpaqueTokenIntrospector` (traditional implementation; depending on version, replacement APIs may exist).
- `SpringOpaqueTokenIntrospector` (implementation in versions that support it).
- `BadOpaqueTokenException` when an opaque token is not accepted by AS.
- `OAuth2IntrospectionException` for introspection/protocol issues depending on implementation.
- `OAuth2AuthenticationException` in authentication processing.

**Specific exception names/types and inheritance may differ by implementation/version.** Do not build security logic solely around `ex.getMessage()` strings or exception types not guaranteed by your deployed version.

### 9.1. What developers should not do

```java
// PHẢN VÍ DỤ - KHÔNG ĐƯỢC DÙNG
return token -> {
    try {
        return delegate.introspect(token);
    }
    catch (Exception ignored) {
        return fakePrincipalWithAdminAuthority();
    }
};
```

This is **fail open**: inactive tokens, invalid tokens, AS outages, or RS credential errors can all receive unverified permissions.

### 9.2. Do not return `null` as success

```java
// PHẢN VÍ DỤ - KHÔNG ĐƯỢC DÙNG
return token -> {
    try {
        return delegate.introspect(token);
    }
    catch (RuntimeException ex) {
        return null;
    }
};
```

Do not rely on `null` or an empty principal as an invalid token signal. Downstream filters may report hard-to-control errors or create unintended "anonymous fallback" logic. **Propagate authentication failure** per contract.

### 9.3. Do not coerce `active=false` into low privileges

Another mistake is creating a fake principal with `SCOPE_public` when AS returns inactive and letting sensitive endpoints run. If a route is genuinely public, handle it with a public security policy; do not turn an invalid bearer token into an authenticated principal.

## 10. Scenarios causing AS to return `active=false`

Each scenario can lead to the same JSON, but internal causes differ:

| Case | Example AS state | Does RS need to know the full reason? |
|---|---|---|
| Token does not exist. | Lookup finds no token digest. | No; just reject. |
| Token was revoked. | `revoked_at` committed. | Not usually; security audit at AS retains reason per permissions. |
| Token has expired. | `now >= expires_at`. | Can use `exp`/policy, but do not infer every inactive token is expired. |
| Token is not yet valid. | `nbf` or activation policy. | No need to return details to the bearer presenter. |
| Grant/Client was disabled. | Parent grant no longer has rights. | RS usually only needs to reject; operators need internal audit. |
| Wrong token type. | Refresh token sent to RS access-token check. | Reject; avoid token-type confusion. |
| Token does not belong to caller policy. | Tasks RS queries a token dedicated to Billing. | May return inactive to limit metadata leakage. |
| AS does not want to disclose info. | Caller has endpoint access but is not allowed to know about the specific token. | Should not receive subject/audience of out-of-scope tokens. |
| Token corrupt or fails handle format. | Invalid integrity/format. | Reject, do not log token string. |

### 10.1. Do not expose a token existence oracle

If an introspection endpoint distinguishes “token belongs to user X but was revoked at ...” from “token does not exist”, someone with a leaked RS credential can probe tokens/metadata. RFC 7662 allows AS to reduce information when a token is inactive or the caller is not authorized to know.

### 10.2. Why is a separate AS audit needed?

AS has the authoritative data source to investigate the real reason (expiration/revocation, Client disabled, grant policy). Detailed audits need access control, retention, and must not record raw tokens. RS is not the place to replicate the entire token state history.

## 11. Token state diagram at AS

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> ACTIVE: Bắt đầu hiệu lực theo policy
    ISSUED --> INACTIVE: Chưa active / grant invalid
    ACTIVE --> EXPIRED: Hết hạn
    ACTIVE --> REVOKED: Revoke token/grant/session
    ACTIVE --> INACTIVE: Client/subject policy vô hiệu
    INACTIVE --> [*]: Dọn trạng thái theo policy
    EXPIRED --> [*]: Giữ tombstone / purge
    REVOKED --> [*]: Giữ tombstone / purge
```

**This is an illustrative model**, not every AS has these exact states. The key point: **AS determines the state**, RS only receives permitted confirmation. For the same revoked/expired token, it must not be accidentally **resurrected** after a cache race or backup restore.

### 11.1. Expiration differs from revocation

- **Expiration:** the token's deadline has arrived, usually per `exp` or server state.
- **Revocation:** the token/grant was invalidated before its expected expiration.
- **Inactive:** minimal introspection result, which may cover both or other reasons.

### 11.2. State may change during introspection

Multi-node AS, token DB replication, caches, and concurrent revokes can cause answers at two different times to differ. Design needs authoritative state, versioning, bounded staleness, and propagation measurement.

## 12. Malformed responses: `active` must be Boolean

The following responses do **not** prove a token is active:

```json
{
  "active": "true"
}
```

```json
{
  "active": 1
}
```

```json
{
  "scope": "tasks:read"
}
```

```json
{
  "active": null
}
```

A safe parser must rely on response schema/contract, not write `Boolean.valueOf(anyString)`, JS truthiness, or assume HTTP 200 always means success.

### 12.1. Why not coerce types loosely?

If logic treats string `"false"` as truthy in a language or framework, an inactive token could be misaccepted. With Spring's introspector, keep the library's JSON/protocol strictness rules and test invalid responses.

### 12.2. Never default missing `active` to true

If AS has a bug returning JSON without `active`, that is a **protocol contract failure**, not a reason to pass. Different implementations may throw different exceptions; the common point is the request must not be allowed.

### 12.3. Invalid content type and non-JSON body

HTML 502 from a proxy, plain text exceptions, or empty bodies are not valid introspection responses. These may be dependency failures; telemetry should keep them distinct from `active=false` properly returned by AS.

## 13. Java custom introspector: decorator preserving the inactive invariant

A custom `OpaqueTokenIntrospector` can add audience checking. Example using APIs commonly found in **Spring Security 6.x**:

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
class OpaqueIntrospectionConfig {

    private static final String TASKS_AUDIENCE =
        "https://tasks-api.example.com";

    @Bean
    OpaqueTokenIntrospector introspector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret
    ) {
        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);

        // Inactive token: delegate.introspect() KHÔNG trả principal thành công.
        return token -> {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

            if (!containsExactAudience(
                principal.getAttribute("aud"),
                TASKS_AUDIENCE
            )) {
                throw new BadOpaqueTokenException(
                    "Token not accepted by this resource"
                );
            }

            return principal;
        };
    }

    private static boolean containsExactAudience(
        Object aud, String expected
    ) {
        if (aud instanceof String audString) {
            return expected.equals(audString);
        }
        if (aud instanceof Collection<?> audValues) {
            return audValues.contains(expected);
        }
        return false;
    }
}
```

### 13.1. Meaning of the decorator

1. `delegate.introspect(token)` **must succeed** before the decorator has a principal.
2. When AS returns inactive, the delegate rejects per implementation; the decorator **does not create a substitute principal**.
3. Then check **exact audience** against the expected resource ID.
4. If audience is wrong/missing, reject even if the token might be active at another resource.
5. Do not log raw `token` or full introspection responses.

### 13.2. Scope of the example

The snippet above only illustrates **inactive propagation + audience validation**; it is not comprehensive production-ready validation yet. Policies for trusted issuer, token type, expiration, tenant, sender binding, cache, timeouts, error classification, and observability per contract must be added.

`NimbusOpaqueTokenIntrospector`/constructors may be deprecated or replaced by newer implementations/builders in other versions. For **Spring Security 6.x matching your project version**, verify the locked API before implementing. The learning goal is preserving the **security invariant** rather than tying strictly to implementation names.

### 13.3. Do not catch all exceptions and grant permissions

Do not add:

```java
// PHẢN VÍ DỤ - KHÔNG ĐƯỢC DÙNG
catch (Exception ex) {
    return authenticated("guest", "SCOPE_tasks:read");
}
```

If you want to customize the HTTP status for dependency failures, do so in deliberate exception translation/error handling, **not** by turning failures into an authenticated principal.

### 13.4. If one application protects multiple audiences

Do not hardcode `TASKS_AUDIENCE` for all endpoints of an application serving both Tasks and Billing, unless that policy is exact for the entire scope chain. You can use an introspector/authorization manager per chain or route, or split RS applications with appropriate expected audiences.

## 14. Pseudocode for handling from receiving Bearer to allowing API

```text
function authenticateAndAuthorize(request, routePolicy):

    token = extractBearerFromAllowedTransport(request)
    if token is missing or malformed:
        return AUTHENTICATION_DENIED_401

    result = introspectAtTrustedAS(token, authenticatedResourceServer)

    if result.kind == TOKEN_INACTIVE:
        return AUTHENTICATION_DENIED_401

    if result.kind == DEPENDENCY_OR_PROTOCOL_FAILURE:
        cached = findVerifiedUnexpiredPositiveCache(token, routePolicy)
        if cached is absent:
            return VERIFICATION_UNAVAILABLE_FAIL_CLOSED
        result = cached

    if result.kind != TOKEN_ACTIVE_VERIFIED:
        return AUTHENTICATION_DENIED

    if result.tokenType not allowed for resource:
        return INVALID_TOKEN_401

    if result.issuer not trustedFor(routePolicy):
        return INVALID_TOKEN_401

    if not exactAudienceAllowed(result.audience, routePolicy.expectedAudience):
        return INVALID_TOKEN_401

    if result.expiry evidence invalid or now >= result.expiry:
        return INVALID_TOKEN_401

    if token is sender constrained and proof is invalid:
        return INVALID_TOKEN_401

    if requiredScope not in parsed(result.scope):
        return INSUFFICIENT_SCOPE_403

    if not canActOnObject(result.subject, request.object, request.tenant):
        return OBJECT_AUTHORIZATION_DENIED

    return PERMIT
```

This is **architectural pseudocode**. A Spring Security implementation needs to wire these steps into token authentication, authority/HTTP/method authorization, and business services. Not all metadata fields are required in RFC 7662; if RS requires any information, it must have a **contract and trustworthy verification mechanism**.

## 15. Error mapping: HTTP 401, 403, and 503

### 15.1. HTTP 401 — Authentication/token failure

Typically when:

- Request lacks a Bearer token on a protected route.
- Bearer token is malformed.
- Introspection returns `active=false`.
- Token is rejected due to wrong audience/issuer/type/expiry per policy.
- Sender-bound token lacks valid proof.

Example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

This is a **sample for invalid token**, not a mandatory header for every error. Per RFC 6750, when a request completely lacks credentials, the challenge may simply be `WWW-Authenticate: Bearer` without adding `error`.

### 15.2. HTTP 403 — Valid token but insufficient permissions

For example, an active token with the right Tasks audience, but only `tasks:read` when calling DELETE:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="tasks:delete"
```

This is an example challenge per RFC 6750; `scope` in the response should be evaluated to avoid leaking sensitive policies. Domain object-level denial may use `403` or safe `404` depending on policy.

### 15.3. HTTP 503 — Unable to verify due to dependency outage

When AS times out/returns 5xx and RS **has no valid positive cache**, it should not say "token inactive". `503 Service Unavailable` may be appropriate if the API wants the Client to understand that the **verification service is temporarily unavailable**.

**Do not assume Spring Security always maps introspection timeouts to 503 by default.** Depending on exception translation, the default response may differ; if 503 is needed, configure the handler/mapping explicitly, write integration tests, and **keep fail closed**.

### 15.4. Why not return detailed errors?

Someone who only possesses a stolen token string must not learn:

- That the token belongs to `user@example.com`.
- Who revoked the token and when.
- How much lifetime remains per internal session policy.
- Internal client secret/AS URI.
- Which tokens another tenant uses.

Minimal public errors should be returned, keeping diagnostic reasons in protected audits.

## 16. Handling `active=false` in production: three responsibilities

### 16.1. Authentication layer

Refuse to create an authenticated principal. Do not fall back to `anonymous` and still let it pass protected routes; anonymous requests should only be permitted on **intentionally public** routes.

### 16.2. Transport/API layer

Return the appropriate error contract without echoing raw tokens in body/header/location. Do not accidentally redirect a Bearer API to an HTML web login instead of 401 when the contract is an API.

### 16.3. Observability layer

Increment a counter for **token validation inactive** without storing raw tokens or falsely concluding that all of them were revoked.

Safe log example:

```json
{
  "event": "oauth2.opaque_token_validation",
  "request_id": "req-test-017",
  "service": "tasks-api",
  "route_template": "/api/tasks/{id}",
  "issuer_partition": "auth-main",
  "decision": "DENY",
  "outcome_class": "INACTIVE_TOKEN",
  "http_status": 401
}
```

Do not log `token`, Authorization headers, Basic introspection credentials, or unnecessary full `sub`/PII.

## 17. Do not mix `active=false` with RS Client authentication errors

The AS introspection endpoint is a **protected endpoint**. Per RFC 7662, AS must authenticate and authorize resource servers/callers querying tokens.

An RS with wrong credentials:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <bad-client-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_DEMO_ACCESS_TOKEN
```

AS may return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

This is an **RS error calling AS**, not an HTTP 401 returned by Tasks RS to the OAuth Client. AS has not verified the token at a trustworthy level.

### 17.1. Why does classification matter?

If every request to Tasks API causes AS HTTP 401 because the RS secret was rotated, all customers may fail. A dashboard that only records “invalid token spike” will misdirect investigation, force unnecessary user re-logins, and obscure the root cause.

### 17.2. Measures

- Secret manager and planned rotation.
- Startup/rollout introspection smoke tests with synthetic tokens.
- Separate metric `introspection_caller_auth_failure`.
- Alert by Client ID/issuer/region, not by raw token.
- Do not enable anonymous access while fixing the secret.
- Retain AS audit for caller auth attempts per permissions.

### 17.3. Can AS return `active=false` because the caller lacks permission for the token?

Yes, depending on introspection/metadata disclosure policy. **However, a caller not authenticated/authorized to use the endpoint** differs from **a caller allowed to use the endpoint but not permitted to know the state of a specific token**. These two scenarios should not be completely merged in internal monitoring.

## 18. Wrong schema, missing `active`, and token-existence oracle

Some custom-written AS implementations might return:

```json
{
  "valid": false,
  "status": "REVOKED",
  "subject_email": "person@example.com"
}
```

That is **not a minimal response conforming to the RFC 7662 contract** when RS expects `active`. If the server wants extension metadata, it must still be protected by caller authorization and must not alter the meaning of `active`.

### 18.1. Why not use `status == REVOKED` for authentication?

Because AS may add/relabel internal states, policy may change, or extensions may not be understood by all RS instances. RS should consume responses according to the agreed contract, not turn arbitrary strings into proof that a token is active.

### 18.2. Schema errors in Spring

Spring's introspector may throw parsing/validation exceptions; specifics depend on library/version. **Do not catch JSON parse errors and try to allow the request based on HTTP 200**.

### 18.3. Reporting to developers/AS team

Log correlation ID, AS endpoint identity, HTTP status, content type, and sanitized reason class. Avoid printing the full body when the response contains token metadata or PII.

## 19. Positive cache: only use still-valid evidence

An RS can cache `active=true` to reduce latency:

```text
10:00:00  Introspect T -> active=true, exp=10:05:00.
10:00:01  RS lưu verified result trong 5 giây.
10:00:03  Request tiếp theo của T dùng cache còn hiệu lực.
10:00:05  Cache hết hạn, RS hỏi AS lại.
```

This caching has a trade-off: if AS revokes at 10:00:02, RS might not know until 10:00:05 or another invalidation point.

### 19.1. TTL must be bounded

```text
effectivePositiveTTL <= min(
    configuredTTL,
    remainingTokenLifetime,
    acceptableRevocationStaleness
)
```

This is a **policy principle**, not a mandatory RFC formula. If the implementation uses event invalidation/versioning, races and consistency must be checked.

### 19.2. Do not call an expired positive cache "still verified"

When AS times out at 10:01 but RS only has an expired entry from 10:00, do not use it to grant permissions. The system must **fail closed** or apply an explicitly threat-modeled exception policy (arbitrarily using stale tokens for uptime is not recommended).

### 19.3. What should a cache key contain?

One idea:

```text
cacheKey = HMAC_SHA256(
    cacheKeySecret,
    trustedIssuer + "|" +
    authenticatedRecipient + "|" +
    tokenType + "|" +
    rawAccessToken
)
```

Do not store raw tokens as Redis keys or metric labels. If the same token has different metadata projections for different RSs, the cache key must reflect the **issuer/caller/recipient/tenant trust context** to prevent leakage and token substitution.

### 19.4. Cache value should only contain what is necessary

Store minimal metadata: active/expiry/audience/scope and the principal identifier needed for domain authorization. Avoid storing full introspection responses with email, device history, or refresh family lineage when unnecessary.

## 20. Negative cache: should `active=false` be cached?

**It can be**, but requires careful consideration. Negative caching helps reduce repeated introspection of the same invalid token, especially against abuse or burst requests, but also carries risks.

### 20.1. Only negative-cache authoritative conclusions

```text
AS HTTP 200 {"active":false}
  -> có thể negative-cache ngắn, bounded, theo policy

AS timeout / 5xx / 401 introspection caller / malformed JSON
  -> KHÔNG cache như confirmed inactive
```

If AS errors are cached as `active=false` for 10 minutes, valid tokens may continue to be rejected after AS recovers; monitoring will also be wrong and cause unnecessary logins/retries.

### 20.2. Negative TTL and cardinality

An attacker can send millions of different junk tokens. If every random token creates a cache entry, the attacker turns the negative cache into a memory/Redis DoS.

Mitigate risk by:

- Rate limiting/token-size limits before introspection.
- Short negative TTL per policy.
- Bounded cache size/admission controls.
- Not storing raw token keys.
- Partitioning by issuer/tenant/caller if needed.
- Preventing high-cardinality per-token metric labels.

### 20.3. Risk of false negatives due to eventual consistency

A multi-region AS that just issued a token whose introspection replica has not seen the record yet may temporarily return `active=false` if state replication is inconsistent. RS should **obey the current result** (deny), while the AS system needs to fix source-of-truth/consistency rather than "letting new tokens through" on intuition.

An overly long negative cache can prolong this error. Base TTL selection on AS architecture and issuance/introspection consistency SLO.

### 20.4. Can an inactive token become active again?

In a secure revocation design, a genuinely revoked/expired token should not be resurrected. However, an `active=false` could result from caller policy, a replication bug, or a race. Do not assume "every false is permanent" to cache indefinitely; preserve the contract and bounded retention.

## 21. Cache race: token revoked but stale `active=true` returns

A dangerous scenario:

```text
T0: RS cache miss, bắt đầu introspection T.
T1: AS DB commit revoke(T), version=8.
T2: Event invalidation đến RS, xóa cache(T).
T3: Introspection T bắt đầu tại T0 trả active=true/version=7.
T4: RS ghi active=true cũ vào cache.
```

If only `DEL cache` is used, it is insufficient; a revoked token may still be accepted after invalidation. The design needs version/epoch/tombstone, fencing/CAS, or equivalent stale-write controls.

### 21.1. When may the cache be used?

A cached `active=true` is only acceptable evidence **within the TTL policy and invalidation state**. Once a known revoke event occurs, an older-version entry must not be written back as fresh.

### 21.2. Refresh token family revocation

AS may revoke a refresh family/grant after reuse. If already-issued access tokens remain active in RS cache, policy must specify whether to cascade-invalidate them or let them expire naturally. Do not claim “revoking a refresh family” automatically blocks every access token immediately.

### 21.3. Multi-region

Replication delay, clock skew, and per-region independent caches can cause two RS instances to see different states. An **end-to-end revocation SLO** measured from AS commit to RS rejection per policy is needed.

## 22. Handling inactive tokens after user logout

When a user logs out:

1. Client clears local session/credentials per architecture.
2. AS may revoke token/grant/session per policy.
3. Introspection after authoritative state updates may return `active=false`.
4. RS must reject the token when receiving the inactive result.
5. RS positive cache may create a window of continued acceptance if not yet invalidated.

**Do not equate UI logout with actual revocation.** If an SPA removes a token from local memory while AS still keeps the token active, a previously copied bearer token can still be used.

### 22.1. Does logout make all tokens on all devices inactive?

Depends on policy: single-session logout, one refresh family, all grants of the user, or all Clients. The scope must be clearly described in the API/admin UI, avoiding global promises when only one access token is revoked.

### 22.2. Impact on Refresh Token must be reviewed

If a refresh token remains valid and an attacker has it, they can request a new access token even though the old access token is inactive. Incident response must evaluate the **token family/grant**, not just a single opaque access token.

## 23. Inactive tokens due to expiration

Access tokens typically have a short lifetime. AS marks a token inactive once past the deadline per contract.

Example:

```text
issued_at  = 10:00:00
expires_at = 10:05:00

10:04:59  token có thể active theo policy
10:05:00  expired, introspection active=false
```

### 23.1. Does RS need to check `exp` when AS already checks active?

There should be a **clear contract** on metadata and caches must not extend a token past expiry. If AS returns `exp`, RS can check the deadline and bound TTL. If AS does not return that field (RFC 7662 makes metadata optional), RS needs a trustworthy **maximum validity** mechanism per policy instead of caching `active=true` indefinitely.

### 23.2. Clock skew

AS/RS in different regions have different clocks. Do not arbitrarily add infinite grace for expired tokens. Clock tolerance policy must be quantified, consistent with AS, and within the security budget.

### 23.3. Refresh tokens differ from access tokens

An expired/rotated refresh token must not be sent to RS in place of an access token. If AS introspection returns active false for a refresh token presented as an access token, RS rejects; do not try using it at `/token` on behalf of the Client.

## 24. Inactive tokens due to revocation

An admin/user/policy can revoke a token before expiration. On the AS side:

```text
Before revoke:
    introspect(T) -> active=true

AS commits revoke(T) at time R

After authoritative state reflected:
    introspect(T) -> active=false
```

### 24.1. Do not infer the cause from the response

An RS seeing `active=false` should not return "Admin revoked your device" to a public API. Privacy must be protected.

### 24.2. Investigating the revocation reason

Security operators can query AS audit by credential identity **with appropriate permissions**, correlation ID, and token HMAC fingerprint, without putting raw tokens in tickets/chat.

### 24.3. Revocation SLO

Example product requirement: all RSs reject a revoked token within at most 5 seconds from **AS authoritative commit**. This is an illustrative number; not an RFC default. Real tests must include multi-node, AS cache, RS cache, and network/event propagation.

## 25. Inactive tokens due to wrong audience or token confusion

A token active at AS may be **unusable at a specific RS**.

An AS may return:

```json
{
  "active": true,
  "aud": "https://billing-api.example.com",
  "scope": "billing:read"
}
```

Tasks API must not accept it. AS may also choose to return `active=false` to a Tasks caller not permitted to see Billing tokens depending on policy. RS should not infer from false that the token "does not exist" at AS; only that it **is not confirmed usable**.

### 25.1. Token type confusion

- **Access token:** used by RS to check API permissions.
- **Refresh token:** presented at the AS token endpoint.
- **ID token:** used per OpenID Connect to authenticate identity at the Client, not implicitly an access token for RS.

AS/RS must have a contract on token type. If only `active=true` is checked while AS accepts multiple token types, a token substitution vulnerability may exist.

### 25.2. Multi-AS/issuer confusion

Do not send raw tokens to probe multiple introspection endpoints based on a Client-specified domain. Select AS using a **trust registry and verified context**. If the issuer is not verified as trustworthy, do not validate a token simply because an arbitrary AS returns active true.

### 25.3. Sender-constrained tokens

Tokens bound by DPoP/mTLS cannot be accepted based solely on `active=true`; AS/RS must verify the corresponding key/cert proof. If proof is missing, RS rejects, but do not call that "AS reported inactive" if AS actually returned active true.

## 26. Purpose of `scope` when a token is active

If AS returns:

```json
{
  "active": true,
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read"
}
```

and Spring creates `GrantedAuthority` `SCOPE_tasks:read`:

- `GET /api/tasks` can be allowed per HTTP authorization rule.
- `DELETE /api/tasks/42` requires `SCOPE_tasks:delete` → typically `403`.
- `GET /api/tasks/task-owned-by-another-user` still requires domain policy, possibly `403`/safe `404`.

**Do not use `scope.contains("tasks:read")`**: scope `tasks:read-all` does not mean `tasks:read`. Compare token scope names exactly and apply reviewed rules.

### 26.1. `scope` does not prove user identity

Client Credentials flow can issue tokens representing a service; `sub` may be absent or not a user. Object-level authorization needs to know the principal type/binding, rather than assuming `client_id` is a human user.

## 27. Do not use IP/User-Agent as evidence of active

A leaked token may be presented from an unfamiliar IP, yet:

- IPs change due to NAT/VPN/mobile networks.
- User-Agent can be spoofed.
- Multiple users can share the same IP.
- An attacker can use the same compromised proxy/device.

Introspection `active` must come from a trusted AS, never "override inactive" because a request comes from a corporate IP. Anomaly detection can help triage/revoke, but does not replace token validity.

## 28. Metrics for inactive tokens and dependency errors

A safe metrics table:

| Recommended metric | When to increment | Purpose of detection |
|---|---|---|
| `opaque_token_introspection_total{result="active"}` | AS returns active, metadata verified. | Valid verification traffic. |
| `opaque_token_introspection_total{result="inactive"}` | AS returns `active=false`. | Unknown/expired/revoked/rejected token load. |
| `opaque_token_introspection_total{result="caller_auth_error"}` | AS HTTP 401/403 due to RS credential. | Secret rotation/permission issues. |
| `opaque_token_introspection_total{result="dependency_error"}` | Timeout/TLS/5xx. | AS/network outage. |
| `opaque_token_introspection_total{result="protocol_error"}` | Response invalid schema/content-type. | Integration regression. |
| `resource_server_authentication_failed_total{reason_class}` | RS not authenticated. | Distribution of auth failures. |
| `resource_server_authorization_denied_total{rule_class}` | Active but lacks scope/object permission. | Policy violations. |
| `introspection_latency_seconds{issuer_partition}` | End-to-end AS request. | p95/p99 and latency risk. |
| `introspection_cache_total{result}` | Hit/miss/expired/invalidated. | Cache performance and stale usage. |
| `revocation_effective_delay_seconds{region}` | AS commit → RS reject. | Revoke SLO. |

**Do not use raw tokens, token fingerprints, `sub`, email, IP, or Client secrets as metric labels.** High-cardinality metric labels can cause DoS, privacy leakage, and make monitoring hard to operate.

### 28.1. Logging outcome class differs from internal reason

RS should log `INACTIVE_TOKEN`, while authorized AS audits can log `EXPIRED` or `REVOKED_BY_ADMIN`. Do not force RS to store reasons AS does not disclose.

### 28.2. Do not log raw tokens for debugging

`Authorization: Bearer` is a credential. Even though opaque claims are unreadable, the string can still be reused. If forensic correlation is needed, use an **HMAC fingerprint with a protected server-side key**, appropriate retention, and access control.

```text
fingerprint = HMAC_SHA256(
    secureForensicKey,
    tokenType + "|" + trustedIssuer + "|" + rawToken
)
```

Fingerprints can still correlate requests, so do not expose them in general analytics. Do not use a plain hash of a secret where unnecessary when a protected HMAC scheme is appropriate.

## 29. Fault tolerance: AS outage does not turn a token into active

Sometimes systems face availability pressure: if AS does not respond, developers want:

```text
if introspection unavailable:
    assume token valid for next 30 minutes
```

That is **fail open** without valid evidence and an approved policy. With lost/revoked tokens, attackers can exploit an outage to call APIs.

### 29.1. Circuit breaker and bulkhead

Use timeouts, bounded connection pools, rate limits, and circuit breakers to avoid cascading failures. However, a circuit breaker **does not grant permissions**; it only stops continuing to call a failing dependency. When the circuit is open, RS:

- Has a still-valid verified positive-cache entry matching resource policy → can use it within the approved budget.
- Has no valid entry → **deny** and return an appropriate service error.

### 29.2. Appropriate retries

Do not retry indefinitely on every user request, and do not send raw tokens to unverified alternate endpoints. For AS HTTP 401 due to a wrong secret, repeated retries do not help and may lock out the Client or increase load.

### 29.3. Negative cache during an outage

**Do not write `active=false` to the negative cache on network timeouts.** Doing so causes valid requests to keep failing after AS recovers and skews monitoring.

### 29.4. Degraded mode may be necessary but must not fail open

A system may temporarily close sensitive features and only allow public health/status routes per policy during an AS outage. Do not open protected operations just to preserve HTTP 200 rates.

## 30. Vulnerability when introspection responses are mis-cached or mis-shared

If a gateway/introspection proxy or Redis shares cache between Tasks and Billing:

```text
Token T:
  aud=Billing
  active=true

Billing caches response for T.

Tasks accidentally uses same cache key T,
receives Billing's active=true without audience check.
```

This is a **cache mix-up and audience validation** flaw. Even though the active true result came from AS, it does not allow Tasks to use a wrong-audience token.

### 30.1. Risk mitigation

- Cache keys include issuer, authenticated recipient, and token HMAC digest.
- Cache values only contain metadata permitted for that recipient.
- RS checks exact audience on every authorization path.
- Do not allow cached authenticated principals to be used across tenants/issuers.
- Include regression tests for wrong audience, invalidation, and multi-AS setups.

### 30.2. Do not trust forwarded identity headers from the Client

If a gateway introspects a token and attaches `X-Verified-Subject`, the backend only trusts the header over an authenticated/trusted hop after the gateway strips Client-sent headers. Do not replace inactive validation with headers sent from the Internet.

## 31. Client handling when a token is inactive: no infinite refresh loops

An OAuth Client may receive `401 invalid_token` from RS and attempt to obtain a new access token via a refresh token if the Client belongs to an appropriate grant.

### 31.1. Reasonable flow

```mermaid
flowchart TD
    A[Client gọi API] --> B{RS trả gì?}
    B -->|2xx| C[Hoàn thành]
    B -->|401 invalid_token| D{Client có thể refresh hợp lệ?}
    D -->|Có| E[Thực hiện refresh theo policy, single-flight]
    D -->|Không| F[Reauthorization / đăng nhập lại]
    E --> G{AS chấp nhận refresh?}
    G -->|Có, token mới| H[Retry request hợp lý tối đa theo budget]
    G -->|invalid_grant / family revoked| F
    B -->|403 insufficient_scope| I[Không tự refresh để tăng scope]
    B -->|503 dependency outage| J[Backoff / retry sau, không refresh storm]
    H --> A
```

### 31.2. Do not keep retrying with the same inactive token

If T is expired/revoked and the Client repeats GET 100 times with the same T, AS receives 100 introspection queries or RS negative cache gets loaded. The Client should refresh/reauthorize or stop per policy.

### 31.3. 403 does not mean “must refresh”

An active token lacking scope may need new authorization/consent, a role change, or policy correction. Refreshing the same grant usually does not automatically grant higher permissions. Clients should not turn every 403 into a refresh loop.

### 31.4. Distinguishing 503

When RS cannot verify a token due to an AS outage, refreshing at AS may also fail and create a retry storm. Clients should back off, respect `Retry-After` when provided by contract, and preserve request idempotency.

## 32. Multiple concurrent requests using the same inactive token

When a web/mobile Client has multiple concurrent HTTP calls when an access token expires, all of them may receive 401. If each call refreshes concurrently, it can cause:

- Refresh token rotation races.
- Unintended reuse detection.
- Token family revocation per policy.
- Overwriting the newly saved access token incorrectly in storage.
- Multiple retries increasing AS load.

**Single-flight refresh** or a refresh coordination mechanism in the Client/BFF is typically needed to reduce races. This is **Client-side token lifecycle** related to handling 401, not a feature of the RS introspector.

### 32.1. Retry after refresh must be bounded

A request should only retry within an appropriate budget/idempotency limit. For state-changing POST/DELETE operations, inspect idempotency keys/operation state; do not automatically retry multiple times merely because a new access token was obtained.

### 32.2. Refresh token reuse does not necessarily prove an attacker

AS may see a consumed refresh token re-presented due to a lost response/concurrent refresh; it must still be handled per rotation policy, but investigations should distinguish attack evidence from client bugs.

## 33. Distinguishing errors when testing Spring MVC

A `MockMvc` test with `opaqueToken()` can inject an authenticated principal:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@Test
void getTasksReadWithInjectedPrincipal() throws Exception {
    mvc.perform(get("/api/tasks/me").with(opaqueToken()))
       .andExpect(status().isOk());
}
```

This snippet is an **illustrative test method**, requiring a proper test class, `MockMvc`, endpoint, and imports. It partially verifies HTTP authorization **with a mocked principal**, **not proving that a real AS was called or an inactive token was rejected**.

### 33.1. Why is `@WithMockUser` also insufficient?

`@WithMockUser` bypasses Bearer token parsing and AS introspection. It can be useful for testing method security, but does not replace opaque token integration tests.

### 33.2. HTTP integration tests with a mock AS are needed

A mock server (WireMock/MockWebServer or equivalent) runs a test-only introspection endpoint:

```text
Test request:
    GET /api/tasks/me
    Authorization: Bearer synthetic-token-T

Mock AS:
    POST /oauth2/introspect
    HTTP 200 {"active":false}

Expectation:
    API rejects request
    Controller is not called
    AS introspection request was made with RS credentials
    No raw token appears in application logs
```

### 33.3. Do not use production tokens in tests

Use synthetic tokens meaningful only in the test environment, do not commit production AS secrets, and do not put real raw bearer tokens into CI logs.

## 34. Unit tests for the `OpaqueTokenIntrospector` decorator

Test the wrapper defined in section 13 with a mocked delegate:

### 34.1. Delegate throws invalid

```text
Given:
    delegate.introspect(T) throws token-invalid exception

When:
    decoratingIntrospector.introspect(T)

Then:
    no principal is returned
    exception is propagated or mapped to invalid-token failure
    metrics report inactive/rejected
    raw T is never logged
```

### 34.2. Delegate throws AS outage

```text
Given:
    delegate.introspect(T) throws network/protocol introspection exception

When:
    decoratingIntrospector.introspect(T)

Then:
    no principal is returned
    no fallback authenticated principal is created
    metrics classify dependency/protocol failure
    HTTP error policy is tested separately
```

### 34.3. Delegate active but wrong audience

```text
Given:
    principal aud="https://billing-api.example.com"
    expected aud="https://tasks-api.example.com"

Then:
    introspector rejects principal
    no Tasks-scoped authenticated principal is established
```

### 34.4. Delegate active, correct audience

```text
Given:
    principal aud="https://tasks-api.example.com"
    scope="tasks:read"

Then:
    principal may be returned to Spring AuthenticationProvider
    downstream route and object authorization still run
```

### 34.5. Null, malformed metadata

A null/wrong-type `aud` field must not be treated as a default match. If issuer/token type/exp are required per contract, testing null/wrong type/invalid values must also reject.

## 35. Integration test suite for the HTTP introspection endpoint

A test suite can set up an AS stub returning each case:

| Case | AS response | Expectation at RS |
|---|---|---|
| INACTIVE | HTTP 200, `{"active":false}` | Deny, typically 401. |
| ACTIVE | HTTP 200, `active=true`, right aud/scope | Can allow after policy. |
| WRONG_AUD | HTTP 200, active true, aud Billing | Deny at Tasks. |
| WRONG_SCOPE | HTTP 200, active true, insufficient scope | 403. |
| MISSING_ACTIVE | HTTP 200, missing `active` | Deny, schema failure. |
| STRING_ACTIVE | HTTP 200, `"active":"true"` | Deny if strict schema. |
| HTTP_401_CALLER | AS 401 due to RS credential | Fail closed, dependency caller-auth error. |
| HTTP_403_CALLER | AS 403 because RS not allowed | Fail closed, no token-state claim. |
| HTTP_500 | AS 500 | Fail closed; status per explicit mapping. |
| TIMEOUT | AS slow beyond timeout | Fail closed; do not negative-cache as inactive. |
| TLS_FAILURE | Untrusted certificate/hostname | Fail closed; do not disable verification. |
| HTML_502 | Gateway returns HTML 502 | Fail closed; protocol/dependency error. |
| AS_RECOVERS | AS times out then active true after recovery | Not negative-cached from timeout error. |
| REVOKED | AS active true then false after revoke commit | RS denies within propagation SLO. |

Must verify **RS HTTP status code**, **presence/absence of controller side effects**, **AS request count**, **caller authentication**, **cache behavior**, and **no raw token leakage**.

## 36. Full test matrix: 64 inactive token scenarios

| # | Input / scenario | Result to verify |
|---|---|---|
| 1 | Missing Authorization header on protected API. | 401/appropriate challenge, controller does not run. |
| 2 | Empty Bearer header. | Reject malformed/invalid token. |
| 3 | Bearer header with random token. | Introspection inactive or parser rejects, do not permit. |
| 4 | AS returns HTTP 200 `active=false` Boolean. | 401 invalid token per contract. |
| 5 | AS returns HTTP 200 `active=true` Boolean + valid metadata. | Passes token validation, continues authz. |
| 6 | HTTP 200 with string `active="false"`. | Do not treat as valid Boolean. |
| 7 | HTTP 200 with string `active="true"`. | Do not treat as verified true if schema is strict. |
| 8 | HTTP 200 with `active=0`. | Reject malformed. |
| 9 | HTTP 200 missing `active`. | Reject/malformed, do not default to true. |
| 10 | HTTP 200 with `active=null`. | Reject/malformed. |
| 11 | HTTP 200 with JSON array instead of object. | Reject invalid introspection schema. |
| 12 | HTTP 200 with invalid content type/body. | Fail closed, log safe protocol class. |
| 13 | HTTP 200 returning HTML login page. | Do not create authenticated principal. |
| 14 | HTTP 200 active false, AS has secret reason revoked. | RS only reports invalid token, does not leak reason. |
| 15 | HTTP 200 active false due to expired. | RS rejects, does not guess revoked. |
| 16 | HTTP 200 active false due to unknown token. | RS rejects, does not disclose token existence. |
| 17 | HTTP 200 active false because caller lacks token permission. | RS rejects, does not demand out-of-scope profile. |
| 18 | AS HTTP 401 due to wrong RS client secret. | Dependency caller-auth failure, fail closed. |
| 19 | AS HTTP 403 due to missing RS permission. | Fail closed, do not treat invalid bearer credential as verified. |
| 20 | AS HTTP 500. | Fail closed; dependency error metric. |
| 21 | AS HTTP 502/503 from proxy. | Fail closed; classify unavailable. |
| 22 | AS connection refused. | Fail closed; do not auto-discover attacker AS. |
| 23 | AS timeout. | Fail closed or still-valid verified cache per policy. |
| 24 | AS TLS cert invalid. | Fail closed; do not trust-all. |
| 25 | AS hostname mismatch. | Fail closed; do not disable hostname verification. |
| 26 | AS endpoint dynamically specified by Client. | Do not accept/do not send raw token to arbitrary host. |
| 27 | AS returns active true but aud Billing. | Tasks rejects wrong audience. |
| 28 | AS returns active true but aud null when contract requires aud. | Reject or require other explicit trusted binding. |
| 29 | aud is an array containing exact Tasks. | Exact match per multi-aud policy. |
| 30 | aud has fake URL prefix `.attacker.test`. | Reject, do not use startsWith. |
| 31 | AS active true but wrong issuer. | Reject per issuer/trust policy. |
| 32 | AS active true but token type refresh. | Reject at RS. |
| 33 | JWT ID token sent to opaque RS. | Do not accept merely due to form/active being insufficient. |
| 34 | AS active true, scope lacks `tasks:delete`. | DELETE 403. |
| 35 | Scope `tasks:read-all`, required `tasks:read`. | Do not substring-match. |
| 36 | Correct scope, object belongs to another user. | Business authorization deny. |
| 37 | Correct scope, different tenant. | Object/tenant authorization deny. |
| 38 | Token expired but RS cache has fake valid active. | Reject due to `exp`. |
| 39 | AS revokes T, RS positive cache. | Measure revoke propagation SLO. |
| 40 | Negative cache stores AS `active=false` short-term. | Do not permit, TTL/cardinality valid. |
| 41 | Timeout mapped by code to `active=false` in cache. | Test must fail; distinguish dependency. |
| 42 | Negative cache receives millions of random tokens. | Bounded size/rate limit, no DoS. |
| 43 | Positive cache entry TTL expires, AS times out. | Do not use stale entry to grant permissions. |
| 44 | Cache invalidated then stale write active true occurs. | Version/tombstone prevents resurrection. |
| 45 | AS DB replica stale after revoke. | Convergence/authoritative consistency meets SLO. |
| 46 | AS returns false right after issuance because replica has not seen token. | RS denies per current state, AS consistency bug tracked. |
| 47 | Wrong issuer token hits same cache key. | Cache partition prevents metadata mixing. |
| 48 | Tasks cached metadata used by Billing. | Recipient/audience isolation, reject. |
| 49 | Same Bearer token used for multiple valid GETs. | Do not automatically treat as malicious replay. |
| 50 | Consumed refresh token retried by Client. | AS handles reuse; RS does not accept refresh tokens. |
| 51 | AS caller secret rotated mid-request. | Do not fail open; alert caller auth failure. |
| 52 | AS health outage, staff temporarily enables permitAll. | Deployment/security test blocks bypass. |
| 53 | Proxy strips Authorization header. | API denies, do not read token from URL query to fix. |
| 54 | Token sent via query `?access_token=...`. | Do not enable query transport fallback arbitrarily. |
| 55 | Gateway spoofed `X-Verified-Subject`. | Backend trusts only trusted context, not client headers. |
| 56 | Client refreshes infinitely after 401. | Client single-flight/limited retry. |
| 57 | Client refreshes after 403. | Does not escalate scope, no refresh storm. |
| 58 | Client refresh storm when RS returns 503. | Backoff/dependency error handling. |
| 59 | Public endpoint receives invalid Bearer header. | Test exact filter-chain behavior, do not assume permit. |
| 60 | New route does not match security chain. | Fallback/default-deny blocks. |
| 61 | Mock `opaqueToken()` test passes while real AS inactive fails. | Integration test catches the bug. |
| 62 | Application log records raw `Authorization`. | Redaction test fails until fixed. |
| 63 | Introspection response contains unnecessary email/PII. | Do not return/log/retain excessively. |
| 64 | Synthetic e2e issue → active → revoke → inactive. | RS denies properly, SLO measurable across all nodes. |

### 36.1. Test layering

- **Unit test:** decorator propagates invalid/infra exceptions, does not grant fake principals.
- **Web security test:** matcher/order, `hasAuthority`, 401/403, object policy.
- **Integration test:** real Spring calls mock AS, handles `active=false`/timeout/401/schema failures.
- **E2E test:** AS token issuance → RS accepted → revoke → RS rejected within SLO; checks multi-region/cache.
- **Security/observability test:** logs contain no raw tokens, secrets, or unnecessary PII.

### 36.2. Which test outcomes should not be lumped together?

`active=false` is a token state signal; `wrong_audience` is resource policy; `AS_401` is RS credential/config; `timeout` is dependency; `insufficient_scope` is authorization. If metrics/alerts lump everything into “401 token revoked”, operations will struggle to find the root cause.

## 37. Case study A — Access token expired, Client retries wrongly

### 37.1. Context

Mobile Client stores opaque access token T. After expiry, the app concurrently calls 20 endpoints.

### 37.2. Symptom

AS returns `active=false`. RS returns 401 for protected routes. Mobile app retries with the same T 5 times per request, creating an introspection spike.

### 37.3. Root cause

Client does not check/token refresh coordinator is broken; `401` is handled by retrying without changing the token.

### 37.4. Fix

- RS still rejects inactive; does not grant arbitrary grace.
- Client coordinates single-flight refresh with a retry budget.
- If refresh token is expired/revoked, reauthorization.
- Rate-limit abusive retries and use a bounded negative cache if appropriate.
- Monitoring distinguishes inactive spikes from AS timeouts.

### 37.5. Lesson

**An inactive token does not need to be made "valid again" at RS** to fix a Client bug. Fix the token lifecycle in the right role.

## 38. Case study B — RS introspection client secret invalidated

### 38.1. Context

AS rotates the secret for `tasks-rs`, but RS pods have not reloaded config yet.

### 38.2. Symptom

AS returns HTTP 401 for all `POST /introspect`. Protected APIs fail verification en masse.

### 38.3. Investigation mistake

The team's dashboard only counts `invalid_token_total` and concludes “all user tokens were revoked”.

### 38.4. Correct handling

- Distinguish **AS HTTP 401 caller auth** from **RS HTTP 401 invalid token**.
- Verify config source/provenance and roll out the secret properly.
- RS continues failing closed, no `permitAll`.
- Perform synthetic introspection tests and measure recovery.
- Do not log Basic auth secrets or raw bearer tokens.

### 38.5. Lesson

An `active=false` response **never occurred**; the error is in **RS identity when calling introspection**, so remediation is completely different from token revocation.

## 39. Case study C — Wrong audience, token still active

### 39.1. Context

AS issues token T with:

```json
{
  "active": true,
  "aud": "https://billing-api.example.com",
  "scope": "billing:read"
}
```

Attacker sends T to Tasks RS.

### 39.2. Vulnerability

Tasks RS configures `authenticated()` and `active=true`, without checking audience. If route authorization is missing or policy is wrong, a Billing token can be used against the wrong intended resource.

### 39.3. Correct handling

Add **exact audience validation** in the verified introspector/authorization policy. Spring's default `OpaqueTokenIntrospector` should not be assumed to always automatically enforce expected audience for every resource. Check multi-audience per contract.

### 39.4. Lesson

**Token active at AS** and **token permitted at the current RS** are two different conditions.

## 40. Case study D — AS outage cached as inactive

### 40.1. Context

A custom introspector has code:

```text
catch every network error:
    negativeCache.put(T, "inactive", ttl=15min)
    throw invalid_token
```

AS outage lasts 30 seconds. After AS recovers, RS continues rejecting many valid tokens for 15 minutes.

### 40.2. Consequences

- Error UX lasts longer than the actual outage.
- Monitoring falsely reports revoked tokens.
- Clients try to refresh/re-login, increasing AS load.
- Some operators may be tempted to disable auth to recover.

### 40.3. Fix

Cache confirmed `active=false` with a bounded TTL; **do not cache dependency errors as inactive**. Have timeouts, circuit breakers, alerts, and explicit 503 mapping if required by contract. Fail closed during outages, but do not fabricate token state.

## 41. Case study E — Token revocation and stale positive cache

### 41.1. Context

Token is compromised; admin revokes at 10:00:04. RS has cached `active=true` until 10:00:12 and the invalidation event is delayed.

### 41.2. Consequences

The stolen bearer token can be accepted by RS after AS commit, within the TTL/propagation window.

### 41.3. Assessment

If the revocation SLO commits to 5 seconds, the system violates it when RS still accepts the token after 10:00:09. It is not enough to say “AS already recorded revoked” without measuring RS decisions.

### 41.4. Fix

Bounded TTL, versioned/tombstoned event invalidation, AS authoritative consistency, and integration/load tests measuring **commit → deny** across RS nodes/regions. For highly sensitive actions, an online check may be needed rather than a long cache.

## 42. Runbook: sudden spike in `401 invalid_token`

### Step 1 — Determine the true outcome

Is RS receiving AS `HTTP 200 {"active":false}`, or is it seeing 401 due to dependency authentication? Do not conclude from the HTTP status returned to the Client alone.

### Step 2 — Classify error groups

- Inactive confirmed.
- Malformed token/response.
- Wrong audience/issuer/type.
- Missing scope/object authorization.
- AS caller-auth failures.
- Timeout/TLS/5xx.

### Step 3 — Review recent changes

- AS deploy/revocation policy.
- RS introspection URI/secret rotation.
- New ConfigData/profile/env overrides.
- TTL/cache invalidation configuration.
- Time drift/replication/network changes.
- Client token storage/refresh regression.

### Step 4 — Preserve fail-closed protection

Do not disable Spring Security, do not switch to `permitAll`, do not bypass introspection on token cache misses. Use incident traffic controls, backoff, and rollout/rollback per procedure.

### Step 5 — Check authoritative AS state

Authorized security operators inspect the token/grant via **secure admin tooling**, correlation ID, or protected HMAC fingerprint, without putting raw tokens in tickets.

### Step 6 — Run synthetic probes

Use test tokens in an authorized environment/tenant to verify active=true, active=false, wrong aud, and AS outage. Do not use production bearer tokens in public monitoring.

### Step 7 — Check AS caller identity

If AS returns 401/403, verify RS Client ID/secret/certificate, truststore, permissions, and rotation history.

### Step 8 — Check cache/replication

Compare DB commit/revoke timestamp, AS cache, RS cache TTL, region, and invalidation events. Evaluate SLO.

### Step 9 — Recover

Fix root cause by role: Client refresh bug, AS state, secret injection, network/TLS, audience policy, or cache consistency. Do not “resurrect” revoked tokens to fix UX.

### Step 10 — Postmortem

Document impact, detection gaps, false-positive caches, privacy/exposure, decision timeline, tests to add, and an owner for each remediation.

## 43. Code review checklist specific to inactive tokens

1. Does the AS introspection response check `active` with the exact Boolean type?
2. Does `active=false` cause the introspector to reject without returning a principal?
3. Is HTTP 200 inactive distinguished from AS HTTP 401/403/5xx/timeout?
4. Is anyone catching all exceptions and returning a default authenticated principal?
5. Does any code return `null`/empty principal for invalid tokens?
6. Are malformed JSON/content types handled fail closed?
7. Is the AS introspection URI a fixed trusted HTTPS endpoint?
8. Are RS caller credentials protected/rotated properly?
9. Does custom SecurityFilterChain enable `oauth2ResourceServer().opaqueToken()` for the right API routes?
10. Are there fallback deny or matcher coverage tests?
11. Does public error display disclose the token owner or revocation reason?
12. Do `401`, `403`, and dependency errors have a consistent contract?
13. Are active tokens checked for exact expected audience?
14. Are there issuer/trust domain binding and token type policies?
15. Are expiry/`nbf`/lifetime checked per contract and not extended by cache?
16. Do sender-bound tokens have proof/mTLS cert verification when required?
17. Does scope authority mapping use `SCOPE_` and exact matching?
18. Does domain object/tenant authorization still run?
19. Does positive cache have TTL/issuer/recipient partitioning and invalidate per revoke SLO?
20. Does negative cache store only **confirmed inactive**, not outages as inactive?
21. Does negative cache have size limits, rate limiting, and no raw token keys?
22. Can multi-node/replica AS temporarily return false right after issuance?
23. Can stale positive reads overwrite revoke tombstones?
24. Do metrics separate `inactive` from `caller_auth_error`/`dependency_error`?
25. Do logs/traces contain raw Bearer tokens, Basic credentials, or PII?
26. Are MockMvc tests supplemented with HTTP mock-AS integration tests?
27. Are there E2E tests checking issue → active → revoke → inactive per SLO?
28. Does the Client have single-flight refresh/backoff to avoid retry storms?
29. Are public health routes explicitly tested for auth behavior when accompanied by an invalid token?
30. Is every assumption about Spring version APIs/classes verified against the locked dependency version?

## 44. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| “Introspection returning HTTP 200 means the token is valid.” | Must check JSON `active`; HTTP 200 can contain `active=false`. |
| “`active=false` always means the token was revoked by an admin.” | It could be expired, unknown, wrong type, invalid grant, or undisclosed state. |
| “AS timeout means the token is inactive.” | There is no evidence of token state; it is a verification/dependency failure. |
| “AS HTTP 401 means the user token is invalid.” | It may be RS introspection Client authentication failing. |
| “Spring `OpaqueTokenIntrospector` returns null for inactive.” | Success contract returns principal; invalid must fail, do not assume null is a safe default. |
| “Catching exceptions and granting an anonymous principal is good for UX.” | If protected routes still let it pass, it is a fail-open vulnerability. |
| “Opaque tokens cannot be stolen because claims cannot be read.” | Bearer opaque tokens can still be reused if the raw token leaks. |
| “An active token allows every resource.” | Still subject to issuer, audience, scope, token type, expiration, and object policy. |
| “Wrong audience means AS token is inactive.” | The token can be active at AS yet invalid for the current RS. |
| “Insufficient scope should be 401 invalid_token.” | An active token lacking scope is typically 403 insufficient_scope. |
| “Every 401 requires refreshing the token.” | It may be wrong audience/issuer/Client config; a refresh loop can cause an outage. |
| “On 403, just refresh to get a higher scope.” | Refreshing the same grant does not auto-escalate permissions; proper authorization policy is needed. |
| “Negative-cache all introspection errors.” | Only negative-cache authoritative inactive if policy allows; an outage is not inactive. |
| “No TTL is needed for negative cache.” | Can prolong false negatives or cause memory DoS. |
| “AS revocation is instant for all RSs.” | RS/AS caches and replication have staleness; SLO must be measured. |
| “A positive cache entry before revocation stays valid forever.” | Only valid within TTL/consistency policy; do not extend past expiration. |
| “Just deleting the cache key is enough.” | In-flight stale writes can overwrite active true, requiring version/tombstone. |
| “API Gateway checks the token so the backend trusts any verified header.” | The backend needs a trusted channel and header sanitization. |
| “MockMvc's `opaqueToken()` tests real introspection.” | It is a test helper simulating authentication; separate HTTP tests with mock AS are needed. |
| “Using `@WithMockUser` proves the Bearer resolver runs.” | No; it bypasses Bearer transport and AS integration. |
| “Logging raw tokens helps debugging.” | It is a credential; use request ID/outcome/authorized HMAC fingerprint. |
| “When AS fails, disable TLS verification for speed.” | Breaks the trust channel and can cause token exfiltration. |
| “Invalid token public responses can state the owner's email.” | No; avoid metadata/token-existence leaks. |

## 45. Self-check questions

**1.** AS returns HTTP 200 with `{"active":false}`. Can RS create an authenticated principal?  
**Answer:** No. HTTP 200 is the success of the introspection request, while the token is rejected by AS.

**2.** Can you conclude a token was revoked solely from `active=false`?  
**Answer:** No. The token may be expired, unknown, wrong type, invalid grant, or AS restricts disclosure to the caller.

**3.** AS returns HTTP 401 because RS's introspection client secret is wrong. Is the bearer token inactive?  
**Answer:** Unverified; this is an RS caller authentication error toward AS and must fail closed.

**4.** AS times out, and RS has no valid positive cache. What should be done?  
**Answer:** Fail closed, return an appropriate service error per contract, and do not fabricate a conclusion that the token is revoked.

**5.** Is JSON `{"active":"true"}` sufficient for authentication?  
**Answer:** No. `active` must follow the Boolean schema; a wrong-type response is a protocol failure.

**6.** What risk arises if `OpaqueTokenIntrospector` returns a principal for an inactive token?  
**Answer:** Authentication bypass; invalid tokens can be placed into the security context as authenticated.

**7.** An active token with the right scope but Billing audience is sent to Tasks. How to handle?  
**Answer:** Tasks rejects due to wrong audience; being active at AS does not grant cross-resource permissions.

**8.** An active token with right audience and scope `tasks:read` calls DELETE. What status is typically returned?  
**Answer:** 403 `insufficient_scope`, do not arbitrarily mark the token inactive.

**9.** Is a Bearer token used 15 times in 5 minutes always a malicious replay?  
**Answer:** No. Bearer access tokens can be validly used multiple times within their lifetime.

**10.** What should a positive cache for active tokens be bounded by?  
**Answer:** Remaining expiration, cache policy, and revocation staleness SLO; add invalidation/versioning when appropriate.

**11.** Can AS timeouts be negative-cached as inactive?  
**Answer:** No. Timeout is a verification error, not an authoritative negative token result.

**12.** Why does a negative cache need bounded cardinality?  
**Answer:** Attackers can send huge numbers of fake tokens, exhausting memory/Redis.

**13.** AS revokes, and RS still has an active cache for 5 seconds. Is the system definitely broken?  
**Answer:** Depends on the revoke SLO/policy; must be measured in practice and TTL/invalidation reduced if violating requirements.

**14.** Why is only calling `DEL` on cache at revocation time insufficient?  
**Answer:** In-flight old introspection/reads can write back active=true; version/tombstone/CAS or equivalent measures are needed.

**15.** Is Tasks RS's `401` the same as the AS introspection endpoint's `401`?  
**Answer:** No. Tasks 401 is the response to the OAuth Client; AS 401 may be an RS authentication failure when calling introspection.

**16.** Should raw tokens be sent to an introspection URL specified by the request?  
**Answer:** No. That is a token exfiltration/SSRF risk; trusted AS configuration must be used.

**17.** Does a passing `opaqueToken()` unit test returning HTTP 200 prove the server handles `active=false` properly?  
**Answer:** No; an integration test with a mock AS returning active=false and sending a raw Bearer token is needed.

**18.** When a Client encounters 401 due to an expired token, should it retry infinitely with the same token?  
**Answer:** No; the Client needs to refresh/reauthorize per grant and limit retries, avoiding refresh rotation races.

**19.** If a Client encounters 503 introspection outage, should it refresh tokens hundreds of times?  
**Answer:** No. It must back off, respect retry budgets, and distinguish dependency outages from invalid tokens.

**20.** Can `token.substring(0,8)` be printed to logs for debugging?  
**Answer:** Avoid printing any raw token segment without a reviewed security rationale; use a protected fingerprint or request ID.

**21.** Can RS use Client ID as user ID for object permission checks?  
**Answer:** No. `client_id` is OAuth Client metadata; the subject may be a user/service depending on grant, requiring domain identity mapping.

**22.** Does `active=false` cause AS to delete the token record immediately?  
**Answer:** Not necessarily. AS may need revoked/consumed tombstones and audits to prevent replay/restore; retention is a separate policy.

**23.** Why must protected routes not fall back to anonymous when introspection fails?  
**Answer:** Because the token has not been verified, allowing anonymous access would be fail-open; public routes must be defined separately by security policy.

**24.** If a response returns `active=true` but `exp` has passed, should RS accept it?  
**Answer:** Not under a contract requiring expiration; this is an inconsistency, RS must not extend tokens past expiry and AS behavior should be investigated.

**25.** What is the most important thing when designing inactive token handling in Spring Security?  
**Answer:** **Deny accurately when AS confirms inactive, classify separately from verification errors, never create a principal on any failure, check audience/scope/object policy, and ensure cache/revocation cannot grant permissions again to expired/revoked tokens.**

## 46. Hands-on exercises

### 46.1. Exercise A — AS returns inactive

Set up a Spring Boot RS with `application.yml` opaque resource server. Use a mock AS:

```text
POST /oauth2/introspect -> HTTP 200 {"active":false}
```

Send a Bearer test token to `GET /api/tasks/me`. Assert the controller does not run and the API returns 401 per contract.

### 46.2. Exercise B — Switch from inactive to dependency error

Switch mock AS from `active=false` to HTTP 500, timeout, HTTP 401 caller authentication. Assert the request is still rejected but the telemetry outcome **differs** from `INACTIVE_TOKEN`.

### 46.3. Exercise C — Audience and scope

Have AS return `active=true` with aud Billing/scope Tasks. Tasks RS must reject aud. Then with aud Tasks but missing `tasks:read`, the GET route returns 403. Demonstrate two separate authorization layers.

### 46.4. Exercise D — Proper caching

Create a cache decorator with bounded TTL, protected key digest, and recipient partition. Test that the negative cache only stores confirmed `active=false`, while timeouts do not become negative token state.

### 46.5. Exercise E — Revocation SLO

Issue a synthetic token, call RS to cache `active=true`, revoke at AS, and measure when RS denies across multiple nodes. Test a stale in-flight write occurring after invalidation; verify version/tombstone/epoch handles it properly.

### 46.6. Exercise F — Client retry

Create a simulated Client with 20 concurrent GET calls and an expired access token. Implement single-flight refresh and a retry budget; ensure only one refresh occurs instead of 20 concurrent requests and no infinite loops.

## 47. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` field, token info, AS caller authorization, and disclosure considerations.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `Authorization: Bearer`, HTTP `401/403`, `invalid_token`, and `insufficient_scope`.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/Client/RS roles, grants, access/refresh tokens, and Client authentication.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and impact on related tokens/grants.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): secure practices for Bearer/refresh tokens, sender constraints, token leakage/threat mitigation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource scoping to help prevent token substitution.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-bound access/refresh tokens, proof validation, and replay protection.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS sender binding/client authentication.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT resource-server validation compared with opaque/introspection.
- [Spring Security Reference — Servlet OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, principals, scopes, and custom introspection.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `FilterChainProxy`/`SecurityFilterChain` and authentication flow.
- [Spring Security Reference — Bearer Token Authentication](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): Bearer token transport/extraction.
- [Spring Security Reference — Servlet Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): MockMvc testing and OAuth2 resource server tests.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): Resource Server auto-configuration and integration by Boot version.

**Conclusion:** **Handling inactive tokens** in `OpaqueTokenIntrospector` is not about turning every error into a Boolean `false`. When AS returns **HTTP 200 with `active=false`**, RS must **reject token authentication and not create an authenticated principal**. When AS times out, returns HTTP 5xx, caller credentials are wrong, or the response does not match the schema, RS must also **not grant permissions**, yet must classify it as a **verification/dependency failure** to avoid falsely concluding the token was revoked and avoid corrupting caches. Only with **still-valid verified evidence**, matching issuer/audience/token type/expiry, and sufficient scope/object/tenant permissions may the request proceed. Combine **fail closed, safe logging, properly bounded positive/negative caches, revocation SLO, integration tests with mock AS, and bounded Client 401/403/503 handling** to protect opaque access tokens throughout their lifecycle.