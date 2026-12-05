# APIs Where Clients Actively Send Bearer Tokens

## Learning Objectives

After completing this lesson in the **Application Integration** chapter, learners can:

- Explain the model of an **API accepting a bearer access token actively placed by the client in the `Authorization` header**, distinguishing it from ambient credentials automatically sent by browsers such as session cookies.
- Identify the **exact conditions** under which traditional cookie-based CSRF generally does not apply to a **genuinely bearer-only** endpoint, and recognize exceptions when an API still accepts cookies, HTTP Basic, client certificates, or proxy/BFF-injected credentials.
- Distinguish **access tokens**, **refresh tokens**, **ID tokens**, **CSRF tokens**, **OAuth `state`**, and **Authorization Code + PKCE**; avoid misusing token types.
- Design **SPA, mobile, and CLI** clients that attach Bearer headers, enforce HTTPS, control token storage, expiration, refresh, and `401`/`403` errors, and avoid logging tokens or placing them in URLs.
- Configure **Spring Security OAuth2 Resource Server** on **Servlet** and **Reactive/WebFlux** to validate JWTs or opaque tokens, verify issuer/audience/expiry, and authorize by scopes.
- Configure **CORS** for a cross-origin SPA using an `Authorization` header, permitting `OPTIONS` preflight without requiring an access token, without confusing CORS with authentication/CSRF.
- Prove through testing that an API group exempted from CSRF **does not accept ambient browser credentials**, with no unintended cookie/session fallback paths.
- Combine **CSP, HSTS, HTTP firewall, cookie/session security, XSS defenses, and safe observability logging** within the `SPRING_SECURITY_HTTP_PROTECTION` module.
- Design a regression suite with `MockMvc`, `WebTestClient`, and real HTTP/browser tests; explain why mock JWT tests alone do not prove the decoder and security chain are configured properly.

## 1. What Is a Bearer Token, and What Does "Client Actively Sends" Mean?

A **bearer token** is a credential where **any party possessing/presenting the token** can access resources according to the token's permissions and constraints. In OAuth 2.0 Bearer Token Usage (RFC 6750), the standard and preferred transport is the HTTP `Authorization` header:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJhbGciOi...
Accept: application/json
~~~

`Authorization: Bearer ...` is typically **explicitly added by client code** to the request: SPA JavaScript, a mobile app, a CLI, a server-to-server client, an SDK, or a reverse proxy enforcing its own auth policy. Browsers do not automatically scan `localStorage` and attach `Authorization` to arbitrary requests to an API.

SPA example:

~~~javascript
const token = getCurrentAccessToken(); // Application helper, not a browser API.

const response = await fetch("/api/orders", {
  method: "GET",
  headers: {
    Authorization: "Bearer " + token,
    Accept: "application/json"
  }
});
~~~

If an external website forces a user's browser to open a link or submit an HTML form to `/api/orders`, it **does not know** the `token` held in SPA memory to populate `Authorization: Bearer ...`. That is the fundamental difference from **session cookies automatically sent by browsers**.

However, **"the API uses Bearer" is not sufficient proof that "there is no CSRF."** You must prove the API accepts **only** explicitly client-placed credentials, with **no secondary auth path** via cookies, sessions, Basic auth, or a gateway converting cookies into headers. The rest of this lesson focuses on proving that condition via configuration and testing.

### 1.1. Three Similar-Looking Requests with Different Threat Models

**A. Ambient session cookie:**

~~~http
POST /api/profile HTTP/1.1
Host: api.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/x-www-form-urlencoded

displayName=Changed
~~~

The browser can attach the cookie automatically even though the attacker does not know the session ID. If the endpoint accepts the session cookie without anti-CSRF, a request triggered from an untrusted site can cause state changes.

**B. JWT inside an HttpOnly cookie:**

~~~http
POST /api/profile HTTP/1.1
Host: api.example.com
Cookie: ACCESS_TOKEN=eyJ...
Content-Type: application/x-www-form-urlencoded

displayName=Changed
~~~

A signed JWT and a backend without `HttpSession` **do not eliminate CSRF**: the JWT is still sent automatically by the browser in the cookie.

**C. Access token exclusively in a client-placed Bearer header:**

~~~http
POST /api/profile HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJ...
Content-Type: application/json

{"displayName":"Alice"}
~~~

If the endpoint genuinely accepts **only** this header, an ordinary cross-site HTML form does not know the secret needed to send an equivalent header. Classic **ambient-credential CSRF** risk drops substantially. Nevertheless, an attacker with a stolen token can still call the API **directly**, without needing CSRF.

### 1.2. Client-Placed Token Flow Diagram

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as SPA / Mobile / CLI
    participant AS as Authorization Server
    participant API as Spring Resource Server
    participant D as Service / Database

    U->>B: Act or sign in via appropriate flow
    B->>AS: Obtain access token via authorized flow
    AS-->>B: Access token with audience, scope, expiry
    B->>API: POST /api/orders + Authorization Bearer token
    API->>API: Verify token and authorize
    alt Valid token, sufficient scope
        API->>D: Check business permissions and update
        D-->>API: Result
        API-->>B: 2xx + appropriate payload
    else Missing/invalid/expired
        API-->>B: 401 and WWW-Authenticate where appropriate
    else Authenticated but insufficient permissions
        API-->>B: 403 and safe error details
    end
~~~

This diagram separates the **Authorization Server** (issuing tokens) from the **Resource Server** (API validating tokens). Spring Security's `oauth2ResourceServer()` protects the API; it **does not implement an Authorization Server** to mint tokens.

## 2. Separating Five Different Credential and Proof Concepts

| Concept | Purpose | Typical usage | Do not misuse as |
|---|---|---|---|
| **Access token** | Authorizes the client to call resources per permissions, audience, and lifetime | `Authorization: Bearer ...` | Not inherently an ID token or CSRF token |
| **Refresh token** | Obtains fresh access tokens per Authorization Server policy | Token endpoint, protected storage/rotation | Do not send like an access token to every resource API |
| **ID token (OIDC)** | Conveys authentication event and identity claims to the OIDC client | OIDC client handling sign-in | Do not use as an API Bearer access token unless governed by a formal custom spec |
| **CSRF token** | Proof against request forgery in flows using ambient credentials | Form parameter or custom header verified by server | Not a user authentication credential |
| **OAuth `state`/PKCE** | Defends authorization redirect/code flows against attacks | Client and Authorization Server in OAuth | Does not replace CSRF tokens for cookie-authenticated business POSTs |

An API can use Bearer access tokens for `/api/**` while **still having** an `/auth/refresh` endpoint using a refresh cookie. Those two endpoints have **different CSRF models**; never treat the entire system as uniform bearer-only.

### 2.1. JWTs and Opaque Tokens Are Two Token Formats

A **JWT** is a token format carrying claims, typically verified by the Resource Server for signature, allowed algorithms, and standard claims like `iss`, `aud`, `exp`, and `nbf`. Using JWT/JWS compact serialization, it looks like three dot-separated Base64URL segments. **A JWT is not inherently secure**; all claims and trust anchors must be validated.

An **opaque token** is a string that does not expose self-contained claims for direct Resource Server inspection. The API typically queries an **introspection endpoint** hosted by the Authorization Server to check whether the token is active and inspect its scopes, paired with appropriate caching/revocation policies.

Both JWTs and opaque tokens can travel in a **Bearer header**. The CSRF profile of the **transport** is similar as long as the client explicitly attaches the header and the server accepts no ambient credentials.

### 2.2. "Stateless" Is Not Proof of Bearer-Only

A security chain configured with `SessionCreationPolicy.STATELESS` generally does not create or use `HttpSession` to persist `SecurityContext` across API requests. That is an important architectural layer, **yet it does not prove**:

- A custom authentication filter does not read a JWT from a cookie;
- An API gateway does not accept a session cookie and inject `Authorization` upstream;
- Another security chain does not match before the API chain;
- HTTP Basic/Negotiate is not sent automatically by the browser;
- A cookie-based refresh/logout endpoint did not accidentally land inside a CSRF-exempt `/api/**` matcher.

You must audit **every actual authentication path**, not just a single session policy flag.

## 3. Conditions for Exempting an API from Traditional Cookie CSRF

An endpoint group can generally be considered **bearer-only** only when all of these hold simultaneously:

1. **The Resource Server authenticates solely via a client-placed Bearer header**, accepting neither `JSESSIONID`, JWT cookies, Basic auth, auto-presented mTLS, nor any ambient credential on those routes.
2. **No authentication fallback:** a request lacking `Authorization` is never authenticated even if the browser carries cookies from another app on the same host or an SSO proxy.
3. **Routes and security chains are cleanly separated** from browser/BFF session endpoints, form login, logout, cookie-based token refresh, and protocol callbacks.
4. **Clients on untrusted origins cannot automatically supply the token.** An attacker website cannot forge the user's access token header merely with an HTML form or navigation.
5. **Proven by tests:** cookie-only POSTs are rejected; only a valid Bearer token with sufficient scope succeeds; missing/invalid/expired tokens fail.
6. **All other defenses remain active:** XSS protection, token storage hygiene, scope/audience/issuer validation, resource authorization, HTTPS, CORS, and safe logging.

~~~mermaid
flowchart TD
    A[Does the endpoint perform writes?] -->|No| B[Verify authentication, authorization, read-only GET]
    A -->|Yes| C[List all accepted authentication mechanisms]
    C --> D{Does the browser automatically send at least one accepted credential?}
    D -->|Yes| E[Evaluate and enforce CSRF on this browser path]
    D -->|No| F{Only client-placed Bearer header?}
    F -->|Proven| G[May exempt route from CSRF while protecting tokens]
    F -->|Unclear| H[Keep defensive policy, investigate fallbacks and test]
    E --> I[Keep appropriate CSRF/Origin checks and test writes]
    G --> J[Test cookie-only fails, valid Bearer succeeds]
~~~

**Conditional conclusion:** `csrf.disable()` can be the right choice inside a **strictly Bearer-only resource-server chain**. Never drop it into a web-session configuration or apply it globally merely because the client is an SPA or uses JWTs.

### 3.1. Note That Not All Authorization Headers Behave Alike

`Authorization: Basic ...` can be **cached and automatically attached by browsers** under certain HTTP authentication flows. Client certificates can also be presented automatically during TLS handshakes. Therefore, claiming "it uses an `Authorization` header so there is no CSRF" is **false**.

What must be proven is a **Bearer token obtained and explicitly attached by the client**, not **just any** `Authorization` header or user-agent-supplied credential.

### 3.2. Hybrid APIs and BFFs

~~~text
Browser -- Cookie BFF_SESSION --> BFF -- Authorization Bearer --> Resource API
~~~

The Resource API behind the BFF can be genuinely Bearer-only. However, the **browser → BFF** leg still relies on an ambient credential and requires CSRF evaluation on the BFF. If the backend API also accepts a cookie fallback, either protect that path or remove the fallback.

Another API accepting Bearer headers for access tokens while accepting a cookie for refresh tokens may need **CSRF protection on the refresh endpoint**, even though business endpoints do not rely on cookies.

## 4. Obtaining Access Tokens: Using OAuth2/OIDC in the Right Place

### 4.1. SPA / Browser Public Clients: Authorization Code with PKCE

For an SPA interacting with an Authorization Server, modern OAuth2/OIDC typically uses the **Authorization Code flow + PKCE**:

1. The SPA generates a random code verifier and derived code challenge, plus `state` to bind the authorization response to the initial request.
2. The browser navigates the user to the Authorization Server; sign-in occurs inside the provider-controlled environment.
3. The Authorization Server redirects back to the registered redirect URI with an authorization code and `state`.
4. The client validates `state` and exchanges the code for tokens using the matching code verifier.
5. The SPA holds a short-lived access token per architectural choice and explicitly attaches the Bearer header when calling the Resource API.
6. Upon expiration, the client executes a token refresh or re-authorization flow suitable **for its client type and provider policy**, without assuming every browser context should hold long-lived refresh tokens.

**Never roll a custom login protocol** just because Bearer syntax looks simple. Use a vetted OAuth/OIDC library and configure redirect URIs, PKCE, `state`, token validation, scopes, and trusted origins accurately.

### 4.2. Native Mobile Clients

Mobile apps typically use the **system browser/external user-agent** with OAuth2 Authorization Code + PKCE, receive tokens via a registered redirect, and store them in platform secure storage where appropriate (e.g., Keychain/Keystore or supported SDKs).

Mobile clients explicitly set `Authorization: Bearer` and do not rely on browser cookie sessions for the Resource API. Still evaluate:

- Token exposure via logs/debug builds, backups, clipboard, IPC, or compromised devices;
- Deep-link/app-link redirect URI spoofing or flawed `state`/PKCE validation;
- TLS verification, token lifetimes, refresh rotation, and revocation;
- Server-side per-resource authorization, never trusting device/client-asserted claims.

### 4.3. CLI and Server-to-Server Clients

CLIs can use device authorization flow, Authorization Code + PKCE, or provider-supported flows. Server-to-server workloads can use the **client credentials grant** when the permission model represents the application rather than an end user.

Example Resource API call:

~~~bash
# Token value stored in an environment variable during testing.
curl --fail-with-body \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Accept: application/json" \
  https://api.example.com/api/orders
~~~

Never paste real access tokens into shared shell histories, commit them to repositories, or pass them in query parameters. Environment variables also require proper hygiene (process inspection, CI secret masking, logging controls).

### 4.4. Do Not Confuse Access Tokens with OIDC ID Tokens

An OIDC ID token is intended for the **client** to attest to the authentication event, whereas a Resource Server requires an **access token minted for that resource**. Presenting an ID token as an API Bearer access token breaks audience boundaries and permission models.

**Mandatory requirement:** The API must verify `aud` matches the resource server, a trusted issuer, signature/active status, expiry, and scopes/permissions—never merely decode the payload and trust claims.

## 5. Bearer Tokens Over HTTP: Minimum Security Requirements

### 5.1. Use HTTPS and the Authorization Header

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJhbGciOi...
Content-Type: application/json

{"itemId":"book-1","quantity":2}
~~~

Use HTTPS with standard TLS certificate verification along the entire client→API path. Avoid sending bearer tokens over `http://` in production; an intercepted token can be replayed directly.

Never pass tokens in URLs:

~~~http
GET /api/orders?access_token=eyJ... HTTP/1.1
~~~

Query strings leak via browser history, proxy logs, analytics, tracing, and shared links; a standard Spring Security Resource Server should accept tokens exclusively via headers under a consistent policy. Avoid unnecessary fallback token transports.

### 5.2. Once a Token Is Stolen, Attackers Do Not Need CSRF

A bearer token generally acts as a **possession-by-presentation** credential: anyone presenting the valid token string is treated as authorized within the token's scope. Hence, the primary threat upon compromise is **token theft/replay**, not CSRF.

Mitigate exposure via:

- **Short-lived** access tokens, least-privilege scopes, and API-specific audiences;
- HTTPS, zero token logging, no URL tokens, and scrubbing error/telemetry payloads;
- Revocation/rotation workflows suited to opaque tokens or JWTs and your provider;
- Browser XSS hardening and restricting untrusted scripts;
- For high-assurance workloads, evaluate **sender-constrained tokens** such as DPoP or mTLS-bound access tokens where supported end-to-end; never claim ordinary bearer JWTs resist replay on their own.

### 5.3. HTTP 401 and 403: Do Not Mix Up CSRF and Permissions

In the resource-server model:

| Condition | Typical API outcome | Meaning |
|---|---|---|
| Missing Bearer header on protected route | `401 Unauthorized` | No valid credential provided |
| Malformed Bearer header | `401` | Invalid credential syntax |
| Invalid JWT signature/issuer/expiry | `401` | Token rejected |
| Inactive opaque token | `401` | Rejected by introspection |
| Valid token lacking required scope/authority | `403 Forbidden` | Authenticated, yet lacks permission |
| Valid token & scope, resource belongs to another user | `403`/`404` per policy | Resource-level access check must block |
| Browser reports CORS error | JS may not see any status code | Inspect CORS preflight/response and network |
| Cookie-web POST missing CSRF token | Typically `403` | CSRF filter rejected ambient-credential request |

Spring Security can return a `WWW-Authenticate: Bearer ...` header on auth/permission failures per RFC 6750. Log status/headers safely per policy without **leaking raw tokens or sensitive data in error bodies**.

## 6. Spring Security Servlet: A Genuinely Bearer-Only Resource Server

### 6.1. Scope and Dependencies of the Example

The following example targets **Spring MVC/Servlet** using Spring Security OAuth2 Resource Server to verify JWT access tokens on `/api/**`. A typical Spring Boot setup includes:

~~~text
spring-boot-starter-web
spring-boot-starter-security
spring-boot-starter-oauth2-resource-server
spring-boot-starter-test              (test)
spring-security-test                  (test)
~~~

**Critical assumption:** Access tokens are minted by a trusted Authorization Server and explicitly placed by clients in the `Authorization` header. The API does not read tokens from cookies, exposes no form login or Basic auth on `/api/**`, and does not rely on `HttpSession` to restore authentication.

In an architecture that also includes cookie-session web pages, **separate the security chains**. Never apply one blanket CSRF exemption across all endpoints simply because most APIs use Bearer tokens.

### 6.2. Isolated Resource Server Chain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletResourceServerSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain bearerOnlyApi(HttpSecurity http)
            throws Exception {

        return http
            // This chain applies only to URLs vetted as bearer-only.
            .securityMatcher("/api/**")

            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public/**")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports:read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated()
            )

            // Resource Server does not use sessions to maintain authentication.
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))

            // Disable incidental browser-auth mechanisms in the API chain.
            .formLogin(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)

            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))

            // Valid only after verifying no ambient credentials or cookie
            // endpoints exist under /api/**.
            .csrf(AbstractHttpConfigurer::disable)

            // Needed only when a cross-origin SPA calls the API.
            .cors(Customizer.withDefaults())

            .build();
    }
}
~~~

**Boundary-by-boundary explanation:**

- `securityMatcher("/api/**")` determines **which requests enter this chain**. Do not confuse it with `requestMatchers(...)`, which applies authorization rules **after the chain is matched**.
- `SessionCreationPolicy.STATELESS` means the Resource Server does not use `HttpSession` to save/restore `SecurityContext` across requests. You must still audit **custom filters**, proxy SSO, cookie token resolvers, and sibling chains.
- `formLogin(...disable)` and `httpBasic(...disable)` prevent unintended browser-managed auth prompts on this chain.
- `oauth2ResourceServer(...jwt)` enables Bearer JWT validation backed by the configured `JwtDecoder`.
- `SCOPE_orders:write`/`SCOPE_reports:read` illustrate default scope-to-`GrantedAuthority` mapping. If your issuer uses custom scope claims/formats, configure an explicit converter rather than assuming every token uses the standard `scope` claim.
- `csrf(...disable)` is a **chain-specific threat-model decision**, not general advice to turn off CSRF on web-session applications.
- `cors(...)` never validates tokens; it only governs browser cross-origin access. Pure mobile/CLI clients do not depend on server-side CORS.

If a real project has `/api/auth/refresh` using a refresh cookie, `/api/logout` using a session cookie, or an API accepting a JWT-cookie fallback, **never match this chain across all of `/api/**`**. Narrow the matcher and protect cookie endpoints with anti-CSRF or redesign the contract.

### 6.3. When the Application Also Serves Cookie-Session Web Pages

An **illustrative** second web chain:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

// Add to a configuration class if the system also serves real web sessions.
@Bean
@Order(2)
SecurityFilterChain browserPages(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/css/**", "/login").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .csrf(Customizer.withDefaults())
        .build();
}
~~~

This snippet **belongs to a multi-chain setup**, not a complete standalone file. `/api/**` routes match the `@Order(1)` chain first; remaining web routes use session cookies and **retain CSRF**.

**Test ordering and scope:** If `/api/profile` is accidentally shifted to the web chain or a new route is added under `/auth/**`, Bearer-only/CSRF behavior can differ from expectations. Never infer which matcher runs in production purely from Java filenames or config class names.

### 6.4. Configuring a Trusted JWT Issuer

Spring Boot can configure a JWT Resource Server via issuer URI:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.com/realms/training
~~~

`issuer-uri` here is an **illustrative URI**; replace it with your Authorization Server's real issuer. When initialized with a matching decoder, the Resource Server fetches metadata/JWKs from the issuer to verify signatures and standard token constraints.

**Do not stop at signature checks.** A production Resource Server must verify:

| Check | Purpose |
|---|---|
| **Signature** | Token was genuinely signed with a trusted key and allowed algorithm |
| `iss` | Token originated from the expected trusted issuer |
| `aud` | Token was issued specifically for **this resource API** |
| `exp`, `nbf` | Token has not expired and is within its valid time window |
| `scope`/`scp` | Granted permissions for the API action |
| Resource ownership | Whether the user or client is allowed to act on the specific record |
| Token type/usage | Reject ID tokens or tokens meant for other resources even if decoding succeeds |
| Key rotation/revocation | Accept rotated keys per JWK policy and honor real revocation strategy |

By default, Spring Security versions may verify signatures and claims like issuer/timestamps when configured with `issuer-uri`, yet **application audience (`aud`) must be explicitly configured or validated for your version**. Never assume every decoder checks the resource audience automatically.

### 6.5. Example: Validating JWT Audience with a Validator

This demonstrates **the technique** using a trusted JWK Set URI and an explicit issuer/audience validator. URIs must come from trusted Authorization Server metadata and be managed per environment.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
class JwtValidationConfig {

    private static final String ISSUER =
        "https://auth.example.com/realms/training";

    private static final String JWK_SET_URI =
        "https://auth.example.com/realms/training/protocol/openid-connect/certs";

    private static final String EXPECTED_AUDIENCE =
        "orders-resource-api";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(JWK_SET_URI)
            .build();

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            if (jwt.getAudience().contains(EXPECTED_AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }

            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "Token is not intended for this resource API",
                    null));
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(ISSUER),
                audienceValidator));

        return decoder;
    }
}
~~~

**Notes:**

- This is an **alternative to property-based decoder auto-configuration**: defining a custom `JwtDecoder` bean overrides auto-configured decoder selection. Avoid competing configurations where you have to guess which bean wins.
- The URI/issuer/audience values here are **sample placeholders**; never use them in production. Externalize them to controlled environment configuration instead of hardcoding in real classes.
- `JwtValidators.createDefaultWithIssuer(...)` combines version-appropriate default checks with issuer validation; the audience validator adds resource-API targeting.
- Allow only trusted signing algorithms, JWKS from trusted issuers, bounded clock skew, and proper key rotation. Never accept `alg: none` or fetch key locations supplied inside attacker-controlled tokens.
- For multi-tenant issuers, maintain an explicit trusted-issuer allowlist rather than treating arbitrary `iss` claims as URLs to fetch (risking SSRF and trust confusion).

### 6.6. Scope Authorization and Per-Resource Permissions

When the Resource Server sees `orders:write` in `scope`, the default JWT authentication converter maps it to `SCOPE_orders:write`. `.hasAuthority("SCOPE_orders:write")` checks **endpoint-level capability**.

However, a token carrying `orders:write` **must not automatically be allowed to edit every user's orders**.

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
class OrderApi {

    private final OrderService orders;

    OrderApi(OrderService orders) {
        this.orders = orders;
    }

    record OrderUpdate(String note) {}

    @PatchMapping("/api/orders/{orderId}")
    ResponseEntity<Void> update(
            @PathVariable String orderId,
            @RequestBody OrderUpdate body,
            org.springframework.security.core.Authentication authentication) {

        // Identify subject/client from trusted claims and verify
        // ownership/tenant in the service layer.
        orders.updateIfAuthorized(
            authentication.getName(), orderId, body.note());

        return ResponseEntity.noContent().build();
    }
}
~~~

`OrderService` is an **application service you must implement**, not a default Spring Security class. Enforce resource ownership, tenant isolation, input validation, auditing, and transactions; method security can help, yet never rely solely on route scopes.

### 6.7. Opaque Token Introspection as an Alternative to JWTs

If the Authorization Server issues **opaque access tokens** requiring Resource Server introspection, a typical Spring Boot configuration looks like:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${INTROSPECTION_CLIENT_ID}
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
~~~

And in the Resource Server chain, replace JWT configuration with:

~~~java
.oauth2ResourceServer(oauth2 -> oauth2
    .opaqueToken(Customizer.withDefaults()))
~~~

**JWT and opaque token configurations target distinct token contracts**—never mix both and expect Spring to auto-detect arbitrarily. `Introspection client-secret` must come from a real secrets manager; the YAML expression above is an **environment configuration placeholder**, not a real secret.

With introspection, verify the `active` flag, audience/resource, scopes, Authorization Server trust, and caching/error behavior when tokens are revoked. Note that the introspection call from Resource Server to Authorization Server is **server-to-server**, not browser CORS.

## 7. CORS for Cross-Origin SPAs Using Only Bearer Headers

### 7.1. CORS Is Still Required When Frontend Calls a Cross-Origin API

Suppose the SPA runs at `https://spa.example.com` and the API at `https://api.example.com`. The SPA sends:

~~~javascript
await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "omit",
  headers: {
    Authorization: "Bearer " + accessToken,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ itemId: "book-1" })
});
~~~

`credentials: "omit"` instructs the browser not to automatically attach cookies or ambient HTTP credentials via `fetch`'s credentials mode; **the explicit `Authorization` header placed by the client is still sent if browser/CORS rules allow it**. This cleanly illustrates a Bearer-only API.

Because `Authorization` is not a CORS-safelisted request header, the browser typically sends an **OPTIONS preflight**:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://spa.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

Preflight **contains no access token** and **requires no authentication**. The API must approve the origin, method, and headers before the browser dispatches the actual POST.

### 7.2. Servlet CorsConfigurationSource Without Cookies

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletBearerCorsConfig {

    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();

        cors.setAllowedOrigins(List.of("https://spa.example.com"));
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"));

        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type"));

        // Credentialed CORS cookies are not needed for a bearer-only API.
        cors.setAllowCredentials(false);
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();

        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

**Scope:** `setAllowCredentials(false)` does not block JavaScript from explicitly setting `Authorization: Bearer`. Its goal is to **avoid granting CORS permission for browsers to use ambient cookies/sessions**; the Resource Server still validates every incoming Bearer token. In complex browser/proxy setups, test actual requests to confirm.

- Never reflect arbitrary `Origin` headers or use `allowedOriginPatterns("*")` just to silence frontend errors.
- Allowlist only genuinely trusted frontend origins and needed methods/headers.
- Never equate a **CORS allowlist** with authentication or authorization: non-browser clients or attackers with stolen tokens can still call the Resource API directly.
- If the SPA also uses cookies on another site for login/logout/refresh, **isolate policies for those endpoints** instead of applying bearer-only rules there.
- With a same-origin frontend behind a reverse proxy, CORS is usually unnecessary for same-origin fetches; access token protection and authorization still apply.

### 7.3. Cookieless/Tokenless Preflight Must Not Return 401

Spring Security's CORS integration must run **before** the chain requires Bearer authentication. In Section 6.2's `HttpSecurity`, we configured:

~~~java
.cors(Customizer.withDefaults())
~~~

alongside the matching `CorsConfigurationSource`.

A valid preflight receives the CORS policy, for example:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://spa.example.com
Access-Control-Allow-Methods: GET,POST,PUT,PATCH,DELETE,OPTIONS
Access-Control-Allow-Headers: Authorization,Content-Type
Access-Control-Max-Age: 1800
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

`Access-Control-Allow-Credentials: true` is unnecessary because this setup **does not rely on browser cookie credentials**. If preflights return `401`, check security/CORS filter ordering and the CORS source path pattern before altering authorization rules. Never mark all `POST` endpoints `permitAll` to "fix" `OPTIONS`.

### 7.4. The Actual Request Still Undergoes Token and Scope Checks

After preflight, the browser sends the actual request:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Origin: https://spa.example.com
Authorization: Bearer ACCESS_TOKEN_VALID
Content-Type: application/json

{"itemId":"book-1"}
~~~

The Resource Server must:

1. Verify the access token is valid against issuer, audience, expiry, and signature/active status.
2. Check authorities/scopes for POST.
3. Enforce resource ownership and tenant permissions in business logic.
4. Validate payload and execute the transaction.
5. Return status/body along with CORS headers for the trusted SPA origin.

**Passing CORS is not proof of a valid Bearer token.** If the actual request lacks a token, it must still be rejected per policy even though the browser cleared preflight.

### 7.5. Same-Origin SPA Still Isolating Cookie Auth

Being same-origin does not force an SPA to rely on cookies when calling a Resource Server in Bearer-only mode. The client can pass `credentials:"omit"`, yet **the server must still reject cookie-only requests** to prove no session fallback exists.

If the SPA and web forms share one hostname, carefully review security chain ordering, cookie scope, and login/logout routes; never rely solely on frontend `omit` to claim the API never accepts cookies.

## 8. SPA Client: Managing Access Tokens and Calling APIs

### 8.1. In-Memory Tokens Are a Storage Choice, Not "XSS Immunity"

Simple client example:

~~~javascript
// Tokens are obtained solely through a verified OAuth/OIDC flow.
// Never mint tokens on the frontend.
let accessToken = null;

function setAccessToken(token) {
  if (typeof token !== "string" || !token.trim()) {
    throw new Error("Invalid access token");
  }
  accessToken = token;
}

function clearAccessToken() {
  accessToken = null;
}

async function bearerFetch(path, options = {}) {
  if (typeof path !== "string" || !path.startsWith("/api/")) {
    throw new Error("Resource path must belong to /api/");
  }

  const url = new URL(path, "https://api.example.com");
  if (url.origin !== "https://api.example.com" ||
      !url.pathname.startsWith("/api/")) {
    throw new Error("Refusing to send token to another origin");
  }

  if (!accessToken) {
    throw new Error("Missing access token");
  }

  const headers = new Headers(options.headers ?? {});
  headers.set("Authorization", "Bearer " + accessToken);

  return fetch(url.toString(), {
    ...options,
    headers,
    credentials: "omit",
    mode: "cors",
    redirect: "error"
  });
}
~~~

**Code illustrates token transport only.** Production apps should use a vetted OAuth2/OIDC library for token lifecycles, refresh/rotation, login/logout errors, and network handling—never invent tokens or blindly accept tokens from untrusted query strings.

Safety highlights:

- Send access tokens only to the **intended API origin**; never forward `Authorization` headers across redirects to another host.
- Never place tokens in URLs, analytics, console logs, or error-reporting payloads.
- Never attach an `Authorization` header to an arbitrary attacker-supplied URL.
- `redirect:"error"` helps catch unexpected redirects here; if an API legitimately redirects, design explicitly and test that tokens do not leak.
- `credentials:"omit"` keeps the browser from attaching unneeded cookies, **yet does not prove the backend rejects cookie fallbacks**.
- Same-origin XSS scripts can still read or misuse in-memory tokens by calling legitimate code paths; memory-only storage does not prevent XSS.

### 8.2. JSON POST API Example

~~~javascript
async function createOrder(itemId) {
  const response = await bearerFetch("/api/orders", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ itemId })
  });

  if (response.status === 401) {
    throw new Error("Access token missing, expired, or rejected");
  }

  if (response.status === 403) {
    throw new Error("Access token lacks permission for this action");
  }

  if (!response.ok) {
    throw new Error("Order creation failed: " + response.status);
  }

  return response.json();
}
~~~

In our example configuration, `/api/orders` requires `SCOPE_orders:write`. We **do not send a CSRF token** on the proven bearer-only path, yet access token validation, input validation, authorization, and idempotency remain mandatory.

### 8.3. Never Blindly Retry POSTs When a Token Expires

A safe refresh strategy considers:

- Token is nearing expiration and the client holds a valid refresh mechanism;
- Controlled single retry only for **safe/idempotent** requests where appropriate;
- For transactional POSTs, avoid blind retries that could cause **duplicate orders**, double charges, or repeated mutations;
- Implement backend-enforced idempotency keys **when business semantics demand them** (idempotency keys are **not CSRF tokens**);
- When a refresh token resides in a browser cookie, the **refresh route may need its own anti-CSRF protection**.

Never make an HTTP client loop endlessly retrying credentials on `401`, especially if the token was revoked or the account locked.

### 8.4. Token Storage Locations: Grounded Trade-Offs

| Storage location | Browser sends automatically like a cookie? | Relative strengths | Risks to manage |
|---|---|---|---|
| **JavaScript memory** | No | Limits long-term persistence on disk/page | Same-origin XSS can still use token; lost on reload |
| `sessionStorage` | No | Scoped roughly to tab/browsing session | Same-origin scripts can read; no inherent XSS defense |
| `localStorage` | No | Survives reloads and browser restarts | Readable by XSS and third-party scripts; long-lived exposure |
| `IndexedDB` | No | Suits structured client storage | Accessible by any same-origin script |
| **HttpOnly cookie holding access token** | **Yes** | Harder for scripts to read directly | Re-enters cookie/CSRF auth model; not Bearer-only |
| **BFF keeping access tokens server-side** | Browser uses BFF cookie | Keeps access tokens out of JS directly | Requires CSRF on BFF, session store, and server-side token care |
| **Mobile Keychain/Keystore** | Not a browser ambient cookie | Platform-backed secure storage | Compromised devices, backups, debugging, access policies |

No single storage choice fits every application. Pick based on your threat model, UX constraints, client platform, and Authorization Server support.

### 8.5. CORS Does Not Protect Stolen Tokens

An attacker holding a valid access token can run:

~~~bash
curl -H "Authorization: Bearer $STOLEN_TEST_TOKEN" \
  https://api.example.com/api/orders
~~~

Non-browser HTTP clients **are not bound by browser CORS**. Therefore, CORS protects browser scripts' data access, **not unauthorized callers holding a leaked token**. Token confidentiality, scopes, and authorization remain decisive.

## 9. Spring Security Reactive/WebFlux: Bearer-Only Resource Server

### 9.1. From Servlet to Reactive: The Threat Model Is Unchanged

WebFlux processes requests via **`SecurityWebFilterChain`** and reactive pipelines instead of Servlet filters, yet browsers still never extract in-memory access tokens and attach `Authorization: Bearer ...` automatically.

| Role | Servlet / Spring MVC | Reactive / Spring WebFlux |
|---|---|---|
| Security builder | `HttpSecurity` | `ServerHttpSecurity` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Bearer verification | OAuth2 Resource Server filter | OAuth2 Resource Server WebFilter |
| JWT decoder | `JwtDecoder` | `ReactiveJwtDecoder` |
| Opaque tokens | Opaque Token Introspector | Reactive Opaque Token Introspector |
| CORS source | `org.springframework.web.cors.UrlBasedCorsConfigurationSource` | `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource` |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` |
| Stateful session | `HttpSession` | `WebSession` |
| Testing | `MockMvc` | `WebTestClient` |

**Golden rule:** Never use `HttpSecurity`/`HttpSessionCsrfTokenRepository` in WebFlux, and never transplant `ServerHttpSecurity`/`WebSession` mechanically into Servlet.

### 9.2. Reactive Security Chain Accepting Only Bearer Tokens

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;
import org.springframework.web.cors.reactive.CorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
class ReactiveResourceServerSecurity {

    @Bean
    SecurityWebFilterChain bearerApi(
            ServerHttpSecurity http,
            CorsConfigurationSource corsSource) {

        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher("/api/**"))

            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/public/**")
                    .permitAll()
                .pathMatchers(HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports:read")
                .pathMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders:write")
                .anyExchange().authenticated()
            )

            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())

            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)

            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))

            // Valid only for Bearer-only APIs with no cookie auth.
            .csrf(ServerHttpSecurity.CsrfSpec::disable)

            .cors(cors -> cors.configurationSource(corsSource))

            .build();
    }
}
~~~

**Explanation:**

- `securityMatcher` scopes this chain strictly to `/api/**`. Web endpoints using cookies/sessions need a **separate chain** with CSRF enabled.
- `NoOpServerSecurityContextRepository` prevents storing `SecurityContext` in `WebSession` on this chain; each request validates its access token independently.
- `formLogin`/`httpBasic` are disabled to avoid unintended browser auth prompts.
- `oauth2ResourceServer(...jwt)` relies on a trusted `ReactiveJwtDecoder`.
- `csrf(...disable)` is used solely because **Bearer-only assumptions were verified**, not because WebFlux is reactive or because the API returns JSON.
- `cors(...)` is needed only for cross-origin SPAs and handles preflights before authentication when wired properly.

**Deployment note:** With multiple `SecurityWebFilterChain` beans, assign explicit `@Order` values and test actual routing. Without a proper default/fallback chain, routes outside the matcher may lack expected protections. Never leave other endpoints unprotected simply because this chain restricts itself to `/api/**`.

### 9.3. Reactive CORS Source

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveBearerCorsConfig {

    @Bean
    CorsConfigurationSource reactiveCorsSource() {
        CorsConfiguration cors = new CorsConfiguration();

        cors.setAllowedOrigins(List.of("https://spa.example.com"));
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type"));

        // Client deliberately uses credentials: omit; browser-cookie CORS not needed.
        cors.setAllowCredentials(false);
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);

        return source;
    }
}
~~~

**Do not** accidentally import Servlet's `org.springframework.web.cors.UrlBasedCorsConfigurationSource`. Inspect CORS headers on both `OPTIONS` and actual requests rather than just observing generic network errors in browser JavaScript.

### 9.4. Reactive JWT Configuration

In Spring Boot Resource Server WebFlux, equivalent issuer URI properties can be used:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.com/realms/training
~~~

A Reactive Resource Server must verify signature/JWK, issuer, expiry, audience, and scopes per policy just like Servlet. **Audience may require an explicit validator/configuration**; never accept every JWT from a shared issuer across all resources blindly.

If switching to opaque tokens, configure `.opaqueToken(...)` and a Reactive introspector/credentials matching the Authorization Server. Never try to "decode" opaque tokens with a JWT decoder or parse them manually without introspection policy.

### 9.5. Reactive Controller: Authentication in WebFilter, Authorization in Service

~~~java
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import reactor.core.publisher.Mono;

@RestController
class ReactiveOrderApi {

    private final ReactiveOrderService orders;

    ReactiveOrderApi(ReactiveOrderService orders) {
        this.orders = orders;
    }

    record NewOrder(String itemId) {}

    @PostMapping("/api/orders")
    Mono<ResponseEntity<Map<String, String>>> create(
            Mono<Authentication> authentication,
            @RequestBody Mono<NewOrder> body) {

        return Mono.zip(authentication, body)
            .flatMap(values -> {
                String itemId = values.getT2().itemId();

                if (itemId == null || itemId.isBlank()) {
                    return Mono.error(new ResponseStatusException(
                        HttpStatus.BAD_REQUEST, "itemId is required"));
                }

                return orders.createIfAuthorized(
                        values.getT1(), itemId)
                    .map(id -> ResponseEntity
                        .status(HttpStatus.CREATED)
                        .body(Map.of("id", id)));
            });
    }
}
~~~

`ReactiveOrderService` is a **hypothetical application service**. It must enforce ownership/tenant/client checks, validate inputs, and persist state using reactive/non-blocking data access. Never run blocking JDBC calls directly on the event loop in a WebFlux API.

### 9.6. When a WebFlux Application Also Has Browser Sessions

You can define two chains:

- `/api/**`: Bearer-only, does not store `SecurityContext` in `WebSession`, CSRF exempted under a verified threat model.
- `/web/**` or browser login/refresh routes: uses `WebSession` cookies, **retains `CsrfWebFilter`** and an appropriate repository.

When using a BFF, the BFF itself receives cookies and needs CSRF on the browser→BFF leg even though downstream Resource APIs use Bearer tokens. Assign explicit `@Order`/matchers to each chain and test that cookie-only requests never slip into the wrong chain.

## 10. Blocking Bearer Token Transports Outside the Header

### 10.1. Why Reject Access Tokens in Query Parameters?

Some clients try taking a shortcut:

~~~http
GET /api/orders?access_token=TEST_VALUE HTTP/1.1
Host: api.example.com
~~~

This easily leaks tokens through access logs, browser history, analytics, error reports, and shared URLs. Following RFC 6750 best practices, accept tokens via the `Authorization` header.

Spring Security Servlet allows strict resolver configuration:

~~~java
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

// Define as a bean or instantiate inside the resource-server chain configuration.
DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();

resolver.setAllowUriQueryParameter(false);
resolver.setAllowFormEncodedBodyParameter(false);
~~~

And wire it into the chain:

~~~java
.oauth2ResourceServer(oauth2 -> oauth2
    .bearerTokenResolver(resolver)
    .jwt(Customizer.withDefaults()))
~~~

**Note:** These lines are an **integration snippet**, not a standalone Java class. `DefaultBearerTokenResolver` disables URI query and form-body parameters by default unless explicitly enabled; stating both explicitly documents the policy.

Whenever supporting non-header transports, evaluate leakage, ambiguity, caching, and security filters. Never add a custom resolver reading tokens from `Cookie` if your goal is a Bearer-only API.

### 10.2. Testing Forged Headers and Multiple Bearer Credentials

A Resource Server should reject:

- Missing or malformed `Authorization` tokens;
- `Authorization: Basic ...` on a chain where Basic auth is disabled;
- JWTs with invalid signatures, wrong `iss`, wrong `aud`, expired `exp`, or premature `nbf`;
- Inactive opaque access tokens;
- Ambiguous credentials supplying multiple token sources outside the contract;
- Requests carrying a session cookie while **missing Bearer**.

**Never hand-roll header parsing with `split(" ")` while skipping signature/expiry/audience checks.** Use Spring Security's authentication filters, decoders, and introspectors, customizing only with strong justification and tests.

### 10.3. API Gateways Can Shift the Security Boundary

If an API gateway authenticates a browser session cookie and injects `Authorization: Bearer ...` toward the Spring upstream, the **upstream** sees Bearer yet the **browser→gateway** hop still relies on an ambient cookie.

You must enforce CSRF at that **gateway/BFF or browser-entry edge**—never claim the overall system is immune to CSRF just because the inner Resource Server sees Bearer headers.

If a gateway merely forwards client-supplied Bearer tokens, also verify the proxy rejects spoofed headers from untrusted networks and never leaks `Authorization` to non-allowlisted upstreams.

## 11. Sessions, CSRF, CORS, and Browser Protections Must Sit at the Right Layer

### 11.1. Bearer-Only APIs Do Not Mean Every System Endpoint Is Bearer-Only

An overall system may include:

~~~mermaid
flowchart TD
    B[Browser SPA] -->|JS-attached Bearer header| API[Resource Server /api/**]
    B -->|Ambient session cookie| WEB[Web app /web/**]
    B -->|Ambient refresh cookie| REFRESH[POST /auth/refresh]
    API -->|Token claims and scopes| POLICY[Business Authorization]
    WEB -->|CSRF token + session auth| POLICY
    REFRESH -->|Origin/CSRF and rotation policy| POLICY
~~~

Apply defenses at the **exact boundary**:

| Endpoint | Accepted credential | Traditional CSRF |
|---|---|---|
| `POST /api/orders` | Client Bearer header only | May be exempted once zero ambient auth is proven |
| `POST /web/profile` | Session cookie | CSRF token required |
| `POST /auth/refresh` | Refresh token `HttpOnly` cookie | Requires dedicated CSRF/token-abuse evaluation |
| `POST /login` | Browser form login creating session | Evaluate login CSRF even pre-authentication |
| `POST /logout` | Browser session cookie | Typically requires CSRF token |
| `GET /api/orders` | Bearer header | Non-mutating; still requires auth/authorization |
| Side-effecting `GET /account/delete` | Session cookie | Broken HTTP semantics; move to a mutating method |

### 11.2. Cookies Carrying JWT Access Tokens Do Not Fit This Model

If a service reads `ACCESS_TOKEN` from a cookie and validates the JWT:

~~~http
Cookie: ACCESS_TOKEN=jwt...
~~~

that is **cookie authentication**, not "client actively attaching a Bearer header" as covered in this lesson. `HttpOnly` does not stop the browser from sending the cookie; `SameSite` mitigates only certain cross-site contexts, especially when same-site cross-origin subdomains exist.

**Never** cite "stateless" APIs as justification for exempting JWT-cookie routes from CSRF.

### 11.3. CORS and CSP Are Complementary Layers, Not Token Validation Substitutes

| Layer | What it protects | What it does not replace |
|---|---|---|
| **CORS** | Which browser origins may read responses or send non-safelisted headers via JS | Does not authenticate users or block `curl` with stolen tokens |
| **CSP** | Restricts script/connect sources and behaviors on the SPA origin | Does not block all XSS by itself or validate access tokens |
| **HTTPS/HSTS** | Prevents insecure HTTP transport and downgrades within policy | Does not validate scopes, audience, or resource permissions |
| **CSRF token** | Verifies state-changing requests using ambient credentials | Does not replace Bearer tokens or stop token theft |
| **HttpOnly/SameSite** | Protects cookies and controls browser auto-attachment | Does not protect in-memory/`localStorage` Bearer tokens |
| **HTTP firewall** | Blocks anomalous URLs and HTTP request shapes per policy | Does not validate JWT claims or scopes |
| **Authentication** | Verifies token or client identity | Does not automatically enforce object/tenant authorization |
| **Authorization** | Enforces scopes/roles and per-resource permissions | Does not protect credentials from exposure |

### 11.4. CSP on SPA HTML

If the SPA is served by Nginx/CDN, CSP must live on the **SPA HTML response**, not merely on Spring API JSON responses. A baseline policy to tailor per build:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; connect-src 'self' https://api.example.com; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
~~~

- `connect-src` constrains where SPA JavaScript can connect; **the API still needs its own CORS rules**.
- `script-src` should tightly constrain script origins; evaluate nonces/hashes/Trusted Types and minimize third-party scripts.
- Never pass untrusted data into `innerHTML`; use safe DOM APIs like `textContent` alongside escaping/sanitization.
- **Same-origin XSS can use an in-memory access token or call APIs through legitimate code paths**, even when CORS allowlists only the SPA.

### 11.5. HTTPS and HSTS

Spring Security and reverse proxies can emit `Strict-Transport-Security` on HTTPS responses. Clarify which layer emits it (API, SPA static host, edge proxy) and which hostnames/subdomains are covered. Enable `includeSubDomains`/preload only when all covered subdomains support HTTPS long-term.

Sending Bearer headers over unencrypted HTTP in production risks credential theft; enforce HTTPS with valid certificates rather than disabling TLS verification in dev workarounds.

### 11.6. HTTP Firewall and Route Matching

Spring Security Servlet includes `StrictHttpFirewall`/HTTP firewall policies to reject anomalous paths and methods; WebFlux handles path matching and security dispatch in its reactive stack. Test path normalization, encoded slashes, semicolons, HTTP methods, and proxy rewrites.

If `securityMatcher` matches `/api/**` while a proxy rewrite shifts the backend path elsewhere, the wrong chain can match. **Never broadly disable the HTTP firewall** to accommodate broken frontend/proxy URLs; fix the URI contract first.

## 12. Testing Resource Servers: Do Not Stop at Mock JWTs

### 12.1. Required Test Matrix

| ID | Scenario | Request credential | Expected outcome |
|---|---|---|---|
| **BR-01** | Valid API POST with required scope | Valid Bearer token | Succeeds per API contract |
| **BR-02** | POST missing token | No Bearer, no cookie | `401`, zero side effects |
| **BR-03** | POST with session cookie only | Logged-in web cookie, **no Bearer** | **Must not** authenticate via cookie |
| **BR-04** | Malformed/bad-signature token | Invalid Bearer | `401`, zero side effects |
| **BR-05** | Wrong `iss` token | Bearer from untrusted issuer | `401` |
| **BR-06** | Wrong `aud` token | Bearer meant for another API | `401` per validator |
| **BR-07** | Expired token past `exp` | Expired Bearer | `401` |
| **BR-08** | Token missing `SCOPE_orders:write` | Valid token lacking scope | `403` |
| **BR-09** | Token with scope, wrong owner | User A Bearer editing B's resource | `403`/`404` per policy, zero side effects |
| **BR-10** | Preflight from allowed SPA | `OPTIONS` without Bearer | Returns CORS permission without requiring login |
| **BR-11** | Preflight from disallowed origin | `OPTIONS` from untrusted origin | Grants no CORS permission |
| **BR-12** | POST from allowed SPA origin without Bearer | CORS-allowlisted origin, missing token | Still `401` |
| **BR-13** | Cookie web route POST missing CSRF | Session cookie, no CSRF token | Rejected by CSRF filter |
| **BR-14** | Cookie web route POST with valid CSRF | Session cookie + valid token | Passes CSRF; still needs authorization |
| **BR-15** | Cookie refresh endpoint | Refresh cookie without anti-CSRF | Must enforce refresh protections, never match bearer-only chain |
| **BR-16** | Query parameter token | `?access_token=...`, no header | Rejected if header-only |
| **BR-17** | Basic header on bearer chain | `Authorization: Basic ...` | Does not authenticate via Basic |
| **BR-18** | `401`/`403` response | Missing/invalid token or lacking scope | Contract status/`WWW-Authenticate`, zero token leakage |
| **BR-19** | CORS error path | Trusted origin, invalid token | Actual response includes CORS headers so SPA can read error |
| **BR-20** | Read-only GET API | Valid Bearer | Zero business side effects |

**BR-03 is decisive:** An API accepting both Bearer tokens and a cookie fallback violates the CSRF-exemption premise. Tests using only `jwt()` without real cookies never catch this.

### 12.2. Positive Tests Must Separate Scope from Object-Level Authorization

`SCOPE_orders:write` proves the client is authorized to invoke that operation class. Resource ownership must still be enforced by the service. Cover:

- Alice editing Alice's order: succeeds.
- Alice editing Bob's order: rejected.
- Token minted for another resource API: rejected despite valid signature.
- Client token without a user subject: permitted only on endpoints designed for machine-to-machine calls.

For every negative case, verify **database rows, domain events, and side effects remain unchanged** rather than relying solely on HTTP status codes.

## 13. Servlet MockMvc: Testing Bearer-Only and Cookie Fallback Paths

### 13.1. Positive and Negative Tests with Mock JWT

`spring-security-test` offers `SecurityMockMvcRequestPostProcessors.jwt()` to attach a `JwtAuthenticationToken` to test requests. It exercises **authorization rules and controllers**, yet **does not make `BearerTokenAuthenticationFilter` decode a real access token**.

Assuming the app has `POST /api/orders` returning `201 Created` when valid and the test service allows Alice to create orders:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class BearerOnlyServletTests {

    @Autowired MockMvc mvc;

    @Test
    void bearerWithWriteScopeCanPostWithoutCsrfToken() throws Exception {
        mvc.perform(post("/api/orders")
                .with(jwt()
                    .jwt(token -> token.subject("alice"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:write")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"itemId\":\"book-1\"}"))
            .andExpect(status().isCreated());
    }

    @Test
    void missingBearerTokenIsUnauthorized() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"itemId\":\"book-1\"}"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void validPrincipalWithoutWriteScopeIsForbidden() throws Exception {
        mvc.perform(post("/api/orders")
                .with(jwt()
                    .jwt(token -> token.subject("alice"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"itemId\":\"book-1\"}"))
            .andExpect(status().isForbidden());
    }
}
~~~

**This is a Resource Server logic test template** with explicit assumptions, not a standalone runnable project. Implement controller/service fixtures first, and align status assertions if your contract differs from `201`.

**Key distinctions:**

- The first test **sends no CSRF token**, yet carries a JWT principal and proper scope; it shows the Bearer-only route accepts POSTs without CSRF.
- The missing-token test omits `with(jwt())` and expects `401` once the Bearer entry point is configured.
- The insufficient-scope test supplies a valid principal and expects `403` from authorization.
- `jwt()` injects an authentication object directly in tests—it **never tests JWT signatures, issuer, audience, expiry, or real `Authorization` header parsing**.
- Never treat passing `jwt()` tests as proof that the production Bearer decoder is secure.

### 13.2. Verifying Cookie-Only Requests Do Not Authenticate

An initial test:

~~~java
import jakarta.servlet.http.Cookie;

@Test
void sessionCookieWithoutBearerDoesNotAuthenticateApi() throws Exception {
    mvc.perform(post("/api/orders")
            .cookie(new Cookie("JSESSIONID", "dummy-session-id"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"itemId\":\"book-1\"}"))
        .andExpect(status().isUnauthorized());
}
~~~

Place this method inside a test class with `MockMvc mvc` configured. It verifies a **fake** cookie creates no authentication on the route, yet **still does not prove** the API rejects a **real logged-in session cookie**.

To truly test fallback behavior:

1. Boot the **integrated application** including the web chain, and log in via real web form/session login (with CSRF token as needed).
2. Capture the **server-issued session cookie** and verify auth on `/web/me`.
3. Send `POST /api/orders` with **that real valid cookie** and **no `Authorization` header**.
4. The API must **refuse to act under the web session identity**, typically returning `401`.
5. Send a valid `Authorization: Bearer ...` token to the Resource Server without cookies and verify token-based execution.
6. If the API ever accepts the cookie-only request, fix the chain/matcher/filter/proxy before exempting CSRF.

This test is among the strongest pieces of evidence supporting a "CSRF does not apply to this bearer-only group" decision.

### 13.3. Testing SPA Preflight Without a Bearer Token

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class BearerCorsServletTests {

    @Autowired MockMvc mvc;

    @Test
    void allowedSpaPreflightDoesNotNeedBearer() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://spa.example.com")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers",
                    "authorization,content-type"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "https://spa.example.com"));
    }

    @Test
    void untrustedOriginDoesNotReceiveCorsPermission()
            throws Exception {

        mvc.perform(options("/api/orders")
                .header("Origin", "https://untrusted.other.test")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers",
                    "authorization,content-type"))
            .andExpect(status().isForbidden());
    }
}
~~~

`403` for untrusted preflight is standard for Spring's CORS processor in this illustrative configuration; match assertions if a custom CORS handler uses a different status. The core invariant is **granting zero CORS permission to untrusted origins**, not a specific status code across every setup.

A valid preflight **carries no real Bearer header** and requires no JWT principal, because the browser is only asking whether `authorization` is allowed on the subsequent POST.

### 13.4. Testing Real Headers and Decoders Without Mock jwt()

At a higher integration tier, send a real header:

~~~http
POST /api/orders HTTP/1.1
Authorization: Bearer TEST_ACCESS_TOKEN
Content-Type: application/json

{"itemId":"book-1"}
~~~

Two strategies:

- **HTTP integration against a test Authorization Server/issuer** minting **genuinely signed** JWTs while the Resource Server uses trusted JWKs and production-like validators. This provides the strongest evidence for JWT decoding, issuer, audience, expiry, and scopes.
- **Test-only stub `JwtDecoder`** accepting a deterministic fixture token and returning a `Jwt`; drive real HTTP requests so `BearerTokenAuthenticationFilter` invokes the decoder. This verifies wiring, though **not real cryptographic verification**.

For invalid signatures or wrong `iss`/`aud`/`exp`, use a **test issuer signing with test keys** or an intentionally failing stub decoder to test error response paths. Never send arbitrary strings and assume full validation works.

### 13.5. Keep Web-Cookie CSRF Tests Separate

In systems that also have a web chain:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;

@Test
void webSessionPostStillRejectsMissingCsrf() throws Exception {
    mvc.perform(post("/web/profile")
            .with(user("alice"))
            .param("displayName", "Changed"))
        .andExpect(status().isForbidden());
}

@Test
void webSessionPostWithCsrfMayProceed() throws Exception {
    mvc.perform(post("/web/profile")
            .with(user("alice"))
            .with(csrf())
            .param("displayName", "Changed"))
        .andExpect(status().isNoContent());
}
~~~

These methods assume an enclosing test class with `mvc` and imports; `/web/profile` is a **hypothetical fixture endpoint** returning `204` on success. This catches regressions where a developer accidentally disables CSRF **application-wide** when intending to modify only the bearer-only API group.

## 14. Reactive WebTestClient: Testing WebFlux Resource Servers

### 14.1. Positive, Missing-Token, and Insufficient-Scope Cases

Use `SecurityMockServerConfigurers.mockJwt()` from Spring Security Test for WebFlux:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class BearerOnlyReactiveTests {

    @Autowired ApplicationContext context;

    WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void validJwtPrincipalWithScopePassesPostWithoutCsrf() {
        client().mutateWith(mockJwt()
                .jwt(jwt -> jwt.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders:write")))
            .post().uri("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"itemId\":\"book-1\"}")
            .exchange()
            .expectStatus().isCreated();
    }

    @Test
    void missingBearerAuthenticationIsRejected() {
        client()
            .post().uri("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"itemId\":\"book-1\"}")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void scopeReadCannotCreateOrder() {
        client().mutateWith(mockJwt()
                .jwt(jwt -> jwt.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders:read")))
            .post().uri("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"itemId\":\"book-1\"}")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

`mockJwt()` verifies reactive authorization similarly to Servlet's `jwt()`, yet **never validates real tokens over the wire**. Never rely on it alone to claim production issuer/JWK/audience settings are correct.

### 14.2. Reactive Preflight

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class BearerCorsReactiveTests {

    @Autowired ApplicationContext context;

    WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void allowedOriginPreflightRequiresNoBearer() {
        client().options().uri("/api/orders")
            .header("Origin", "https://spa.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "authorization,content-type")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "Access-Control-Allow-Origin",
                "https://spa.example.com");
    }

    @Test
    void otherOriginPreflightIsRejected() {
        client().options().uri("/api/orders")
            .header("Origin", "https://untrusted.other.test")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "authorization,content-type")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

Adjust status assertions if the app uses custom CORS error handling, while upholding the rule that **untrusted origins are denied response access**.

### 14.3. Reactive Integration: Confirming Cookies Never Act as Bearer

`WebTestClient` with `mockJwt` **is not enough** to prove no `WebSession` fallback exists. Run HTTP integration tests:

~~~text
Client A: real login on web-session route -> receives Cookie: SESSION=A.
Client A: POST /api/orders with Cookie: SESSION=A, no Bearer.
  Expected: no authentication via cookie, no order created.

Client B: POST /api/orders with real Bearer access token, no cookie.
  Expected: valid issuer/audience/scope -> 201 Created.

Client B: POST /api/orders with expired or wrong-audience token.
  Expected: 401, no data written.

Client B: POST with valid token lacking scope.
  Expected: 403, no data written.
~~~

When WebFlux has multiple `SecurityWebFilterChain`s, test matcher priority, CORS integration, and `SecurityContext`/`WebSession` persistence. With a BFF or gateway converting cookies to Bearer headers, test the **browser entry edge** as well.

## 15. Browser E2E and HTTP Client Integration

### 15.1. Cross-Origin SPA Scenario

Test environment:

~~~text
SPA:          https://spa.example.test
Resource API: https://api.example.test
Issuer:       https://auth.example.test
~~~

These hostnames are **model names** requiring proper DNS/hosts and test certificates; never place real access tokens in documentation or logs.

Procedure:

1. **Open the SPA from a trusted origin** and verify CSP on the actual HTML allows `connect-src` to the API.
2. **Complete OAuth/OIDC login** using PKCE and `state`. Never build fake password forms that mint access tokens in JavaScript.
3. **Receive a valid access token** from the test provider; confirm requested scopes and audience match.
4. **Call `GET /api/reports`** with `Authorization: Bearer ...` and `credentials:"omit"`. Inspect the browser `OPTIONS` preflight triggered by the `Authorization` header.
5. **Call `POST /api/orders`** with JSON and Bearer. Confirm `201` and newly created data.
6. **Repeat the POST without the `Authorization` header**; must return `401` even if the browser holds unrelated cookies for the target origin.
7. **Send a Bearer token lacking scope**; must return `403` with zero side effects.
8. **Send a token for a different resource** (wrong audience); API must reject it.
9. **Send an expired token**; API must reject it and the client must follow refresh/re-auth policy.
10. **Test an untrusted Origin**; browser must withhold CORS permission to read API responses, even though non-browser clients holding a token could still call directly.
11. **Test cookie-only fallback:** When a valid web login session exists, call the API with that cookie and **no Bearer**; must be rejected.
12. **Check URL/query parameters:** Confirm the API rejects tokens in query strings or form bodies when configured header-only.
13. **Verify OAuth client logout:** Clear client state and confirm whether refresh/access tokens are truly revoked or only removed from the browser, per provider behavior.
14. **Audit logs and proxy:** Confirm neither `Authorization` nor full JWTs are logged, and private responses are never mis-cached.

### 15.2. Reading Network DevTools When the Browser Reports a CORS Error

For cross-origin requests carrying a Bearer header, the sequence is usually:

~~~text
OPTIONS /api/orders
  Origin: https://spa.example.test
  Access-Control-Request-Method: POST
  Access-Control-Request-Headers: authorization,content-type

=> Preflight OK? If not, the browser may not send the actual POST.

POST /api/orders
  Origin: https://spa.example.test
  Authorization: Bearer ...
  Content-Type: application/json

=> Resource Server then verifies Bearer and scope.
~~~

**Never "fix" a Resource Server 401 by opening CORS to every origin.** And never "fix" an `OPTIONS` 401 by making all `POST` endpoints `permitAll`. Those are errors on separate layers.

### 15.3. Curl Tests Differ from Browser E2E

An HTTP client like cURL can send `Authorization` headers **without being constrained by browser CORS**:

~~~bash
curl --silent --show-error \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Accept: application/json" \
  https://api.example.test/api/reports
~~~

cURL tests validate decoders, status codes, and API contracts; they do not prove CORS preflights will work for an SPA. Browser tests verify CORS, CSP, and client header attachment, yet proving JWT signature/audience checks still requires integration tests with real signed tokens.

### 15.4. Auditing Transmitted Credentials

A security test should verify (without logging secret values):

| Header/property | Expected for Bearer-only resource API |
|---|---|
| `Authorization` | Contains Bearer header on authorized requests |
| `Cookie` | Unnecessary; server **does not authenticate** cookie-only requests |
| `Origin` | Present on cross-origin requests; matches browser allowlist |
| Preflight `Access-Control-Request-Headers` | Lists `authorization` and `content-type` as needed |
| `WWW-Authenticate` | Emitted per Bearer auth policy on appropriate failures |
| `Cache-Control` | Private data responses excluded from public/shared caches |
| CSP on SPA HTML | `connect-src` restricts destinations to trusted endpoints |
| Logs | Free of access tokens, refresh tokens, and private JWT payloads |

## 16. Diagnosing Security Conflicts During Deployment

| Symptom | Likely cause | Diagnostic direction |
|---|---|---|
| `OPTIONS /api/orders` returns `401` | CORS runs after Bearer authentication | Wire `http.cors(...)` and CORS source on the chain; preflight needs no auth |
| Browser reports CORS, yet `curl` succeeds | CORS applies only to browsers | Check `OPTIONS`/ACAO/allowed headers and exact `Origin` |
| SPA GET works, yet POST with `Authorization` hits CORS error | `authorization` header missing from CORS allowlist | Add needed header for trusted origins only; do not open wildcard |
| API returns `401` for a seemingly valid JWT | Wrong issuer, signature, audience, expiry, `nbf`, JWK, token type, or missing header | Inspect server decoder/claims safely without logging raw tokens |
| API returns `403` with a valid token | Missing `SCOPE_...` or object-level permission | Check authorities and resource-level authorization |
| API accepts access tokens meant for another API | `aud` not checked | Add audience validator and negative audience tests |
| JWT contains scope, yet request fails with `403` | Scope/claim mapping differs from converter expectations | Inspect JWT claims and `JwtAuthenticationConverter` |
| Cookie-only POST succeeds without Bearer | Fallback via session, gateway, or another filter | Remove fallback or enforce CSRF on the browser path |
| `SessionCreationPolicy.STATELESS` yet cookie auth works | Custom filter or gateway still reads cookies | Audit every authentication source and request path |
| Spring Security emits HTML login redirect on API | FormLogin/default entry point/wrong chain matched | Set Resource Server chain, entry point, and matcher properly |
| SPA leaks Bearer token to untrusted host | Unvalidated URL input or redirect leaks `Authorization` | Allowlist API origin, reject unexpected redirects, review client code |
| Token appears in query strings or logs | Wrong client transport or overly verbose logging | Use headers exclusively; mask tokens in logs and traces |
| Client retries infinitely on expired token | Unbounded refresh/re-auth loop | Cap retries, refresh cleanly, and separate `401` vs. `403` |
| Cookie-based refresh endpoint skips CSRF | `/api/**` matcher too broad | Split routes and apply CSRF/Origin/rotation rules to cookie refresh |
| BFF uses Bearer downstream, yet browser POST suffers CSRF | BFF accepts session cookie without CSRF token | Keep anti-CSRF on browser→BFF |
| CSP blocks `fetch` to Resource API | SPA HTML lacks `connect-src` for API origin | Update CSP on **SPA HTML**, not only API responses |
| HTTPS browser call to HTTP API is blocked | Mixed content or wrong TLS endpoint | Serve API over HTTPS with trusted certificates |
| API works locally, returns `404`/`401` in production | Reverse proxy path rewrite or wrong matcher | Compare public vs. upstream paths, forwarded headers, and filter chains |
| Route test with `with(jwt())` passes, yet real header gets `401` | Mock test skips Bearer decoder and JWK validation | Add HTTP integration with real signed JWTs or stub decoders |
| Untrusted-origin request shows "CORS blocked," yet server mutates data | CORS only blocks reading; endpoint accepted request/other credential | Audit auth/CSRF/routing and assert zero side effects |
| `WWW-Authenticate` missing or altered by proxy | Error handler or edge proxy override | Compare Spring vs. edge responses; preserve safe auth headers |
| Mobile client sees a CORS error? | Native HTTP clients ignore browser CORS; likely a WebView or unrelated error | Verify actual client runtime instead of applying browser rules blindly |
| WebFlux logout/session behavior differs from Servlet | Different `WebSession` handler or lingering auth state | Test each stack's chains/handlers directly instead of assuming MVC behavior |

### 16.1. Flowchart for Distinguishing 401, 403, CORS, and CSRF

~~~text
Browser calls cross-origin API
    |
    +-- Did the browser send OPTIONS?
    |      |
    |      +-- Failed: CORS / preflight / network / config source
    |      +-- Passed: browser sends the actual request
    |
    +-- Does the actual request carry Authorization: Bearer ...?
           |
           +-- No: missing access token / client failed to attach header
           |         => Resource Server typically returns 401
           |
           +-- Yes: Resource Server validates token
                     |
                     +-- Invalid/expired/wrong audience => 401
                     +-- Valid, lacking scope/permission => 403
                     +-- Valid, sufficient permission => controller executes

    If the request relies on cookies:
        Evaluate CSRF for ambient credentials;
        never follow the bearer-only branch.
~~~

When logging, capture only safe metadata: request path/method, matched chain, authentication type, failed JWT claim category, redacted principal ID, and exception class. **Never log raw tokens or full `Authorization` headers.**

## 17. Architectural Decisions to Document

### 17.1. When Is a Bearer-Only Resource Server Appropriate?

| Context | Fits Bearer-only API? | What must be proven |
|---|---|---|
| **Native mobile app** calling Resource API | Usually fits | App sets header explicitly, device token storage secured, no cookie auth fallback |
| **CLI** calling API with tokens | Usually fits | Tokens kept out of command history/logs; scopes/audience/expiry enforced |
| **Server-to-server** via client credentials | Fits when machine-to-machine permissions are modeled cleanly | Client credentials, TLS, scope/resource authorization, no user-ID confusion |
| **SPA** holding OAuth access token in memory | Can fit | Authorization Code + PKCE, XSS hardening, CORS, lifecycle management, no cookie auth |
| **SPA** storing access token in `localStorage` | Works at transport level | Token remains exposed to XSS; storage choice needs explicit threat modeling |
| **SPA using HttpOnly JWT cookie** | **Not Bearer-only header** | Browser sends cookie automatically; CSRF evaluation required |
| **Web SSR/form login with JSESSIONID** | No | Ambient session cookie; retain CSRF for POSTs |
| **BFF accepting cookies, calling API with Bearer** | Downstream Resource API can be bearer-only | Browser→BFF must enforce CSRF separately |
| **SPA Bearer access token + refresh cookie** | Only the true Bearer routes | Cookie refresh route needs separate CSRF evaluation |
| **API accepting both JWT header and session cookie** | Not eligible for blanket CSRF exemption | Remove cookie fallback or protect the cookie path |

**Never choose an architecture based solely on a buzzword like "stateless."** A system can be stateless for access tokens while remaining stateful in a BFF, refresh-token store, rate limiter, or login session.

### 17.2. When Is a BFF Better Than an SPA Holding Tokens Directly?

A BFF can be preferable when you:

- Want to keep OAuth tokens **out of browser JavaScript**;
- Can serve frontend and BFF on the same origin or share a BFF-managed session cookie;
- Want to centralize OAuth client secrets, refresh rotation, and authorization server-side;
- Accept operating a session store, browser→BFF CSRF protection, and an API proxy layer.

A BFF does not **automatically** neutralize all XSS: same-origin script can still invoke the BFF under the user's session, so CSP, output encoding, permission checks, and anti-abuse controls remain vital. Nor does a BFF excuse the downstream Resource API from validating Bearer tokens sent by the BFF.

### 17.3. When Are Sender-Constrained Access Tokens Warranted?

For high-sensitivity workloads, a stolen bearer token could be replayed from another device or network. Consider:

- **mTLS-bound access tokens:** The Resource Server verifies a client certificate bound to the token, requiring end-to-end mTLS or careful proxy termination.
- **DPoP (Demonstrating Proof of Possession):** The client proves possession of a private key via per-request proofs, and the Resource Server validates the DPoP/token binding per spec with replay/nonce protections.

These are advanced extensions requiring Authorization Server and Resource Server support. **Never** invent a custom HTTP header and claim a bearer token is now proof-of-possession. In this lesson, the baseline model remains the **Bearer header**.

### 17.4. What Must an API Protect Beyond JWT Validation?

- **Scopes/roles:** Permit actions only with matching authorities.
- **Object-level authorization:** Verify the user/client may access the target tenant or record.
- **Input validation:** Enforce JSON schemas, field bounds, and sanitize hazardous payloads.
- **Rate limiting/abuse detection:** Key on real principals, not just IP; holding a token does not prevent abuse.
- **Idempotency:** For order/payment creation and network retries, use dedicated idempotency keys.
- **HTTP firewall:** Keep URL/method/path normalization aligned with security matchers.
- **Cache policy:** Never publicly cache private responses; handle `Authorization` carefully in cache keys.
- **Secret hygiene:** Never log `Authorization`, hardcode tokens, or pass tokens in URLs.
- **TLS and headers:** HTTPS, HSTS, CSP on SPA HTML, and standard defensive response headers.
- **Logging/monitoring:** Categorize failures cleanly without emitting raw JWTs into traces or telemetry.

That is why Bearer-only APIs belong inside **SPRING_SECURITY_HTTP_PROTECTION** rather than being treated as merely toggling an OAuth Resource Server flag.

## 18. Implementation and Change-Review Process

### 18.1. Per-Endpoint Policy Record

For each route group, document at least:

| Field | Example |
|---|---|
| API | `POST /api/orders` |
| Primary client | Cross-origin SPA, mobile, CLI, or service-to-service |
| Exclusive credential | `Authorization: Bearer access_token` |
| Token format | Signed JWT / opaque introspection |
| Trusted issuer | Exact Authorization Server URI |
| Expected audience | Resource API identifier |
| Required scope/authority | `SCOPE_orders:write` |
| Object-level permission | Which accounts/tenants the user/client may create orders for |
| Cookie/session fallback | **None**; verified by cookie-only negative tests |
| CORS policy | Allowed origins for reading responses; allowed headers/methods |
| CSRF policy | Exempt **on the bearer-only chain** due to zero ambient credentials |
| Sensitive logging | Mask tokens and private claims |
| TLS/proxy | Public HTTPS endpoint, forwarding/trust boundary |
| Security tests | `401`/`403`/`201`, invalid audience/scope, preflight, cookie-only |
| Regression trigger | Adding cookie SSO, refresh endpoint, BFF, auth provider, or proxy changes |

A CSRF exemption must never be treated as permanent outside design governance: **whenever authentication paths change, re-evaluate immediately**.

### 18.2. Change-Review Workflow

~~~mermaid
flowchart TD
    A[Propose new route or auth change] --> B[List all accepted credentials]
    B --> C{Any ambient browser-sent credential?}
    C -->|Yes| D[Retain/design anti-CSRF and test]
    C -->|No| E[Design Bearer-only chain with strict matcher]
    E --> F[Issuer, audience, scopes, resource permissions]
    F --> G[CORS for SPA if cross-origin]
    G --> H[Test invalid token, missing scope, and cookie-only]
    D --> H
    H --> I[Verify HTTPS, headers, proxy, cache, and logging]
    I --> J[Browser/HTTP integration and regression before release]
~~~

Specifically, when adding **cookie-based refresh**, **gateway SSO**, or **form login** on the same host, check that new routes never fall into a chain configured with `csrf.disable()`.

## 19. Bearer-Only Resource Server Implementation Checklist

| Item | Verification criterion |
|---|---|
| **Routes** | Bearer-only paths strictly scoped via `securityMatcher`; excludes cookie endpoints |
| **Authentication** | Bearer header only; zero form login, Basic auth, or cookie fallbacks in this chain |
| **Sessions** | Stateless/no-op `SecurityContext` persistence per stack; web sessions never authenticate APIs |
| **JWT trust** | Signature, JWK, issuer, expiry, `nbf`, and audience strictly validated |
| **Opaque trust** | Introspection over trusted TLS; client credentials secured and `active` flag checked |
| **Token transport** | Reject bearer tokens in query strings or forms if header-only |
| **Token type** | Resource-targeted access tokens only; never accept ID tokens as substitutes |
| **Scopes** | Endpoints require accurate `SCOPE_...` or mapped authorities |
| **Resource authorization** | Owner, tenant, and object-level permissions enforced |
| **CORS** | Specific trusted origins; `Authorization`/`Content-Type` in allowed headers |
| **Preflight** | `OPTIONS` from trusted SPA requires no Bearer token; untrusted origins denied |
| **SPA client** | Explicitly attaches `Authorization`; guards against sending tokens to other origins |
| **Credential mode** | Bearer-only requests can use `credentials: "omit"`; server still rejects cookie-only calls |
| **Token storage** | Accounts for XSS threat model, leakage, refresh, and logout |
| **HTTPS/HSTS** | Zero tokens sent over plain HTTP in production; appropriate HSTS policy |
| **CSP** | CSP set on real SPA HTML with `connect-src` allowing API origin |
| **HTTP firewall/proxy** | Path rewrites never bypass matchers; `Authorization` never logged |
| **Cache** | Private responses excluded from shared caches; `Authorization` handled safely |
| **Tests** | Mock JWT + real JWT/test decoder; audience/scope; cookie-only; CORS/browser E2E |
| **Zero side effects** | All `401`/`403`/invalid-token failures persist no changes |
| **Change review** | Triggered whenever adding cookies, BFFs, SSO, or refresh flows |

## 20. Self-Assessment Questions

**1.** Why does an API accepting client-placed Bearer tokens typically have a different CSRF profile from an API reading JWTs from cookies?

**Answer:** Browsers **automatically attach** JWT cookies when requests are triggered from external sites; they **do not automatically extract** Bearer tokens from SPA memory/`localStorage` into `Authorization` headers. When an API accepts solely Bearer headers with no ambient-auth fallback, the ambient-credential precondition of classic CSRF generally does not apply.

**2.** Is setting `SessionCreationPolicy.STATELESS` enough to disable CSRF across the entire application?

**Answer:** No. Custom filters or gateways may still read cookies, BFF/refresh/login endpoints may rely on ambient credentials, and routes may hit different security chains. You must verify the condition per endpoint group.

**3.** Does `Authorization: Basic ...` count as a "client actively sending a token" like Bearer headers?

**Answer:** No. Browsers can cache and automatically attach HTTP Basic credentials in certain contexts. CSRF analysis depends on **who attaches the credential to the request**, not merely the header name.

**4.** Why must a Resource Server still reject a validly signed JWT with the wrong `aud`?

**Answer:** That token may have been minted for **a different resource**. Without audience validation, a valid token from a trusted issuer intended for another API could be misused against yours.

**5.** A cross-origin SPA sends `Authorization: Bearer ...` and `Content-Type: application/json`. Does `OPTIONS` need an access token?

**Answer:** No. The browser sends a cookieless/tokenless **CORS preflight** before the actual POST. CORS handles the preflight, and the Resource Server validates Bearer/scopes on the subsequent POST.

**6.** CORS allows only `spa.example.com` to read the API. Can someone with a stolen token still call it from another machine using `curl`?

**Answer:** Yes. CORS is a browser-enforced policy; `curl` is unaffected by browser CORS. You still need token confidentiality, scope/audience checks, short lifetimes, authorization, and sender-constrained tokens where warranted.

**7.** Why aren't `jwt()` helpers in `MockMvc`/`WebTestClient` enough to validate decoder configuration?

**Answer:** Those helpers inject authentication directly in tests without sending a real Bearer token through the decoder to verify signature, issuer, audience, JWK, or expiry. You need HTTP integration or decoder tests using real/test-issuer signed tokens.

**8.** A request lacking a `Bearer` header yet carrying a valid web cookie still succeeds on `POST /api/orders`. What does that reveal about the CSRF exemption?

**Answer:** The API **is not truly bearer-only** because it accepts ambient browser credentials. Either remove the cookie fallback or enforce CSRF on cookie paths after auditing chains, matchers, and gateways.

**9.** True or false: keeping an access token in JavaScript memory makes XSS unable to hijack access.

**Answer:** False. Same-origin XSS can leverage legitimate JS functions to dispatch authenticated requests with the active token or access it depending on implementation. Memory storage alters persistence/lifetime rather than preventing XSS.

**10.** An SPA uses Bearer access tokens, while `POST /auth/refresh` relies on an `HttpOnly` refresh cookie. Can you exempt refresh from CSRF because business APIs are bearer-only?

**Answer:** Never assume that. The refresh endpoint accepts an **ambient cookie**, requiring dedicated evaluation of CSRF/Origin/Fetch Metadata, token rotation/abuse, and browser cookie policy.

**11.** What is the primary risk when clients pass tokens via `?access_token=...`?

**Answer:** Tokens leak into URL history, proxy logs, analytics, caches, and shared links. Use the `Authorization` header and leave query parameter resolution disabled unless strictly justified and protected.

**12.** The API returns `403` even with a valid token; must that be CSRF?

**Answer:** Not necessarily. On a CSRF-exempt Bearer-only chain, `403` commonly means missing scopes/authorities or object-level authorization denial. Inspect the active security chain and exception class instead of guessing from status alone.

**13.** Where should CSP be attached to constrain SPA scripts—on API JSON responses or SPA HTML?

**Answer:** CSP governs **the document the browser loads and executes**; it must appear on the SPA HTML from the frontend origin. APIs emit their own headers, yet CSP on JSON never protects HTML served by a CDN or Nginx.

**14.** Should you test the HTTP firewall and proxy when an API uses `securityMatcher("/api/**")`?

**Answer:** Yes. URI normalization, proxy path rewrites, and matchers decide which security chain runs. Bad rewrites can route requests outside intended security policies; test both public and upstream URLs.

**15.** Why might a team choose a BFF instead of letting an SPA hold access tokens directly?

**Answer:** A BFF keeps access and refresh tokens server-side while the browser uses a same-origin session cookie with the BFF, reducing direct token exposure to JS. Note that browser→BFF **re-introduces CSRF and session security**, alongside XSS and authorization controls.

## Conclusion

**APIs where clients actively send bearer tokens** protect resources by having clients (SPAs, mobile apps, CLIs, or backend services) **explicitly attach an access token** in `Authorization: Bearer ...`. For a **genuinely bearer-only Resource Server**, an attacker site normally cannot make a browser attach a secret Bearer token via ordinary HTML forms or navigations; hence, traditional ambient-credential CSRF is generally **not needed on those specific endpoints**. This is a **conditional engineering conclusion**, never a blanket rule to "disable CSRF for JWT/REST/SPA."

Spring Security **Servlet** uses `SecurityFilterChain`, `HttpSecurity`, and `oauth2ResourceServer()`; **Reactive/WebFlux** uses `SecurityWebFilterChain`, `ServerHttpSecurity`, and reactive decoders. In both stacks, validate issuer, signature/active status, audience, expiry, scopes, and per-resource permissions while keeping web sessions, refresh cookies, and BFFs on separate CSRF-protected chains.

When a cross-origin SPA calls the API, **CORS** governs browser request/response visibility and must run preflights before authentication. Yet CORS **does not stop callers holding stolen tokens**, while CSP, HSTS, the HTTP firewall, and cookie/session security address complementary risks. Keep Bearer tokens out of logs and URLs, enforce HTTPS, harden against XSS, and manage token lifecycles tightly.

**The decisive proof for a CSRF exemption** is never `csrf.disable()` in config—it is **verifying that cookie-only requests fail to authenticate on the API**, alongside testing valid/invalid Bearer tokens, scopes, audiences, preflights, web-session CSRF, and **zero side effects on rejected requests**. That is how the defense layers of `SPRING_SECURITY_HTTP_PROTECTION` integrate verifiably.

## References

- [Spring Security — OAuth2 Resource Server JWT (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): bearer JWT validation, issuers, authorities, and decoders.
- [Spring Security — OAuth2 Resource Server Opaque Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): token introspection.
- [Spring Security — OAuth2 Resource Server JWT (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html): Reactive JWT decoders and authentication.
- [Spring Security — OAuth2 Resource Server Opaque Tokens (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): Reactive opaque token introspection.
- [Spring Security — CORS Integration (Servlet)](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): CORS filter order and allowlists.
- [Spring Security — CORS Integration (Reactive)](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): CORS in WebFlux.
- [Spring Security — Servlet OAuth2 Resource Server Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `jwt()` and Resource Server testing.
- [Spring Security — Reactive OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()` with `WebTestClient`.
- [Spring Security — CSRF Protection (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): when to use CSRF, synchronizer tokens, and cookie authentication.
- [Spring Security — CSRF Protection (Reactive)](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` in WebFlux.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `Authorization: Bearer`, error responses, and token security.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): PKCE in OAuth.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): validation layers and avoiding JWT confusion.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight, `Origin`, and credentialed requests.
- [MDN — Request.credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials): `omit`, `same-origin`, and `include`.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF threat model and token patterns.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): XSS defenses protecting browser-held tokens.
