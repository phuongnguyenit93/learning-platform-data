# Invalid Authentication Schemes

## Learning objectives

After the **"Invalid Authentication Schemes"** lesson in the **"Bearer token filter"** chapter, you will be able to:

- Explain the structure of the **HTTP Authorization header** consisting of an **authentication scheme** and **credentials**, specifically the **Bearer** scheme per RFC 6750.
- Distinguish a request **missing a Bearer credential**, a request **using a different scheme**, a **malformed Bearer header**, and an **opaque token confirmed inactive by the Authorization Server (AS)**.
- Understand why `Authorization: Basic ...`, `Digest ...`, `Negotiate ...`, or `DPoP ...` **are not valid Bearer tokens simply because they contain a token-like string**.
- Know that HTTP scheme names are **case-insensitive** but **similar-looking names must not be accepted automatically** such as `Bear`, `BearerX`, or ignoring invalid whitespace.
- Explain the roles of **BearerTokenAuthenticationFilter**, **BearerTokenResolver**, **DefaultBearerTokenResolver**, **AuthenticationManager**, and **OpaqueTokenIntrospector** in Spring Security Resource Server.
- Design a **Bearer-only** API that does not unintentionally fall back to Basic/cookies/sessions or another credential type; separate filter chains when multiple authentication mechanisms are required.
- Classify **401 + WWW-Authenticate: Bearer**, **400 invalid_request**, **401 invalid_token**, **403 insufficient_scope**, and **unverifiable** AS introspection errors.
- Point out the risks of tokens in URLs/queries/bodies, multiple Authorization headers, header normalization, proxies, and gateway bypasses.
- Write **MockMvc** and **AS stub** integration tests confirming wrong schemes are rejected **before introspection**, while valid Bearers continue to be checked for active, audience, scope, and object permissions.
- Build a test matrix, security checklist, incident runbook, and understand compatibility limits across Spring Security versions.

> **Scope:** Examples describe HTTP OAuth 2.0 Bearer tokens per **RFC 6750**, opaque access tokens per **RFC 7662**, and **Spring Boot 3.x / Spring Security 6.x** at an illustrative DSL level. How `DefaultBearerTokenResolver`, `BearerTokenAuthenticationFilter`, and entry points interpret malformed headers may vary by **version, configuration, and filter chain**; test your project's runtime behavior. All tokens/secrets/hostnames in this lesson are **dummy placeholders**; do not use real credentials.

## 1. What is an authentication scheme?

In HTTP, a Client typically presents credentials via a header:

~~~http
Authorization: Bearer <OPAQUE_ACCESS_TOKEN_GIA_LAP>
~~~

Here:

- **Authorization** is the standard HTTP header name.
- **Bearer** is the **authentication scheme**: describing how the Resource Server (RS) should interpret the credential that follows.
- **<OPAQUE_ACCESS_TOKEN_GIA_LAP>** is the credential; when using OAuth 2.0 opaque tokens, this is usually an **unguessable reference/handle string**.
- **RS** is the protected API, e.g., `orders-api`.
- **AS** is the Authorization Server that issued the token, typically managing lifetime, scope, audience, and revocation state.

**Invalid authentication scheme** occurs when a Client sends a header using a scheme not accepted by the endpoint, for example:

~~~http
Authorization: Basic dXNlcjp0ZXN0
~~~

In this example, the RS requires a **Bearer token**, but the Client presents **Basic credentials**. Even though the trailing part looks like Base64, it is **not a Bearer access token**.

### 1.1. Concepts easily confused

| Situation | Example | Actual issue |
|---|---|---|
| No Authorization sent | No header | Missing credential for protected endpoint. |
| **Wrong scheme** | `Authorization: Basic ...` | No Bearer credential presented via the required method. |
| Misspelled scheme | `Authorization: Bear ...` | Not the Bearer scheme name. |
| **Malformed Bearer** | `Authorization: Bearer` or `Bearer a b` | Client tried to use Bearer, but header/token syntax is wrong. |
| Valid Bearer syntax, inactive token | `Authorization: Bearer abc123` | String looks right, yet AS returns `active:false`. |
| Active Bearer, wrong audience | Token for `payments-api` sent to `orders-api` | Token invalid **for the current RS**. |
| Active Bearer, missing scope | Token has `orders:read`, endpoint requires `orders:cancel` | Insufficient endpoint permissions. |
| AS timeout or introspection credential error | RS fails to call AS | **Unverifiable**, distinct from an inactive token. |

**Token string format and scheme are two different layers.** Do not strip the scheme to "salvage" the credential part and try introspecting it.

### 1.2. Why is an invalid scheme not merely a formatting error?

The scheme is **part of the authentication contract** between Client and RS. Ignoring the scheme can lead to:

1. Accepting a **Basic password** as a Bearer token, causing unpredictable behavior.
2. Accepting requests via **HTTP Basic/session cookie** even though the API is designed as **Bearer-only**.
3. Bypassing **DPoP sender proof**, turning a proof-of-possession mechanism into an unbound Bearer token.
4. Sending the wrong credential type to the introspection endpoint, needlessly exposing data.
5. Creating **authentication confusion** when gateways, proxies, and backends interpret headers differently.
6. Creating unclear 401 branches that trigger Clients to refresh tokens or retry infinitely.

**Rule:** The API must accept **the exact authentication scheme published for that route**, and still verify the token/authorization in subsequent steps.

## 2. Bearer syntax per HTTP and OAuth 2.0

RFC 6750 specifies how to transmit a Bearer token, most commonly:

~~~http
Authorization: Bearer mF_9.B5f-4.1JqM
~~~

Conceptual form:

~~~text
Authorization: <auth-scheme> <credentials>
Authorization: Bearer <b64token>
~~~

### 2.1. Case-insensitive scheme

Per HTTP authentication scheme rules, scheme names are **case-insensitive**. The examples below all denote Bearer regarding the **scheme name**:

~~~http
Authorization: Bearer AbC123
Authorization: bearer AbC123
Authorization: BEARER AbC123
Authorization: BeArEr AbC123
~~~

**Do not** reject solely because the letter `b` is lowercase if syntax and token are valid. Separate two concerns: **casing of the scheme** and **casing of the token string**.

- `Bearer` and `bearer` are the same scheme.
- **Opaque token strings** are typically **case-sensitive**; `AbC123` and `abc123` must not be treated as the same token.
- Do not lowercase tokens, and do not arbitrarily trim/normalize tokens after extraction if doing so alters the credential.

### 2.2. Bearer token syntax

RFC 6750 describes the credential via `b64token`: letters, digits, and `-`, `.`, `_`, `~`, `+`, `/`, optionally ending with `=` per the grammar. That is **not** a requirement that the string **must Base64-decode** or **must be a JWT**.

Examples of syntactically conforming shapes:

~~~text
abc123
opq_Ns9lU7yv2.h
AbC+/8_~.5==
~~~

That **does not prove** the token was issued by the AS, is active, has the right audience, or has sufficient scope.

### 2.3. Whitespace and header parsing

Per RFC 6750, the scheme is followed by separating whitespace and then the credential. However, **specific parsers may be stricter regarding the count/characters of whitespace**. Do not write on your own:

~~~text
header.replace("Bearer", "").trim()
~~~

because this operation can:

- Accept `BearerXYZ` as Bearer.
- Strip the string "Bearer" in a non-scheme position.
- Silently accept tabs/commas outside the contract.
- Alter the token string.
- Cause behavior differences across gateways, RSs, and tests.

**Use a framework-tested BearerTokenResolver**, and create tests for edge cases if integrating unusual proxies/clients.

### 2.4. Do not assume tokens have JWT format

An opaque token can contain dots, and a JWT can be used as an access token per the AS–RS contract. **The Bearer scheme only states the token presentation method**, not whether the token is opaque or a JWT.

In Spring Security:

- `oauth2ResourceServer(...opaqueToken(...))` typically forwards the Bearer token to `OpaqueTokenIntrospector`.
- `oauth2ResourceServer(...jwt(...))` typically forwards the Bearer token to `JwtDecoder`.
- Both paths still use **BearerTokenAuthenticationFilter** to extract the token.
- Do not choose the verification method merely by counting dots in the token.

## 3. Table of common schemes

| Authorization header | Interpretation | Bearer-only API |
|---|---|---|
| `Bearer abc123` | Bearer token. | Proceed to token extraction, introspection. |
| `bearer abc123` | Bearer token, case-insensitive scheme. | Proceed to verification. |
| `BEARER abc123` | Bearer token. | Proceed to verification. |
| `Basic dXNlcjpwYXNz` | HTTP Basic credentials. | **Not treated as Bearer**. |
| `Digest ...` | Digest authentication. | **Not treated as Bearer**. |
| `Negotiate ...` | SPNEGO/Kerberos-style authentication. | **Not treated as Bearer**. |
| `DPoP abc123` | DPoP scheme per sender-constrained profile. | **Not treated as Bearer**; requires DPoP-aware stack. |
| `ApiKey abc123` | Application-specific scheme if any. | **Not treated as Bearer**. |
| `Bearer` | Attempted Bearer but missing credential. | Reports authentication/syntax error per implementation. |
| `Bearer a b` | Contains internal whitespace invalid for b64token. | Do not introspect as a valid token. |
| `Bear abc123` | Scheme name is not Bearer. | Reject per Bearer-only policy. |
| `BearerX abc123` | Scheme name is not Bearer. | Disallowed; depending on parser may be treated as malformed Bearer-like. |

**Important note:** How Spring Security **precisely responds over HTTP** to unfamiliar schemes, headers looking like Bearer with bad syntax, or duplicate headers **depends on the resolver and other authentication filters**. Do not equate every row in the table with the same error code.

## 4. How does an invalid-scheme token flow through the Bearer filter?

In a Servlet-style Spring Security Resource Server, a typical processing model:

~~~mermaid
flowchart TD
    A["HTTP request tới API protected"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["BearerTokenResolver đọc request"]
    C --> D{"Bearer credential được nhận diện?"}
    D -->|"Không: thiếu/scheme khác"| E["Không tạo Bearer Authentication"]
    D -->|"Malformed/duplicate"| F["OAuth2AuthenticationException theo resolver"]
    D -->|"Có"| G["AuthenticationManager"]
    G --> H["OpaqueTokenIntrospector gửi token tới AS"]
    H --> I{"AS xác nhận active và policy?"}
    I -->|"Không"| J["Authentication thất bại"]
    I -->|"Có"| K["Tạo Authentication / authorities"]
    E --> L{"Route có yêu cầu authentication?"}
    L -->|"Có"| M["401 + Bearer challenge khi không có cơ chế khác"]
    L -->|"Không"| N["Route public theo policy"]
    F --> O["401/400 theo lỗi + entry point/config"]
    J --> O
    K --> P{"Đủ scope và quyền object?"}
    P -->|"Không"| Q["403/404 theo policy"]
    P -->|"Có"| R["Cho phép xử lý nghiệp vụ"]
~~~

The diagram intentionally separates:

- **Extraction:** Whether the request has a **Bearer credential valid in header form**.
- **Authentication/validation:** Whether the opaque token is confirmed by the AS and suitable for the RS.
- **Authorization:** Whether scope and resource permissions are sufficient.

### 4.1. If the scheme is Basic

A default `BearerTokenResolver` typically **does not treat Basic as Bearer**. Because there is no Bearer token to extract, there is **no reason to send the Basic credential portion to AS introspection as an opaque token**.

If the endpoint is configured to **only accept Bearer** and the route is protected, the request ultimately usually receives a **401 Bearer challenge**. However, if the same `SecurityFilterChain` enables HTTP Basic or session authentication, **another filter may handle Basic**. In that case the outcome may differ.

**Conclusion:** The Bearer resolver ignoring Basic **does not mean** the whole application blocks HTTP Basic. To be Bearer-only, configure **all authentication mechanisms** and test.

### 4.2. If the scheme is Bearer but the credential has the wrong shape

~~~http
Authorization: Bearer a b
~~~

The scheme name is right, yet the credential contains internal whitespace. The Bearer resolver can report a malformed token/header right at the extraction step, before calling the AS.

**Do not equate** this with `active:false`: the AS may never have been called; the error lies in the **HTTP request format**. Test the exact HTTP/WWW-Authenticate codes of the version in use.

### 4.3. If the header has valid shape but the token is invalid

~~~http
Authorization: Bearer syntacticallyFineButUnknown
~~~

The string may pass the resolver and be sent to the AS:

~~~json
{"active": false}
~~~

This is the case of an **inactive token per RFC 7662**, distinct from an unfamiliar scheme or malformed header. In a Bearer-only API, the response is typically **401 invalid_token**.

### 4.4. If the scheme is DPoP

Per **RFC 9449**, tokens sender-constrained with DPoP normally use **Authorization: DPoP <access-token>** paired with a DPoP proof header per profile. A Bearer-only resolver **does not turn DPoP into Bearer on its own**.

If the application needs DPoP, it must have **DPoP-aware authentication/validation** checking proof, signature, `htu`, `htm`, `ath`, `iat`, `jti`, and token binding. **Do not modify the resolver to accept the string after `DPoP` as an unproved Bearer token.**

## 5. Fundamental rules from RFC 6750 and RFC 9110

### 5.1. RFC 6750: three ways to present a Bearer token

RFC 6750 describes:

1. **Authorization header:** `Authorization: Bearer <token>` — preferred method.
2. **Form-encoded body parameter:** `access_token` — only under RFC-permitted conditions and with dedicated risks.
3. **URI query parameter:** `access_token` — **not recommended** due to URL/log/referrer/history leakage risks.

Clients **should not use multiple methods in a single request**. For production APIs, **accept only the Authorization header** unless there is an approved compatibility need with proper RFC protections implemented.

### 5.2. RFC 9110: authentication scheme is a case-insensitive token

HTTP authentication schemes are names distinct from credentials. Although multiple authentication methods may exist, **each route must explicitly define which schemes are accepted**.

Do not do:

~~~text
if request.headers["Authorization"] exists:
    authenticated = true
~~~

Nor do:

~~~text
value = request.headers["Authorization"]
token = value.substring(value.indexOf(" ") + 1)
return introspect(token) // Bỏ qua scheme hoàn toàn.
~~~

### 5.3. Scheme and token type are not identical

| Term | Example | Must not be confused with |
|---|---|---|
| Authentication scheme | Bearer, Basic, DPoP | Opaque/JWT format. |
| Access token format | Opaque handle, JWT (per AS contract) | HTTP scheme. |
| Token type/binding | Bearer, sender-constrained per profile | Audience or scope. |
| Audience | `orders-api` | HTTP scheme. |
| Scope | `orders:read` | Token format, object owner. |
| Token state | Active, revoked, expired | Whether the parser recognized the scheme. |

### 5.4. Preventing downgrades across mechanisms

If an API requires **DPoP-bound access tokens**, accepting the same token string under the Bearer scheme without **verifying the sender proof** is a dangerous downgrade.

If an API requires **mTLS-bound tokens**, the HTTP scheme may still be Bearer, yet the RS must check **binding against the actual Client certificate**. The Bearer scheme **does not prove on its own** that the token is not sender-constrained.

**Protecting per the right profile** means verifying scheme, token state, audience/scope, and sender proof if required.

## 6. HTTP responses when the scheme is wrong

There is **no single HTTP status for all invalid-scheme inputs**. The outcome depends on:

- Whether the request is missing a token or carrying an unrecognized credential.
- Whether the request attempted Bearer yet is malformed.
- Whether the route requires authentication or is public.
- Whether another filter chain supports another scheme.
- Whether the Bearer resolver allows form/query fallback.
- How the application's entry point and error handling are configured.

### 6.1. No Bearer credential: usually 401 and a Bearer challenge

For a Bearer-only protected API, request:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Basic dXNlcjpwYXNz
~~~

may be handled by the RS similarly to **no Bearer credential presented**:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

This is the **target behavior to test**, not a claim that every Spring Security configuration always emits identical headers/error bodies. RFC 6750 recommends **omitting `error`** when the client did not present appropriate authentication information.

### 6.2. Invalid Bearer token: 401 invalid_token

If a Bearer credential was extracted yet the AS confirms the token is inactive, expired, or revoked:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Do not state whether the token exists or whom it belongs to; overly specific error details can assist token probing.

### 6.3. Malformed request: invalid_request may apply

RFC 6750 defines `invalid_request` for requests missing required parameters, repeating parameters, using multiple token transmission methods, or otherwise malformed; **HTTP 400** is the recommended response for this error.

Conceptual example:

~~~http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
Cache-Control: no-store
~~~

**Do not assume** Spring Security will use HTTP 400 for every Bearer-like header with bad syntax. Some cases are classified by `DefaultBearerTokenResolver` as malformed Bearer tokens and may return **401 invalid_token** depending on version. Test the actual handler; design a consistent response contract for the Client.

### 6.4. Valid token yet insufficient permission: 403 insufficient_scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

This situation is **not an invalid token scheme**: Bearer was recognized, the token may be active, yet the endpoint requires an ungranted scope.

### 6.5. AS introspection unavailable: fail closed

If the RS extracted a Bearer token yet the AS returns **timeout/5xx/401 wrong caller credentials**, the RS **has no trustworthy verification result**. Do not treat it as `active:false`, and **do not grant access**.

**503 Service Unavailable** may be returned per API contract when no valid cached entry exists, requiring version-compatible Spring Security handler/exception classification. Do not let infrastructure errors trigger a Client refresh/relogin storm.

## 7. DefaultBearerTokenResolver in Spring Security

**`DefaultBearerTokenResolver`** is a common implementation of **`BearerTokenResolver`** for the Servlet stack.

### 7.1. Core responsibilities

The resolver receives `HttpServletRequest` and then:

1. Determines whether a Bearer credential is presented on an allowed channel.
2. Extracts the token string **without concluding it is active**.
3. If the header/token is malformed or the request uses an invalid token input channel, can throw `OAuth2AuthenticationException`.
4. If no Bearer credential is found, normally returns **null**; Authentication/Authorization layers decide whether credentials are required.

**The resolver does not call the AS**, nor does it check scope, audience, expiry, or revocation. Those belong in the introspector/validators and downstream policy.

### 7.2. Default behavior to understand by version

In common Spring Security 6.x releases:

- Authorization headers with the **Bearer** scheme are recognized case-insensitively.
- Headers using **another scheme** such as Basic are typically **not extracted as Bearer**, so the resolver may return null.
- Headers starting like Bearer whose credential syntax does not match can cause the resolver to **throw a malformed Bearer error**.
- **Form body** and **query parameter** channels are typically not enabled by default.
- Configuration setters control accepting form/query or header names, yet should not be enabled just to "fix" a Client sending the wrong scheme.

**Do not depend on an internal/regex detail when writing security policies.** When upgrading the framework or changing resolvers, test results on the **real filter**: foreign headers must not be able to yield a privileged Authentication.

### 7.3. More precisely: Basic is not introspected, yet may be handled by another filter

Suppose:

~~~text
SecurityFilterChain:
  oauth2ResourceServer().opaqueToken()
  httpBasic() cũng được bật
~~~

A Client sending `Authorization: Basic ...` may be processed by **BasicAuthenticationFilter**, not BearerTokenAuthenticationFilter. If the Basic credentials are valid and the route only requires `authenticated()`, the request may be permitted, even if the product intended Bearer-only.

**An invalid scheme in the Bearer resolver does not mean the request will be rejected globally if the application intentionally enables another scheme.** This is a **multi-authentication confusion** design flaw that must be viewed across the entire chain.

### 7.4. Do not enable Bearer tokens in query/body lightly

In some versions, DefaultBearerTokenResolver supports options like `setAllowFormEncodedBodyParameter(...)` and `setAllowUriQueryParameter(...)`. Those are **options requiring their own threat models**, not fixes for `Authorization: Basic ...`.

Drawbacks:

- Queries can leak into gateway/server logs, history, referrer, and monitoring.
- Body/form can leak into exceptions, tracing, or body-capture middleware.
- Supporting multiple channels increases the risk of **multiple different tokens in a single request**.
- Client debugging may print access tokens unaware they are secrets.

**Recommendation:** Bearer header over HTTPS for ordinary APIs; keep form/query disabled unless an approved special compatibility requirement exists.

## 8. BearerTokenAuthenticationFilter and processing order

A conceptual processing sequence:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as HTTP Client
    participant F as BearerTokenAuthenticationFilter
    participant R as BearerTokenResolver
    participant AM as AuthenticationManager
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant P as Authorization Policy

    C->>F: GET /api/orders/123 + Authorization header
    F->>R: resolve(request)
    alt Scheme khác hoặc không có Bearer
        R-->>F: null
        F->>P: Không tạo Bearer Authentication
        P-->>C: 401 Bearer challenge nếu route yêu cầu auth
    else Bearer header malformed
        R-->>F: OAuth2AuthenticationException
        F-->>C: Bearer authentication failure theo entry point
    else Bearer header hợp lệ về cấu trúc
        R-->>F: token string
        F->>AM: authenticate token
        AM->>I: introspect(token)
        I->>AS: POST /introspect + RS caller auth
        AS-->>I: active, aud, scope, exp...
        I-->>AM: principal hoặc exception
        AM-->>F: authenticated principal/authorities
        F->>P: kiểm tra scope và object quyền
        P-->>C: 200 / 401 / 403 theo policy
    end
~~~

### 8.1. When **not** to call introspection?

AS introspection should not be called for:

- Requests lacking a Bearer credential and having no other supported token mechanism.
- Requests containing `Authorization: Basic ...` where a Bearer-only RS does not accept Basic.
- Bearer headers malformed to the point where the resolver cannot extract a valid token.
- Public requests not needing authentication, **if** filters/policies are designed to skip tokens; note some filters still process tokens if the Client actively sends Bearer to a public route.

**Do not treat "AS was not called" alone as proof the API is protected**: combine it with asserting status/WWW-Authenticate and verifying no other filter granted access.

### 8.2. When must introspection occur?

If the resolver extracted a Bearer string per contract, the RS uses the **opaque-token validator** to query the AS. A syntactically plausible string is **not enough** to grant access.

Introspection per RFC 7662 may return:

~~~json
{"active": false}
~~~

If `active:true`, the RS must still check **issuer/AS trust, audience, scope, expiry, sender binding if any, and object/tenant permissions**.

### 8.3. Do not convert "wrong scheme" into "AS inactive"

Sometimes system logs record "token invalid" for all 401 errors. Maintain **internal reason classes**:

~~~text
bearer_missing
unsupported_auth_scheme
bearer_malformed
opaque_token_inactive
wrong_audience
insufficient_scope
authorization_dependency_unavailable
~~~

These values are **illustrative custom names** for observability and testing, not mandatory RFC error codes. Avoid writing raw credentials into logs/traces for classification.

## 9. Configuring Spring Security for a Bearer-only API

A Spring Boot API accepting opaque access tokens via RFC 7662 can use:

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

AS introspection configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_RS_INTROSPECTION_SECRET}
~~~

This is the **RS's credential when calling the AS**, not the client secret of the frontend calling the API. Protect via secret manager/runtime injection; do not hardcode.

### 9.1. Sample Servlet Spring Security 6.x SecurityFilterChain

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ResourceServerSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .csrf(csrf -> csrf.disable()) // Chỉ API thuần Bearer, không dùng cookie
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

**Explanation:**

1. **httpBasic(disable):** Intentionally does not handle Client Basic credentials on the business API.
2. **formLogin(disable):** Does not allow form-based login on this chain.
3. **STATELESS:** Does not use HTTP sessions as the primary Authentication source for the Bearer-only API.
4. **opaqueToken():** Activates Bearer resolver, filter, and introspection.
5. **hasAuthority(SCOPE_...):** Route permissions based on AS-verified/mapped scopes.
6. **anyRequest().denyAll():** Routes without an explicit policy are not opened automatically.

**CSRF:** Disable only when routes accept no browser **auto-sent** credentials, such as cookies/sessions. If there is a BFF/hybrid session, design CSRF separately; do not turn it off mechanically just because the API is REST.

### 9.2. Expected behavior of the sample API

| Request to protected route | Result |
|---|---|
| Missing Authorization | No Bearer, usually 401 challenge. |
| `Authorization: Basic ...` | No Bearer and Basic disabled, 401. |
| `Authorization: Digest ...` | Not treated as Bearer, 401. |
| `Authorization: bearer validToken` | Extracts Bearer, proceeds to introspection. |
| `Authorization: BEARER validToken` | Extracts Bearer, proceeds to introspection. |
| `Authorization: Bearer` | Missing/malformed credential, no access granted. |
| `Authorization: DPoP ...` | Not Bearer in this chain, 401 without a DPoP stack. |
| Active Bearer yet wrong aud | Rejected, usually 401 invalid_token. |
| Active Bearer, right aud, missing scope | 403 insufficient_scope. |

**Do not look only at `httpBasic().disable()`:** the application may still have custom filters, gateway pre-authentication, session cookies, remember-me, or multiple SecurityFilterChains. Audit **all authentication paths**.

### 9.3. If the application has multiple SecurityFilterChains

Policy diagram:

~~~text
Chain /api/**   : OAuth2 opaque Bearer-only
Chain /admin/** : phương thức nội bộ khác nếu đã được phê duyệt
Fallback       : denyAll
~~~

When implementing, verify `securityMatcher`, `@Order` ordering, methods/routes, and direct-backend access. A broad chain running earlier can cause the API to be authenticated via session/Basic unintentionally.

**Do not use `authenticated()` as proof a request carried a Bearer token** if routes allow multiple Authentication types. Set explicit policies on token type, authorities, audience, and role per chain.

## 10. When is a custom BearerTokenResolver needed?

For RFC 6750-compliant APIs, **DefaultBearerTokenResolver** is usually a better choice than writing a custom parser. Self-parsing schemes risks misaccepting Basic/DPoP and mutating opaque tokens.

### 10.1. When is customization reasonable?

Can be considered when:

- A trusted gateway creates a special internal header and the system has an explicit contract.
- Multiple Authorization headers must be detected at ingress.
- Metrics on unsupported schemes/malformed headers are needed **without logging raw credentials**.
- Performing a legacy migration with a deprecation deadline for the old channel and thorough testing.

Any custom resolver must **keep exact schemes, preserve token bytes/case, not read unapproved query/body sources, and not accept conflicting credentials**.

### 10.2. Configuring default resolver without query/form enabled

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

@Bean
BearerTokenResolver bearerTokenResolver() {
    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
    resolver.setAllowFormEncodedBodyParameter(false);
    resolver.setAllowUriQueryParameter(false);
    return resolver;
}
~~~

Wired in Resource Server config (replacing the matching portion of the bean in section 9):

~~~java
.oauth2ResourceServer(oauth2 -> oauth2
    .bearerTokenResolver(bearerTokenResolver())
    .opaqueToken(Customizer.withDefaults()))
~~~

This is a **supplementary snippet**, not a second SecurityFilterChain. Many versions default these options to false; the example aims to express the policy decision.

**Do not enable query/body support just to fix a Client sending Basic instead of Bearer.**

### 10.3. Scheme-stripping antipattern

~~~java
// KHÔNG DÙNG: Basic, DPoP và Bearer bị lẫn
String authorization = request.getHeader("Authorization");
String token = authorization.substring(authorization.indexOf(' ') + 1);
return introspector.introspect(token);
~~~

This code can send Basic passwords as opaque tokens to the AS or downgrade DPoP to Bearer without proof. It can also crash when the header is missing. **Prefer a framework-tested, scheme-accurate parser.**

### 10.4. Public routes and malformed Authorization

A `permitAll()` route does not mean all authentication filters ignore presented headers. If a Client sends `Authorization: Bearer` missing a credential, the filter may still return an error even if the route is permitted.

If health/readiness must be independent of authentication, a separate chain can be isolated, while still protecting Actuator, metrics, and admin endpoints per policy.

## 11. Gateway, reverse proxy, and multiple Authorization headers

### 11.1. Gateway rewriting the scheme wrongly

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant RS as Spring Security RS

    C->>G: Authorization Bearer tokenA
    G->>G: Sai rule rewrite
    G->>RS: Authorization Basic proxyCredential
    RS->>RS: Không trích được Bearer credential
    RS-->>G: 401 Bearer challenge nếu Bearer-only
    G-->>C: HTTP response
~~~

If the proxy replaces Authorization with Basic, **do not strip the scheme at the backend to "rescue" the credential**. Fix the token forwarding contract, or design a separate pre-authenticated identity flow with gateway–RS protection and anti-spoofing.

### 11.2. Multiple Authorization header lines

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Basic <BASIC_CREDENTIAL_GIA_LAP>
Authorization: Bearer <OPAQUE_TOKEN_GIA_LAP>
~~~

Proxies, Servlet containers, and downstream parsers may select the first value, last value, merge, or reject. This poses an **authentication ambiguity** risk when layers decide differently.

**At trusted ingress, reject multiple Authorization values when the contract forbids them**; then test through the real load balancer/gateway/runtime, not just MockMvc.

### 11.3. Do not split on commas

~~~http
Authorization: Basic <A>, Bearer <B>
~~~

Do not treat this string as an arbitrary list to pluck the Bearer token. HTTP authentication headers have dedicated syntax; splitting by commas easily causes wrong parsing/downgrades. Prefer rejecting ambiguity.

### 11.4. Scheme case-insensitive, token case-sensitive

A proxy might accidentally lowercase the entire value. That turns `AbC123` into `abc123`, altering the opaque token. **Only the scheme is case-insensitive; preserve the credential** and test across every hop.

### 11.5. Identity headers do not prove Bearer authorization

`X-Forwarded-*`, `X-User`, `X-Verified-Scope` from the Internet carry no intrinsic authentication value. If the gateway authenticates on behalf of the backend, you need **channel integrity, stripping of spoofed headers, true backend audience, and blocking direct-backend bypasses**; that is a different architecture, not a "Bearer-type parser validating" headers.

## 12. DPoP scheme and mTLS-bound tokens: avoiding downgrades

### 12.1. DPoP is not another name for Bearer

Per RFC 9449, a DPoP-bound token may be sent:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: DPoP <DPOP_BOUND_TOKEN_GIA_LAP>
DPoP: <SIGNED_DPOP_PROOF_GIA_LAP>
~~~

The RS must verify the proof signature, public key binding to the access token, HTTP method, URI, `ath`, timestamp, anti-replay `jti`, and nonce when required by the profile.

**A BearerTokenResolver that only understands Bearer does not support DPoP automatically.** Do not modify the parser to accept the string after `DPoP` as Bearer and skip the proof. That is a **security downgrade**.

### 12.2. mTLS-bound tokens can still use the Bearer scheme

A token bound to a Client certificate can be transmitted:

~~~http
Authorization: Bearer <MTLS_BOUND_ACCESS_TOKEN_GIA_LAP>
~~~

Yet the RS must still check the verified certificate and token binding per RFC 8705. **The right Bearer scheme does not replace sender proof.**

### 12.3. Comparison

| Profile | Common scheme | Required checks beyond the access token |
|---|---|---|
| Bearer RFC 6750 | `Bearer` | No separate sender proof; protect against leaks and restrict audience/scope. |
| DPoP RFC 9449 | `DPoP` | Signed proof, request method/URI, token hash, timestamp, jti. |
| mTLS RFC 8705 | Usually `Bearer` | TLS Client certificate and certificate binding. |

If a Client sends DPoP to a Bearer-only API, the right fix is to **align AS–Client–RS on the supported profile**, not mechanically swap the word `DPoP` for `Bearer`.

## 13. Invalid scheme differs from token errors at the Authorization Server

### 13.1. Basic is not a token to introspect

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Basic dGVzdDp0ZXN0
~~~

In a Bearer-only chain:

~~~text
Bearer resolver: không tìm thấy Bearer credential
Opaque introspection: không cần gọi AS với Basic credentials
Protected route: chưa có Authentication được chấp nhận
Response: thường 401 Bearer challenge
~~~

### 13.2. Valid Bearer scheme, inactive token

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer unrecognizedToken123
~~~

Introspection returns:

~~~json
{"active": false}
~~~

This is an **inactive token per RFC 7662**, typically 401 invalid_token. The AS was queried; different from a Basic scheme error.

### 13.3. Valid Bearer scheme yet AS errors

~~~text
Authorization: Bearer syntacticallyValidToken
AS introspection: timeout / HTTP 401 caller / HTTP 5xx
RS status: UNVERIFIABLE, không kết luận active/inactive
~~~

Without valid unexpired cached metadata, the RS must **fail closed**. To return 503 for dependency errors, configure exception handling matching the Spring Security version.

### 13.4. Active yet lacking route or object permissions

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"]
}
~~~

If calling `POST /api/orders/123/cancel`, which requires `orders:cancel`, the RS rejects due to missing scope, usually **403 insufficient_scope**. If scope is sufficient yet the object belongs to another subject/tenant, the service must deny per business policy.

### 13.5. Do not collapse all failures into invalid_token

Distinguish **missing Bearer**, **unsupported scheme**, **malformed Bearer**, **inactive**, **wrong audience**, **insufficient scope**, and **introspection unavailable**. Using one generic code in logs complicates operations troubleshooting and causes Clients to trigger refresh storms.

Do not expose raw tokens, `sub`, other audiences, or private metadata in public error bodies. Use standardized internal reason classes.

## 14. How should the Client handle a Bearer challenge?

### 14.1. Fix the credential, not just the text in the header

If a Client sends:

~~~http
Authorization: Basic <USER_PASSWORD_BASE64>
~~~

and receives:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
~~~

the Client must request an **AS-issued access token using a valid grant**, and then call:

~~~http
Authorization: Bearer <OPAQUE_ACCESS_TOKEN_DUOC_CAP>
~~~

Do not change the `Basic` scheme to `Bearer` while keeping the Base64 user:password. That string is **not an OAuth access token**.

### 14.2. Rule against infinite retry loops

| Response/symptom | Appropriate Client action |
|---|---|
| Missing Bearer on protected route | Run OAuth flow to obtain token per contract. |
| Basic instead of Bearer | Fix HTTP Client code and credential type. |
| DPoP sent to Bearer-only API | Align AS–RS–Client profile and proof validation. |
| Bearer token invalid_token | May obtain/refresh token if policy permits, with bounded attempts. |
| 403 insufficient_scope | Appropriate grant/scope/consent needed; refreshing same permissions will not elevate scope. |
| Wrong audience | Request token for the right resource/audience; do not relax RS. |
| 503 AS dependency unavailable | Retry with cap and backoff; avoid refresh/login storms. |

### 14.3. Falling back to Basic/session after Bearer failure is risky

~~~text
try Bearer
  -> failure
  -> try Basic
  -> try cookie session
  -> grant default user role
~~~

If a route is declared **Bearer-only**, such fallback is a downgrade. Applications legally supporting multiple mechanisms must have **explicit per-route policies, Authentication types, and trust boundaries**, rather than trying all credentials until one succeeds.

## 15. MockMvc: testing rejected schemes

A test suite for a Bearer-only API must prove:

1. Basic/Digest/Negotiate/DPoP do not become Bearer Authentication.
2. Protected routes reject when no other valid mechanism exists.
3. **`OpaqueTokenIntrospector` is not called** for Basic/unknown schemes per configuration.
4. Mixed-case Bearer schemes are still recognized.
5. Syntactically valid Bearers proceed to verify active/audience/scope; **no automatic permission grant**.
6. Malformed requests do not cause the filter to synthesize fake principals or bypass routes.

### 15.1. Spring Boot + MockMvc example

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class BearerSchemePolicyTest {
    @Autowired MockMvc mvc;

    @Test
    void basicIsNotAcceptedByBearerOnlyApi() throws Exception {
        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Basic dGVzdDp0ZXN0"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void unknownSchemeIsNotAccepted() throws Exception {
        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Something abc123"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void missingAuthorizationIsUnauthorized() throws Exception {
        mvc.perform(get("/api/orders/123"))
            .andExpect(status().isUnauthorized());
    }
}
~~~

**Conditions:** The test uses the Bearer-only SecurityFilterChain from section 9, routes require authentication, and no other custom filter accepts Basic. If another authentication mechanism unexpectedly opens access, a test FAIL is a useful signal.

### 15.2. Checking the Bearer challenge

An assertion can be added with Spring MockMvc/Hamcrest:

~~~java
mvc.perform(get("/api/orders/123")
        .header("Authorization", "Basic dGVzdDp0ZXN0"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string("WWW-Authenticate",
        containsString("Bearer")));
~~~

Static imports for `header` and `containsString` are needed; test against the real entry point. Do not hardcode the entire error string if policy/realm is customized.

### 15.3. Using a spy/stub to verify the AS is not called

A test can use an `OpaqueTokenIntrospector` test-double counting calls to `introspect()`:

~~~text
calls = 0

send Authorization: Basic testCredential
assert response == 401
assert calls == 0

send Authorization: Digest testCredential
assert response == 401
assert calls == 0

send Authorization: Bearer validFormatTestToken
assert calls == 1
~~~

This is **pseudocode**, not a complete JUnit class. When using `@MockBean` or `@MockitoBean`, check which annotation is supported by your Spring Boot/Spring Framework version and verify the **test-double is actually used by the filter chain**.

**Not calling the AS is a necessary but insufficient condition**: you must still assert status/Authentication to rule out HTTP Basic or sessions being accepted by another filter.

### 15.4. Case-insensitive scheme, token bytes preserved

~~~text
Authorization: Bearer opaqueTestToken => recognized
Authorization: bearer opaqueTestToken => recognized
Authorization: BEARER opaqueTestToken => recognized
Authorization: BeArEr opaqueTestToken => recognized
~~~

Tests use an AS stub knowing the exact **opaqueTestToken** and rejecting lower-cased/altered tokens. A "header recognized" test must be kept distinct from "token confirmed active by AS".

### 15.5. Malformed and lookalike syntax

~~~text
Authorization: Bearer
Authorization: Bearer 
Authorization: Bearer a b
Authorization: Bearer=abc
Authorization: BearerX abc
Authorization: Bear abc
Authorization: Bearer abc, Basic def
~~~

Do not assert that all inputs return the exact same code across every version. For each case, assert **no request is wrongly granted access**, introspection occurs only when the resolver actually receives a syntactically valid Bearer credential, and the HTTP response matches the application contract.

## 16. Integration tests with an AS stub: separating extraction from introspection

The MockMvc test helper `opaqueToken()` in Spring Security Test can inject a synthetic Authentication without extracting a Bearer header and without calling the AS. **Do not rely on this helper alone to prove invalid Basic schemes are blocked.**

### 16.1. AS stub and real filter chain

In a controlled test environment:

~~~text
Spring Boot Resource Server:
    GET /api/orders/123

AS stub:
    POST http://127.0.0.1:<TEST_PORT>/oauth2/introspect
~~~

Use WireMock, MockWebServer, or an appropriate mock HTTP server with **dummy** caller credentials/tokens. Loopback HTTP for testing does not mean production may send tokens/secrets over plaintext HTTP; production must use HTTPS to a trusted AS.

### 16.2. Minimum test suite

| Request to RS | Calls AS stub? | AS response | RS outcome |
|---|---|---|---|
| `Basic xyz` | **No** | N/A | 401 on Bearer-only route. |
| `Digest xyz` | **No** | N/A | 401 on Bearer-only route. |
| `DPoP xyz` | **No** if only Bearer supported | N/A | 401. |
| No Authorization | **No** | N/A | 401 if protected. |
| `Bearer tokenA` | Yes | active=true, right aud/scope | Passes auth; object permissions still apply. |
| `bearer tokenA` | Yes | active=true, right aud/scope | Same. |
| `Bearer tokenB` | Yes | active=false | 401 invalid_token. |
| `Bearer tokenC` | Yes | active=true, wrong aud | 401/deny wrong audience. |
| `Bearer tokenD` | Yes | AS timeout/5xx | Fail closed, dependency error. |

### 16.3. Integration test diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test
    participant RS as Spring Bearer-only RS
    participant AS as Stub AS

    T->>RS: Authorization Basic testBasic
    RS-->>T: 401 Bearer challenge
    Note over RS,AS: AS không nhận introspection request

    T->>RS: Authorization bearer tokenA
    RS->>AS: POST /introspect tokenA
    AS-->>RS: active=true aud=orders-api scope=orders:read
    RS-->>T: Qua authentication; fixture quyết định 200

    T->>RS: Authorization Bearer tokenB
    RS->>AS: POST /introspect tokenB
    AS-->>RS: active=false
    RS-->>T: 401 invalid_token
~~~

### 16.4. Edge cases to add

- HTTP 200 yet string `active:"true"`: must not be treated as Boolean true.
- AS returns `active:true`, wrong or missing aud: RS must enforce the audience contract.
- AS returns right aud yet missing scope: typically 403.
- AS returns HTTP 401 due to **wrong RS caller secret**: do not mark the token inactive.
- AS timeout/5xx: no permitAll, caches must still be within TTL and right context to be used.
- Gateway rewrites Bearer to Basic: RS does not introspect the Basic value.
- Another filter enabled: integration test catches unexpected acceptance of Basic requests.
- Multiple Authorization headers: test **through the real gateway/proxy** to rule out parser mismatches.

## 17. Logging, tracing, and metrics on invalid schemes

### 17.1. Do not log the raw Authorization header

~~~java
// ANTIPATTERN: làm lộ Basic password hoặc opaque Bearer token
logger.info("Unsupported Authorization: {}",
    request.getHeader("Authorization"));
~~~

If sent to logs/traces/APM, an active Bearer token can be replayed at the right audience. HTTP Basic also contains usable credentials; Base64 is **not secure encryption**.

### 17.2. Safer telemetry

~~~json
{
  "event": "resource_server_authentication_rejected",
  "route": "/api/orders/{id}",
  "reason_class": "unsupported_auth_scheme",
  "scheme_category": "basic",
  "http_status": 401,
  "resource_server": "orders-api",
  "policy_version": "v3"
}
~~~

The `scheme_category` field should come from an **allowlist** (bearer/basic/dpop/other/missing), not log the raw unknown header string supplied by the Client. This is a custom telemetry schema, not a mandatory RFC standard.

### 17.3. Useful metric groups

| Metric | Meaning |
|---|---|
| `bearer_missing_total` | Protected requests missing Bearer credentials. |
| `unsupported_auth_scheme_total` | Schemes outside the Bearer-only allowlist. |
| `bearer_malformed_total` | Intended Bearer yet invalid syntax. |
| `opaque_token_inactive_total` | AS reliably returned active:false. |
| `introspection_unverifiable_total` | AS timeout/5xx/caller error/schema issue. |
| `wrong_audience_total` | Token introspected yet not intended for this RS. |
| `insufficient_scope_total` | Authenticated yet missing route authority. |

Do not use raw tokens, Basic credentials, subjects, emails, or full Authorization headers as **metric labels** due to data leakage and high-cardinality risks.

### 17.4. Investigating spikes in unsupported schemes

Possible causes:

- Client SDK configured with Basic instead of Bearer.
- Gateway/service mesh rewriting Authorization.
- DPoP migration without upgrading RS yet.
- Another filter chain rolled out.
- Attacker traffic probing multiple schemes.

**Metrics are diagnostic signals**, not proof on their own that an attack succeeded. Correlate deployment times, Client versions, and AS introspection request volumes; do not log credentials to debug.

## 18. Case study: HTTP Client sends Basic to orders-api

### 18.1. Hypothetical architecture

A system uses:

- **Authorization Server:** `auth.example.test`, issuing opaque access tokens.
- **Resource Server:** `orders-api`, protecting `GET /api/orders/{id}` with Bearer access tokens.
- **Introspection caller:** `orders-rs`, using **Basic client authentication with the AS**.
- **OAuth Client:** `shopping-web`, requesting tokens for audience `orders-api`, scope `orders:read`.
- **Gateway:** routes HTTP requests from frontend to orders-api.
- **Spring Security:** BearerTokenAuthenticationFilter and OpaqueTokenIntrospector.

Two Authorization headers **share the same name yet sit on two different hops**:

~~~text
Hop Client -> orders-api:
    Authorization: Bearer <OPAQUE_ACCESS_TOKEN>

Hop orders-api -> AS introspection:
    Authorization: Basic <ORDERS_RS_CLIENT_CREDENTIAL>
    Body: token=<OPAQUE_ACCESS_TOKEN>
~~~

**Common point of confusion:** The RS is **right** to use Basic to authenticate **the RS itself to the AS** at the introspection endpoint, but **that does not mean** orders-api should accept shopping-web's Basic username/password on business endpoints.

### 18.2. Client SDK bug

A developer configures the HTTP Client with default Basic username/password:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Basic <CLIENT_USERNAME_PASSWORD_BASE64>
~~~

Expected result in a Bearer-only system:

1. Gateway forwards the header per policy, without swapping schemes.
2. Spring Bearer resolver does not treat Basic credentials as a Bearer token.
3. No Bearer Authentication is created.
4. Protected route returns 401 Bearer challenge.
5. **Base64 username/password is not sent to AS introspection**.
6. Client fixes configuration: requests an access token and sends Bearer.

### 18.3. Dangerous wrong fix

An incorrect workaround:

~~~java
String candidate = request.getHeader("Authorization").split(" ", 2)[1];
return introspector.introspect(candidate);
~~~

This code ignores the scheme. Consequences:

- Base64 Basic credentials can be sent to the AS as tokens.
- Gateway/RS may accept the wrong credential type and debug/log it.
- When DPoP is applied, it can break sender proof requirements.
- The parser may handle duplicate headers inconsistently.

**Fix properly at the Client/contract**, do not turn the RS into a place that tries every credential type.

### 18.4. Another mistake: enabling HTTP Basic on a Bearer-only route

Suppose after failing to fix the Client, the team turns on `httpBasic()` and changes the route rule to `authenticated()`. Someone with valid Basic credentials can call `GET /api/orders/123` **without OAuth scope/audience**.

This is an **authentication mechanism substitution** bug. To preserve Bearer-only, disable Basic on that chain, require `SCOPE_orders:read`, and check audience and object. If an admin route legitimately uses Basic, put it in a **separate chain/route policy**.

### 18.5. Acceptance tests

| Test | Expectation |
|---|---|
| Client Basic hitting orders-api | 401 Bearer challenge, introspection count = 0. |
| Client Bearer active right aud/scope | Passes introspection and route auth, domain policy still applies. |
| Client Bearer inactive | 401 invalid_token. |
| Client Bearer right aud yet wrong scope | 403 insufficient_scope. |
| AS Basic credential wrong when RS introspects | Dependency error, fail closed; do not treat as Client sent Basic. |
| Gateway receives two Authorization headers | Reject ambiguity before layers parse differently. |

**Conclusion:** Schemes must be evaluated **per hop and per endpoint**; the same header name does not imply the same authentication method.

## 19. Case study: API migrating to DPoP

### 19.1. Context

An organization wants to reduce Bearer replay risk. The AS starts issuing **DPoP-bound access tokens** to Clients with signing keys. Clients send:

~~~http
Authorization: DPoP <DPOP_BOUND_TOKEN>
DPoP: <DPOP_PROOF>
~~~

Yet some orders-api instances still run a **Bearer-only Spring Security chain**.

### 19.2. Safe outcome

- Bearer-only instances **do not accept** `Authorization: DPoP ...` as Bearer.
- Measure `unsupported_auth_scheme_total{scheme_category="dpop"}` at a normalized level.
- Do not extract the token and introspect as Bearer **skipping the proof**.
- When DPoP support is needed, roll out a **DPoP-aware filter/validator**, testing proof binding, header parser, and replay protection.
- Only after the RS supports the profile properly, enable DPoP issuance for the corresponding Client flows.

### 19.3. Scenario proving no downgrade

~~~text
Given:
    Access token is DPoP-bound.
    Client sends Authorization: DPoP <token>.
    No valid DPoP proof.

When:
    Request reaches DPoP-required Resource Server.

Then:
    Request must be rejected.
    No fallback to Authorization: Bearer.
    No permission from opaque introspection active=true alone.
~~~

A Bearer-only implementation can reject DPoP because it does not recognize the scheme; a DPoP-aware implementation must reject when proof is invalid. These are **two different mechanisms sharing the same goal of not granting access without evidence**.

## 20. In-depth test matrix for invalid-scheme tokens

The matrix should be used in pipelines and gateway migrations, combining **unit resolver**, **MockMvc security filter**, **AS-stub integration**, and **end-to-end through proxy**. Test data uses dummy tokens/credentials, never production secrets.

| ID | Scenario | Security outcome to achieve |
|---|---|---|
| **T01** | Protected route without Authorization. | 401 with Bearer challenge if Bearer-only. |
| **T02** | Authorization: Basic with dummy credential. | Does not create Bearer Authentication; 401. |
| **T03** | Authorization: Digest. | Does not create Bearer Authentication; 401. |
| **T04** | Authorization: Negotiate. | Does not become Bearer. |
| **T05** | Authorization: ApiKey. | Does not become Bearer. |
| **T06** | Authorization: DPoP hitting Bearer-only endpoint. | Not treated as Bearer, does not skip sender proof. |
| **T07** | Authorization: Bearer tokenA. | Resolver recognizes Bearer, AS verifies. |
| **T08** | Authorization: bearer tokenA. | Scheme case-insensitive, continues validation. |
| **T09** | Authorization: BEARER tokenA. | Scheme case-insensitive, continues validation. |
| **T10** | Authorization: BeArEr tokenA. | Scheme case-insensitive, continues validation. |
| **T11** | Bearer tokenA and tokena with differing case. | Do not lowercase token, AS distinguishes properly. |
| **T12** | Authorization: Bearer with no token. | No access granted; parser-appropriate error. |
| **T13** | Authorization: Bearer followed by space, empty token. | No access granted. |
| **T14** | Authorization: Bearer a b. | Reject malformed token syntax. |
| **T15** | Authorization: Bearer=abc. | Not treated as standard Bearer token syntax. |
| **T16** | Authorization: Bear abc. | Do not treat similar-looking name as Bearer. |
| **T17** | Authorization: BearerX abc. | Rejected; may be classified as malformed depending on resolver. |
| **T18** | Authorization with tab or multiple spaces. | Test actual resolver and policy behavior; never wrongly grant access. |
| **T19** | Authorization: Bearer abc, Basic def. | Reject ambiguity/malformed; do not split to grab token. |
| **T20** | Two Authorization header lines Basic and Bearer. | Trusted ingress rejects or has consistent contract, no parser confusion. |
| **T21** | Two different Bearer Authorization header lines. | Do not randomly pick one credential to allow. |
| **T22** | Header Bearer + different query access_token. | Query token ignored by default; if multiple channels enabled, must reject ambiguity. |
| **T23** | Query access_token only on protected endpoint. | Rejected if policy allows Bearer header only. |
| **T24** | Form body access_token sent to API. | Rejected if policy does not enable form channel. |
| **T25** | Basic credentials through Bearer-only Spring chain. | `OpaqueTokenIntrospector` is not called. |
| **T26** | Digest/Negotiate through Bearer-only chain. | `OpaqueTokenIntrospector` is not called. |
| **T27** | Valid Bearer token through chain. | Introspection called if no valid cache hit. |
| **T28** | Bearer valid syntax, AS active:false. | 401 invalid_token; distinct from invalid scheme. |
| **T29** | Bearer active:true, audience payments-api sent to orders-api. | RS rejects wrong audience. |
| **T30** | Bearer active:true, right audience, missing scope. | 403 insufficient_scope. |
| **T31** | Bearer right scope yet order belongs to another tenant. | 403/404 per domain policy. |
| **T32** | AS timeout introspecting Bearer. | Fail closed, do not switch to Basic/session. |
| **T33** | AS returns HTTP 401 due to wrong RS credential. | Caller/dependency error, do not mark token inactive. |
| **T34** | AS returns 429/5xx. | Bounded retry if suitable; fail closed. |
| **T35** | AS returns string active="true". | Not treated as Boolean true. |
| **T36** | AS returns response missing active. | Do not allow request. |
| **T37** | API has BasicAuthenticationFilter alongside Bearer. | Test detects Basic bypass if route requires Bearer-only. |
| **T38** | Route uses `authenticated()` while Basic is on. | Violates policy; fix chain/authorization. |
| **T39** | Gateway rewrites Bearer to Basic. | RS rejects; do not strip scheme. |
| **T40** | Gateway strips Authorization. | Protected route 401, no anonymous allow. |
| **T41** | Proxy lowercases full value. | Test detects mutated token; fix proxy. |
| **T42** | Gateway sends trusted identity header spoofable by Client. | Strip/verify and block direct-backend bypass. |
| **T43** | DPoP token sent as Bearer without proof. | RS enforces token binding, rejects if DPoP-bound. |
| **T44** | mTLS-bound token presented as Bearer with wrong cert. | RS rejects binding. |
| **T45** | Trace auto-records Authorization Bearer. | Must not store raw access tokens. |
| **T46** | Trace auto-records Basic credential. | Must not store password/Base64 value. |
| **T47** | Malformed Bearer on public route. | Behavior per filter chain/tests; does not open admin routes. |
| **T48** | Resource Server is WebFlux rather than Servlet. | Test corresponding Reactive token resolver/filter. |
| **T49** | MockMvc uses `opaqueToken()` helper. | Do not treat this test as verifying scheme extraction/AS HTTP. |
| **T50** | Client keeps refreshing upon 503 AS outage. | Client uses bounded retries, no refresh storm. |
| **T51** | Unsupported auth scheme spikes after deploy. | Metric/alert identifies Client/gateway version; no raw header logging. |
| **T52** | AS introspection receives RS's Basic caller credential. | Valid RS→AS hop if AS policy permits; do not confuse with Client→RS. |
| **T53** | Multi-chain route matches in wrong order. | Protected /api/** must not slip through another session/Basic chain. |
| **T54** | Word "Bearer" appears inside token value/custom JSON. | Do not grep substring to pick Authentication scheme. |

### 20.1. Must test both status and side effects

A good test does not just assert HTTP 401, it also:

- Verifies **zero introspection calls** for Basic/Digest/unknown schemes.
- Verifies **zero business service calls** when authentication/authorization is insufficient.
- Verifies **no principal created** from wrong credential types.
- Verifies Bearer is case-insensitive while token value is unchanged.
- Verifies `WWW-Authenticate` reflects Bearer-only policy.
- Verifies zero tokens/Basic credentials in logs/traces/test reports.
- Verifies gateway→RS integration has no alternate-path bypass.
- Verifies malformed headers are not normalized into Bearer by ad-hoc code.

### 20.2. Acceptance criteria for a new API

An invariant can be stated:

~~~text
If route is Bearer-only:
    accepted authentication must originate from trusted Bearer validation.
    unsupported scheme never yields authenticated principal.
    malformed Bearer never becomes a valid token.
    valid syntax alone never grants access.
    AS unavailable never permits an unchecked token.
    scope/audience/object checks cannot be bypassed.
~~~

This is a **policy-expressing assertion**, not runnable source code. It must be proven by layered tests.


## 21. Runbook when the API sees elevated invalid-scheme token errors

### 21.1. Classify the incident before fixing

| Symptom | Cause worth checking | What not to do |
|---|---|---|
| Many 401s, Basic headers from frontend | HTTP client configured for Basic instead of OAuth Bearer. | Enable Basic for all APIs to dodge errors. |
| Many 401s after gateway change | Proxy strips/rewrites Authorization header. | Remove scheme checking at backend. |
| Many 401s after DPoP rollout | RS does not yet support DPoP-aware authentication or proof missing. | Accept DPoP as Bearer without proof. |
| Different-cased Bearer headers fail | Custom resolver compares scheme case-sensitively. | Lowercase the token value too. |
| 401 only with strange whitespace | Parser/SDK disagree on syntax. | Uncontrollably trim/split all strings. |
| Multiple Authorization headers, regional differences | Gateway and Servlet containers handle duplicates differently. | Arbitrarily pick "whichever header is valid". |
| 200 with Basic on Bearer-only route | Basic filter/session or pre-auth filter bypassing policy. | Conclude Bearer resolver protected it since it didn't extract Basic. |
| 401 invalid_token with right scheme | AS active:false, wrong audience, expiry, or validator policy. | Switch token to Basic or grant permitAll. |
| 503 AS outage after Bearer extracted | AS timeout, caller credential, network/schema. | Lumped together with invalid Client scheme. |
| 403 insufficient_scope | Token verified yet missing route scope. | Drop `SCOPE_` requirement to get HTTP 200. |

### 21.2. 12-step investigation procedure

1. **Scope:** route, method, Client version, gateway, backend instance, start time.
2. **Check metrics by reason class:** missing Bearer, unsupported scheme, malformed Bearer, inactive, wrong audience, insufficient scope, dependency error.
3. **Check route contract:** does the endpoint accept only Bearer or multiple approved schemes?
4. **Verify header shape at a controlled point:** scheme category and header count, without logging raw values.
5. **Check proxy rewrites:** Strip/replace Authorization, upstream Basic, header normalization, duplicate handling.
6. **Check matching SecurityFilterChain:** matcher order, `httpBasic`, `formLogin`, session, custom filters, gateway pre-auth.
7. **Confirm resolver:** DefaultBearerTokenResolver or custom, is form/query fallback enabled?
8. **Check side effects:** did the invalid scheme invoke introspection or business services?
9. **If Bearer was extracted:** distinguish AS `active:false` vs. AS timeout/401 caller/5xx; check audience/scope/expiry.
10. **Fix the offending layer:** Client/SDK, gateway, filter chain, or AS credentials; do not relax policies to silence HTTP errors.
11. **Canary rollout:** confirm Basic remains blocked and valid Bearer still passes; test DPoP/mTLS if applicable.
12. **Post-incident:** document root cause, policy owner, integration tests, alert thresholds, and recurrence prevention deadline.

### 21.3. Investigation principle: never leak credentials

Do not paste into tickets/chat:

~~~text
Authorization: Bearer <RAW_ACCESS_TOKEN>
Authorization: Basic <RAW_BASIC_VALUE>
introspection request body: token=<RAW_ACCESS_TOKEN>
~~~

Instead use:

~~~json
{
  "incident_id": "INC-AUTH-SCHEME-042",
  "route": "/api/orders/{id}",
  "scheme_category": "basic",
  "error_class": "unsupported_auth_scheme",
  "backend": "orders-api",
  "gateway_config_version": "v17",
  "trace_id": "<RESTRICTED_CORRELATION_ID>",
  "introspection_invocations_for_request": 0
}
~~~

If a raw token/Basic credential was already logged or captured in APM, that is a **credential leakage incident** requiring its own assessment: read/export scope, whether the token is still active, appropriate rotation/revocation, copies in collectors/backups, and access auditing.

### 21.4. Do not fix by converting wrong schemes into Bearer

If a Client sends Basic while policy requires Bearer, the right fix is:

- Fix the OAuth Client to request an access token from the AS via the proper grant.
- Fix the interceptor to send `Authorization: Bearer <access-token>` for **business APIs**.
- Keep HTTP Basic only where the AS supports it for **Client/RS authentication to the AS**, if the contract uses Basic.
- For DPoP-bound tokens, implement the complete DPoP profile.
- Do not extract credentials of arbitrary schemes and feed them to introspection.

**Fix the root cause at the right trust boundary**, rather than silently expanding the credential acceptance surface.

## 22. Bearer scheme policy implementation checklist

### 22.1. HTTP and parsing

- [ ] Protected API explicitly declares **Bearer** or allowed auth profiles.
- [ ] HTTP `Authorization` is used per RFC 6750.
- [ ] Scheme names are recognized case-insensitively.
- [ ] Raw opaque tokens are not arbitrarily lowercased, decoded, or normalized.
- [ ] Basic/Digest/Negotiate/ApiKey schemes are not treated as Bearer.
- [ ] DPoP scheme is not treated as Bearer when DPoP proof is missing.
- [ ] Bearer headers missing tokens or with bad syntax do not create principals.
- [ ] Multiple Authorization header values are handled consistently, no ambiguity between proxy and RS.
- [ ] Do not split merged headers by commas or substrings.
- [ ] Query/form access_token is not enabled without an approved business case.
- [ ] HTTPS and TLS validation are enforced for API/AS requests.

### 22.2. Spring Security and Resource Server

- [ ] SecurityFilterChain enables **oauth2ResourceServer opaqueToken** when using opaque tokens.
- [ ] `DefaultBearerTokenResolver` or custom resolver is tested for the exact version.
- [ ] **Basic/form/session** are not unintentionally accepted on Bearer-only routes.
- [ ] Matchers, filter chain order, and fallback routes are tested.
- [ ] `hasAuthority("SCOPE_...")` enforces per-endpoint scopes.
- [ ] Wrong audience is rejected even when AS active=true.
- [ ] Missing scope is not mapped into granted permissions.
- [ ] Subject/tenant/object authorization is independent of route scope.
- [ ] RS's AS introspection credentials are protected and not confused with the Client→RS scheme.
- [ ] Inactive tokens, AS errors, and invalid schemes have separate reason classes.
- [ ] Do not fail open when the AS cannot verify the token.
- [ ] Do not use CORS/CSRF policies as substitutes for token validation.

### 22.3. Sender-constrained tokens and gateways

- [ ] If DPoP is supported, RS enforces DPoP scheme, proof, and binding per profile.
- [ ] If mTLS-bound tokens are supported, RS checks cert binding even though the scheme is Bearer.
- [ ] Gateway does not rewrite Bearer to Basic or swap credentials behind the backend's back.
- [ ] Gateway strips untrusted identity headers before constructing trusted context.
- [ ] Backend has no uncontrolled direct-access bypass.
- [ ] Proxies/load balancers share the same duplicate-header policy.
- [ ] Client/AS/RS DPoP support migrates in sync, without downgrades.
- [ ] Never send raw tokens to a Client-chosen introspection URI.

### 22.4. Observability, errors, and testing

- [ ] 401 challenge/400 invalid_request/401 invalid_token/403 insufficient_scope tested per contract.
- [ ] Missing Bearer/unsupported schemes do not trigger unintended AS introspection.
- [ ] MockMvc tests cover other schemes and mixed-case Bearer.
- [ ] AS stub tests cover Bearer active/inactive, wrong audience, AS outages.
- [ ] Regression tests verify routes cannot be bypassed by HTTP Basic/session filters.
- [ ] Test duplicate headers through a real gateway/proxy.
- [ ] Test malformed `Bearer`, `BearerX`, mixed whitespace.
- [ ] Logs/traces/metrics contain no raw Authorization or introspection form data.
- [ ] Clients have refresh/retry caps to prevent login storms.
- [ ] Runbooks exist for scheme errors and credential leakage.

## 23. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Having an Authorization header means already authenticated." | Requires right scheme, token validation, and authorization. |
| "Bearer and bearer are two different schemes." | HTTP auth scheme names are **case-insensitive**. |
| "The token can also be lowercased since the scheme is case-insensitive." | Opaque token values must be preserved; they can be case-sensitive. |
| "`Basic dXNlcjpwYXNz` looks like a Base64 token so it works." | Basic credentials are not OAuth Bearer tokens. |
| "Just strip Basic and introspect the rest." | Stripping the scheme can leak passwords and break trust boundaries. |
| "Wrong scheme means the token was revoked by AS." | Schemes are handled at extraction; the AS may not even have been called. |
| "Valid Bearer syntax means the token is active." | Must query the AS or verify per contract; syntax does not prove token state. |
| "HTTP 200 introspection means active." | Must read the `active` Boolean, which can be false. |
| "Spring Security always returns the exact same error code for every wrong scheme." | Depends on resolver, entry point, routes, and filter chains. |
| "HTTP 401 from the AS means the user sent an invalid token." | It may mean **the RS introspection credential is wrong**. |
| "Fix 401s by enabling httpBasic() on all APIs." | Creates bypasses when APIs require OAuth scopes/audience. |
| "Bearer resolver ignoring Basic means the API definitely rejects Basic." | Another filter may handle Basic if enabled. |
| "`authenticated()` guarantees valid OAuth Bearer." | `authenticated()` can be satisfied by other Authentication types. |
| "DPoP is just Bearer renamed." | DPoP requires sender proof; binding checks must not be skipped. |
| "mTLS tokens use Bearer so certificates aren't needed." | Tokens still carry certificate binding. |
| "Opaque tokens and JWTs mandate two different HTTP schemes." | Both can use Bearer; validation is a separate matter. |
| "`BearerX` is another way to write Bearer." | That is a different scheme name or malformed header depending on parser; reject it. |
| "The parser can pick one of two Authorization headers." | Duplicates create ambiguity; need a consistent policy or rejection. |
| "Form/query tokens are safe because of SSL." | Adds leakage paths via logs/history/referrer/monitoring. |
| "CORS allowlist replaces Bearer checks." | CORS is a browser policy, not authorization. |
| "Client refreshes tokens infinitely on 401." | Must distinguish wrong scheme, wrong aud, invalid_token, missing scope, and outages. |
| "MockMvc `opaqueToken()` tests Bearer header extraction." | The test helper injects Authentication and skips filter/network paths. |
| "A public endpoint always ignores malformed headers." | Authentication filters may still process headers; test the real chain. |
| "No object check needed if the token has SCOPE_orders:read." | Scope does not replace subject/tenant/object authorization. |
| "AS outages allow temporarily setting permitAll to preserve SLA." | Fail open is a security risk; use unexpired evidence or reject. |

## 24. Self-check questions

1. What is the authentication scheme in an HTTP Authorization header? How does it differ from an opaque access token string?
2. Why is `Authorization: Basic dGVzdDp0ZXN0` invalid for a Bearer-only API?
3. Are `bearer`, `BEARER`, and `BeArEr` recognized as the Bearer scheme?
4. Why must opaque token values not be lowercased?
5. Distinguish **wrong scheme**, **malformed Bearer**, **inactive token**, **wrong audience**, and **insufficient_scope**.
6. Does `BearerTokenResolver` check whether a token is active/revoked itself? Which component does that?
7. How do the roles of `BearerTokenAuthenticationFilter` and `OpaqueTokenIntrospector` differ?
8. When a Client sends `Authorization: Basic ...`, why is AS introspection usually not called?
9. If the Bearer resolver ignores Basic yet `httpBasic()` is enabled, what can happen?
10. Why might a route using only `authenticated()` fail to enforce the right scheme?
11. Which access token transmission methods does RFC 6750 specify, and which should be preferred?
12. What are the risks of `access_token` in a URL query or form body?
13. Why must Authorization headers not be split on commas to pick a token?
14. How can two Authorization header lines create gateway/backend ambiguity?
15. Why should a gateway bug rewriting Basic/Bearer not be fixed by stripping schemes at the backend?
16. What is a Bearer challenge, and when should overly specific error codes be avoided?
17. How do `invalid_request`, `invalid_token`, and `insufficient_scope` differ per RFC 6750?
18. Why does an AS 401 due to wrong RS credentials not prove the Client's token is inactive?
19. Should an active token with the wrong audience be accepted? Can scope replace audience?
20. Can a token with scope `orders:read` read another tenant's orders?
21. A Client sends the DPoP scheme to a Bearer-only API: why should the scheme not be swapped while skipping proof?
22. What additional verification is needed for an mTLS-bound token sent with the Bearer scheme?
23. Why is MockMvc `opaqueToken()` insufficient to prove the Bearer filter processes headers properly?
24. Design a test proving Basic triggers neither introspection nor business service execution.
25. Write a test verifying Bearer scheme is case-insensitive while token string is case-sensitive.
26. When an HTTP Basic filter is added to a Bearer-only chain, which test suite catches the privilege bypass?
27. Why can a `permitAll()` public route still return an error if a Client sends a malformed Authorization?
28. How do you test duplicate Authorization headers in a system using a reverse proxy?
29. Why must the entire header not be logged to debug unsupported schemes?
30. What can cause a spike in `unsupported_auth_scheme` after a deployment?
31. A Client receives a 401 Bearer challenge while sending Basic: what is the right fix?
32. A Client receives 503 due to an AS outage: what behavior prevents a refresh/login storm?
33. Distinguish Basic caller auth between RS→AS from Basic from Client→business RS.
34. Why must an RS fail closed when introspection is unavailable, even if the Bearer scheme is right?
35. Create a dedicated checklist for DPoP migration without accidentally permitting DPoP-bound tokens through a Bearer-only filter.

**Remember:** **Invalid authentication schemes** occur **before opaque access token verification**: the Resource Server must only process **Bearer credentials** when a request presents the right scheme for a protected route. **Scheme names are case-insensitive, yet raw tokens must not be altered.** Basic/Digest/DPoP headers must not be treated as Bearer by stripping prefixes; at the same time, another filter may accept Basic if the system enables multiple authentication mechanisms. Once Bearer is validly extracted, **RFC 7662 introspection, audience, scope, expiration/revocation, sender proof when present, and object/tenant permissions** are still required. Testing must cover **resolver → filter chain → AS stub → business policy**, remaining **fail closed** and protecting credentials from logs/traces.

## References

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 9110 — HTTP Semantics (Authentication and Authorization)](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 7235 — HTTP/1.1 Authentication (superseded by RFC 9110)](https://www.rfc-editor.org/rfc/rfc7235)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security Reference — OAuth 2.0 Resource Server, Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security API Javadoc — DefaultBearerTokenResolver and BearerTokenAuthenticationFilter](https://docs.spring.io/spring-security/site/docs/current/api/)
- [Spring Security Reference — Authorization, Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
