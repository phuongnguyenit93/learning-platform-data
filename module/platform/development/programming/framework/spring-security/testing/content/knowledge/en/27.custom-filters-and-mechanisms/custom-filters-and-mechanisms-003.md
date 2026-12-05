# Token extraction filters from headers, cookies, or custom sources

When an API uses Spring Security for HTTP protection, credentials are typically sent in the `Authorization: Bearer <token>` header. However, some systems receive tokens from **cookies**, **internal headers forwarded by a gateway**, or specialized sources. In those cases, the question is not just "where can the token be read?" but also "does the filter pick a single unambiguous token, pass it through the same verification mechanism, and reject conflicting sources?".

This lesson belongs to the **Custom Filters and Mechanisms** chapter of the **SPRING_SECURITY_TESTING** module. The focus is verifying authentication, authorization, and HTTP protection using **spring-security-test** in **Servlet** applications with **MockMvc**; a later section contrasts this with **Reactive / WebTestClient**. We will move from the default `BearerTokenAuthenticationFilter` to a custom `BearerTokenResolver`, and then write allowed and denied test cases.

## 1. Separating three responsibilities: finding the token, authenticating, and authorizing

For an OAuth2 Resource Server on Servlet, the conceptual flow is as follows:

```mermaid
flowchart TD
    A["HTTP request"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["BearerTokenResolver reads token from allowed source"]
    C --> D{"Found exactly one token?"}
    D -- "Conflicting sources / malformed syntax" --> E["400 Bad Request"]
    D -- "No token" --> F["Continue filter chain"]
    F --> G{"Endpoint requires authentication?"}
    G -- "Yes" --> H["401 Unauthorized"]
    G -- "No" --> I["Publicly permitted endpoint"]
    D -- "Yes" --> J["AuthenticationManager / JwtDecoder"]
    J --> K{"Valid token?"}
    K -- "No" --> L["401 Unauthorized"]
    K -- "Yes" --> M["SecurityContext holds Authentication"]
    M --> N{"Sufficient permissions?"}
    N -- "No" --> O["403 Forbidden"]
    N -- "Yes" --> P["Controller executes"]
```

This is a conceptual diagram; it does not depict every error-handling branch or the exact internal ordering of all filters.

| Component | Responsibility | What must not be assumed |
| --- | --- | --- |
| `BearerTokenResolver` | Locates the bearer token string in the request and detects conflicting sources | Reading a token **does not mean** the token is trusted |
| `BearerTokenAuthenticationFilter` | Connects token extraction to the Resource Server authentication pipeline | Does not grant access merely because a header/cookie exists |
| `JwtDecoder` or `OpaqueTokenIntrospector` | Validates signatures, claims, or introspection results per configuration | A valid token does not necessarily have the scope to call an endpoint |
| `AuthorizationFilter` / method security | Checks authorities, roles, and scopes on the created `Authentication` | Missing permissions differ from an invalid or expired token |

If the token source differs from `Authorization`, **prefer configuring extraction on the existing Resource Server**. Do not write a custom filter like `request.getHeader("X-User")` that attaches an authenticated `Authentication` without verifying a token. Doing so skips cryptographic verification or introspection.

## 2. Default source and policy for multiple sources

Spring Security provides `DefaultBearerTokenResolver`. In a typical Resource Server configuration, it reads `Authorization: Bearer ...`, enforces Bearer token syntax rules, and by default rejects access tokens in URI query parameters. APIs can configure a different header name when there is an explicit deployment contract.

Standard request example:

```http
GET /api/profile HTTP/1.1
Host: api.example.test
Authorization: Bearer eyJhbGciOi...
```

A system might additionally need to accept:

```http
GET /api/profile HTTP/1.1
Host: api.example.test
Cookie: ACCESS_TOKEN=eyJhbGciOi...
```

or an application-specific header:

```http
GET /api/profile HTTP/1.1
Host: api.example.test
X-Service-Token: eyJhbGciOi...
```

In this lesson, `X-Service-Token` carries a **token string that still must be authenticated**, not a self-asserted username, role, or authentication result from the client. Accepting a custom header is a design decision; if a gateway sets that header, the gateway must strip any header of the same name sent by external clients before inserting its trusted value.

Recommended selection rules for this practice exercise:

1. Accept a token from **exactly one** of three sources: the standard Bearer header, the `ACCESS_TOKEN` cookie, or the `X-Service-Token` header.
2. If tokens appear in **two or more sources**, return an `invalid_request` error instead of silently preferring one source. This prevents proxies, browsers, and client apps from disagreeing on which token is active.
3. If multiple `ACCESS_TOKEN` cookies or multiple `X-Service-Token` headers appear, reject the request rather than picking arbitrarily.
4. Do not read tokens from `?access_token=...`, because URLs routinely enter browser history, logs, referrers, and monitoring systems.
5. Regardless of which source provided the token, pass it through the **same decoder/introspector** to validate it and apply authorization.

| Input | Resolver outcome | Expected HTTP result in example |
| --- | --- | --- |
| Valid Bearer header only | Returns token string | Proceeds to authentication; may return 200 |
| Valid `ACCESS_TOKEN` cookie only | Returns token string | Proceeds to authentication; may return 200 |
| Valid `X-Service-Token` only | Returns token string | Proceeds to authentication; may return 200 |
| No token | `null` | 401 if endpoint requires authentication |
| Both Bearer header and cookie present | Throws `invalid_request` error | 400 |
| Empty cookie, duplicate names, or control characters | Throws `invalid_request` error | 400 |
| Single token string with invalid signature / expired | Resolver may still extract it | 401 at authentication step |
| Valid token lacking required authority | Resolver and authentication succeed | 403 at authorization step |

These status codes assume `BearerTokenAuthenticationEntryPoint` and the access rules configured below. If the application customizes exception handlers, verify against the active HTTP contract.

## 3. Implementing a controlled BearerTokenResolver

We declare a `BearerTokenResolver` in the Servlet application code. It reuses `DefaultBearerTokenResolver` for the standard Bearer header, then extends extraction to the cookie and internal header.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletRequest;

import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.BearerTokenErrors;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

public final class MultiSourceBearerTokenResolver
        implements BearerTokenResolver {

    private static final String COOKIE_NAME = "ACCESS_TOKEN";
    private static final String CUSTOM_HEADER = "X-Service-Token";
    private static final int MAX_TOKEN_LENGTH = 8192;

    private final DefaultBearerTokenResolver standard =
        new DefaultBearerTokenResolver();

    public MultiSourceBearerTokenResolver() {
        // Do not transport bearer tokens in URLs or form bodies.
        standard.setAllowUriQueryParameter(false);
        standard.setAllowFormEncodedBodyParameter(false);
    }

    @Override
    public String resolve(HttpServletRequest request) {
        List<String> authorizationHeaders =
            Collections.list(request.getHeaders(HttpHeaders.AUTHORIZATION));

        if (authorizationHeaders.size() > 1) {
            throw invalidRequest("Multiple Authorization headers");
        }

        List<String> tokens = new ArrayList<>();

        // Standard resolver validates Bearer syntax on the Authorization header.
        String headerToken = standard.resolve(request);
        if (headerToken != null) {
            tokens.add(headerToken);
        }

        Cookie[] cookies = request.getCookies();
        boolean cookieSeen = false;
        if (cookies != null) {
            for (Cookie cookie : cookies) {
                if (COOKIE_NAME.equals(cookie.getName())) {
                    if (cookieSeen) {
                        throw invalidRequest("Duplicate access token cookies");
                    }
                    cookieSeen = true;
                    tokens.add(requireToken(cookie.getValue()));
                }
            }
        }

        List<String> customHeaders =
            Collections.list(request.getHeaders(CUSTOM_HEADER));

        if (customHeaders.size() > 1) {
            throw invalidRequest("Duplicate custom token headers");
        }
        if (!customHeaders.isEmpty()) {
            // X-Service-Token holds the raw value without a Bearer prefix.
            tokens.add(requireToken(customHeaders.get(0)));
        }

        if (tokens.size() > 1) {
            throw invalidRequest("Bearer token in multiple locations");
        }

        return tokens.isEmpty() ? null : tokens.get(0);
    }

    private static String requireToken(String value) {
        if (value == null || value.isBlank()
                || value.length() > MAX_TOKEN_LENGTH
                || value.chars().anyMatch(ch ->
                    Character.isWhitespace(ch)
                    || Character.isISOControl(ch))) {
            throw invalidRequest("Malformed access token");
        }
        return value;
    }

    private static OAuth2AuthenticationException invalidRequest(
            String description) {
        return new OAuth2AuthenticationException(
            BearerTokenErrors.invalidRequest(description));
    }
}
```

The length limit and character checks here protect the extraction layer from blank values, control characters, or oversized inputs; remaining tokens **must still be verified by the decoder/introspector**. For a specific token issuer, appropriate syntax constraints can be added once the issued format is known. Never treat string-format checks as JWT verification.

Note the behavior when a request carries both `Authorization: Basic ...` and a cookie token: the standard resolver does not treat Basic as bearer; this example is specific to a Resource Server, so define an explicit policy if the real application accepts **multiple authentication mechanisms** on the same route. Avoid automatically falling back to another source when a supplied credential is invalid.

### Why throw BearerTokenErrors.invalidRequest?

When a token appears in two places, the request is **ambiguous about the token source**. `BearerTokenErrors.invalidRequest(...)` carries a Bearer error type understood by Spring Security that `BearerTokenAuthenticationEntryPoint` can translate into HTTP **400 Bad Request**. This is a request error, distinct from an extracted token rejected by `JwtDecoder`, which typically responds with **401 Unauthorized**.

The error response may include `WWW-Authenticate: Bearer` and RFC 6750 `error` details. Do not assert the exact verbatim header across all versions or when a custom entry point is used; tests should prioritize status codes and error types per the contract.

## 4. Wiring the resolver into Resource Server's SecurityFilterChain

In a Servlet application using JWT:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;

@Configuration
class TokenSourceSecurityConfig {

    @Bean
    BearerTokenResolver bearerTokenResolver() {
        return new MultiSourceBearerTokenResolver();
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            BearerTokenResolver bearerTokenResolver) throws Exception {

        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/health").permitAll()
                .requestMatchers("/api/ops")
                    .hasAuthority("SCOPE_ops:read")
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .bearerTokenResolver(bearerTokenResolver)
                .jwt(Customizer.withDefaults()))
            .build();
    }
}
```

Do not manually build an authenticated `Authentication` from cookie/header values. Resource Server takes the token returned by the resolver and passes it to `JwtDecoder`. In a real environment, configure a trusted decoder, for example:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test/realms/training
```

When using `issuer-uri`, configure against a trusted issuer and verify signature, expiration, issuer, and audience per API requirements. Extracting a token from a cookie **does not exempt** any validation step.

If the product uses opaque tokens, configure `.opaqueToken(...)` with the appropriate introspection URI, credentials, and introspector, while keeping the same token-source selection rules. Switching from JWT to opaque tokens changes the **verification step**, not the requirement to reject ambiguous sources.

### Controller for observing outcomes

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class TokenSourceController {

    @GetMapping("/health")
    String health() {
        return "ok";
    }

    @GetMapping("/api/profile")
    String profile(@AuthenticationPrincipal Jwt jwt) {
        return jwt.getSubject();
    }

    @GetMapping("/api/ops")
    String operations() {
        return "ops";
    }

    @PostMapping("/api/change")
    String change() {
        return "changed";
    }
}
```

`/api/profile` requires authentication; `/api/ops` additionally requires `SCOPE_ops:read`. `POST /api/change` will help illustrate the **CSRF risk when a bearer token is stored in a cookie**.

## 5. Testing the resolver with MockMvc without depending on a JWT provider

To separate **token source extraction** bugs from **JWT verification** bugs, we first provide a test `JwtDecoder`. This decoder only accepts the fixed token strings `test-user-token` and `test-ops-token`, rejecting everything else.

**Scope of this technique:** these test cases prove that the filter extracts the token from the right place, invokes the decoder, and enforces authorization. They do **not** verify RSA signatures, issuer, or audience; to verify cryptography, write separate tests using real signed JWTs and the production (or equivalent) decoder.

Create this configuration **only in `src/test/java`**; never put a fake decoder bean into production code:

```java
import java.time.Instant;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.jwt.BadJwtException;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;

@TestConfiguration(proxyBeanMethods = false)
class TestJwtDecoderConfig {

    @Bean
    JwtDecoder jwtDecoder() {
        return token -> {
            String scope;
            if ("test-user-token".equals(token)) {
                scope = "profile:read";
            } else if ("test-ops-token".equals(token)) {
                scope = "ops:read";
            } else {
                throw new BadJwtException("Rejected test token");
            }

            Instant now = Instant.now();
            return Jwt.withTokenValue(token)
                .header("alg", "test-only")
                .subject("alice")
                .issuedAt(now.minusSeconds(10))
                .expiresAt(now.plusSeconds(600))
                .claim("scope", scope)
                .build();
        };
    }
}
```

The default `JwtAuthenticationConverter` typically maps the `scope` or `scp` claim to `SCOPE_`-prefixed authorities, so `scope = "ops:read"` satisfies the `SCOPE_ops:read` rule.

### HTTP test cases through SecurityFilterChain

```java
import jakarta.servlet.http.Cookie;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@Import(TestJwtDecoderConfig.class)
class MultiSourceTokenTests {

    @Autowired
    MockMvc mvc;

    @Test
    void bearerHeaderIsAccepted() throws Exception {
        mvc.perform(get("/api/profile")
                .header(HttpHeaders.AUTHORIZATION, "Bearer test-user-token"))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
    }

    @Test
    void accessTokenCookieIsAccepted() throws Exception {
        mvc.perform(get("/api/profile")
                .cookie(new Cookie("ACCESS_TOKEN", "test-user-token")))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
    }

    @Test
    void customHeaderIsAccepted() throws Exception {
        mvc.perform(get("/api/profile")
                .header("X-Service-Token", "test-user-token"))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
    }

    @Test
    void missingTokenIsUnauthorized() throws Exception {
        mvc.perform(get("/api/profile"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void invalidCookieTokenIsUnauthorized() throws Exception {
        mvc.perform(get("/api/profile")
                .cookie(new Cookie("ACCESS_TOKEN", "unknown-token")))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void headerAndCookieTogetherAreRejected() throws Exception {
        mvc.perform(get("/api/profile")
                .header(HttpHeaders.AUTHORIZATION, "Bearer test-user-token")
                .cookie(new Cookie("ACCESS_TOKEN", "test-user-token")))
            .andExpect(status().isBadRequest());
    }

    @Test
    void duplicateCookieNamesAreRejected() throws Exception {
        mvc.perform(get("/api/profile")
                .cookie(
                    new Cookie("ACCESS_TOKEN", "test-user-token"),
                    new Cookie("ACCESS_TOKEN", "test-ops-token")))
            .andExpect(status().isBadRequest());
    }

    @Test
    void queryParameterDoesNotBecomeBearerToken() throws Exception {
        mvc.perform(get("/api/profile")
                .param("access_token", "test-user-token"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void validTokenWithoutScopeIsForbiddenOnOps() throws Exception {
        mvc.perform(get("/api/ops")
                .header(HttpHeaders.AUTHORIZATION, "Bearer test-user-token"))
            .andExpect(status().isForbidden());
    }

    @Test
    void tokenWithOpsScopeCanCallOps() throws Exception {
        mvc.perform(get("/api/ops")
                .cookie(new Cookie("ACCESS_TOKEN", "test-ops-token")))
            .andExpect(status().isOk())
            .andExpect(content().string("ops"));
    }

    @Test
    void cookieOnStateChangingRequestStillNeedsCsrf() throws Exception {
        mvc.perform(post("/api/change")
                .cookie(new Cookie("ACCESS_TOKEN", "test-user-token")))
            .andExpect(status().isForbidden());
    }

    @Test
    void cookieAndValidCsrfCanChangeState() throws Exception {
        mvc.perform(post("/api/change")
                .cookie(new Cookie("ACCESS_TOKEN", "test-user-token"))
                .with(csrf()))
            .andExpect(status().isOk())
            .andExpect(content().string("changed"));
    }
}
```

In this example, `@AutoConfigureMockMvc` activates the security filter chain. Each `perform()` is an HTTP request processed through Spring Security; no pre-built identity is attached via `@WithMockUser` or `jwt()`, because the goal is to prove **the resolver extracts data from the request**.

How to read the results:

- `bearerHeaderIsAccepted`, `accessTokenCookieIsAccepted`, `customHeaderIsAccepted`: the same token is accepted by the test decoder across all three sources.
- `missingTokenIsUnauthorized`: the request lacks credentials and cannot pass `.authenticated()`.
- `invalidCookieTokenIsUnauthorized`: the resolver finds a token, but the test decoder rejects it; distinct from finding no token.
- `headerAndCookieTogetherAreRejected` and `duplicateCookieNamesAreRejected`: ambiguous sources are rejected at the resolver layer with HTTP 400.
- `queryParameterDoesNotBecomeBearerToken`: query parameters are not an accepted token channel in this policy.
- `validTokenWithoutScopeIsForbiddenOnOps`: the token passes the decoder but lacks `SCOPE_ops:read`, so authorization blocks it.
- The two POST cases: remind us that when browsers automatically send cookies, CSRF must actually be checked rather than disabling protection just because the API uses OAuth2 Resource Server.

If the application customizes `AuthenticationEntryPoint` or `AccessDeniedHandler`, status codes and error details may differ. Assert according to the real contract while keeping the three error branches clear: **ambiguous source / invalid token / missing permissions**.

## 6. Cookies carrying bearer tokens: CSRF, cookie security, and token lifecycle

Cookies have a fundamental difference compared to JavaScript explicitly setting a bearer header: **browsers can automatically send cookies** to matching domains and paths. Therefore, an API accepting access tokens in cookies can be vulnerable to CSRF if state-changing requests are sent from another site and the server lacks proper CSRF defenses.

Points to design and test:

| Issue | Mitigation | Corresponding test |
| --- | --- | --- |
| CSRF for POST/PUT/PATCH/DELETE | Enable and configure `CsrfTokenRepository` / appropriate rules | Missing CSRF is blocked; valid CSRF succeeds |
| Cookie read by JavaScript | Use `HttpOnly` when the browser does not need to read the token | Assert `Set-Cookie` includes `HttpOnly` |
| Cookie sent over unencrypted HTTP | Set `Secure`, use HTTPS | Verify `Secure` in deployment environments |
| Cross-site cookies | `SameSite` as required; do not treat `SameSite` as the sole defense | Browser tests with cross-site navigation/submission |
| Overly broad cookie scope | Restrict `Domain` and `Path` | Test cookie scope against relevant routes |
| Expired or revoked token | Decoder/introspection rejects; clean up cookie per policy | Test expired/revoked token returns 401 |
| Both header and cookie sent | Single-source policy | Test multiple sources return 400 |

Example of a more securely issued cookie over HTTPS:

```http
Set-Cookie: ACCESS_TOKEN=eyJhbGciOi...; Path=/api; Secure; HttpOnly; SameSite=Lax
```

The `SameSite=Lax` attribute is illustrative and does not automatically fit every login, iframe, or cross-site API flow. Real configuration must be evaluated against domains, reverse proxies, and browser behavior. `HttpOnly` reduces the chance of scripts reading the cookie, yet **does not stop browsers from automatically attaching cookies** in CSRF requests.

**Do not disable CSRF application-wide simply because the token is named "Bearer"**. If the same API accepts both client-attached bearer headers and auto-sent bearer cookies, define an explicit CSRF policy for cookies and state-changing requests. For pure bearer-header APIs without cookies, some stateless architectures configure CSRF differently; that is a threat-model decision, not a conclusion drawn from the filter's name.

## 7. Why not write a custom filter to mark a user as logged in?

An error-prone approach:

```java
// INCORRECT EXAMPLE CODE: do not use in a real application.
String user = request.getHeader("X-Authenticated-User");
Authentication auth = UsernamePasswordAuthenticationToken
    .authenticated(user, null, List.of());
SecurityContextHolder.getContext().setAuthentication(auth);
```

If any client can send `X-Authenticated-User: admin`, the server is **trusting a self-asserted identity from the sender**. Even if the header comes from a gateway, such a filter still requires gateway authentication, ensuring the header is controlled by the gateway and cannot arrive from untrusted clients. Typically this requires mTLS, trusted networking, signature checks, or proxy authentication per system design.

In this lesson, `X-Service-Token` still passes through `JwtDecoder`; the header itself has no privilege to mint an `Authentication`. If you are not using Bearer/JWT and instead use an API key or custom mechanism, you may need `OncePerRequestFilter` or `AuthenticationFilter` with a dedicated `AuthenticationManager`/`AuthenticationProvider`. In that case:

1. Extract credentials explicitly, checking for missing or multiple sources.
2. Pass credentials to a provider that **actually verifies** them (API-key store, cryptography, trusted service), never assuming mere string presence means valid.
3. Only build an authenticated `Authentication` after the provider succeeds; set and clear `SecurityContext` per Spring Security's lifecycle.
4. Use proper failure handling so authentication failures do not turn into 500s or continue with a stale identity.
5. Place the filter at the right spot in `SecurityFilterChain` and avoid duplicate registration via the Servlet container.

Testing a custom filter should verify **that the filter calls the provider**, behavior when credentials are missing or invalid, and that subsequent requests do not retain authentication from prior requests. However, if you only need to change where a bearer token is read from, `BearerTokenResolver` is usually the cleaner and safer extension point.

## 8. Testing with real signatures and real introspection

The fake decoder in Section 5 is appropriate for isolating **token extraction** behavior. To verify the whole system, add other integration tests:

| Goal | Test type | What it proves |
| --- | --- | --- |
| `BearerTokenResolver` selects header/cookie/custom header and rejects conflicts | MockMvc + input-controlling fake decoder | Token extraction rules and filter routing |
| Validly signed JWT with expected issuer and audience is accepted | MockMvc + RS256 JWT signed with test key + `NimbusJwtDecoder` | Real signature and validator checks |
| JWT with bad signature/issuer/expired is rejected | Send real signed JWT with one failing condition | 401 from decoder/validator |
| Opaque token with `active=false` is rejected | Mock HTTP introspection + real `OpaqueTokenIntrospector` | 401 from introspection |
| Insufficient scope | Valid authentication lacking `SCOPE_...` | 403 from authorization |
| Cookie with valid CSRF | MockMvc or browser integration with `CsrfTokenRepository` | CSRF rules work |
| Cross-site cookie, `Secure`, `SameSite` in browser | Near-production E2E/HTTP tests | Cookie behavior in browsers |

Do not use `jwt()` from `SecurityMockMvcRequestPostProcessors` to assert that the filter read the cookie properly. That helper **injects a mocked Authentication into the mock request** without requiring `BearerTokenResolver` to locate a token. Use it intentionally to test roles/scopes, and use real HTTP headers/cookies when testing the resolver.

## 9. Reactive / WebTestClient counterpart

**Spring WebFlux** applications do not use Servlet's `HttpServletRequest` or `BearerTokenResolver`. For a Reactive Resource Server, the corresponding extension point is `ServerBearerTokenAuthenticationConverter` or a custom `ServerAuthenticationConverter`. The incoming HTTP abstraction is `ServerWebExchange`, and authentication runs inside the `SecurityWebFilterChain` pipeline.

The following conceptual snippet illustrates picking a token from a cookie in Reactive:

```java
// Conceptual illustration only; add multi-source checks,
// character validation, and error translation to AuthenticationException.
ServerAuthenticationConverter cookieConverter = exchange -> {
    HttpCookie cookie = exchange.getRequest()
        .getCookies()
        .getFirst("ACCESS_TOKEN");

    if (cookie == null) {
        return Mono.empty();
    }

    return Mono.just(
        new BearerTokenAuthenticationToken(cookie.getValue()));
};
```

In Spring Security WebFlux, Resource Server configuration can accept a converter via `oauth2ResourceServer().bearerTokenConverter(...)` depending on the version's API. In a real implementation, connect the same JWT/opaque verification pipeline and ensure simultaneous header/cookie conflicts are blocked; do not use the unvalidated illustration above directly.

With **WebTestClient**, there are two testing levels:

- **Mock server**: `WebTestClient.bindToApplicationContext(context).apply(springSecurity())` with requests carrying `Authorization`/cookies to test the converter; `mockJwt()` is only for mocking Authentication when testing authorization.
- **Real running HTTP server**: `WebTestClient.bindToServer().baseUrl(...)` with `headers.setBearerAuth(signedJwt)` or real cookies. Mock mutators do not transfer Java `SecurityContext` across processes to an external server.

Use the right stack: `MockMvc` and `BearerTokenResolver` belong to Servlet; `WebTestClient`, `ServerWebExchange`, and reactive authentication converters belong to WebFlux. Do not mix filters across stacks.

## 10. Practice exercises

1. Configure `MultiSourceBearerTokenResolver` in a Servlet application. Send the same valid token in `Authorization: Bearer`, the `ACCESS_TOKEN` cookie, and `X-Service-Token` one at a time. Explain why all three reach the same decoder.
2. Send both the header and cookie simultaneously with the **same token string**. Verify the request still returns 400. Explain why you should not automatically pick the header and ignore the cookie.
3. Send the token via `?access_token=test-user-token`. Verify that the request is not authenticated via a URL query parameter alone.
4. Create a test case with `unknown-token` in the cookie and verify 401. Compare with a valid token missing `SCOPE_ops:read` returning 403.
5. Add tests with duplicate `X-Service-Token` headers or duplicate `ACCESS_TOKEN` cookies. Ensure the resolver returns `invalid_request`.
6. Call `POST /api/change` with a cookie token and no CSRF, then add `.with(csrf())`. Explain the difference and why cookies introduce CSRF risk.
7. Generate a real RSA-signed JWT from a test key pair and send it in a cookie. Verify that `NimbusJwtDecoder` rejects invalid signatures/expired JWTs; compare with the fake decoder in Section 5.
8. Add a token from a gateway header. Propose how the gateway strips client-supplied headers of that name and how Resource Server still verifies the token after receiving it.
9. Port the example to WebFlux with `WebTestClient`, verifying that the converter reads the cookie properly and does not ignore cases where a Bearer header is also present.

## 11. Takeaways

- **Reading a token from a header, cookie, or custom source is only extraction**. The value must still pass through `JwtDecoder` or `OpaqueTokenIntrospector` to be authenticated.
- **`BearerTokenResolver` is the natural extension point on Servlet Resource Server** when changing where bearer tokens are read from. There is no need to manually construct authentication from an unverified string.
- **Multiple sources are a security decision**, not just a technical precedence rule. Define an explicit policy and test conflicting sources, duplicate names, and invalid values.
- **Cookie tokens bring CSRF and cookie-security responsibilities**. `HttpOnly`, `Secure`, `SameSite`, and CSRF protection address different risks.
- **400, 401, and 403 test different layers**: ambiguous or malformed requests, invalid credentials, and authenticated users lacking permissions.
- **Mock principals and fake decoders have narrow scope**. Real signed JWTs or real introspection are required to conclude that token trust holds in the system.

In **SPRING_SECURITY_TESTING**, a valuable test suite needs to show **where the token comes from, whether it is verified by the same trusted mechanism, and whether post-authentication authorities suffice for the endpoint**. Separating these three questions lets you customize filters while keeping the application's security boundaries intact.

### References

- [Spring Security — Bearer Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security — OAuth2 Resource Server JWT (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Security — OAuth2 Resource Server Bearer Tokens (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/bearer-tokens.html)
- [Spring Security — Testing OAuth2 Resource Server](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
