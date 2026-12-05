# Missing Bearer Token

## Learning objectives

The lesson **"Missing Bearer Token"** in the **"Error semantics"** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module focuses on a common scenario: a Client calls a **protected API** without **presenting a Bearer access token**. In an OAuth 2.0 system using **opaque access tokens**, this error occurs **before the RFC 7662 introspection step**, so it must not be conflated with an inactive token, wrong audience, missing scope, or an Authorization Server (AS) outage.

After this lesson, you can:

- Accurately identify requests **without credentials**, missing the `Authorization` header, using another authentication scheme, or containing a malformed header.
- Explain **RFC 6750** requirements for **HTTP 401** and **`WWW-Authenticate: Bearer`** on a protected resource.
- Distinguish **missing token**, **malformed Bearer request**, **invalid/expired/revoked token**, **insufficient_scope**, **AS introspection unavailable**, and **business authorization denied**.
- Understand why, when there is genuinely **no Bearer token**, the Resource Server (RS) typically **does not call AS introspection**, does not look up the token cache, and cannot know whether a token has expired or been revoked.
- Configure Spring Security Servlet **`SecurityFilterChain`**, **`BearerTokenAuthenticationFilter`**, **`BearerTokenAuthenticationEntryPoint`**, and route authorization with clear separation of responsibilities.
- Diagnose forgotten tokens in the Client, gateway, reverse proxy, CORS preflight, BFF, or service-to-service calls.
- Design HTTP responses that are useful to Clients without leaking secrets, token details, or business data.
- Write unit/integration tests proving **401 with proper Bearer challenge**, no fail-open, no AS calls when the token is missing, and no unintended exposure of protected routes.
- Operate logs, metrics, and incident runbooks safely for missing Bearer token errors.

> **Context:** The Client sends a Bearer access token to the Resource Server; if the token is **opaque**, the RS usually verifies it via RFC 7662 introspection. URLs, credentials, and tokens in this lesson are illustrative examples only. Specific HTTP response semantics may be adjusted by an application in certain scenarios, but **RFC 6750's Bearer challenge requirement and the boundary of not granting access when credentials are missing** must be respected. This lesson focuses on endpoints designed to be **Bearer-only**; BFF/cookie sessions and other authentication mechanisms are separate contracts.

## 1. What exactly is a "missing Bearer token"?

A **Bearer token** in OAuth 2.0 is a credential that the possessor can present to access a resource, subject to token binding and profile constraints. When a protected endpoint requires an OAuth Bearer access token and the request **does not provide** a Bearer credential, the RS has no input to verify token state.

### 1.1. Normal request

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN_GIA_LAP>
Accept: application/json
~~~

The RS extracts the access token from `Authorization`, performs appropriate verification (introspection for opaque tokens), and checks audience/scope/expiry and order permissions.

### 1.2. Request missing a Bearer token

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Accept: application/json
~~~

The request above **has no** `Authorization` header. If `/api/orders/123` is a protected resource requiring a Bearer token, it **must not** be allowed through merely because the body, session, cookie, or self-asserted Client ID looks valid, unless the endpoint is designed with **another independent authentication mechanism** and the SecurityFilterChain permits it.

### 1.3. Things that cannot be inferred

When a request has no Bearer token, the RS **cannot conclude**:

- The user's token has expired.
- The token has been revoked.
- The token has a wrong signature/issuer/audience.
- The user is disabled or lacks permissions.
- The AS returned `active:false`.
- The AS is down or the introspection caller secret is wrong.

The RS only knows **the request has not provided the credential required for the protected endpoint**. This distinction is important for HTTP error codes, UX, and log analysis.

### 1.4. Four cases often lumped together

| Scenario | HTTP example | Characteristics |
|---|---|---|
| **No Authorization header** | No `Authorization` line present. | True missing credential. |
| **Different scheme present, no Bearer** | `Authorization: Basic ...`. | Authentication information exists, but **not the Bearer method the route requires**. |
| **Bearer scheme present with empty/malformed token** | `Authorization: Bearer` or `Bearer    `. | Malformed/incomplete credential; exact response depends on parser and RFC semantics. |
| **Token present but invalid** | `Authorization: Bearer not-valid-token`. | A token string was provided to verify, unlike a missing token. |

Do not treat all four cases as `active:false`. Only the AS with a trusted introspection response can speak to an opaque token's state.

## 2. Scope of OAuth Bearer and how the Resource Server receives tokens

**RFC 6750** describes how Clients use OAuth 2.0 Bearer tokens to call protected resources. The common and recommended approach is placing the token in the **HTTP Authorization request header**:

~~~http
Authorization: Bearer <access_token>
~~~

In practice, the header name `Authorization` and auth scheme `Bearer` follow HTTP auth case-insensitivity; **the opaque token value must retain its exact bytes/characters per the transport contract**, without lowercasing or altering it.

### 2.1. The Bearer scheme does not indicate whether the token is JWT or opaque

The Client may send:

~~~text
Authorization: Bearer <OPAQUE_RANDOM_HANDLE>
~~~

or in another system:

~~~text
Authorization: Bearer <SIGNED_JWT_ACCESS_TOKEN>
~~~

The header scheme is **Bearer** in both cases. How the RS verifies it (RFC 7662 introspection or JWT local validation) depends on **the AS–RS contract**, not whether the string contains dots or looks like a JWT.

### 2.2. Where tokens should not be placed

Do not place access tokens in:

- URL query strings, e.g. `?access_token=...`, due to risks from browser history, proxy logs, analytics, referrers, or monitoring.
- Paths, e.g. `/api/token/<token>/orders`.
- Cookies/sessions where the endpoint lacks an explicit BFF/cookie authentication policy.
- Custom `X-Access-Token` headers unless both Client and RS have a dedicated, protected contract.
- Self-asserted `client_id` or `sub` fields; they do not replace a Bearer credential.

RFC 6750 describes passing tokens in form bodies and URI queries under certain conditions, but the **Authorization header is the preferred method**. Do not enable query/body fallback just to "fix" missing Bearer headers on modern APIs; if required for compatibility, assess risks and ensure multiple methods are never accepted simultaneously.

### 2.3. Do not accept access tokens from arbitrary multiple locations

Dangerous request:

~~~http
POST /api/orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer <TOKEN_A>
Content-Type: application/x-www-form-urlencoded

access_token=<TOKEN_B>&action=create
~~~

If a proxy and backend pick different tokens, authentication confusion can occur. Per RFC 6750, Clients **must not** use multiple methods to present a token in a single request; the RS needs a clear parser policy and must reject ambiguous cases.

### 2.4. Do not confuse Client → RS with RS → AS

~~~text
Client -> Resource Server:
    Authorization: Bearer <opaque access token>

Resource Server -> Authorization Server:
    POST RFC 7662 introspection
    Caller authentication: Basic/mTLS/private_key_jwt/... theo AS contract
    Form field: token=<opaque access token>
~~~

A missing Bearer in **Client → RS** does not mean RS caller credentials are wrong. The two hops have different credentials and error semantics.

## 3. RFC 6750: HTTP 401 and the WWW-Authenticate Bearer challenge

This is the core requirement. RFC 6750, Section **3 — The WWW-Authenticate Response Header Field**, requires that when a protected resource request **does not contain authentication credentials** or **does not contain an access token permitting access**, the RS responds using the HTTP authentication challenge and must include **`WWW-Authenticate`**.

### 3.1. Standard response when Bearer credentials are completely absent

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Cache-Control: no-store
~~~

This is a minimal **Bearer challenge**. Another response includes `realm`:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

**`realm` is an optional parameter** describing the protection space. Clients should not parse realm as tenant identity or user role; it is merely challenge metadata.

### 3.2. Missing token: do not automatically attach error=invalid_token

Per RFC 6750, when a request **completely lacks authentication information**, the RS **SHOULD NOT** include an error code or other error details in the Bearer challenge.

Recommended example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
~~~

Do not return by default:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

for every request **missing an Authorization header**. `invalid_token` implies the RS saw an invalid token; in the missing-credential case, the RS **never received a token**.

### 3.3. If the Client tries an unsupported authentication scheme

Request:

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Basic <GIA_LAP>
~~~

For an endpoint supporting Bearer only, RFC 6750 also recommends **omitting error codes** when the Client uses an unsupported authentication method, challenging with Bearer instead. Example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
~~~

However, if Spring Security simultaneously enables HTTP Basic, a Basic request may be handled by another provider. Thus, **configuring routes as Bearer-only** is as important as the response code itself.

### 3.4. Role of parameters in the Bearer challenge

| Parameter | Example | Meaning |
|---|---|---|
| Scheme | `Bearer` | Indicates the required authentication method. |
| `realm` | `realm="orders-api"` | Protection space/resource group, optional. |
| `error` | `error="invalid_token"` | Bearer error type per RFC 6750 when applicable. |
| `error_description` | `error_description="The access token expired"` | Descriptive hint; should not expose sensitive information. |
| `error_uri` | Link to error docs | Use only safe, governed URIs. |
| `scope` | `scope="orders:read"` | May indicate required scope in appropriate insufficient_scope cases. |

`realm`/error details are no place to write Bearer tokens, user IDs, issuer credentials, or DB lookups.

### 3.5. Can a JSON body be returned?

An application-specific JSON body can be added:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/json
Cache-Control: no-store

{"error":"authentication_required","message":"Bearer access token is required"}
~~~

This is an **API response contract**, not a response body mandated by RFC 6750. The body **does not replace** the `WWW-Authenticate` header. If using RFC 9457 Problem Details, retain the Bearer challenge where required.

### 3.6. Do not promise 401 for every endpoint

If a route is **public** or uses session/BFF authentication per a separate contract, a missing Bearer token is not necessarily an error. Evaluate the **SecurityFilterChain, endpoint classification, and authentication mechanisms** before determining the response. This lesson examines protected endpoints **accepting OAuth Bearer only**.

## 4. Comparing 401, 400, 403, and dependency errors

### 4.1. Core semantics matrix

| Scenario | Typically appropriate HTTP status | Bearer challenge/error |
|---|---|---|
| Missing Bearer and route requires Bearer | **401 Unauthorized** | `WWW-Authenticate: Bearer`, usually **no error code**. |
| Using Basic on a Bearer-only route | **401** | Bearer challenge; usually no error code. |
| Malformed/multi-method/ambiguous Bearer request | Usually **400 Bad Request** when applying RFC 6750 `invalid_request`. | `error="invalid_request"` if handled per Bearer error contract. |
| Bearer token presented but expired/revoked/invalid | **401** | `error="invalid_token"`. |
| Active token for right resource but missing scope | **403 Forbidden** | `error="insufficient_scope"`; may include `scope`. |
| Active token with right scope but object/tenant disallowed | Usually **403** or **404** per domain/privacy policy. | Do not assign `insufficient_scope` if scope is actually sufficient. |
| AS introspection timeout/5xx, token unverifiable | **Fail closed**; app may use **503** per contract. | Do not fake `invalid_token` or `active:false`. |
| RS rate-limits Client requests | Usually **429 Too Many Requests** | Does not mean missing token; auth and rate limiting have clear ordering. |

These values are **implementation guidelines per error class**, not a guarantee that every Spring Security version emits the exact status/body without configuration and testing. RFC 6750 directly specifies the Bearer errors; dependency/business error responses are designed by the application within appropriate boundaries.

### 4.2. Missing token vs. invalid_token

**Missing token:**

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
~~~

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
~~~

**Token sent but confirmed inactive by AS:**

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer <TOKEN_DA_THU_HOI_GIA_LAP>
~~~

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

The Client may try acquiring/refreshing a token for an invalid token per grant policy. For a **missing token**, the Client should investigate why the credential was not attached to the request rather than refreshing infinitely.

### 4.3. Missing token vs. insufficient_scope

Token verified active:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "user-42"
}
~~~

Request requires `orders:cancel`; RS may return:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
~~~

The scope challenge is a useful hint, but **do not disclose sensitive scopes/permissions if API policy forbids it**. Do not return insufficient_scope when **no token** was provided to check.

### 4.4. Missing token vs. invalid_request

Request uses two token presentation methods or invalid Bearer syntax:

~~~http
GET /api/orders/123?access_token=<TOKEN_B> HTTP/1.1
Authorization: Bearer <TOKEN_A>
~~~

RFC 6750 permits `invalid_request` when a request uses multiple methods to present an access token or is malformed. The usual status is **400**, not 401 missing credential. Some Bearer parsers may reject query methods upfront; exact status depends on the resolver and error mapping — test actual behavior.

### 4.5. Do not lump every 403 into missing scope

If the token has the right scope but the user does not own the order, the error belongs to **domain authorization** (usually 403 or 404 to avoid disclosing objects). Returning `insufficient_scope` may cause the Client to futilely request higher scopes.

### 4.6. AS HTTP 401 differs from RS HTTP 401

**RS→AS introspection HTTP 401** may be due to a wrong RS caller secret; this is a server-to-server authentication failure. **Client→RS HTTP 401 missing Bearer** happens **before the RS calls the AS**. Do not turn an AS caller error into a "Client sent no token" message.

## 5. Why does a missing token skip introspection?

### 5.1. Normal flow with an opaque token

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server

    C->>RS: GET /api/orders/123 + Bearer O
    RS->>RS: Extract nonempty Bearer token O
    RS->>AS: POST /introspect token=O
    AS-->>RS: HTTP 200, active=true, aud/scope/exp
    RS->>RS: Audience, scope and object authorization
    RS-->>C: Protected response
~~~

### 5.2. Missing token flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant DB as Orders Database

    C->>RS: GET /api/orders/123 (no Authorization)
    RS->>RS: Bearer resolver finds no token
    RS->>RS: Protected endpoint requires authentication
    RS-->>C: 401 + WWW-Authenticate: Bearer
    Note over AS: No introspection request
    Note over DB: No protected data lookup
~~~

**You cannot introspect a token that was never sent.** If the system still calls the AS in a missing-token case, check whether code is injecting an empty string, a dummy token, or making an unnecessary health call.

### 5.3. AS outages do not change missing-token semantics

Even while the AS is down, a request **without a token** still does not need to call the AS. A protected Bearer-only route can still return a 401 Bearer challenge **locally at the RS**.

Do not change a missing token into **503 AS unavailable** merely because dashboards report the AS is down. Conversely, when a token **was sent** and the AS times out, that is an **unverifiable dependency**, not a missing token.

### 5.4. Caching does not help when there is no token

An introspection cache keyed by token (typically HMAC of the raw token plus issuer/caller context) has no valid key when the token is missing. You must never use:

- The "most recent token" seen on the same TCP connection.
- The previous request's principal in the Servlet thread.
- An old user session on a Bearer-only API if sessions are outside the auth contract.
- A cached `Authentication` from another tenant.
- A default service principal simply because the request came from the internal network.

All of these can constitute **authentication bypasses** or **cross-request/tenant leakage**.

### 5.5. Layered security boundary

A missing-token request is handled before the token store, domain authorization, and database. The ideal path does not disclose whether an order exists; this reduces token-oracle and object-enumeration risks.

## 6. Decision tree: classifying Bearer credentials before calling the AS

~~~mermaid
flowchart TD
    A["HTTP request tới endpoint"] --> B{"Endpoint có thật sự yêu cầu Bearer?"}
    B -->|"Public / policy khác"| C["Theo route authentication contract"]
    B -->|"Bearer-only"| D{"Authorization Bearer credential có hiện diện?"}
    D -->|"Không header / scheme khác"| E["401 WWW-Authenticate: Bearer (không error code)"]
    D -->|"Có nhưng malformed/ambiguous"| F["Reject theo Bearer parser contract; có thể 400 invalid_request"]
    D -->|"Có token syntactically accepted"| G["Validate theo AS–RS contract"]
    G -->|"AS active=false / token invalid"| H["401 error=invalid_token"]
    G -->|"AS không thể xác minh"| I["Fail closed; dependency error theo contract"]
    G -->|"Active + đúng issuer/audience/time"| J{"Scope có đủ?"}
    J -->|"Không"| K["403 error=insufficient_scope"]
    J -->|"Có"| L{"Tenant/object permission có đủ?"}
    L -->|"Không"| M["403/404 domain denial"]
    L -->|"Có"| N["Business API response"]
~~~

### 6.1. Steps that must not be skipped

- Do not jump from missing header to calling the AS with an empty token.
- Do not jump from missing header to `active:false`.
- Do not jump from invalid token to `insufficient_scope` when the token is unverified.
- Do not jump from `active:true` straight to business logic skipping audience/scope/object policies.
- Do not jump from AS timeout to an expired cached principal or `permitAll`.

### 6.2. A principle on status precedence

There is no single HTTP status order that applies to **every** framework/proxy/route (e.g., rate limiting may run before authentication). However, for a protected Bearer-only endpoint, authentication checks must **prevent data disclosure and business execution** until a valid credential is verified; the final response must be consistent and must not leak secrets.


## 7. Variants of "missing Bearer token" in real-world HTTP

### 7.1. No Authorization header

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Accept: application/json
~~~

If the endpoint requires Bearer, the response is usually **401 + Bearer challenge**. No introspection occurs.

### 7.2. Header present but empty value

~~~http
GET /api/orders/123 HTTP/1.1
Authorization:
~~~

A header exists, but without useful credentials. Proxies/containers may strip it or keep an empty string; the application should **never treat it as a valid token**. The exact response for an empty/malformed header is decided by the parser and should be tested on the real HTTP stack.

### 7.3. Only the word Bearer

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer
~~~

The header contains the scheme without an access token. Depending on the parser, this may be classified as a **malformed Bearer request** rather than a completely absent header. Do not send the string `"Bearer"` to the AS as a token, and do not create a principal.

### 7.4. Literal strings "undefined" or "null" from a frontend

~~~http
Authorization: Bearer undefined
~~~

~~~http
Authorization: Bearer null
~~~

This is **no longer a missing header**: the RS received the literal token string `undefined` or `null`. Therefore, the RS may run validation/introspection and get inactive; the resulting error may be **invalid_token**. The root cause remains the Client building the header before the token variable has a value.

The Client needs a guard before sending, rather than treating the 401 response as proof of an AS failure.

### 7.5. Wrong scheme

~~~http
Authorization: Basic <BASIC_CREDENTIAL>
~~~

~~~http
Authorization: Token <TOKEN_VALUE>
~~~

A Bearer-only endpoint must not silently accept credentials from another scheme. If the application has a separate Basic provider, **inspect matcher/chain order** so Basic cannot accidentally satisfy `authenticated()` on a Bearer API.

### 7.6. Multiple Authorization headers

~~~http
Authorization: Bearer <TOKEN_A>
Authorization: Bearer <TOKEN_B>
~~~

Some HTTP proxies/frameworks may fold headers or pick the first or last one. **Reject ambiguity** rather than letting the gateway validate A while the backend validates B. This is an HTTP parser differential and bypass risk, not merely a UX bug.

### 7.7. Header containing multiple Bearer tokens or commas

~~~http
Authorization: Bearer <TOKEN_A>, Bearer <TOKEN_B>
~~~

Bearer authorization must not be interpreted as a list of tokens. Do not split on commas and pick the first item "for convenience."

### 7.8. Whitespace, line folding, and invalid characters

Cases to fuzz-test:

- `Authorization: bearer <token>` (auth scheme may be case-insensitive).
- `Authorization: Bearer    <token>` (multiple spaces; parser may reject).
- `Authorization: Bearer\t<token>` (tab, parser-dependent).
- Token containing newlines/CRLF/control characters → **reject** to prevent header injection.
- Header exceeding the HTTP stack limit → bounded reject, no unbounded allocation.
- Leading/trailing whitespace on token → do not mutate raw token into a different token.
- Multiple header names differing in case → follow HTTP semantics and prevent duplicate ambiguity.

**Do not hand-roll a parser with `startsWith("Bearer ")` + `substring` and ignore these cases** when the framework already provides a battle-tested resolver.

### 7.9. Credential in request body or query

~~~http
POST /api/orders?access_token=<TOKEN_Q> HTTP/1.1
Content-Type: application/json

{"orderId":"123"}
~~~

If the RS is designed **to accept Authorization Bearer only**, the request above is still considered **lacking a valid Bearer credential per contract**. Do not silently enable query-token support to reduce 401s; if special compatibility requires it, apply RFC 6750 constraints, egress/log safeguards, no multi-method ambiguity, and tests.

### 7.10. Token truncated at ingress

Some reverse proxies limit header size; exceeding it can cause 400/431 or mutated upstream requests. If the Client sent Authorization yet the backend sees it missing, inspect **redacted upstream capture metadata** rather than logging full headers/tokens to debug.

## 8. Spring Security Servlet: the path of a missing Bearer token

Spring Security OAuth2 Resource Server provides a useful processing flow for this case.

### 8.1. Components

| Component | Responsibility |
|---|---|
| `BearerTokenAuthenticationFilter` | Extracts Bearer token from HTTP request using the resolver; when present, delegates to authentication manager. |
| `BearerTokenResolver` | Rules for extracting the token from headers (or other sources if configured). |
| `DefaultBearerTokenResolver` | Default resolver with parsing/checks provided by Spring Security. |
| `AuthenticationManager`/Provider | Processes the presented token according to Resource Server mode. |
| `OpaqueTokenIntrospector` | In opaque mode, verifies the access token via AS/metadata. |
| `AuthorizationFilter` | Enforces authenticated/route authorities per configuration. |
| `ExceptionTranslationFilter` | Translates certain authentication/authorization exceptions to entry points/handlers. |
| `BearerTokenAuthenticationEntryPoint` | Produces the Bearer challenge when authentication is required. |
| `BearerTokenAccessDeniedHandler` | Handles certain post-authentication denials, such as insufficient scope. |

The names/classes above belong to the Spring Security Servlet stack; exact filter ordering/invocation and exception handling depend on version/configuration. Do not assume any arbitrary custom exception is automatically handled by the entry point.

### 8.2. When the header is completely absent

A conceptual flow:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as BearerTokenAuthenticationFilter
    participant A as AuthorizationFilter
    participant E as Exception Translation / Entry Point
    participant AS as Authorization Server
    participant API as Orders Controller

    C->>F: GET /api/orders/123 (no Authorization)
    F->>F: Resolver returns no token
    F->>A: Continue chain without Bearer authentication
    A->>A: Protected route requires authority/authentication
    A->>E: Authentication required / anonymous denied
    E-->>C: 401 WWW-Authenticate: Bearer
    Note over AS: No RFC 7662 introspection call
    Note over API: Controller not executed
~~~

**Common misconception:** The filter does not necessarily return 401 the moment the resolver returns null. It can let the chain continue; **route authorization** determines whether the endpoint requires authentication and triggers the entry point when missing.

### 8.3. When a token is presented

With `Authorization: Bearer <token>`, the resolver produces a raw token credential; the opaque authentication provider calls the introspector. The AS response `active:true/false`, metadata, scope/audience/expiry are processed next. This is a **different path** from a missing token.

### 8.4. If the endpoint is public

When `/health` is configured with `permitAll()`, having no Bearer token is normal, and the request can reach the controller without introspection. A 200 public health response does not prove protected APIs are also open.

### 8.5. Do not turn a missing token into a privileged anonymous principal

Spring Security may use `AnonymousAuthenticationToken` to represent unauthenticated requests. "Anonymous" is **not** equivalent to an OAuth-authenticated user. If a route uses `permitAll` or a flawed custom rule, anonymous callers could enter the API.

For protected routes, use appropriate `hasAuthority(...)`/`authenticated()` and domain policy; do not carelessly rely on `isAuthenticated()` over a dummy principal synthesized by the application when a token is missing.

## 9. Configuring Spring Boot Resource Server opaque tokens with clear boundaries

### 9.1. Dependency and properties

In a Spring Boot Servlet application, the commonly used starter is:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

YAML example:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

The RS caller secret is the **RS's credential with the AS**; do not use it as a Client access token and do not hardcode it in source. The AS introspection URI is **not** the token endpoint or issuer root.

### 9.2. Illustrative SecurityFilterChain for a Bearer-only API

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> {}));

        return http.build();
    }
}
~~~

This is an **illustrative Servlet API snippet using the Spring Security DSL**, which must be compiled/tested for your Spring Boot/Security version. An alternative DSL syntax is `.opaqueToken(Customizer.withDefaults())`. Never adopt a Bearer starter default without inspecting the filter chain.

**CSRF warning:** `csrf.disable()` is only appropriate for truly stateless APIs that do **not** use browser-sent cookie/session authentication. BFFs or hybrid apps need a separate CSRF policy.

### 9.3. Why disable Basic and formLogin in a Bearer-only API?

If Basic/formLogin is enabled on the same chain, callers might authenticate via another mechanism, allowing requests **without a Bearer token** to satisfy `authenticated()`. That is not necessarily a bug if the product intentionally supports multiple authentication mechanisms, but it **violates the "Bearer-only" contract** if the route is designed that way.

Therefore:

- Enable only Bearer authentication for API routes.
- Disable other authentication mechanisms **when the API does not allow them**.
- Do not open `anyRequest().authenticated()` if new routes need dedicated scopes.
- Use `anyRequest().denyAll()` when policy is missing.
- Test whether HTTP Basic/cookie/session can bypass the route.

### 9.4. Default and custom entry point

A properly configured Resource Server usually uses a Bearer entry point for missing-token requests, producing `WWW-Authenticate: Bearer`. If the application writes a custom `AuthenticationEntryPoint` to return JSON yet **forgets the Bearer challenge**, that is a regression against the HTTP Bearer contract.

A combined approach in an entry point:

~~~text
response.status = 401
response.header["WWW-Authenticate"] = "Bearer realm=\"orders-api\""
response.header["Cache-Control"] = "no-store"
response.body = safeJson({
    error: "authentication_required"
})
~~~

The pseudocode only describes the response; when implementing, protect header encoding, JSON escaping, never log raw tokens, and respect RFC 6750 when error details are present.

### 9.5. Do not force `error="invalid_token"` for missing tokens

Some applications share one error handler for all authentication failures:

~~~java
// ANTIPATTERN: tạo thông báo sai ngữ nghĩa cho request hoàn toàn không có token.
response.setHeader(
    "WWW-Authenticate",
    "Bearer error=\"invalid_token\"");
~~~

If the Authorization header is missing, use a challenge without an error code. When a token is genuinely invalid, the entry point can include `invalid_token` per RFC 6750.

### 9.6. Choosing the right SecurityFilterChain

Many applications have:

- `/api/**`: Bearer opaque access token.
- `/ui/**`: user session/cookie.
- `/admin/**`: admin-specific controls.
- `/actuator/health`: public health.

If a high-priority chain matches `/**` before the API chain, requests may hit the session/Basic policy without a Bearer challenge. Test matchers/order and prevent a "default" chain from accidentally opening protected APIs.

### 9.7. Configuring the resolver to accept headers only

Idea using `DefaultBearerTokenResolver`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;

@Bean
BearerTokenResolver bearerTokenResolver() {
    DefaultBearerTokenResolver resolver =
        new DefaultBearerTokenResolver();

    // Giữ chính sách nhận token ở Authorization header.
    resolver.setAllowUriQueryParameter(false);
    resolver.setAllowFormEncodedBodyParameter(false);

    return resolver;
}
~~~

A resolver bean is only used when wired into Resource Server config per your version; do not **assume the bean takes effect automatically in all setups**. When needed, wire it via the `oauth2ResourceServer(...).bearerTokenResolver(...)` DSL and integration-test it. Do not add custom header/query fallbacks because a Client forgot Authorization.

## 10. Client responsibility: sending credentials intentionally

### 10.1. Correct curl example

~~~bash
curl --request GET \
  --url https://orders.example.test/api/orders/123 \
  --header "Authorization: Bearer <OPAQUE_TOKEN_GIA_LAP>" \
  --header "Accept: application/json"
~~~

The token must be an access token issued by the AS for **orders-api** with the appropriate scope. Tokens taken from a login page, browser cookie, refresh token, or Client secret **do not automatically substitute** for an access token.

### 10.2. Missing-token curl example

~~~bash
curl --include \
  --url https://orders.example.test/api/orders/123
~~~

Expected from a Bearer-only protected API:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
~~~

The AS does not need to be up to answer this case if the request truly has no token.

### 10.3. JavaScript fetch — do not build `Bearer undefined`

~~~javascript
async function loadOrder(accessToken, orderId) {
  if (typeof accessToken !== "string" || accessToken.length === 0) {
    // Không gửi Bearer undefined/null hay chuỗi rỗng.
    // UI/auth flow quyết định cách lấy token hợp lệ.
    throw new Error("Access token is unavailable");
  }

  const response = await fetch("/api/orders/" + encodeURIComponent(orderId), {
    method: "GET",
    headers: {
      "Authorization": "Bearer " + accessToken,
      "Accept": "application/json"
    },
    cache: "no-store"
  });

  if (response.status === 401) {
    // Phân loại challenge và bối cảnh Client, không refresh vô hạn.
    throw new Error("Protected resource requires valid authentication");
  }
  if (!response.ok) {
    throw new Error("API request failed with HTTP " + response.status);
  }
  return response.json();
}
~~~

This is an example of **Client logic**, not a replacement for security frameworks, token storage policies, or OAuth flows. Never print `accessToken` in error logs, analytics, or crash reports.

### 10.4. Token acquisition and race conditions

A Client may call an API immediately at application startup, **before the token acquisition/refresh promise completes**. The first request lacks Authorization; later requests have the token.

Instead of firing requests prematurely and relying on 401 retries:

1. Determine whether the route requires an access token.
2. Complete the OAuth flow or await token store readiness per policy.
3. Verify the token belongs to the right issuer/resource/scope.
4. Attach the credential **once** in the header.
5. Send the request; handle status/challenge per context.
6. Do not store tokens in URLs or insecurely in global browser state.

### 10.5. Do not use a refresh token as Bearer

If the access token is not yet available but the Client has a refresh token, the Client may use the **refresh grant with the AS** if issued and permitted by Client type. It must never send the refresh token to the Resource Server as `Authorization: Bearer ...`. Refresh tokens have a separate trust boundary and lifecycle.

### 10.6. Do not retry infinitely on 401

- Missing token from Client code: fix the failure to attach the Authorization header.
- Invalid token: may acquire/refresh token per OAuth grant policy, with an attempt budget.
- Insufficient scope: requires a different permission/grant, do not refresh tokens with the same scope infinitely.
- AS unavailable during introspection: may indicate a dependency error, not a relogin storm.
- Business forbidden: do not treat as token expiration.

SDKs should inspect **response status + WWW-Authenticate**; the JSON body is supplementary information per the API contract.

## 11. Browser CORS preflight: missing Authorization is normal

A cross-origin browser `fetch` with an `Authorization` header typically performs a **CORS preflight** before the actual request.

### 11.1. Preflight is not the actual protected API request

Illustrative preflight:

~~~http
OPTIONS /api/orders/123 HTTP/1.1
Host: orders.example.test
Origin: https://shop.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

Preflights usually **do not carry a Bearer token**. They ask the server whether the browser is permitted to send the actual request with the Authorization header.

If the API returns 401 to the preflight due to a missing Bearer token, the browser may block the actual request before the token is ever sent. This makes developers think the Bearer token "was lost," when **the actual request never happened**.

### 11.2. CORS policy at the right boundary

An allowed CORS preflight may receive:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://shop.example.test
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 300
Vary: Origin
~~~

These origin, methods, and max-age values are illustrative; production must comply with **CORS allowlist/credential policy** and browser specifications. Never unconditionally reflect any Origin when credentials/cookies are present; do not expose sensitive headers unnecessarily.

### 11.3. Spring Security CORS integration

API configuration can use `http.cors(Customizer.withDefaults())` and a properly registered `CorsConfigurationSource` so CORS is processed before authentication when appropriate.

**Do not treat `OPTIONS /** permitAll` as the sole fix**: ensure the request is a **valid CORS preflight** from an allowed origin, and actual GET/POST requests **still require Bearer**. Do not open all API methods or disable the security filter chain just to get past preflight.

### 11.4. Does the browser block JavaScript from reading WWW-Authenticate?

The browser can receive 401, but cross-origin JavaScript wanting to read the `WWW-Authenticate` header needs the server to expose it via CORS:

~~~http
Access-Control-Expose-Headers: WWW-Authenticate
~~~

Exposing headers must be reviewed under the CORS policy. If not exposed, the frontend may observe HTTP 401 without being able to read the challenge header, making error handling less accurate. **Never try to embed raw tokens in body/URL to "work around CORS."**

### 11.5. DevTools diagnosis

When the frontend reports a missing token:

1. Check whether the inspected request is an **OPTIONS preflight** or the actual GET/POST.
2. Check whether the actual request has `Authorization: Bearer ...` — **do not screenshot/paste real token values**.
3. Check Origin, allowed headers, redirects, and request mode.
4. Check whether a reverse proxy strips Authorization.
5. Test the protected request directly using a synthetic test token or least-privilege staging token.
6. Do not fix CORS with `permitAll` on actual business endpoints.


## 12. Reverse proxy and API Gateway: token sent yet backend sees it missing

In a layered architecture, **the Client sending Authorization** does not guarantee the header reaches the Resource Server. Headers can be stripped, rewritten, or hidden by an authentication proxy, ingress controller, CDN, or service mesh filter.

### 12.1. Flow with a gateway

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant RS as orders-api
    participant AS as Authorization Server

    C->>G: GET /api/orders/123 + Authorization: Bearer O
    G->>G: Route /api/orders/* to orders-api
    Note over G: Lỗi: header Authorization bị strip
    G->>RS: GET /api/orders/123 (no Authorization)
    RS->>RS: Resolver sees no Bearer token
    RS-->>G: 401 WWW-Authenticate: Bearer
    G-->>C: 401 (challenge phải được giữ)
    Note over AS: No introspection by RS
~~~

**The cause lies in the credential transport path**, not the AS revoking the token or the Client failing to log in.

### 12.2. Inspecting header forwarding without leaking tokens

Avoid logging:

~~~text
Authorization: Bearer <TOKEN_GIA_TRI_THAT>
~~~

Instead, emit controlled diagnostics:

~~~json
{
  "event": "resource_server_authentication_required",
  "route": "GET /api/orders/{id}",
  "scheme_seen": "none",
  "authorization_header_present": false,
  "ingress_header_forwarding": "unknown",
  "introspection_attempted": false,
  "correlation_id": "trace-test-123"
}
~~~

Note that even `authorization_header_present` or `scheme_seen` may be sensitive in some environments; restrict telemetry/retention per policy. **Never log raw headers, token prefixes, easily linkable token hashes, URLs containing tokens, or full principals.**

### 12.3. Proxies must preserve the response challenge

A gateway might intercept an upstream 401 and return an HTML login page/JSON while stripping:

~~~http
WWW-Authenticate: Bearer
~~~

Clients will fail to recognize the protected resource challenge per RFC 6750. Gateways should preserve or reconstruct the Bearer challenge **per the API contract** when returning 401 from a protected OAuth resource; do not replace it with cookie redirects for machine-to-machine APIs.

### 12.4. Cross-origin/cross-host redirects

When a Client follows a redirect from `https://api.example.test/orders` to another hostname, the HTTP client/browser may **drop the Authorization header** for security reasons. If the destination returns 401, inspect the redirect chain and hostname configuration source.

**Do not fix this by forwarding Bearer tokens to arbitrary redirect destinations**: that can leak credentials to an attacker. Use canonical API URLs, trusted redirect policies, resource indicators, and proper endpoint routing instead.

### 12.5. Centralized gateway authentication

Two distinct architectures:

| Architecture | Evidence the backend RS needs |
|---|---|
| **Route-only gateway** | Backend receives Bearer and verifies/introspects itself. |
| **Pre-authenticating gateway** | Gateway verifies and passes a **trusted internal identity assertion** to the backend over mTLS/signed metadata. |

If pre-authentication is the approved design, the backend does not necessarily receive the original Bearer, but must have **another protected authentication method**. Do not accept plain Client-supplied `X-User: admin` or `X-Scope: payments:refund`. If the backend route is defined as Bearer-only and the gateway strips the token without passing a trusted assertion, 401 is the right response.

### 12.6. Service mesh and duplicate headers

A proxy might add an Authorization header for outbound AS/mesh while the request already has Bearer. Do not let different layers pick different credentials. Establish a clear header contract, normalize/reject ambiguity, and integration-test at ingress, gateway, sidecar, and application.

### 12.7. Do not attach tokens from cache or connection identity

A gateway must not "remember" the previous request's Bearer token and inject it into a current request missing credentials. HTTP connection reuse, HTTP/2 multiplexing, and proxy pools **do not identify users**. Credentials must belong to the request or an explicit protected session/assertion contract.

## 13. BFF, cookie authentication, and public routes: when "no Bearer" is not an error

### 13.1. Must define each route's authentication contract

The same system may have:

| Route | Permitted credential | When Bearer is absent |
|---|---|---|
| `GET /api/orders/123` (Bearer-only) | OAuth access token | 401 Bearer challenge. |
| `GET /public/products` | No auth required | Public response per route policy. |
| `GET /actuator/health` | Public probe per SRE policy | May return 200 even without token. |
| `GET /ui/orders` (BFF cookie) | Session cookie + CSRF rules per BFF | Can be authenticated via session, no browser Bearer needed. |
| `POST /internal/reconcile` | mTLS/workload token per dedicated contract | Cannot infer from "no Bearer" if route is not Bearer-only. |
| `OPTIONS /api/orders/123` valid CORS preflight | Browser preflight | CORS handler may return 200/204 without token. |

**The bug is protecting the wrong route**, not that every request without Bearer must return 401.

### 13.2. BFF architecture

In a BFF, the browser may send a session cookie to the BFF. **The BFF**, acting as an OAuth Client, manages access tokens and sends Bearer to the downstream Resource Server:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server
    participant RS as orders-api Resource Server

    B->>F: GET /orders with secure session cookie
    F->>F: Verify session, CSRF where applicable
    F->>AS: Obtain/refresh access token if needed
    AS-->>F: Opaque access token for orders-api
    F->>RS: GET /api/orders + Authorization: Bearer O
    RS->>AS: Introspect token O
    AS-->>RS: active=true / aud / scope
    RS-->>F: Order data after authorization
    F-->>B: Browser response
~~~

If a browser request to the BFF **has no Bearer**, it can be completely valid. Yet if the BFF's outbound call to the RS **forgets to attach Bearer**, the RS is right to return 401.

### 13.3. Do not auto-fallback to cookies on Bearer-only APIs

An API accepting both cookies and Bearer without clear separation can face session fixation, CSRF, privilege confusion, or unintended login redirects. If a BFF uses sessions, BFF routes need **CSRF and cookie security**; Bearer-only Resource Server routes should not implicitly accept browser cookies.

### 13.4. Public health needs minimal exposure

A public health endpoint must not accidentally return environment variables, secrets, user info, or admin diagnostics. Configure `permitAll()` only for approved routes; never turn `/api/**` public during an AS outage or when a Client misses a token.

### 13.5. Bearer token present on a public route

Note: even on a `permitAll` route, a Bearer token **that was sent but is malformed** may be rejected by the security filter prior to authorization depending on the filter chain. Do not assume "a public route always returns 200 for any arbitrary Authorization header"; test it directly.

## 14. Backend-to-backend: when a service calls an API but forgets Authorization

### 14.1. One service plays two OAuth roles

`orders-service` receives an opaque Bearer from the frontend → acting as a **Resource Server**. When calling `inventory-api`, it acts as an **OAuth Client** of the inventory API.

~~~text
frontend -> orders-api:
    Authorization: Bearer <TOKEN_O_DANH_CHO_ORDERS>

orders-service -> inventory-api:
    Authorization: Bearer <TOKEN_I_DANH_CHO_INVENTORY>
~~~

If the outbound HTTP client fails to add the header, inventory-api returns a 401 Bearer challenge. This is **no** reason for inventory-api to accept orders' token or open anonymous access.

### 14.2. HTTP client interceptor did not run

Causes:

- Instantiating `new RestClient`/`WebClient` outside the bean registered with the OAuth interceptor.
- Feign client using a configuration different from the standard service setup.
- WebClient filter attaching the token before async acquisition finishes.
- Thread pool/async job lacking the delegated user context.
- Scheduled task running without a user request while code still demands a user token.
- HTTP redirect/URL change causing the client to drop Authorization.
- Retry client reconstructing the request without copying headers.
- Test/mock environments using dummy principals instead of invoking real AS/token acquisition.

Fix this in **OAuth Client/token acquisition wiring**, not by changing Resource Server error handling to pass missing tokens.

### 14.3. Workload vs. delegated user tokens

For scheduled jobs or service-to-service actions, use **Client Credentials** to request an access token for the downstream workload, or **Token Exchange RFC 8693** if the AS supports it and on-behalf-of user delegation is needed. The new token must have the right downstream audience/scope.

Never use:

- The RS introspection client secret as an access token.
- The frontend's refresh token as a downstream Bearer token.
- An inbound opaque token with the wrong audience.
- Client-provided `X-User` as proof of user delegation.
- A global admin service token for all tenants/actions.

### 14.4. Missing token vs. wrong audience

If outbound lacks Authorization → **missing Bearer**. If it has Token O while inventory requires Token I → **token presented but invalid for inventory**, typically 401 invalid_token due to wrong audience. The two cases differ in cause and remediation.

### 14.5. Event-driven jobs should not depend on old request Bearer tokens

An async worker processing a message hours later should not hold a raw user Bearer token in the queue. Use event identity/tenant context with trusted provenance, then acquire a scoped workload credential or reauthorize per business rules at execution time. A worker lacking Authorization on outbound APIs indicates token acquisition architecture needs design, **not permission to drop authentication**.

## 15. Missing Bearer in multi-tenant and multi-Resource-Server systems

### 15.1. Tenant ID does not replace Bearer credentials

Request:

~~~http
GET /t/tenant-a/api/orders/123 HTTP/1.1
X-Tenant-ID: tenant-a
X-User: user-42
~~~

No Bearer token is present. On a Bearer-only Resource Server, self-asserted headers confer no identity. Typically return **401 Bearer challenge**, do not call the AS, and do not read orders for that tenant.

### 15.2. Do not guess the user from domain/subdomain

`tenant-a.api.example.test` may select **tenant routing context**, not automatically grant access to orders. Token tenant/audience and object permissions must still be verified if the endpoint requires OAuth Bearer.

### 15.3. Do not probe another tenant's AS because the token is absent

An anti-pattern:

~~~text
No Authorization header
    -> try introspection using empty token at AS tenant-a
    -> if error, try tenant-b AS
    -> if still error, allow as default tenant
~~~

There is no credential whatsoever to introspect. This fallback chain both wastes AS load and can create a cross-tenant bypass.

### 15.4. When the Client sends a token for the wrong tenant

This is a **different** error from missing Bearer. After introspection, the RS sees token `tenant_id=tenant-a` on a `tenant-b` route and must deny per tenant binding policy. Do not turn the error into missing credential and do not return sensitive metadata about the token's tenant.

### 15.5. Each RS has its own challenge

`orders-api`, `payments-api`, and `inventory-api` may all require Bearer, yet have different scopes/audiences. A Client forgetting Bearer at orders-api gets a 401 challenge; a Client holding a payments-api token must not send it to orders-api to "solve 401." An access token with the right **resource indicator/audience** is needed.

### 15.6. Do not reuse a user session from one tenant for another tenant

If the application uses cookies/BFF, sessions must bind to the right user/tenant and anti-CSRF policy. A Bearer-only API must not pick up a cached tenant-a session when a tenant-b request lacks a token. Never leave stale ThreadLocal/global user contexts across requests.

## 16. Missing Bearer and safety during an AS outage

### 16.1. Two independent error paths

~~~text
Case A: Missing token
  RS sees no Bearer token.
  Protected endpoint requires OAuth authentication.
  => Local 401 Bearer challenge.
  => No AS introspection.

Case B: Token supplied, AS unavailable
  RS has Bearer token O.
  Introspection HTTP times out or AS returns 5xx.
  => Unverifiable token state.
  => Fail closed, dependency response per contract (possibly 503).
~~~

Case B is **not a missing token**, because a credential is present. Case A **does not need the AS**; do not turn every missing-header request into a dependency error just because of an AS outage.

### 16.2. AS HTTP 401 is a caller error, not a user missing token

Request had Bearer; RS called AS yet AS returned 401 because the RS credential expired:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
~~~

This is **the AS rejecting the Resource Server caller**, not the Client failing to send Bearer. Handle rotation/registration and fail closed if no valid cache exists; do not conclude the user's token is inactive.

### 16.3. Do not use stale cache when there is no credential

A cache holding `user-42` metadata from a prior introspection cannot authenticate a request with no token at all; cache entries are bound to **token/issuer/caller/policy context**, never IP, HTTP connection, or "last authenticated user."

### 16.4. No-token requests can generate load without the AS

An attacker may send floods of requests missing tokens to cause a 401 flood. The RS should handle this cheaply:

- Bearer resolver does not call the AS.
- Do not query object databases.
- Apply edge rate limiting/bot controls if needed.
- Do not log excessively per request causing log exhaustion.
- Do not perform refresh token or discovery calls when no credential exists.
- Bound error-body size and allocations.

This way **authentication need not be weakened** to maintain throughput.

### 16.5. Rate limit and 401 precedence

A gateway may return 429 before a request reaches the RS if traffic exceeds rate limits, even when the request has no token. This is a difference in **request processing order**, not a rule that "missing token must always be 401 at every layer." Test/monitor where decisions occur and never let a rate limiter bypass authorization to return data.


## 17. Testing Spring Security for missing Bearer requests

### 17.1. Test objectives

For `GET /api/orders/123` as a protected Bearer-only route:

1. Request without Authorization → **401**.
2. Has `WWW-Authenticate` with Bearer scheme.
3. **Does not** include `error="invalid_token"` when there is no authentication info at all.
4. **Does not** invoke `OpaqueTokenIntrospector` or the AS.
5. **Does not** invoke the order controller/service/database.
6. Does not turn into a 302 login redirect, 403, or 200 via Basic/session/anonymous bypass.
7. Public routes/CORS preflight per policy still work.
8. Sending a synthetic Bearer token via the AS stub → separate validation path, not conflated with missing token.

### 17.2. Resolver unit test

A unit test for `BearerTokenResolver` should check:

| Input | Expectation |
|---|---|
| No Authorization | No token resolved. |
| `Authorization: Basic ...` | Does not resolve Bearer token; Bearer-only route still requires authentication. |
| `Authorization: Bearer <TOKEN>` | Resolves exact raw token. |
| `Authorization: Bearer` | Resolves no token; parser may throw a Bearer authentication exception. |
| `Authorization: Bearer undefined` | Resolves string `undefined` if syntactically valid, then validation must reject it. |
| Duplicate or conflicting Authorization | Layers must not pick different tokens; test parser/proxy behavior. |
| Query `access_token` when resolver allows header only | Does not resolve token from query. |
| Authorization header with token containing `+`, `/`, `=` | If valid token syntax/transport, preserves raw value. |

Do not test with production tokens. Tokens with special characters must conform to Bearer credential grammar and AS handles; never URL-decode the Authorization header automatically.

### 17.3. MockMvc integration: no header → Bearer challenge

Illustrative snippet assuming the Spring Boot test context has a `SecurityFilterChain` and a mock introspector **genuinely wired** into the AuthenticationProvider. The API controller runs only if authenticated:

~~~java
import static org.hamcrest.Matchers.startsWith;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.web.servlet.MockMvc;

// Mock-introspector registration is test-framework/version specific.
// E.g., @MockitoBean in supported Spring Framework versions;
// ensure mock truly replaces the introspector consumed by the filter.
@SpringBootTest
@AutoConfigureMockMvc
class MissingBearerIntegrationTest {

    @Autowired MockMvc mvc;

    // Inject a mock that is wired into the Resource Server provider.
    @Autowired OpaqueTokenIntrospector introspector;

    @Test
    void missingBearerReturnsChallengeWithoutIntrospection()
            throws Exception {

        mvc.perform(get("/api/orders/123"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                startsWith("Bearer")));

        // Valid only if introspector is a Mockito mock.
        verifyNoInteractions(introspector);
    }
}
~~~

**Do not copy this snippet verbatim and expect it to be runnable for every project**: mock introspector/bean configuration is intentionally omitted; Mockito mocks, test controllers, and application context must be built for your Spring version. The primary goal is asserting both the HTTP challenge and the **absence of introspection**. A test may use `@MockitoBean` on supported Spring Framework versions, `@MockBean` on older Spring Boot (deprecated in some versions), or a test configuration defining an explicit mock bean.

### 17.4. Assert absence of `error=invalid_token` when header is missing

A stronger test:

~~~java
import static org.hamcrest.Matchers.not;
import static org.hamcrest.Matchers.containsString;

// After performing GET with no Authorization:
.andExpect(header().string(
    HttpHeaders.WWW_AUTHENTICATE,
    not(containsString("invalid_token"))));
~~~

This is an additional assertion chained onto `MockMvc ResultActions` in a test, not a standalone runnable chain. This reflects the RFC 6750 recommendation **not to include an error code when authentication info is missing**.

### 17.5. Test no business side effects

If the controller/service has a mocked `OrdersService`:

~~~java
// After GET /api/orders/123 without Bearer:
verifyNoInteractions(ordersService);
~~~

Rejecting before domain logic reduces data leakage, lowers DB load, and prevents side effects from unauthenticated requests. If the framework invokes an intentionally non-sensitive monitoring/business helper, still assert **the protected operation did not execute**.

### 17.6. `opaqueToken()` helper does not prove missing-token behavior

~~~java
mvc.perform(get("/api/orders/123")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))));
~~~

This test **intentionally attaches a mock Authentication** to the request, so it cannot prove:

- Requests without Authorization receive 401.
- The Bearer resolver/parser works.
- The Resource Server entry point produces `WWW-Authenticate`.
- AS introspection is not called when the token is missing.
- The gateway does not strip Authorization.

Authorization tests using the helper and **no-header** tests must be kept separate.

### 17.7. Test AS down with no header

The AS stub can be configured to always time out. For a request without Bearer:

~~~text
Given:
    GET /api/orders/123 requires Bearer
    Authorization header absent
    AS stub unavailable

Then:
    RS responds 401 Bearer challenge
    AS stub sees zero introspection requests
    Protected controller/business service not invoked
~~~

If the response becomes 503 merely because the AS is down, the application may be calling introspection without a token or running an improperly placed dependency check.

### 17.8. Test CORS preflight separately

~~~text
OPTIONS /api/orders/123
Origin: https://shop.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
(no Authorization Bearer)

Expected:
    CORS policy handles allowed preflight without demanding Bearer.
    Subsequent actual GET /api/orders/123 without Bearer still 401.
~~~

Do not assert every OPTIONS returns 200; origins/methods outside the allowlist must be handled properly by CORS policy.

## 18. Error Semantics test matrix for missing Bearer token

The response codes in the table represent **expectations under a Bearer-only API contract** and RFC 6750 in defined scenarios. For malformed headers, Spring Security/HTTP stacks may classify `invalid_request` or `invalid_token` differently; test actual values rather than baselessly overriding exceptions.

| ID | Scenario | Expectation |
|---|---|---|
| **B01** | Protected GET API without Authorization. | 401, `WWW-Authenticate: Bearer`. |
| **B02** | Protected POST API without Authorization. | 401, does not execute mutation. |
| **B03** | Request missing header but has query `client_id`. | Do not treat Client ID as token; 401. |
| **B04** | Request missing header but has `X-User=admin`. | Do not trust self-asserted identity; 401. |
| **B05** | Request missing header but has `X-Scope=orders:read`. | Grant no authority; 401. |
| **B06** | Request missing header but has cookie on Bearer-only API. | Do not use cookie for auth if contract forbids; 401. |
| **B07** | Request missing header yet Basic credentials valid for another system. | Do not bypass Bearer-only route. |
| **B08** | No header on public health route. | No Bearer needed; public policy works. |
| **B09** | No header on public catalog. | Public response if genuinely public. |
| **B10** | No header on admin route. | Grant no access; reject per admin auth contract. |
| **B11** | Authorization header present but empty. | Reject/no principal; parser behavior verified. |
| **B12** | `Authorization: Bearer` without token. | Reject malformed/incomplete, do not introspect literal Bearer. |
| **B13** | `Authorization: Bearer   ` spaces only. | Reject, do not create privileged empty token. |
| **B14** | `Authorization: Bearer undefined`. | Do not treat as no header; token string rejected by validation. |
| **B15** | `Authorization: Bearer null`. | Do not treat as valid credential. |
| **B16** | `Authorization: Basic ...` on Bearer-only route. | 401 Bearer challenge, do not accept Basic. |
| **B17** | `Authorization: Token abc` on Bearer-only route. | Do not accept custom scheme outside policy. |
| **B18** | Mixed-case header name `authorization`. | HTTP field names are case-insensitive. |
| **B19** | Lowercase scheme `bearer`. | Parser follows HTTP auth scheme semantics. |
| **B20** | Valid token containing `+`, `/`, `=`. | Do not alter raw token. |
| **B21** | Token containing CRLF/control characters. | Reject header injection/malformed. |
| **B22** | Token/header exceeding max HTTP header size. | Bounded reject (400/431 possibly at proxy). |
| **B23** | Two Authorization headers with different tokens. | No parser differential; reject ambiguous handling. |
| **B24** | Authorization header with comma-separated Bearer tokens. | Do not arbitrarily pick first/last token. |
| **B25** | Different Bearer header and query access_token. | Do not accept multiple presentation methods. |
| **B26** | Only query access_token under header-only policy. | Do not treat query as Bearer credential. |
| **B27** | Only JSON body field access_token. | Do not automatically use body under header-only policy. |
| **B28** | No header, AS healthy. | 401, AS introspection **not called**. |
| **B29** | No header, AS down. | Still 401 local challenge, zero introspection. |
| **B30** | No header, wrong AS caller secret. | Still missing Bearer; do not call AS. |
| **B31** | No header, cache holds previous request's token. | Do not reuse cached principal. |
| **B32** | No header on reused HTTP/2 connection. | Do not inherit another stream's token. |
| **B33** | No header on reused Servlet thread. | Do not reuse thread-local user context. |
| **B34** | No header, controller accesses order DB. | Test must FAIL; protected method must not run. |
| **B35** | No header returns 401 without WWW-Authenticate. | Regression against Bearer challenge contract. |
| **B36** | No header returns error=invalid_token. | Test detects semantic mismatch. |
| **B37** | No header gets Basic challenge from HTTP Basic entry point. | Fix filter chain for Bearer-only API. |
| **B38** | No header gets 302 redirect to login page. | Fix API authentication entry point/chain. |
| **B39** | No header returns 403 due to misconfigured authorization. | Classify/analyze entry point, do not assume Bearer path is right. |
| **B40** | No header returns 200 because `permitAll` on `/api/**`. | Security regression; lock down protected route. |
| **B41** | Real token sent yet AS active:false. | 401 invalid_token, not missing. |
| **B42** | Real token active yet missing scope. | 403 insufficient_scope. |
| **B43** | Real token active yet wrong audience. | Reject token for current resource. |
| **B44** | Real token active yet wrong tenant. | Reject cross-tenant, do not say "missing." |
| **B45** | AS 503 when token is sent. | Fail closed, dependency classification; do not lump with missing. |
| **B46** | AS HTTP 401 due to RS caller secret. | Do not blame Client for missing header. |
| **B47** | AS malformed introspection JSON. | Do not create principal. |
| **B48** | Valid CORS OPTIONS without Bearer. | Preflight handled by CORS handler. |
| **B49** | CORS actual GET without Bearer. | Protected API 401 challenge. |
| **B50** | CORS actual GET with Bearer yet preflight gets 401. | Test detects CORS configuration issue. |
| **B51** | Origin outside allowlist. | CORS denies per policy, do not disable auth. |
| **B52** | Browser needs to read WWW-Authenticate cross-origin. | Expose header per policy if needed. |
| **B53** | Frontend starts before token acquisition. | Do not send `Bearer undefined`; wait/handle auth flow. |
| **B54** | Frontend global token variable unset. | Client detects before request. |
| **B55** | Mobile background task missing token. | Bounded acquisition flow, do not bypass RS. |
| **B56** | BFF browser request uses valid session cookie. | Do not force browser to send Bearer if BFF contract is session. |
| **B57** | BFF outbound to orders-rs forgets Bearer. | RS 401 Bearer challenge; fix BFF OAuth client. |
| **B58** | OAuth Client refresh token sent as Bearer to RS. | Do not accept refresh token as access token. |
| **B59** | Gateway strips Authorization before backend. | Backend 401; test identifies hop dropping header. |
| **B60** | Gateway upstream 401 loses WWW-Authenticate. | Regression; preserve proper challenge. |
| **B61** | Client cross-host redirect drops Authorization. | Diagnose redirect; do not forward credentials to untrusted hosts. |
| **B62** | Gateway replaces Bearer with proxy's Basic credentials. | Do not let backend mistake it for user Bearer. |
| **B63** | Valid gateway pre-auth assertion yet backend configured Bearer-only. | Fix trust contract, do not fake Bearer tokens. |
| **B64** | Direct backend access without Bearer even with Client fake X-User. | No bypass. |
| **B65** | orders-service WebClient fails to attach inventory token. | Inventory 401, fix OAuth outbound integration. |
| **B66** | Retry HTTP client rebuilds request and drops Authorization. | Test captures presence across attempts, without logging raw tokens. |
| **B67** | Feign Client uses different config so omits Bearer. | Inventory 401, fix client-specific config. |
| **B68** | Orders token sent to payments rather than missing. | Reject wrong audience, do not confuse with missing token. |
| **B69** | Public static request gets 401 due to global Bearer requirement. | Test route-specific authorization so public assets are not blocked. |
| **B70** | No-header 401 yet API body contains AS caller secret. | Security test prevents leak. |
| **B71** | No-header response cache reused across users. | Check cache policy/no-store, prevent content leak. |
| **B72** | Gateway rate-limits no-token flood with 429. | Distinguish layer/outcome; still grant no access. |
| **B73** | Client auto-refreshes infinitely when missing Authorization due to bug. | Retry budget/test prevents refresh storm. |
| **B74** | Logs use raw Authorization as metric label. | Redaction/privacy/cardinality test FAILS if leaked. |
| **B75** | Test uses MockMvc opaqueToken() without testing no header. | Add real missing-token integration test. |
| **B76** | Application builds default principal if header is missing. | Test detects fail-open. |
| **B77** | Basic chain's `/**` security matcher matches before `/api/**`. | Test detects wrong Bearer challenge. |
| **B78** | Logged-in session user makes Bearer-only request without token. | Must not authenticate via session outside contract. |
| **B79** | No header on WebSocket handshake using Bearer-only auth. | Reject handshake per protocol, do not promote anonymous connection. |
| **B80** | No header on protected GraphQL operation. | Do not execute sensitive data resolvers. |

### 18.1. What else to verify besides HTTP status?

A passing test should assert:

- `WWW-Authenticate` has the Bearer scheme and **case-appropriate** error details.
- Zero AS HTTP requests when **genuinely no bearer**.
- Zero protected controller/DB side effects.
- Zero identity/session/cache reuse from a prior request.
- No other chain (Basic/formLogin/session) "rescuing" the Bearer-only requirement.
- CORS preflight and actual request handled separately.
- Responses/logs leak no raw tokens, Client secrets, or internal metadata.
- Client SDK does not infinitely refresh/relogin due to a missing-header bug.

### 18.2. Testing without guessing RFC error mapping for malformed headers

For example, `Authorization: Bearer` without a token: Spring's resolver may throw an `OAuth2AuthenticationException` with a framework-defined Bearer error; with a custom resolver, the status may differ. The core criterion is **safe rejection, no introspecting empty tokens, consistent response**. Only assert 400 `invalid_request` when that is the decided and tested contract of the deployment's HTTP parser.


## 19. Case study A: frontend sends `Bearer undefined`

### 19.1. Context

A Single Page Application uses Authorization Code + PKCE per the AS profile and calls `GET /api/orders/123`. At app startup, code fetches the access token asynchronously:

~~~javascript
// ANTIPATTERN — code minh họa lỗi.
let accessToken; // chưa được nạp

fetch("/api/orders/123", {
  headers: {
    Authorization: "Bearer " + accessToken
  }
});
~~~

The actual request can be:

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer undefined
~~~

### 19.2. Why is this error not purely a missing Bearer?

The string `undefined` was placed in the Bearer header, so the RS has a token value (syntactically acceptable to the resolver) and passes it to the introspector. The AS may return:

~~~json
{"active": false}
~~~

Thus, the RS may respond **401 invalid_token**, rather than the **error-code-free** challenge of a completely missing Authorization header.

### 19.3. Anti-pattern when the Client handles the response

Client sees 401 → refreshes token → async fetch reruns while token is still undefined → 401 → refreshes continuously. When many users open the app simultaneously, **the Client generates excess traffic to the AS** and may trigger rate limiting.

### 19.4. Fix at the source

~~~javascript
// Minimized illustration: app controls token acquisition lifecycle.
async function fetchOrder(authClient, orderId) {
  const accessToken = await authClient.getAccessTokenForResource(
    "orders-api"
  );

  if (!accessToken || typeof accessToken !== "string") {
    // Explicit auth state/error, not "Bearer undefined".
    throw new Error("Authentication required before API call");
  }

  const response = await fetch(
    "/api/orders/" + encodeURIComponent(orderId),
    {
      headers: { Authorization: "Bearer " + accessToken },
      cache: "no-store"
    }
  );

  if (response.status === 401) {
    // Handle bounded auth remediation based on challenge/context.
    throw new Error("OAuth credential was not accepted");
  }
  return response;
}
~~~

`authClient.getAccessTokenForResource` is **mock SDK API pseudocode**, not a standard browser/OAuth function. An OAuth Client must follow grant/token storage/resource scope per profile and guard against XSS/secret leaks.

### 19.5. Acceptance tests

| Input | Expected Client behavior |
|---|---|
| Token not ready | Do not send malformed Authorization; wait/display authentication state. |
| Token acquisition canceled by user | Do not retry infinitely and do not send `undefined`. |
| Token present but expired | Bounded refresh if grant permits; never send refresh token to RS. |
| AS down | Do not spam refresh/login. |
| Token wrong audience | Request token for right orders resource per policy. |
| Client intentionally sends no header for testing | Receives 401 Bearer challenge; no order data leaked. |

**Lesson:** The error can originate from the Client token lifecycle, not the Resource Server or AS. Reading accurately **whether Authorization is present** and **the scheme type** (without reading the real value) is the first diagnostic step.

## 20. Case study B: token disappears at the reverse proxy

### 20.1. Context

A Mobile Client presents a valid opaque access token; the gateway routes `/orders/*` to orders-api. A reverse proxy configuration change accidentally omits forwarding the `Authorization` header.

~~~text
Mobile:
    GET https://api.example.test/orders/123
    Authorization: Bearer <TOKEN_O>

Gateway:
    receives Bearer O
    routes to orders-api
    mistakenly strips Authorization

orders-api:
    GET /api/orders/123
    no Authorization -> 401 Bearer challenge
~~~

The AS is healthy and Token O may be completely active. Yet the Resource Server **does not receive the token**, so it does not call introspection.

### 20.2. Distinguishing from a revoked token

If a token was revoked at the AS yet the header reached the RS, the RS would introspect and receive active:false. In the proxy-strip case:

- The AS introspection request count from the RS **does not increase** for failing requests.
- The RS `authorization_header_present=false` event increases.
- The gateway may see the header arrived at ingress (as a boolean only, without logging values).
- The Client sent a token yet receives a 401 with no error code.
- APIs not routed through the new gateway continue working normally.

### 20.3. Eight-step investigation

1. Confirm the Client uses the canonical HTTPS API URL and includes the Bearer header **before the proxy** (safe observation, never storing raw credentials).
2. Check redirect chains from the public domain to upstream.
3. Check gateway/proxy header forwarding configuration.
4. Check whether the gateway uses pre-authentication and intentionally removes the token; if so, the backend must use a trusted assertion contract.
5. Check whether the backend sees scheme Bearer or none.
6. Confirm there are zero RFC 7662 introspection calls for the failing requests.
7. Canary the header-forwarding fix with a least-privilege staging test token.
8. Regression-test requests through the real gateway and direct-backend denial.

### 20.4. What NOT to do to fix it?

- Do not enable `permitAll` on orders-api.
- Do not accept Client-supplied `X-User` instead of Bearer.
- Do not move Bearer into URL query parameters.
- Do not log full Authorization headers for debugging.
- Do not replace `WWW-Authenticate` with an HTML login redirect for mobile/API callers.
- Do not send tokens to hosts outside the allowlist on redirects.

### 20.5. Lesson

**No Bearer at the RS is a local observation; do not assume the Client failed to send a token.** Observe hop by hop to locate where the credential was lost.

## 21. Case study C: BFF and service-to-service both return 401 for different reasons

### 21.1. Frontend browser → valid BFF request without Bearer

A browser with a valid session cookie calls the BFF. The BFF acts as an OAuth Client and makes an outbound request to payments-api.

~~~text
Browser -> BFF:
    Cookie: secure session
    (no Authorization Bearer: bình thường)

BFF -> payments-api:
    Authorization: Bearer <TOKEN_PAYMENTS>
    (required by downstream API)
~~~

When the downstream HTTP client interceptor fails to run, the BFF sends a request **without Bearer** to payments-api. Payments-api returns a 401 Bearer challenge. Developers must not conclude "the browser must send a Bearer token" if the BFF is designed to keep tokens server-side.

### 21.2. Service-to-service without a user session

A scheduled worker calls `inventory-api`, yet its token acquisition relies on a thread-local user context from a previous request. The scheduled task has no user context → outbound requests lack Authorization.

Solution: define a **workload Client Credentials token** or suitable grant for the scheduled job. Never copy a user token from a prior job or turn off inventory authentication.

### 21.3. Comparing responsibilities

| Hop | What does missing Bearer mean? | Responsible team |
|---|---|---|
| Browser → BFF cookie route | May be valid; authenticated via session per contract. | BFF/Identity. |
| BFF → payments-api Bearer-only | BFF OAuth outbound credential is missing. | BFF team. |
| orders-service → inventory-api Bearer-only | Client Credentials/Token Exchange/interceptor missing. | Orders/integration team. |
| Third-party Client → orders-api Bearer-only | Client has not presented the required credential. | Client integrator; RS returns challenge. |
| API Gateway → backend Bearer-only | Gateway may be stripping Authorization or lacks trusted assertion. | Platform/Gateway. |

### 21.4. If the BFF returns errors to the browser

The BFF should **translate error semantics to match the UI/session contract**, while preserving internal technical error details in redacted telemetry. Expired browser sessions and downstream RS missing Bearer are two distinct errors; the BFF should not respond "User logout" for every downstream 401 without classifying first.

### 21.5. Idempotency and retry

If the BFF replays a mutation after receiving 401 and acquiring a token, ensure the action has idempotency semantics (especially payments/refunds). Do not blindly retry every POST just because the API issued a Bearer challenge.

## 22. Monitoring and runbook for handling "missing Bearer token"

### 22.1. Useful metrics

| Suggested metric | Question it helps answer |
|---|---|
| `api_auth_missing_bearer_total` | How many protected requests lacked Bearer credentials? |
| `api_auth_wrong_scheme_total` | Are Clients frequently sending Basic/Token schemes instead of Bearer? |
| `api_auth_malformed_bearer_total` | Are malformed headers or duplicate/multiple presentations increasing? |
| `api_auth_invalid_token_total` | Was a token **sent** yet rejected by RS/AS at validation? |
| `api_auth_insufficient_scope_total` | Was the token active yet missing scope? |
| `api_auth_wrong_audience_total` | Are Clients using tokens for the wrong resource? |
| `api_auth_dependency_unverifiable_total` | Is AS/introspection unavailable separate from missing Bearer? |
| `api_auth_unauthorized_requests_total` | HTTP 401 by route/Client type, must separate reason classes. |
| `api_cors_preflight_denied_total` | Were OPTIONS preflights blocked by CORS policy? |
| `gateway_authorization_header_dropped_total` | Is there evidence the proxy dropped headers (if measurable safely)? |
| `introspection_calls_on_missing_bearer_total` | Should be **0**; detects redundant HTTP calls. |
| `auth_entrypoint_missing_challenge_total` | Are 401 Bearer responses missing WWW-Authenticate? |
| `api_no_token_rate_limited_total` | Is edge rate limiting blocking 401 floods? |

Metric names are suggestions only. **Do not** use raw tokens, RS caller secrets, user emails, full URIs with tokens, or high-cardinality identities in labels. You may use HTTP method, route template, environment, API name, auth outcome class, and deployment revision per policy.

### 22.2. First diagnostic questions

1. Is the endpoint **Bearer-only protected** or public/BFF/cookie?
2. Did the Client send **no Authorization**, wrong scheme, empty token, or literal `undefined`?
3. Is the error on **browser preflight OPTIONS** or the actual API request?
4. Did the gateway/proxy receive Bearer while the backend saw none?
5. Did the RS call AS introspection for the failing request?
6. Does the HTTP response include **`WWW-Authenticate: Bearer`** properly?
7. Is the Client refreshing/logging in infinitely by lumping all 401s together?
8. Which SecurityFilterChain matches the route, and is there a Basic/formLogin/session bypass?
9. Is an AS outage tied to requests carrying tokens, or are all failing requests missing tokens?
10. Were any raw tokens/credentials exposed in logs/screenshots/tickets during debugging?

### 22.3. Fifteen-step runbook

1. **Scope it:** timeframe, API route/method, Client SDK/version, gateway/RS deployment.
2. **Define auth contract:** should the route be Bearer-only, public, mTLS, or BFF session?
3. **Classify the actual request:** no header, wrong scheme, malformed, literal Bearer, valid-looking token.
4. **Read HTTP status and Bearer challenge:** 401 no error vs. 401 invalid_token vs. 403 insufficient_scope vs. 503 dependency.
5. **Verify CORS:** OPTIONS preflight differs from actual GET/POST; verify allow-origin/headers.
6. **Diagnose Client token lifecycle:** race conditions, storage, expired state, token acquisition resource.
7. **Inspect redirects and proxy hops:** header forwarding, canonical URL, trust domains.
8. **Inspect BearerTokenResolver:** reads from header, no arbitrary query/body fallbacks.
9. **Inspect SecurityFilterChain:** route matchers, chain order, session/Basic/formLogin, and fallbacks.
10. **Verify zero introspection on no-token:** if the AS is still called, investigate code injecting default/empty tokens.
11. **Verify no side effects:** protected controller/DB actions do not run for missing credentials.
12. **Inspect entry point:** 401 Bearer challenge survives the gateway; body leaks no secrets.
13. **Canary:** test no header, Basic, malformed Bearer, valid staging Bearer, inactive, and CORS preflight.
14. **Analyze telemetry:** separate missing/invalid/AS outage, verify zero raw token logs.
15. **Post-incident:** fix root cause, add regression tests, enforce Client retry limits, update runbook and owner.

### 22.4. Quick diagnosis table

| Symptom | Likely diagnosis | Remediation |
|---|---|---|
| Browser reports 401 before actual GET. | OPTIONS preflight blocked by auth. | Fix CORS policy/ordering, keep auth on actual requests. |
| Some requests contain `Bearer undefined`. | Client race/uninitialized token store. | Guard token acquisition lifecycle, no infinite auto-refresh. |
| Mobile sends Bearer yet RS logs `scheme_seen=none`. | Proxy strips/redirects; or different Client path. | Trace redacted header presence per hop. |
| RS sees no header and AS introspection 5xx spikes. | Code might call AS despite missing token or unrelated traffic. | Correlate per request; no-token path must make zero AS calls. |
| 401 missing `WWW-Authenticate`. | Faulty custom entry point/gateway transform. | Preserve Bearer challenge per RFC 6750. |
| 302 login page for API Client. | FormLogin/session chain matched wrongly. | Separate Bearer-only API SecurityFilterChain. |
| 403 for no token. | Wrong entry point/anonymous/authorization policy or non-Bearer-only route. | Inspect exception translation and chain. |
| 200 for no-Bearer request on protected route. | `permitAll`, Basic/session bypass, or default principal. | Treat as a security regression/incident. |
| No-token 401 yet body reveals order exists. | Controller/business query ran before authorization. | Block before business logic, minimize error details. |
| Client refreshes infinitely on `invalid_token`. | Missing/invalid semantics conflated, or SDK mishandling. | Distinguish challenge and apply bounded remediation. |
| Gateway rate limiter returns 429 on no-token flood. | Rate limiter runs before RS auth. | Monitor per layer, do not weaken protected permissions. |
| AS down and no-token protected request returns 503. | Auth dependency called without token or global dependency gate. | Fix missing-token path; review contract/service availability by design. |

### 22.5. When is security escalation needed?

- Protected API returns data/side effects without Bearer and without alternative trusted auth.
- Header spoofing or proxy confusion causes another user's identity to be accepted.
- Client tokens/RS caller credentials are logged or sent to untrusted hosts.
- A no-token request reuses another request's principal.
- CSRF/cookie/session bypass on an endpoint declared Bearer-only.
- Cross-tenant data access due to missing-token fallback tenant/user.
- AS outage leads the system to enable `permitAll` or synthesize principals.

These scenarios can be **security incidents**, not mere UX bugs. Preserve evidence via controlled channels; never paste raw tokens into tickets/chat.


## 23. Checklist for implementing a Bearer-only API rejecting missing-token requests

### 23.1. HTTP and RFC 6750

- [ ] Protected APIs are explicitly classified as **Bearer-only**, public, or another authentication mechanism.
- [ ] Requests completely lacking credentials return **401** with `WWW-Authenticate: Bearer` on protected Bearer endpoints.
- [ ] Challenge includes `realm` if desired, without defaulting to `error=invalid_token` when authentication information is absent.
- [ ] Error code `invalid_token` is used only when a Bearer token was presented and deemed invalid per contract.
- [ ] Error code `insufficient_scope` is used only after token/identity is valid yet scope is insufficient.
- [ ] `invalid_request`/400 is handled for malformed/ambiguous Bearer requests per parser contract; tests verify real behavior.
- [ ] Resource Server HTTP 401 is distinguished from AS introspection caller HTTP 401.
- [ ] JSON/Problem Details body (if any) **does not replace** WWW-Authenticate.
- [ ] Error body does not expose raw tokens, refresh tokens, caller secrets, or user/tenant/object details.
- [ ] HTTP status and challenge are preserved across API Gateways/reverse proxies.
- [ ] Response cache policy restricts inappropriate caching of authentication errors.
- [ ] Headers are emitted with proper encoding, preventing header injection from Client-supplied values.

### 23.2. Bearer extraction and SecurityFilterChain

- [ ] Use framework BearerTokenResolver instead of manual parsing when unnecessary.
- [ ] Authorization header is the token source per policy; do not arbitrarily enable query/form fallbacks.
- [ ] Duplicate/multiple presentation methods are not ambiguously accepted.
- [ ] Missing, empty, wrong-scheme, and malformed headers are distinguished.
- [ ] `Bearer undefined`/`Bearer null` are never treated as active tokens.
- [ ] Never use IP, HTTP connection, ThreadLocal, or a previous request's cached user to authenticate a no-header request.
- [ ] HTTP Basic/formLogin/session cannot bypass routes declared Bearer-only.
- [ ] `anyRequest().denyAll()` or default deny applies to routes without explicit policy.
- [ ] Protected endpoints use appropriate required authorities/subject/object authorization.
- [ ] Public endpoints are permitted intentionally and expose no sensitive metadata.
- [ ] CSRF is not disabled on cookie/session routes without a dedicated threat model.
- [ ] Spring Security entry point is tested with no-header requests and Bearer challenges.
- [ ] Multiple SecurityFilterChains are tested for precedence and matcher overlap.

### 23.3. Opaque introspection and dependency resilience

- [ ] **No-token** requests do not call the RFC 7662 introspection endpoint.
- [ ] Only syntactically/contractually valid presented tokens enter the validation path.
- [ ] `active` Boolean from the AS is parsed strictly, without coercing strings to true.
- [ ] Audience, issuer, scope, exp, tenant, and sender proof are still checked when a token is present.
- [ ] AS caller HTTP 401/429/5xx/timeout is not lumped into missing token.
- [ ] AS downtime does not open no-token routes or synthesize principals.
- [ ] Introspection cache is looked up only by proper token/context, never "last principal."
- [ ] Cache TTL does not exceed exp, and stale active entries are not used indefinitely when the AS is unavailable.
- [ ] No-token floods do not generate unnecessary AS load or database load.
- [ ] Timeout/retry/breaker apply to **token-present introspection**, never running with empty tokens.

### 23.4. Browser, BFF, and service-to-service

- [ ] Client token acquisition completes before constructing the Authorization header.
- [ ] JavaScript/mobile SDKs never send `Bearer undefined` or `Bearer null`.
- [ ] Client retries/refreshes are budgeted, avoiding login storms.
- [ ] Valid CORS preflights can be handled without Bearer; actual APIs still require auth.
- [ ] CORS allow origins/methods/headers/expose headers match the browser contract.
- [ ] BFF browser-session hop and BFF→RS Bearer hop are kept distinct.
- [ ] Service-to-service OAuth Clients have token acquisition/interceptors for the right audience.
- [ ] Scheduled jobs do not reuse a previous request's user Bearer token.
- [ ] Refresh tokens/RS caller secrets are never sent as Bearer access tokens.
- [ ] Cross-host redirects do not accidentally forward Bearer credentials to untrusted hosts.
- [ ] Gateways do not strip Authorization on routes requiring backend validation.
- [ ] If the gateway pre-authenticates, the backend receives a protected trusted assertion, not plain spoofable headers.
- [ ] Direct backend access cannot bypass authentication requirements.

### 23.5. Acceptance testing

- [ ] No Authorization → 401 Bearer challenge, **without** default error=invalid_token.
- [ ] Basic-only → cannot bypass Bearer-only route.
- [ ] Empty/Bearer-only/malformed header → rejected, no principal issued.
- [ ] `Bearer undefined` → not confirmed active by AS; Client-side guard tested.
- [ ] Duplicate Authorization headers → no credential ambiguity.
- [ ] Header-only policy does not accept tokens in query/body.
- [ ] No-token + AS healthy/down → **zero introspection calls**.
- [ ] No-token requests do not touch protected controllers/services/databases.
- [ ] Valid token with right audience/scope → access permitted after domain authorization.
- [ ] Expired/revoked token → 401 invalid_token per validation contract.
- [ ] Insufficient scope → 403 insufficient_scope per Bearer contract.
- [ ] AS failure when token is present → fail closed, dependency mapping tested.
- [ ] Public routes and allowed CORS preflights are not mistaken for protected missing-token requests.
- [ ] Gateway preserves Authorization inbound and WWW-Authenticate outbound.
- [ ] Session/cookie/Basic cannot bypass when the API has a Bearer-only contract.
- [ ] No raw tokens, secrets, or sensitive user identifiers appear in error logs/metrics/traces.
- [ ] Cross-tenant/multi-resource wrong-token cases are not "fixed" by dropping Bearer validation.

## 24. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "HTTP 401 always means the access token expired." | 401 can occur due to **missing credentials**; inspect the challenge and request first. |
| "Missing token equals invalid_token." | Having no token to verify differs from sending a token that is invalid. |
| "Missing Bearer should return error=invalid_token." | RFC 6750 recommends **no error code** when no authentication info is present. |
| "A JSON error body alone is enough, no header needed." | Protected Bearer resources require a `WWW-Authenticate` challenge per RFC 6750. |
| "WWW-Authenticate is only for Basic auth." | Bearer is also an HTTP auth scheme with a Bearer challenge. |
| "On 401, switch to 403 so the Client won't re-login." | Status must reflect the cause; missing authentication is normally 401. |
| "No token but has scope header means 403 insufficient_scope." | Self-asserted Client headers do not prove auth; scopes are checked only after a valid token. |
| "No Authorization means the user was revoked." | There is no data to infer token state. |
| "No Authorization still requires introspecting the AS to identify the user." | There is no raw token to introspect. |
| "AS down means missing-token requests should return 503." | No-token 401 is a decision that can be made locally at a Bearer-only RS. |
| "Bearer token means JWT." | Bearer is a usage scheme; the token may be opaque or JWT. |
| "Opaque tokens have no claims so audience/scope checks aren't needed." | The RS uses introspection metadata and policies to validate them. |
| "The RS introspection Basic secret is the Client's Bearer token." | The two credentials belong to different hops and roles. |
| "If the Client hasn't sent a token, the RS uses the token from the prior connection." | Reusing identities/cached principals across requests is forbidden. |
| "Bearer undefined is the same as a missing header." | The header contains a literal token string; validation outcomes may differ. |
| "A Bearer header without a token acts as an empty token." | Reject malformed/incomplete requests; never fake introspection. |
| "Basic auth header should be accepted because the same user logged in." | Bearer-only routes do not accept Basic unless the contract permits it. |
| "Spring Security `authenticated()` guarantees Bearer authentication." | Not if the route also has Basic/cookie/session mechanisms. |
| "`permitAll` temporarily keeps the API working during an AS outage." | That is a fail-open security bypass on a protected route. |
| "CORS OPTIONS without Bearer is a frontend bug." | Preflights normally omit Bearer; CORS and actual requests differ. |
| "Simply permitAll all OPTIONS for CORS security." | Origin/method/header policies and protection of actual APIs are required. |
| "A browser cookie can always replace Bearer." | Only when the route has a dedicated BFF/cookie auth contract. |
| "BFF browser doesn't send Bearer so orders-api must allow anonymous." | The BFF is an OAuth Client and must attach Bearer when calling downstream RS. |
| "Gateway stripping Bearer is an AS bug." | The token can be lost before reaching the RS; the AS was never called. |
| "Seeing no header at RS proves the Client didn't send a token." | Inspect redacted proxy/redirect hops. |
| "Bearer can be forwarded across all redirects." | Leaks credentials to untrusted hosts. |
| "Clients can put Bearer in the URL to fix header issues." | Query tokens easily leak in logs/history/referrers; avoid this. |
| "Duplicate Authorization headers are harmless." | Proxies/backends may pick different tokens, causing auth confusion. |
| "Token present with wrong audience is missing Bearer." | A token was presented, yet is invalid for that RS. |
| "Active token missing scope should also be 401 invalid_token." | RFC 6750 uses 403 insufficient_scope for appropriate missing-scope cases. |
| "Object in another tenant is insufficient_scope." | That can be domain authorization, 403/404 per policy. |
| "AS HTTP 401 caller proves the user didn't present Bearer." | The RS credential may be wrong while introspecting a token the Client did send. |
| "Any RuntimeException from introspector automatically becomes HTTP 503." | Error translation depends on Spring config/version; integration tests are needed. |
| "MockMvc opaqueToken() sufficiently tests no-header behavior." | The helper injects Authentication, bypassing the Bearer resolver/entry point. |
| "Returning 401 from the API is enough, no need to test no side effects." | Must ensure protected services/DBs do not run prior to authorization. |
| "Health 200 proves no routes need auth." | Public health routes differ from protected APIs. |
| "Rate limiter 429 means missing Bearer is valid." | 429 can come from a layer before the RS; it grants no access. |
| "Logging full Authorization helps debugging and is safe due to HTTPS." | Logs are a common leak surface for Bearer credentials; redact them. |
| "Missing Bearer in service-to-service should be fixed with a static admin service token." | Use workload OAuth registration/least privilege per AS/RS contract. |
| "Sending a refresh token directly to the API counts as Bearer access." | Refresh tokens belong to the token endpoint/client grant flow, not access-token credentials. |
| "Without Bearer, we can infer the user from email/query parameters." | Client self-asserted identity is not authentication proof. |

## 25. Self-check questions

1. What does "missing Bearer token" mean in a protected Bearer-only endpoint?
2. Distinguish no Authorization header from `Authorization: Bearer undefined`.
3. In a request without Bearer, can the RS know whether a token has expired/been revoked? Why?
4. By what protocol is an opaque access token verified when present?
5. Why do no-token requests normally not call RFC 7662 introspection?
6. Which response header does RFC 6750 require when a Bearer protected resource lacks credentials?
7. Write the minimal correct HTTP response for a missing Bearer token.
8. Is `realm` mandatory in a Bearer challenge?
9. Why should `error=invalid_token` not be added when authentication information is absent?
10. When a Client uses Basic on a Bearer-only route, what might the challenge look like?
11. Distinguish 401 missing Bearer, 401 invalid_token, and 403 insufficient_scope.
12. When is `invalid_request` per RFC 6750 appropriate?
13. Why can duplicate Authorization headers lead to parser confusion?
14. What risk arises when a request contains both a Bearer header and a query access_token?
15. Why should URL queries not be used to carry access tokens?
16. Does the Bearer HTTP auth scheme prove the token is a JWT?
17. If a token is present yet the AS times out, how should status/logic differ from a missing token?
18. What does an AS HTTP 401 caused by an incorrect RS caller secret mean?
19. Why does an AS outage not necessarily make no-header requests return 503?
20. How should a `BearerTokenResolver` behave when no header is present?
21. What is the role of `BearerTokenAuthenticationFilter` when no token is found?
22. Why is it route authorization/entry point that ultimately triggers 401?
23. What is the responsibility of `BearerTokenAuthenticationEntryPoint`?
24. Why is `BearerTokenAccessDeniedHandler` more relevant to missing permissions after authentication?
25. How can a protected API using `anyRequest().authenticated()` be bypassed via Basic/session?
26. Why should routes without policy have default deny?
27. When might disabling CSRF be appropriate and when is it a risk?
28. Write a `MockMvc` test for no-header → 401 Bearer challenge.
29. How do you assert the introspector was not called in a missing-token test?
30. Why must you assert the business controller did not run even when 401 was received?
31. What does the `MockMvc opaqueToken()` helper fail to prove?
32. Design a no-header test while the AS stub always returns 503.
33. Why might a frontend produce `Authorization: Bearer undefined`?
34. How do you guard token acquisition in JavaScript before calling an API?
35. Why can auto-refreshing on every 401 trigger a refresh storm?
36. Why must refresh tokens never be sent as Bearer to a Resource Server?
37. Describe the difference between a CORS preflight OPTIONS and an actual GET with Authorization.
38. Why can a 401 on an OPTIONS preflight cause the browser to block the actual request?
39. What are the roles of `Access-Control-Allow-Headers: Authorization` and `Access-Control-Expose-Headers: WWW-Authenticate`?
40. Why is `OPTIONS /** permitAll` not a complete CORS security policy?
41. Client sends a token yet a proxy strips the header: what will the RS observe?
42. How do you diagnose a header lost at a hop without logging the raw Bearer?
43. Why not forward Bearer across arbitrary cross-host redirects?
44. How must a pre-authenticating gateway send trusted assertions so the backend cannot be spoofed?
45. Does a browser BFF session request always need a Bearer header?
46. How does a BFF outbound call to orders-api missing Bearer differ from an inbound browser request without Bearer?
47. Which OAuth method should a scheduled job missing Bearer use for its workload?
48. Why not take an access token from a prior user request and attach it to the next request?
49. An orders-api token sent to payments-api: is this a missing-token or wrong-audience error?
50. When a route contains a tenant ID yet lacks Bearer, why does the `X-Tenant-ID` header grant no permission?
51. Why can a public health route omit tokens while orders-api must still return 401?
52. If a protected route returns 302 to a login page for a mobile Client, which config should be checked?
53. When the RS returns 401 without `WWW-Authenticate`, what regression is that?
54. When the AS introspection response is active:false, should the Client retry the same token?
55. When a token is authenticated yet lacks scope, should the Client be forced to re-login as with a missing token?
56. When an object does not belong to the user, why might status 403/404 fit better than Bearer insufficient_scope?
57. Which metrics distinguish no-header, malformed header, invalid token, and AS unavailable?
58. Why must raw access tokens not be used as metric labels or in error logs?
59. How do you defend against no-token floods while preserving Bearer-only authorization?
60. Write acceptance criteria for orders-api covering: missing token, Basic-only, Bearer undefined, valid opaque token, expired token, insufficient scope, AS down, and CORS preflight.

**Remember:** When a request to a **Bearer-only protected API** carries no access token, the Resource Server must normally return **HTTP 401 with `WWW-Authenticate: Bearer`**. RFC 6750 recommends **omitting `error=invalid_token`** if the request contains no authentication information at all. This error occurs **before RFC 7662 introspection**, so **do not call the AS**, do not check old token caches, do not infer the token is expired/revoked, and do not execute protected business logic. Distinguish missing Bearer from **malformed request (invalid_request), invalid token (invalid_token), insufficient scope (insufficient_scope), domain authorization denied, and AS unavailable**. Spring Security, CORS, gateway/BFF, and OAuth Client configurations must remain consistent; never solve missing Bearer with `permitAll`, tokens in URLs, or reusing a prior request's principal.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Boot Reference — Security and OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
