# Missing Tokens

**"Missing token"** (*missing Bearer token*) is the situation where an HTTP request arrives at the **Resource Server** without **carrying an access token in the manner the Bearer token filter is configured to accept**. In Spring Security servlet, **`BearerTokenAuthenticationFilter`** extracts the token from the request (usually via `DefaultBearerTokenResolver`). When there is no token, the filter **continues the filter chain** without **creating a Bearer authentication from that request**; whether the request is permitted to proceed or returns **401** is decided by **downstream filters, `SecurityFilterChain`, and authorization policy**.

This point is critical with **opaque access tokens in OAuth 2.0**. A token can only be sent to the **Authorization Server (AS)** via the **RFC 7662 introspection** endpoint if the Resource Server (RS) actually receives a token value to inspect. When the token is **missing**, there is no token to introspect; one **cannot** conclude "the token expired" or "it was revoked". When a token **is present yet invalid**, the RS must check the trusted source, scope, audience, lifetime, revocation, and domain ACL before granting access.

The **"Missing Tokens"** lesson, part of the **Bearer token filter** chapter in the **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`** module, covers the filter flow, RFC 6750 Bearer challenges, Spring Boot configuration, status codes, public endpoint/CORS/proxy scenarios, security boundaries, fault tolerance, testing, and real-world troubleshooting.

> **Core rule:** **No Bearer token does not mean an invalid token.** For endpoints requiring Bearer authentication, a missing-token request typically results in **401 Unauthorized and `WWW-Authenticate: Bearer`** after the authorization layer rejects it; **no need to call introspection**. For `permitAll()` endpoints, the request can be processed publicly. **Do not synthesize an anonymous principal with business permissions or grant `SCOPE_...` when no token exists.**

## 1. Lesson objectives

After this lesson, learners can:

1. Explain accurately what `BearerTokenAuthenticationFilter` does when `BearerTokenResolver` finds no token.
2. Distinguish **missing**, **malformed**, **invalid**, **expired**, **revoked**, **insufficient scope**, and **AS unavailable**.
3. Understand why a tokenless request can receive **200** on a public route, **401** on a protected route, or other results in applications using multiple authentication mechanisms.
4. Use `SecurityFilterChain` to require Bearer authentication by path/HTTP method.
5. Understand `AnonymousAuthenticationFilter`, `ExceptionTranslationFilter`, `AuthenticationEntryPoint`, and related authorization rules.
6. Apply `WWW-Authenticate` properly and avoid attaching `invalid_token` when no token was sent.
7. Detect cases where a reverse proxy/gateway/client strips the `Authorization` header.
8. Prevent custom resolvers/filters from accidentally treating a missing token as granted permission.
9. Write unit/integration tests proving **no introspection call** and **no side effects** when the token is missing.
10. Separate missing-token handling from caching, revocation, expiry, audience, scope, and AS outages.

## 2. Context: how is a Bearer token sent?

A request with a token:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <opaque-access-token>
Accept: application/json
```

A request missing a token:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
Accept: application/json
```

`<opaque-access-token>` is a placeholder, not a real credential. Opaque access tokens are typically non-self-describing strings; the RS queries the AS via introspection if the request carries a token.

**RFC 6750** specifies how Bearer tokens are used and how protected resources respond when credentials are missing. **RFC 7662** specifies how the AS returns token status when the RS actually has a token to introspect. Neither requires sending an "empty token string" to the AS to guess the cause.

### Two distinct layers

| Layer | Question |
|---|---|
| Token extraction at RS | Does the request carry a Bearer credential via the configured transport? |
| Token introspection at AS | Is the received token value still active and valid for the context? |

**A missing token is an issue at the input extraction/authentication step**, not an introspection result of `active:false`.

## 3. Which cases are considered "missing token"?

In the default servlet Resource Server configuration, Spring usually reads the `Authorization` header. Several scenarios:

| Request | What the resolver typically observes | Classification to note |
|---|---|---|
| No `Authorization` | No Bearer header | **Missing** |
| `Authorization: Basic ...` | Not Bearer in the default resolver | **No Bearer**; a separate Basic mechanism may handle it |
| Token only in query `?access_token=...` | Query transport off by default | **No Bearer to the default resolver** |
| Token only in `access_token` form body | Form transport off by default | **No Bearer to the default resolver** |
| `Authorization: Bearer xyz` | Candidate token present | Proceeds to verification; outcome unknown |
| `Authorization: Bearer` or empty `Bearer ` | Intent to use Bearer but invalid syntax | **Malformed/invalid request**, do not lump with absent header |
| `Authorization: Bearer xyz` and body also contains token | Multiple credential sources | May `invalid_request`/reject per resolver/profile |
| `Authorization` header stripped by gateway | RS does not see Bearer | **Missing at RS**, even if client believes it sent one |

**Important:** Classifying "missing" at the RS is an observation of the **actual HTTP request after the gateway/proxy**, not the client's intent. Custom `BearerTokenResolver` configurations can change transport; evaluate against the **exact resolver and Spring Security version** running.

## 4. Where does `BearerTokenAuthenticationFilter` sit?

In the Servlet stack:

```mermaid
flowchart TD
    C["Client HTTP request"] --> P["DelegatingFilterProxy / FilterChainProxy"]
    P --> F["SecurityFilterChain đã match"]
    F --> R{"BearerTokenAuthenticationFilter: có Bearer token?"}
    R -- "Có" --> A["AuthenticationManager / OpaqueTokenAuthenticationProvider"]
    A --> I["AS introspection: active + metadata"]
    I --> V{"Validation thành công?"}
    V -- "Không" --> E1["Authentication failure / Bearer entry point"]
    V -- "Có" --> CONT["SecurityContext có Bearer Authentication"]
    R -- "Không" --> CONT2["Filter tiếp tục, không tạo Bearer Authentication"]
    CONT --> Z["AuthorizationFilter và các filter còn lại"]
    CONT2 --> Z
    Z --> Q{"Route có đòi xác thực và quyền?"}
    Q -- "Có, chưa đạt" --> E2["ExceptionTranslationFilter → AuthenticationEntryPoint / Deny"]
    Q -- "Đạt hoặc permitAll" --> H["Controller/handler"]
```

**The diagram illustrates the logical flow, not exact source code across all Spring Security versions.** Other filters such as `SecurityContextHolderFilter`, `AnonymousAuthenticationFilter`, CORS, CSRF, exception translation, and additional authentication mechanisms may participate.

### Role of each layer

| Component | Function |
|---|---|
| `FilterChainProxy` | Selects the first `SecurityFilterChain` matching the request |
| `BearerTokenAuthenticationFilter` | Looks for a Bearer token; if present, requests authentication |
| `BearerTokenResolver` | Decides whether tokens come from header, form, or query per configuration |
| `AuthenticationManager` | Invokes the appropriate provider to authenticate |
| `OpaqueTokenAuthenticationProvider` | Uses `OpaqueTokenIntrospector` for opaque tokens |
| `OpaqueTokenIntrospector` | Calls the AS to verify the token and provide principal and scope metadata |
| `AnonymousAuthenticationFilter` | Can place an anonymous authentication when no authentication exists yet |
| `AuthorizationFilter` | Enforces configured access rules |
| `ExceptionTranslationFilter` | Translates certain authn/authz errors into entry point or access denied |
| `BearerTokenAuthenticationEntryPoint` | Returns Bearer challenge when authentication is required |
| `BearerTokenAccessDeniedHandler` | Presents insufficient-permission errors for already authenticated callers |

**`BearerTokenAuthenticationFilter` is not the component that always decides whether an endpoint is public or protected.** It generally handles **the presence and verification of tokens**.

## 5. Standard path: token truly absent

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant B as BearerTokenAuthenticationFilter
    participant R as BearerTokenResolver
    participant X as AnonymousAuthenticationFilter
    participant Z as AuthorizationFilter
    participant E as ExceptionTranslationFilter / EntryPoint
    participant A as AS introspection
    C->>B: GET /api/orders/42 (không Authorization)
    B->>R: resolve(request)
    R-->>B: null (không token)
    B->>X: doFilter tiếp tục
    X->>X: Có thể đặt AnonymousAuthenticationToken
    X->>Z: Áp rule /api/orders/**
    Z-->>E: Không có authenticated principal đủ quyền
    E-->>C: 401 + WWW-Authenticate: Bearer
    Note over B,A: Không có introspection call vì không có token
```

### Preconditions of the diagram

- The endpoint requires Bearer authentication or another valid authentication.
- No trusted authentication is already present from session/form/Basic/mTLS.
- An appropriate Spring Security chain was selected and has a Bearer entry point.
- CORS/preflight or an earlier filter has not already returned a response.

**If any of the above conditions is missing, the outcome may differ.** For example, a `permitAll()` route can let the request reach the handler. If the app supports session authentication and a valid session exists, missing a Bearer token may not reject the request.

### Security invariants

- Do not construct `BearerTokenAuthenticationToken` with `null` or `""` and introspect it.
- Do not assume `active:true` when there is no input.
- Do not automatically add `GrantedAuthority("SCOPE_orders:read")`.
- Do not call AS introspection merely to figure out why a token is missing.
- Do not run business side effects before authorization.
- Do not output PII/tokens in error responses.

## 6. Three states that must not be conflated

**Case A: missing token**

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
```

Can lead to:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
```

**Case B: token present but AS confirms inactive**

```http
GET /api/orders/42 HTTP/1.1
Authorization: Bearer <invalid-opaque-token>
```

Can lead to:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
```

**Case C: valid token but missing required scope**

```http
GET /api/orders/42 HTTP/1.1
Authorization: Bearer <valid-token-without-read-scope>
```

Can lead to:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
```

These examples illustrate responses **following the OAuth Bearer model**; exact headers, error details, and HTTP statuses still depend on handlers/policy/framework version.

### Why distinguish?

| Event | Is there a token to send to AS? | What can be concluded? |
|---|---|---|
| **Missing** | No | No Bearer credential on the chosen transport |
| **Malformed** | Intended Bearer but failed to parse properly | Invalid request; not necessarily a token to introspect |
| **Invalid/inactive** | Yes | AS/validator concluded the token is invalid in context |
| **Insufficient scope** | Yes | Caller is authenticated but lacks authority for the operation |
| **Introspection timeout** | Yes | Token state is **unknown**; do not infer expired/revoked |

**Do not use `error="invalid_token"` for missing tokens just because both may yield HTTP 401.**

## 7. RFC 6750: `WWW-Authenticate` when there is no token

For a protected resource missing credentials, **RFC 6750 section 3** requires responding with a Bearer challenge via `WWW-Authenticate`. Example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
```

- `Bearer` is the scheme.
- `realm` helps the client understand the protection space; use a server-managed value.
- Adding `error` is not necessary.
- When no authentication information was included, RFC 6750 advises **not including an error code or error description** unnecessarily.
- Do not return "token expired" when no token has been received.

### For requests that tried sending a token and failed

```http
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
```

For requests that authenticated but lack scope:

```http
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
```

**Do not echo raw tokens, issuer secrets, full introspection details, or internal details in `error_description`.** A message like `"Token <raw> is missing"` is both semantically wrong and leaks credentials.

## 8. `AnonymousAuthenticationFilter`: having an object does not mean logged in

After the Bearer filter skips a tokenless request, Spring may place an **`AnonymousAuthenticationToken`** in `SecurityContext`. This gives the software a principal representing a guest visitor and supports the `anonymous()` rule.

### Common point of confusion

```java
Authentication a =
    SecurityContextHolder.getContext().getAuthentication();

if (a != null) {
    // KHÔNG được kết luận caller là user đã đăng nhập.
}
```

Even `AnonymousAuthenticationToken.isAuthenticated()` can be truthy per the object's semantics; checking **anonymous vs authenticated** requires using **Spring Security's trust resolver and authorization rules** instead of treating any non-`null` object as valid.

### Proper approach

In HTTP config:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/public/**").permitAll()
    .requestMatchers("/api/**").authenticated()
    .anyRequest().denyAll()
)
```

`authenticated()` here applies framework semantics, **never treating an anonymous principal as a real user**.

**Do not write custom handlers like:**

```java
// KHÔNG AN TOÀN:
if (SecurityContextHolder.getContext().getAuthentication() != null) {
    return allOrders(); // anonymous token cũng có thể khác null!
}
```

## 9. `ExceptionTranslationFilter` and why 401 appears

When a request lacks a token:

1. Bearer filter creates no Bearer authentication, continues the chain.
2. `AnonymousAuthenticationFilter` may set an anonymous context.
3. `AuthorizationFilter` checks whether the request satisfies `authenticated()`/`hasAuthority(...)`.
4. For an anonymous/unauthenticated caller, authorization fails.
5. `ExceptionTranslationFilter` uses the trust resolver/context to invoke **`AuthenticationEntryPoint`** to initiate authentication, usually resulting in **401** in a Bearer-only API.

**This is why 401 typically appears "after the filter"**, rather than `BearerTokenAuthenticationFilter` returning a response itself every time the resolver sees `null`.

### The `AccessDeniedHandler` case

If the caller **is validly authenticated** yet **lacks authority**, the access-denied path usually leads to **403**. Merely seeing HTTP status 403 and concluding "missing token" is wrong.

### Do not catch 401s manually in controllers

If a controller receives an unauthenticated request and returns 401 in business code, **route/filter configuration likely fails to protect it properly**; verify `SecurityFilterChain` rather than moving validation into the controller.

## 10. Configuring Spring Boot Resource Server with opaque introspection

Properties example:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
```

Spring Boot can auto-configure Resource Server if appropriate dependencies/classpath are present. However, properties only state **where the RS queries the AS and with what credentials**; they do not fully define permissions for each endpoint.

### Sample `SecurityFilterChain` bean

```java
import static org.springframework.http.HttpMethod.GET;
import static org.springframework.http.HttpMethod.POST;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/public/catalog/**").permitAll()
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }
}
```

**Read carefully:**

- `GET /api/orders/42` without token → does not satisfy authority → typically **401**.
- `GET /public/catalog/items` without token → `permitAll()` → can be **200** if handler is valid.
- Active token with only `orders:write` hitting GET Orders → typically **403** due to missing `SCOPE_orders:read`.
- An active token with the right scope **must still have audience, issuer, and permission on Order 42 checked** per policy; the snippet only handles HTTP scope.
- Other HTTP methods such as PUT/PATCH/DELETE have not been granted permissions and fall into `denyAll()`.
- There is no `permitAll()` for all of `/api/**`.

**Warning:** This is an illustrative chain without full CORS/CSRF/actuator/session policies. If the app accepts browser cookies/CSRF-sensitive actions, do not disable CSRF just because it is called a Resource Server.

## 11. `permitAll()` does not mean "skip all security filters"

`permitAll()` states that the **authorization layer permits unauthenticated access** to that route. It does not necessarily make the Bearer filter disappear.

### Two situations

**Public route without token:**

```http
GET /public/catalog/items HTTP/1.1
Host: orders.example.com
```

→ Resolver sees no Bearer; filter continues; authorization `permitAll()`; handler can return 200.

**Public route with an invalid Bearer token:**

```http
GET /public/catalog/items HTTP/1.1
Host: orders.example.com
Authorization: Bearer <bad-token>
```

→ The Bearer filter may **attempt to authenticate the token**, then return an authentication error **before** the `permitAll()` authorization rule is evaluated. Therefore, do not promise "permitAll is always 200 regardless of headers".

### When a public endpoint must be completely independent

You can design a **dedicated `SecurityFilterChain`** with a security policy for public routes, while evaluating **CORS, CSRF, sessions, headers, monitoring, and fallbacks**; do not use `web.ignoring()` casually to fix missing-token issues.

## 12. `authenticated()` differs from `hasAuthority("SCOPE_...")`

```java
.anyRequest().authenticated()
```

Only requires **having a valid authentication**. If the system has multiple token/grant types or endpoints needing different permissions, such as Orders read/write, that is insufficient.

```java
.requestMatchers(GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
.requestMatchers(POST, "/api/orders/**")
    .hasAuthority("SCOPE_orders:write")
```

This is **coarse-grained authorization**. When the token is missing, both rule types usually lead to 401 if no other authentication is present. When a valid token is present, scope authorization rules can block with 403.

### Multi-authentication issues

If the same chain enables `httpBasic`, form login, or session authentication, `authenticated()` can be satisfied **without a Bearer token**, for instance via an already logged-in session. To ensure an API **only accepts Bearer**, design a dedicated chain for the right security scheme and test allowed authentication types, rather than assuming it from `authenticated()`.

## 13. Do not send `""` to introspection when the token is missing

With request:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
```

**There is no valid token string**, so normally **there is no POST `/introspect`**.

### Anti-pattern

```java
String token = request.getHeader("Authorization");
if (token == null) {
    token = "";
}
OAuth2AuthenticatedPrincipal principal = introspector.introspect(token);
```

Consequences:

- Causes useless network calls and increases load on the AS.
- Can create a token-oracle/DoS path from tokenless requests.
- Equates missing with `active:false`.
- Masks gateway/client header-dropping bugs.
- Error-prone if a custom introspector assumes an empty string is a test/anonymous token.
- Can be abused by flooding requests without Authorization to trigger introspection.

**Let Spring's `BearerTokenResolver`/filter handle extraction**, and let authorization rules deny protected endpoints if authentication is missing.

## 14. Do not guess `expired` or `revoked` when no token is present

Returning a misleading error like:

```json
{"error":"token_expired","message":"Your access token has expired"}
```

when the request **sent no token** can cause the client to:

- Call the refresh token flow even though the header was merely lost at a proxy.
- Log out unnecessarily.
- Retry login needlessly.
- Mask an API gateway regression.
- Send bursts of requests to the AS, increasing load.

**Better** is to describe the authentication requirement neutrally:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/json

{"error":"unauthorized","message":"Bearer credentials required"}
```

This is an **illustrative custom response body**, not a mandatory body of RFC 6750 or default Spring Security. The HTTP challenge is the important standard signal.

### When to state "expired"?

Only when there is reliable evidence from the AS/validation and the caller error-disclosure policy permits revealing the cause. `active:false` per RFC 7662 **does not itself distinguish expired/revoked/nonexistent**.

## 15. `DefaultBearerTokenResolver` and default token sources

Spring Security provides `DefaultBearerTokenResolver` (Servlet). Key APIs:

```java
DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();

// Các lựa chọn sau TẮT theo mặc định.
resolver.setAllowFormEncodedBodyParameter(false);
resolver.setAllowUriQueryParameter(false);

// Header mặc định là Authorization.
```

**Standard source:** `Authorization: Bearer ...`.

**Sources disabled by default:** `access_token` in query or form-urlencoded body. RFC 6750 lists transmission options, but tokens in URL queries **are not recommended** because they can enter logs, browser history, Referer, and caches.

### Why can query-only be treated as missing?

```http
GET /api/orders/42?access_token=<sensitive-token> HTTP/1.1
Host: orders.example.com
```

Because the default resolver does not enable URI query transport, `resolve(request)` finds no Bearer token in the way it is configured. Protected routes will be denied as lacking an appropriate credential.

**Do not enable query transport just to "fix a 401"** if the application can send an Authorization header. Fix the client/gateway to use standard transport first.

## 16. Configuring a custom Bearer resolver: risks and examples

Spring Security supports replacing Bearer token resolution, e.g., for a header from a **trusted proxy** in a special architecture:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;

@Bean
BearerTokenResolver bearerTokenResolver() {
    DefaultBearerTokenResolver resolver =
        new DefaultBearerTokenResolver();
    resolver.setBearerTokenHeaderName(HttpHeaders.PROXY_AUTHORIZATION);
    return resolver;
}
```

The resolver must be wired into the Resource Server DSL per your version/configuration if auto-wiring does not behave as desired:

```java
http.oauth2ResourceServer(oauth2 ->
    oauth2.bearerTokenResolver(bearerTokenResolver)
         .opaqueToken(Customizer.withDefaults())
);
```

**The wiring example assumes the variable `bearerTokenResolver` is injected**; production code should inject the bean via `@Bean SecurityFilterChain` method parameters, not by arbitrarily calling a factory method.

### Trust boundary

Only use a custom header if:

- The Gateway **strips untrusted headers from the Internet** before setting the controlled value.
- The gateway→RS channel is authenticated/protected so nobody else can send the header directly.
- The contract specifies who is permitted to put tokens into the header.
- Multiple uncontrolled transports are not opened simultaneously, causing ambiguity.
- The header is not logged or forwarded to the wrong services.

**Do not do:** `request.getHeader("X-User-Token")` and grant `ROLE_ADMIN` based on the header's presence. **An unverified header is not proof that the sender is authenticated.**

## 17. "Missing" tokens caused by gateways or reverse proxies

The Client may properly send:

```http
Authorization: Bearer <opaque-token>
```

yet when the request reaches the RS, the header is gone because:

- Proxy/ingress strips `Authorization` by default or security policy.
- CDN/Gateway has misconfigured header-forwarding rules.
- API gateway consumes the bearer token to authenticate but **fails to forward the token** to a downstream service that needs introspection.
- Ingress translates the token into another header that the RS resolver is not configured to read.
- Route rewrite goes to a different service/port.
- Sidecar/mesh policy filters headers.
- Client follows a redirect to another origin and the HTTP library drops Authorization.
- Browser CORS preflight or frontend auth interceptor fails to attach the token to the actual request.

### How to diagnose without leaking tokens

Measure **presence**, do not log values:

```json
{
  "event": "http.auth_header.observed",
  "service": "orders-rs",
  "route": "/api/orders/{id}",
  "authorization_header_present": false,
  "request_id": "req-80e1"
}
```

At the gateway, you can compare request IDs and a safely defined/normalized `bearer_present` boolean. **Do not record raw Authorization headers or full URLs** in APM/tickets.

**If the gateway already authenticated and issued identity assertions**, the RS needs a **different trust contract** to receive the assertion; do not blindly skip all verification just because the gateway says "checked".

## 18. Client-side: why do requests lack tokens despite being logged in?

A frontend may hold a valid login session yet fail to attach the access token at the right time:

1. Access token was issued, but the HTTP interceptor was not registered yet.
2. Request ran before the SDK finished token acquisition.
3. Token was stored in a different module/state (race condition).
4. Cross-origin CORS request did not have the Authorization header configured by the client.
5. BFF holds tokens server-side; the browser **is not allowed to hold tokens**, and must call the BFF on the right origin.
6. A newly created HTTP client does not share the auth interceptor.
7. Redirects dropped Authorization when the host/origin changed.
8. Outbound HTTP client from service A→service B failed to propagate the token (or failed to request a token scoped for B).

### Example of a client sending the proper header

```javascript
async function readOrder(orderId, accessToken) {
  if (typeof accessToken !== "string" || accessToken.length === 0) {
    throw new Error("Access token is unavailable for this call");
  }

  return fetch("/api/orders/" + encodeURIComponent(orderId), {
    method: "GET",
    headers: {
      Authorization: "Bearer " + accessToken,
      Accept: "application/json"
    }
  });
}
```

This code **only illustrates transport**, lacking token acquisition, refresh, secure storage, and error handling; do not log `accessToken` and do not place tokens in URL queries.

**If using a BFF:** The browser can send a session cookie to the BFF, and the BFF uses the server-side access token to call the RS. **Do not force the browser to export raw tokens** just to stop RS 401s if the architecture intentionally keeps tokens out of the browser.

## 19. Public routes, optional authentication, and "missing tokens"

Some APIs are public yet return personalized data if a token is present:

- `GET /catalog`: guests view the catalogue.
- `GET /catalog` with active token: sees account-specific prices/discounts.
- `GET /catalog` with invalid token: may receive 401 right at the Bearer filter.

**Do not assume `permitAll()` makes authentication optional in every sense.** If the app requires "invalid bearer does not block guest fallback", that is a **special risky policy**; the threat model must be explicitly defined, avoiding letting a revoked or forged identity token still receive personalized data.

### Recommendations

- Clearly separate public and protected APIs.
- If a personalized response is needed, have a dedicated endpoint requiring an authenticated token.
- Do not use a fallback `if auth failed then anonymous with elevated partial access`.
- Keep handling consistent for **missing** and **invalid** per public endpoint policy.
- Do not construct a principal from a parsed header whose token failed introspection.

## 20. HTTP methods, route matching, and rule ordering

Misconfigured matchers can create routes that do not require tokens:

```java
// RỦI RO: rule rộng permitAll đứng trước rule bảo vệ.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .requestMatchers("/api/admin/**").authenticated()
);
```

In many configurations, the first matching matcher wins; admin routes may be permitted because they already matched `/api/**`.

### Intentional configuration

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(GET, "/public/**").permitAll()
    .requestMatchers(GET, "/api/orders/**")
        .hasAuthority("SCOPE_orders:read")
    .requestMatchers(POST, "/api/orders/**")
        .hasAuthority("SCOPE_orders:write")
    .anyRequest().denyAll()
);
```

**Test all HTTP methods.** If only GET/POST are protected while PUT/PATCH/DELETE have no rules and a loose fallback, a tokenless client could still reach sensitive routes.

## 21. Multiple `SecurityFilterChain`s and routes outside every chain

`FilterChainProxy` selects the **first matching SecurityFilterChain**. If there is only a single chain `securityMatcher("/api/v1/**")`, requests to `/api/v2/orders` may **not be protected by that chain**.

```java
@Bean
@Order(1)
SecurityFilterChain api(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/v1/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults())
        )
        .build();
}

@Bean
@Order(2)
SecurityFilterChain fallback(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll()
        )
        .build();
}
```

`@Order` imports are omitted. A **fallback deny chain** helps block paths outside intentional configuration. If no chain matches, Spring Security filters may not apply to the request at all — do not blame "Bearer filter saw missing token" if the filter **never ran**.

**Check chain selection** before diagnosing missing tokens. A 200 response on an unfamiliar route might be a matcher gap, not an "anonymous access" feature.

## 22. 401 is not 403: operational meaning

| HTTP | Typical situation | Could it be "missing token"? | Appropriate response |
|---|---|---|---|
| **200** | Public endpoint, no token needed | Yes | Not an error if route is intentionally public |
| **401** | Missing/lacking suitable credential | **Yes** | Send Bearer challenge, check client/header |
| **401** | Bearer token inactive or invalid | No | Check AS/token lifecycle |
| **400** | Malformed Bearer request/transport conflict | Intended to send, but wrong | Fix syntax/transport |
| **403** | Authenticated but missing scope/domain permission | Usually not in Bearer-only APIs | Check `SCOPE_` and ACL |
| **404** | Domain policy avoiding enumeration | Possible in some designs | Maintain consistent policy |
| **429** | Rate limit before/after auth | Possible | Tune traffic; do not bypass auth |
| **503** | AS introspection outage or dependency error | Usually when a token is present | Fail closed; check availability |

**Do not hardcode every auth error to 401 or every RS error to "token expired".** Classify by where it originated and available evidence.

## 23. CORS preflight lacking Authorization is not an expired-token error

Browsers send a **CORS preflight** before the main request:

```http
OPTIONS /api/orders/42 HTTP/1.1
Origin: https://shop.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

Preflight usually **does not carry a Bearer token**; it asks the server whether the subsequent request is allowed to use the Authorization header.

### Key points

- Preflight is not an authenticated business request.
- CORS must be processed **in the right order**, before security checks that treat OPTIONS as requiring Bearer auth.
- No token introspection is needed to answer preflight.
- Allowed origins, methods, and headers must be restricted per policy.
- Do not **open all OPTIONS** or all origins expecting CORS itself to protect business endpoints.
- The actual GET request after preflight still requires a Bearer token and scope.
- CORS allow **does not equate to** granting authentication/authorization.

### Illustrative Spring Security CORS configuration

```java
http.cors(Customizer.withDefaults());

http.authorizeHttpRequests(auth -> auth
    .requestMatchers(GET, "/api/orders/**")
        .hasAuthority("SCOPE_orders:read")
    .anyRequest().denyAll()
);
```

A `CorsConfigurationSource` or matching Spring-integrated CORS configuration is required; do not copy the snippet while omitting allowed origins/headers.

**Symptom:** Browser reports a CORS error right before 401, while curl works. Check preflight and actual client Authorization requests, **do not blame opaque token expiration**.

## 24. Do not disable CSRF arbitrarily when testing missing tokens

For **stateless APIs accepting Bearer tokens in headers**, CSRF requirements differ from systems using session cookies. However, when the same application supports browser sessions/BFF cookies, CSRF can still be a risk.

| Architecture | Consideration |
|---|---|
| Machine-to-machine API, Bearer-only | Bearer headers are not auto-sent by browsers like cookies; evaluate CSRF per threat model |
| Web app session cookie | Browsers auto-send cookies; CSRF protection needed for mutation routes |
| BFF holding opaque tokens server-side | Browser authenticates to BFF via cookie; CSRF at BFF still needs protection |
| Gateway swapping bearer for session | Check how credentials are auto-attached |
| Mixed mode Basic + Bearer + cookies | Accepted authentication methods must be defined per chain |

**Do not disable `csrf()` just to avoid 403 when testing a POST missing a token.** A 403 may be the CSRF filter blocking before auth, not `BearerTokenAuthenticationFilter` detecting a missing token. Test filter ordering and real request methods.

## 25. `WWW-Authenticate`, client refresh, and retry loops

A client may receive a 401 and immediately call the refresh token endpoint, but **401 is not always an expired token**.

### Client-side classification

- 401 **with no token sent**: check auth interceptor/token acquisition, **do not refresh infinitely**.
- 401 `invalid_token` with a sent token: review suitable refresh/reauth policy; do not assume only expired.
- 403 `insufficient_scope`: request a valid scope under a new grant/consent if allowed; **do not retry infinitely with the same token**.
- 503 AS outage: retry API with backoff/budget per policy; **do not wipe the session automatically**.
- 429 rate limit: respect retry-after if published.
- 401 from BFF session layer: may differ from 401 from downstream RS; distinguish caller paths.

**Do not automatically send a refresh token to the Resource Server** to substitute for a missing access token; refresh tokens are used only at the AS/token endpoint and must be protected.

## 26. Introspection caching does not help when no token exists

An introspection cache is keyed by token fingerprint and verification metadata. When a token is **missing**, there is no valid token key to look up.

### Anti-pattern

```text
if no Authorization header:
    use last successfully validated token from previous request
```

This is a severe **credential mix-up / confused deputy** bug: a new user could inherit permissions from a previous request, especially in thread-local contexts, connection pooling, or shared state.

### Principles

1. Each request needs authentication belonging to that exact request/caller.
2. Do not reuse prior Bearer authentication as a default fallback.
3. If sessions are allowed, **design dedicated session authentication**, never grabbing a random "last token".
4. Introspection caching is only used when an appropriate **token value and context** are present.
5. Never allow a `null`/`""` cache key to map to a principal/authorities.
6. Never use positive caching beyond `exp` and never bypass revocation SLOs.
7. Any sender-constrained token also needs proof on the **current request**.
8. Ensure `SecurityContext` does not leak across requests/threads.

**Missing token ≠ cache miss for a present token.** Do not aggregate the two events together if you want accurate AS load analysis.

## 27. Anonymous, mTLS, and other authentication methods

A request without Bearer **can still** be validly authenticated by another mechanism **if the API intentionally configures and allows it**:

- Session authentication from cookies.
- HTTP Basic authentication.
- mTLS client authentication at the gateway/filter.
- Pre-authenticated identity from a trusted proxy with contract and verification.
- Form login in web applications.
- Service-to-service trusted identity via non-OAuth-Bearer mechanisms.

### Therefore ask precisely

**"Missing token" means missing a Bearer token, or missing all authentication credentials?**

A mixed-mode app may return 200 for a request without Bearer that has a valid session. Do not conclude "the filter lets tokenless requests bypass" is a security bug when session mode is **genuinely allowed**.

**Conversely**, if the Orders API contract requires Bearer-only, you must **isolate chains and not enable unintended alternative authentication**. Returning 200 without Bearer via Basic/session when policy forbids it is a security bug.

## 28. Tracing and logging when a Bearer token is absent

Diagnostics must help distinguish "client didn't send" from "AS inactive" without **leaking credentials**.

### Suggested event

```json
{
  "event": "api.authentication.missing",
  "request_id": "req-b47e",
  "service": "orders-api",
  "route": "/api/orders/{id}",
  "method": "GET",
  "auth_scheme": "none",
  "bearer_present": false,
  "http_status": 401
}
```

**Do not log:**

- `Authorization: Bearer <token>`, `Authorization: Basic <secret>`.
- Raw query `?access_token=...`.
- Introspection body `token=...`.
- `Cookie`/`Set-Cookie` session identifiers.
- Full request/response objects or SDK errors containing credentials.
- Unverified user IDs/emails/claims just to explain missing credentials.

### Do not use tokens as metric labels

```text
api_auth_missing_total{service="orders-api",route="/api/orders/{id}"} 42
api_auth_invalid_total{service="orders-api"} 7
api_auth_introspection_unavailable_total{service="orders-api"} 3
```

Use **route templates**, not URLs with queries or user IDs. **Missing requests usually have no authenticated subject**, so do not attach an imagined identity to them.

## 29. Distinguishing missing tokens from proxy header-stripping bugs

**Scenario:** A customer reports login succeeded yet Orders RS returns 401. AS monitoring shows no corresponding increase in introspection traffic.

### Evidence-based reasoning

1. Did the client actually send the Bearer header?
2. Did the header reach the gateway?
3. Did the gateway forward Authorization to the RS?
4. Did the RS select the right `SecurityFilterChain`?
5. Did the resolver look in the right header/transport?
6. Was the request blocked earlier by CORS/CSRF/another filter?
7. Did an alternative authentication mechanism alter the outcome?
8. If the token exists, **AS introspection is the next step**.

If **there is no AS introspection call**, that is **only an indicator** that the token did not reach the provider; it could be missing, a malformed header blocked by the resolver, a cache hit, or a different chain — **not absolute proof** that the client failed to send a token.

### Debugging without exposing tokens

```text
client:  outgoing Authorization present?  true
gateway: inbound Bearer present?        true
gateway: outbound Bearer present?       false
RS:      inbound Bearer present?        false
RS:      resolver outcome?              missing
```

The discrepancy at the gateway forward step explains the 401. Fix gateway policy/header forwarding; **do not disable authentication at the RS**.


## 30. MockMvc testing: missing token must return 401 and not call AS

A proper test for this topic does not just assert status; it must verify **no authentication created**, **no introspection called**, and **no domain handler executed**.

Spring Boot MVC example using `@SpringBootTest`, `@AutoConfigureMockMvc`, and `@MockitoBean` (newer Spring Test; for older versions use compatible mock bean/test configuration):

```java
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class MissingBearerTokenTests {

    @Autowired MockMvc mockMvc;
    @MockitoBean OpaqueTokenIntrospector introspector;

    @Test
    void missingTokenDoesNotCallIntrospection() throws Exception {
        mockMvc.perform(get("/api/orders/42"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                org.hamcrest.Matchers.containsString("Bearer")
            ));

        verifyNoInteractions(introspector);
    }
}
```

**Mandatory assumptions:** Route `GET /api/orders/42` is protected in a chain with `opaqueToken`, no other valid authentication mechanism applies, and the test context actually uses this mock introspector. If the app has session or Basic auth on the route, expecting 401 may be wrong. When real HTTP delegation needs testing, use an **AS stub and raw Bearer headers**, not just bean mocks.

### Verifying zero side effects

```java
// Pseudocode: spy domain service được cấu hình trong test.
@Test
void requestWithoutBearerNeverReadsOrder() throws Exception {
    mockMvc.perform(get("/api/orders/42"))
        .andExpect(status().isUnauthorized());

    verify(orderService, never()).readOrder(anyString());
    verifyNoInteractions(introspector);
}
```

`orderService` is a hypothetical collaborator. For write endpoints, assert **no transaction commits, events/messages, or external calls** occur before auth passes. An HTTP 401 in the response does not prove business side effects never happened.

## 31. Testing public routes and invalid Bearer tokens

A public route under `permitAll()` does not require a token:

```java
@Test
void publicRouteWithNoTokenWorks() throws Exception {
    mockMvc.perform(get("/public/ping"))
        .andExpect(status().isOk());

    verifyNoInteractions(introspector);
}
```

An actual `GET /public/ping` controller must exist. **Do not use `permitAll()` as proof the Bearer filter skips every request.** A public request **with an invalid Bearer token** can still be rejected by the filter before `AuthorizationFilter` reaches the `permitAll()` rule.

### Tests must separate two cases

```text
GET /public/ping, no Authorization         -> public response
GET /public/ping, Authorization: Bearer BAD -> có thể auth failure
```

If a product truly wants public endpoints to **ignore all tokens**, a dedicated chain must be designed and its impact on headers/CORS/CSRF/session tested; do not "swallow" authentication failures while retaining the identity of an invalid token.

## 32. Testing missing, malformed, invalid, and insufficient scope

| Case | Input | Invariant |
|---|---|---|
| **Missing** | No `Authorization` | 401 on protected Bearer-only; **AS not called** |
| **Empty Bearer** | `Authorization: Bearer ` | Malformed/4xx per parser, **no access granted** |
| **Wrong scheme** | `Authorization: Basic ...` | Bearer resolver does not accept; other mechanism only if enabled |
| **Invalid** | `Authorization: Bearer invalid-T` | AS/provider verifies and rejects token |
| **Insufficient scope** | Active token, missing `orders:read` | 403 on GET Orders |
| **Wrong audience** | Active token, right scope but `aud=billing` | Denied by resource policy |
| **AS timeout** | Token present, AS unverified | Unknown; fail closed, possibly 503 |
| **Query only** | `?access_token=T` no header | Default resolver does not use query |
| **Form only** | `access_token` form body no header | Default resolver does not use form |

### Example testing 403 with Spring Security Test

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;

@Test
void validAuthenticationWithoutReadScopeIsForbidden()
        throws Exception {
    mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_billing:read")
        )))
        .andExpect(status().isForbidden());
}
```

`opaqueToken()` **simulates authentication/authorities** to test authorization; it does not call the AS and does not test a custom introspector. To test the real pipeline: send `Authorization: Bearer test-T` and have an AS stub return `active:true/false` with corresponding issuer/audience.

### 401 challenge when token is missing

```java
@Test
void missingTokenDoesNotClaimTokenExpired() throws Exception {
    String challenge = mockMvc.perform(get("/api/orders/42"))
        .andExpect(status().isUnauthorized())
        .andReturn().getResponse().getHeader("WWW-Authenticate");

    assertThat(challenge).contains("Bearer");
    assertThat(challenge).doesNotContain("invalid_token");
    assertThat(challenge).doesNotContain("insufficient_scope");
}
```

`assertThat` is AssertJ; the snippet needs imports and fixtures. Challenge content depends on handlers/config, but **do not fabricate "token expired" when there is no token**.

## 33. Testing filter chain and SecurityContext non-leakage

A subtle bug is reusing `SecurityContext` from a previous request, or a singleton service holding `lastAuthentication`.

```text
Request A: Authorization: Bearer valid-A
    -> principal of tenant-a, result 200

Request B: no Authorization
    -> must NOT inherit A
    -> 401 for protected Bearer-only route
```

### What to assert

- B cannot access A's Orders.
- B does not have `SCOPE_orders:read` from request A.
- B does not trigger introspection with token A.
- B does not use cache key `null`/`""` to retrieve a previously verified principal.
- A request B with a valid designed session **is tested separately**, not mixed into Bearer-only tests.

**Do not store `Authentication` in a shared mutable field**, and do not use `SecurityContextHolder` as storage for user state across requests.

### Multiple `SecurityFilterChain`s

With a chain for `/api/v1/**` and a fallback deny for other paths:

- `/api/v1/orders` without token → 401 per Bearer policy.
- `/api/v2/orders` without token → denied per fallback; status may depend on entry point.
- No chain matching while a sensitive route returns 200 → **security coverage failure**.
- `@Order` and `securityMatcher` must also be tested for URL rewrite/path normalization.

## 34. CORS preflight and CSRF: test without confusing with missing Bearer

Sample preflight request:

```http
OPTIONS /api/orders/42 HTTP/1.1
Origin: https://shop.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

Preflight typically carries no Bearer. Tests must ensure CORS is processed per **origin/method/header allowlist** in the right order, without calling introspection. The **actual GET** request after preflight still requires a token.

**Do not use broad `OPTIONS /** permitAll or disable CORS validation** just to avoid preflight 401s. CORS policy must be configured separately and tested with disallowed origins.

With **session/BFF cookies** and unsafe HTTP methods, a 403 may come from CSRF before authorization logic touches the request; **do not turn off CSRF to "fix missing tokens"**. A pure Bearer-only stateless API has a different threat model, yet still needs testing for whether cookies/implicit credentials are allowed.

## 35. WebFlux: same problem, different components

Spring WebFlux uses **`SecurityWebFilterChain`**, `ServerHttpSecurity`, and **`ServerBearerTokenAuthenticationConverter`**, rather than Servlet `BearerTokenAuthenticationFilter` directly.

| Aspect | Servlet | Reactive WebFlux |
|---|---|---|
| Bearer extraction | `DefaultBearerTokenResolver` / converter by version | `ServerBearerTokenAuthenticationConverter` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| HTTP security builder | `HttpSecurity` | `ServerHttpSecurity` |
| Opaque validation | `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| Rule DSL | `authorizeHttpRequests` | `authorizeExchange` |
| Context | Servlet security context | Reactor security context |

```java
@Bean
SecurityWebFilterChain webfluxApi(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/public/**").permitAll()
            .pathMatchers("/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyExchange().denyAll()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults())
        )
        .build();
}
```

This is a **WebFlux-specific configuration**, requiring reactive imports/dependencies. Do not run blocking introspection clients on the event loop or read principals from Servlet thread-locals in a reactive pipeline.

## 36. Threat model: exploitable flaws from missing tokens

| Threat | Scenario | Defense |
|---|---|---|
| Auth bypass | Custom filter grants `ROLE_ADMIN` if token is null | Never create authorities if unauthenticated |
| Rule bypass | `permitAll("/api/**")` placed before admin rule | Specific matchers + deny fallback + tests |
| Chain gap | No chain matches a protected URL | Catch-all security chain |
| Anonymous confusion | `Authentication != null` treated as user | Trust resolver/framework authorization |
| Context leakage | Tokenless request B keeps principal A | Request-scoped security context, integration tests |
| Header stripping | Gateway drops Authorization | Trusted forwarding, presence-only tracing |
| Trusted header spoofing | Attacker sends `X-User=admin` | Gateway strips untrusted + verifies assertions |
| DoS | Every missing request calls introspection("") | Never call AS when no token; rate limits |
| Credential leak | Logs full headers to debug missing | Structured logging, redaction |
| Incorrect error oracle | Missing reported as expired/revoked | Only reflect actual evidence |
| Auth scheme confusion | Basic/session accepted on Bearer-only route | Separate filter chains and test |
| CSRF regression | Disabling CSRF so tokenless POST avoids 403 | Dedicated CSRF threat model |

### Consolidated policy pseudocode

```text
request -> selected trusted SecurityFilterChain
bearer = configured BearerTokenResolver.resolve(request)

if bearer == ABSENT:
    DO NOT call introspection
    DO NOT construct Bearer Authentication
    continue to authorization policy
else:
    authenticate using trusted AS
    validate token state and resource context

if protected route remains unauthenticated:
    issue Bearer challenge (401)
else if authenticated but lacks scope/domain permission:
    deny (usually 403)
else:
    run domain handler within tenant/ACL constraints
```

This is a **flow model**, not the signature of a Spring Security class. Filters may have different mechanisms/configurations, so testing the actual chain is mandatory.

## 37. Case study: Gateway dropping the Authorization header

After routing traffic through a new API gateway, the application returns 401 while the AS introspection dashboard **sees zero** corresponding calls.

```text
Browser HTTP request:       Authorization present = true
Gateway ingress:            Authorization present = true
Gateway upstream:           Authorization present = false
Resource Server:            Authorization present = false
BearerTokenResolver result:  missing
AS introspection calls:     zero
```

**Hypothesized cause:** Gateway fails to forward Authorization to upstream RS.

### Remediation

1. Use request IDs and boolean header-presence flags across client/gateway/RS, **never printing tokens**.
2. Verify gateway policy, route rewrites, and filters.
3. Verify the RS endpoint/chain and which header the resolver is reading.
4. Fix forwarding/trust contract; do not disable security at the RS.
5. Use synthetic tokens to re-test the client → gateway → RS → AS path.
6. Ensure tokens have the right issuer/audience, right scope, ACL, and revocation policy.
7. Add regression tests: **no token still 401**, valid matching token permitted, foreign audience denied.

**Zero AS calls does not prove with certainty that the header was lost**: it could also be an introspection cache hit, a malformed header blocked early, a request not entering the Bearer chain, or another filter handling it first.


## 38. 72-scenario "Missing Token" test matrix

The cases below are a **test plan**, not a claim that all Spring Security versions return identical HTTP statuses when additional authentication schemes/filters exist. For negative tests, also verify **no data read, no side effects written, and no permissions attached**.

| # | Scenario | Expectation |
|---:|---|---|
| 1 | Protected GET without `Authorization` | 401 + Bearer challenge |
| 2 | Protected GET without `Authorization` | Introspector not called |
| 3 | Protected GET without `Authorization` | Domain handler not executed |
| 4 | Public GET without `Authorization` | Permitted per route policy |
| 5 | Public GET without `Authorization` | No introspection `""` call |
| 6 | Header `Authorization: Basic ...`, Basic disabled | Not treated as Bearer; protected route denies |
| 7 | Header `Authorization: Bearer` without token | Malformed/4xx, not authenticated |
| 8 | Header `Authorization: Bearer ` whitespace only | Parser rejects, no permissions granted |
| 9 | Lowercase `authorization` header | Header name handled case-insensitively |
| 10 | Uppercase `AUTHORIZATION` header | Header name handled case-insensitively |
| 11 | Bearer candidate with nonexistent token | AS inactive → 401 per policy |
| 12 | Query `?access_token=T` without header | Default resolver ignores query |
| 13 | Form-urlencoded `access_token=T` without header | Default resolver ignores form |
| 14 | Bearer header and form body token simultaneously | Ambiguous transport rejected |
| 15 | Two `Authorization` headers with different credentials | Parser/proxy policy safely rejects/normalizes |
| 16 | Custom header contains token yet default resolver | Token not read by resolver |
| 17 | Trusted proxy custom header + configured resolver | Introspection runs when valid token present |
| 18 | Header `X-Role=ADMIN` from Internet | Grants no authority |
| 19 | Unverified `X-User` header | Does not impersonate user |
| 20 | Gateway drops Authorization | RS sees missing, returns 401 |
| 21 | Gateway swaps Bearer scheme for Basic outside contract | Not treated as Bearer |
| 22 | Cross-origin redirect drops Authorization | RS sees missing, does not fail-open |
| 23 | App properly uses cookie/BFF session by design | Browser not required to hold OAuth token |
| 24 | BFF forgets to attach token calling downstream RS | RS rejects; BFF classifies error |
| 25 | Service A calls B without downstream token | B rejects; does not send refresh token |
| 26 | Valid CORS preflight OPTIONS without token | CORS handled per policy |
| 27 | CORS preflight with disallowed origin | No CORS allowance granted |
| 28 | Actual GET after preflight without Bearer | 401 |
| 29 | Cookie-backed POST missing CSRF token | CSRF protects per policy |
| 30 | CSRF filter returns 403 when no bearer | Monitoring does not misclassify as missing scope |
| 31 | Public route with invalid Bearer | Test auth filter before permitAll |
| 32 | Public route without credential | Valid public response |
| 33 | Basic unintentionally enabled on Bearer-only route | Test detects authentication scheme bypass |
| 34 | Session unintentionally enabled | Test detects Bearer-only policy gap |
| 35 | Mixed-mode route intentionally accepting sessions | Allows only intended identity/policy |
| 36 | `authenticated()` route with anonymous context | Does not treat anonymous as user |
| 37 | Custom code `Authentication != null` | Test detects anonymous confusion |
| 38 | Custom code trusts `isAuthenticated()` alone | Security test detects |
| 39 | `permitAll("/api/**")` before sensitive route | Test fails if bypassed |
| 40 | `denyAll()` as default fallback | Unknown route denied |
| 41 | Chain only matches `/api/v1/**` | `/api/v2/**` must not be uncovered |
| 42 | Multiple chains with wrong `@Order` | Test detects route hitting wrong chain |
| 43 | Missing fallback chain | Route coverage test fails |
| 44 | Token has `orders:read` scope, wrong audience | Domain/resource policy rejects |
| 45 | Token has `orders:write` scope hitting read GET | 403 when authenticated |
| 46 | Token has `orders:read` scope hitting write POST | 403 when authenticated |
| 47 | Token with right scope, order belongs to another tenant | Business ACL denies |
| 48 | Revoked token, AS returns inactive | 401 per validation/caching policy |
| 49 | Expired token, no longer active | Deny |
| 50 | AS timeout when client **has no token** | Does not call AS; does not depend on AS to return missing 401 |
| 51 | AS timeout when client **has token** | Unknown; fail closed |
| 52 | AS 200 with `active:false` | Does not create Authentication |
| 53 | AS 200 with string `active:"true"` | Schema rejected |
| 54 | AS response has exact `SCOPE_orders:read` | Does not automatically skip audience/ACL |
| 55 | Cache stores request A's token, request B missing | Does not apply A to B |
| 56 | Null/empty cache key | Does not return a valid principal |
| 57 | Consecutive requests A valid → B missing | B does not inherit A's SecurityContext |
| 58 | Missing token hitting custom introspector wrapper | Wrapper not called if filter sees no token |
| 59 | Missing token flood 10k requests | AS receives zero of the 10k introspection calls |
| 60 | Malformed Bearer flood | Bounded parser/runtime/logging |
| 61 | Query-only bearer candidate appears in access log | Logs contain no raw credentials |
| 62 | Missing 401 with arbitrary `error=invalid_token` | Conformance test fails |
| 63 | Missing 401 with `error=insufficient_scope` | Conformance test fails |
| 64 | Missing 401 without `WWW-Authenticate` | RFC 6750 conformance test fails |
| 65 | 401 error body prints raw token/header | Security test fails |
| 66 | APM captures raw `Authorization` on failure | Redaction test fails |
| 67 | Metrics label uses token/raw request URL | Test fails |
| 68 | `@WithMockUser` test passes yet real no-token request | Raw HTTP test must still reject |
| 69 | MockMvc `opaqueToken()` test passes, real filter unwired | Integration test detects |
| 70 | WebFlux app mistakenly uses Servlet filter | Architecture test fails |
| 71 | Spring Security version upgrade changes resolver/converter | Missing semantics remain tested |
| 72 | Production enables fake `allowAllIntrospector` | Startup/security regression test blocks |

### Minimum expected matrix before release

```text
No Bearer on protected GET:
  status=401; Bearer challenge; AS calls=0; domain calls=0

No Bearer on public GET:
  status=public response; AS calls=0

Invalid opaque Bearer:
  AS validation attempted (unless verified cache exists)
  no business side effect
  denied result

Active opaque Bearer, missing scope:
  authentication succeeds
  authorization denies (typically 403)

Active opaque Bearer, correct scope but wrong audience:
  resource policy denies

AS unavailable with Bearer present:
  no unverified principal
  fail closed

AS unavailable with Bearer absent:
  no introspection needed
  missing credential response according to route policy
```

**When an environment has multiple security schemes**, tests must configure dedicated Bearer-only paths so an already authenticated session/Basic caller is not mistaken for "nobody logged in".

## 39. Case study: public and protected endpoints in one application

Suppose an API has these routes:

```text
GET  /public/health       public
GET  /public/catalog      public
GET  /api/orders/{id}     orders:read
POST /api/orders          orders:write
GET  /api/admin/audit     audit:read + staff policy
```

### Decision per request

| Request | Expected |
|---|---|
| `GET /public/health`, no Bearer | Public response |
| `GET /api/orders/42`, no Bearer | 401 and no introspection |
| `GET /api/orders/42`, active token + read scope | Passes scope check, ACL still applies |
| `GET /api/orders/42`, active token + write-only scope | 403 |
| `POST /api/orders`, no Bearer | 401, does not create order |
| `GET /api/admin/audit`, no Bearer | 401 |
| `GET /api/admin/audit`, Orders token | Denied due to audience/scope/policy |

**Safe design:**

- `permitAll` only on the two public routes.
- Orders routes require `SCOPE_...` authorities.
- Audit route uses separate audience/scope/role/tenant/purpose.
- Default `denyAll()` for unknown routes.
- Domain ACL for Order 42.
- Do not jump from missing token to revoked/expired token.
- Test missing tokens across all methods, not just GET.

A `GET /public/health` request with an invalid token must also be tested: the Bearer filter may reject it even though the route is `permitAll`.

## 40. Implementation checklist when Bearer tokens are missing

### Filter and extraction

- [ ] Identify Servlet vs. WebFlux stack and the right filter/converter.
- [ ] Understand that by default Bearer tokens come from the `Authorization` header.
- [ ] Query/form token transport remains off unless specially required.
- [ ] Resolver distinguishes **missing** from **malformed**.
- [ ] Do not synthesize empty tokens; do not call introspection when there is no token.
- [ ] Do not pull authorities/identity from untrusted custom headers.
- [ ] Do not log raw `Authorization`/query tokens/cookies.
- [ ] No fake `allow-all` authentication in production.

### Endpoints and exception handling

- [ ] Protected routes have authentication/authority requirements.
- [ ] Public routes are explicitly listed, no accidental broad `permitAll`.
- [ ] Rule order, `securityMatcher`, `@Order`, and fallback chains are tested.
- [ ] Missing Bearer on a Bearer-only protected API gives 401 + challenge.
- [ ] Do not include `invalid_token`/`expired` in missing responses without evidence.
- [ ] Valid token missing scope gives 403/`insufficient_scope` when appropriate.
- [ ] Token with right scope still checks issuer/audience/tenant/ACL.
- [ ] Anonymous context is not treated as a real user.
- [ ] Mixed authentication is enabled only on allowed routes.

### CORS/CSRF/gateway/client

- [ ] CORS preflight is handled before auth per policy, without introspection.
- [ ] Actual requests after preflight still require Bearer.
- [ ] Cookie/BFF session endpoints retain appropriate CSRF controls.
- [ ] Client attaches token in header, not passed arbitrarily in query.
- [ ] Gateway does not drop Authorization unintentionally; trusted forwarding is tested.
- [ ] Reverse proxy/CDN redirects and custom header contracts are tested.
- [ ] Troubleshooting logs only presence/outcome, never credentials.

### Testing and operations

- [ ] MockMvc test no-header → 401; verify introspector call count = 0.
- [ ] No-header → service handler not called / zero side effects.
- [ ] Public no-header and public invalid-header tested separately.
- [ ] Bearer malformed, invalid, revoked, wrong audience, missing scope distinguished.
- [ ] AS timeout/503 only tied to requests carrying tokens with unknown validation.
- [ ] Consecutive requests valid → missing do not leak `SecurityContext`.
- [ ] Tests cover multiple chains/fallback and all HTTP methods.
- [ ] WebFlux tests present if using the reactive stack.
- [ ] Alerts categorized by `missing`, `inactive`, `insufficient_scope`, `dependency_unavailable`.
- [ ] No tokens/fingerprints in metric labels.

## 41. 20 self-check questions

**1. Does `BearerTokenAuthenticationFilter` always return 401 itself when `Authorization` is missing?**

No. If the resolver finds no token, the filter typically **continues the chain**; the protected endpoint's authorization policy and entry point are what cause the request to receive 401.

**2. If there is no token, should `introspect("")` be called to get `active:false`?**

No. There is no token for the AS to inspect; that network call is pointless, adds load, and misclassifies the outcome.

**3. Why is missing different from revoked?**

Missing means no credential arrived at the RS on the configured transport; revoked means the token was known to the AS and invalidated per state/policy.

**4. Does a missing-token 401 need `WWW-Authenticate`?**

For protected Bearer resources, RFC 6750 requires a challenge; for example `WWW-Authenticate: Bearer realm="orders"`.

**5. Should `invalid_token` be added to a missing-token 401?**

No. RFC 6750 advises avoiding error codes/descriptions if the request carried no credential; do not infer invalid/expired when no token exists.

**6. Why does `Authentication != null` not prove the user is logged in?**

Because `AnonymousAuthenticationFilter` may set an `AnonymousAuthenticationToken`. Use the trust resolver/framework rules instead of guessing.

**7. Can a `permitAll()` endpoint return 200 when a token is missing?**

Yes, if the handler is valid and no other filter blocks it.

**8. Does a `permitAll()` endpoint ignore an invalid token sent along with the request?**

Not by default. The Bearer filter can authenticate and reject the invalid token before authorization runs.

**9. Why is `403` not the typical Bearer-only result of a missing token?**

Because 403 is usually an authenticated caller lacking authority/domain permission; missing usually triggers the entry point with 401. CSRF/CORS/other filters may create exceptions.

**10. Does Spring read access tokens from `?access_token=...` by default?**

No. `DefaultBearerTokenResolver` uses the Authorization header by default; query/form are disabled.

**11. Should a token missing due to a gateway be fixed with `permitAll()`?**

No. Fix header forwarding/trust contract; do not create an auth bypass.

**12. Does a CORS preflight OPTIONS request carry a Bearer token?**

Usually no. CORS must be handled properly and the main request still requires authentication.

**13. Does a logged-in client mean every request carries a Bearer token?**

No. Interceptors, BFFs, redirects, gateways, race conditions, or separate HTTP clients can cause the RS not to receive a token.

**14. If the AS is down and a request is missing a token, should the RS call the AS to report 503?**

No. Missing credentials do not need the AS. Protected Bearer-only routes can return 401 immediately per authorization policy.

**15. If the AS is down yet a token is present, can the token be assumed expired?**

No. Token state is **unknown**; fail closed, never grant unverified permissions.

**16. What is the main goal of a missing-token test besides 401?**

**Zero introspector calls, zero authentication/authority creation, zero domain handler execution, and zero leakage of sensitive information.**

**17. Why is testing a valid request right before a missing request important?**

To catch request B accidentally reusing request A's `SecurityContext`/principal or faulty caching.

**18. When valid mTLS/session/Basic exists, is 401 mandatory when Bearer is missing?**

Not if policy intentionally permits an alternative authentication mechanism. Bearer-only routes need dedicated chains and clear tests.

**19. Why does zero introspection calls not conclusively prove no token was sent?**

It could be a cache hit, a malformed header, a request not entering the Bearer chain, or another filter/gateway handling it.

**20. Can a token with `SCOPE_orders:read` and the right audience read another tenant's Order?**

No. Business ACL/tenant ownership must still be checked.

## Remember

**A missing token is a condition where the Resource Server cannot find a Bearer credential via the configured resolver; it does not prove the token is expired, revoked, or inactive.** In **Spring Security Servlet**, `BearerTokenAuthenticationFilter` usually **continues the filter chain** when a token is absent, and a **Bearer-only protected endpoint** typically produces **401 Unauthorized with `WWW-Authenticate: Bearer`** via authorization/entry point. A `permitAll()` endpoint can allow tokenless requests; mixed-auth applications can accept Basic/session/mTLS per separate policy.

**Do not call introspection with an empty token, do not create principals/authorities from unauthenticated requests, do not reuse authentication/cache from a prior request, and do not disable protections to fix client/gateway header loss.** Distinguish missing/malformed/invalid/insufficient_scope/unknown, protect CORS/CSRF and filter-chain coverage, and reserve scope/audience/expiry/revocation/ACL checks for when a token is present. Tokenless tests must verify **zero AS calls + zero business side effects** beyond the HTTP status.

### References

- [Spring Security — `BearerTokenAuthenticationFilter` API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationFilter.html).
- [Spring Security — `DefaultBearerTokenResolver` API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/DefaultBearerTokenResolver.html).
- [Spring Security — OAuth 2.0 Bearer Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html).
- [Spring Security — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html).
- [Spring Security — Anonymous Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/anonymous.html).
- [Spring Security — Servlet Architecture / FilterChainProxy](https://docs.spring.io/spring-security/reference/servlet/architecture.html).
- [Spring Security — HTTP Authorization Rules](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html).
- [Spring Security — CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html).
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html).
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750).
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662).
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009).
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700).

**Version note:** Spring Security 7 adds Bearer authentication converter APIs and deprecates certain old setters. Check the Spring Boot BOM, actual security chain, and Javadocs of your project's version. MockMvc/JavaScript/WebFlux/domain snippets in this lesson are examples with stated assumptions; they do not replace production integration/security tests.
