# Separating Reactive Helpers from Similarly Named MockMvc APIs

When migrating Spring Security tests from Servlet to Reactive, a common mistake is keeping helper names like `jwt()`, `oauth2Login()`, or `oidcLogin()` and only swapping `MockMvc` for `WebTestClient`. At a glance, the helpers look similar: they create an authenticated identity to test endpoints. Yet they belong to **two different test API suites**, accept **two different object types**, and plug into **two different points in the HTTP call**.

This lesson belongs to the **Reactive OAuth2** chapter of **SPRING_SECURITY_TESTING**. The module's goal is verifying authentication, authorization, and real HTTP protection with `spring-security-test` on **Servlet and Reactive**, using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mock JWT/OAuth2/OIDC, and allowed/denied cases. The content below lays out exact imports, DSLs, `Authentication` creation flows, test setup, and each helper's limits to avoid "green" tests that skip the security logic under test.

## 1. Two Ecosystems with Similar Names That Cannot Be Mixed

In MockMvc, request post-processors typically come from:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Login;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oidcLogin;
```

In **WebFlux's** `WebTestClient`, the corresponding configurers come from:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOAuth2Login;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOidcLogin;
```

The packages `web.servlet.request` and `web.reactive.server` distinguish them right at the import block. Do not just find-and-replace `jwt` with `mockJwt` project-wide: you must know whether the request is built by MockMvc or `WebTestClient`.

| Purpose | MockMvc / Servlet | WebTestClient / Reactive |
|---|---|---|
| Mock username/password user | `user("alice")` inside `.with(...)` | `mockUser("alice")` inside `.mutateWith(...)` |
| Mock JWT principal | `jwt()` | `mockJwt()` |
| Mock OAuth2 Login principal | `oauth2Login()` | `mockOAuth2Login()` |
| Mock OIDC Login principal | `oidcLogin()` | `mockOidcLogin()` |
| Mock opaque token principal | `opaqueToken()` | `mockOpaqueToken()` |
| Valid mock CSRF token | `csrf()` inside `.with(...)` | `csrf()` inside `.mutateWith(...)` |
| Integrating security on manual client setup | `MockMvcBuilders...apply(springSecurity())` | `WebTestClient.bindToApplicationContext(...).apply(springSecurity())` |
| Server-side configuration | `HttpSecurity` / `SecurityFilterChain` | `ServerHttpSecurity` / `SecurityWebFilterChain` |
| Testing method security | `@EnableMethodSecurity` | `@EnableReactiveMethodSecurity` |

`@WithMockUser` can be used in test types supported by Spring Security Test, yet it is a **test-context annotation**, not a helper method replacing `mockUser()`. Which requests or publishers the annotation affects depends on test execution listeners and how the test integrates Spring Security.

## 2. Distinguishing the Two Syntaxes Directly at the Request

MockMvc uses `MockHttpServletRequestBuilder` and `RequestPostProcessor`:

```java
mockMvc.perform(
        get("/api/reports")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

WebTestClient uses configurers from `SecurityMockServerConfigurers`:

```java
webTestClient
    .mutateWith(mockJwt().authorities(
        new SimpleGrantedAuthority("SCOPE_reports.read")))
    .get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isOk();
```

Although formatted similarly, these are **two differently typed call chains**:

```mermaid
flowchart TB
    subgraph S["Servlet: MockMvc"]
        S1["MockMvcRequestBuilders.get(...)"] --> S2[".with(jwt() / oauth2Login() / oidcLogin())"]
        S2 --> S3["mockMvc.perform(request)"]
        S3 --> S4[".andExpect(status().isOk())"]
    end
    subgraph R["Reactive: WebTestClient"]
        R1["webTestClient.mutateWith(mockJwt() / mockOAuth2Login() / mockOidcLogin())"] --> R2[".get().uri(...)"]
        R2 --> R3[".exchange()"]
        R3 --> R4[".expectStatus().isOk()"]
    end
```

Never write `webTestClient.get().uri("/api/reports").with(jwt())`: WebTestClient's request spec does not expose a `.with(...)` accepting a Servlet `RequestPostProcessor`. Likewise, `mockMvc.perform(get(...).with(mockJwt()))` does not type-check.

Another pitfall is importing the wrong `csrf()`: the method name in both APIs is identical, while the return types differ. When your IDE suggests imports, inspect both the **package** and test structure rather than only the method name.

## 3. How Do the Simulated Authentication Objects Differ?

Spring Security Test helpers prepare an `Authentication`/principal for testing without running the full real authentication flow:

| Helper | Object Typically Built | What It Should Verify |
|---|---|---|
| `user()` / `mockUser()` | Username/password-style authenticated principal | `hasRole`/`hasAuthority`, user details |
| `jwt()` / `mockJwt()` | `JwtAuthenticationToken` | JWT scopes/authorities, subject/claims read by controller |
| `oauth2Login()` / `mockOAuth2Login()` | `OAuth2AuthenticationToken` with `OAuth2User` | Permissions and business flow after OAuth2 Login |
| `oidcLogin()` / `mockOidcLogin()` | `OAuth2AuthenticationToken` with `OidcUser` | OIDC claims and permissions after OIDC Login |
| `opaqueToken()` / `mockOpaqueToken()` | Authentication representing an opaque bearer token | Permissions from attributes/authorities after introspection |

These helpers **do not automatically prove** the backend parsed `Authorization: Bearer ...`, fetched JWKS, verified JWT signatures, called an introspection endpoint, redirected to an IdP, exchanged an authorization code, or validated a real ID token. They primarily test **authorization after Authentication exists**.

Specifically, in WebFlux code, the mocked principal is placed in the **Reactor Context of the security chain**. Handlers or services can read it via `ReactiveSecurityContextHolder.getContext()`; it is not necessarily available via Servlet's ThreadLocal `SecurityContextHolder.getContext()`.

## 4. Setting Up a WebFlux Test with Real Security Filters

Sample API reading identity and reports:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveApiSecurity {

    @Bean
    SecurityWebFilterChain apiSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/api/me")
                    .authenticated()
                .pathMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .pathMatchers(HttpMethod.POST, "/api/reports")
                    .hasAuthority("SCOPE_reports.write")
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

This example deliberately enables `httpBasic()` as the entry point so unauthenticated cases are easy to observe as HTTP 401. On systems using form login or custom entry points, unauthenticated requests may receive a 302 redirect. CSRF protection can still apply to POST; hence POST tests later use `csrf()`.

WebFlux controller returning data from `ReactiveSecurityContextHolder`:

```java
import java.util.Map;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api")
class ReactiveApiController {

    @GetMapping("/me")
    Mono<Map<String, String>> me() {
        return ReactiveSecurityContextHolder.getContext()
            .map(context -> Map.of(
                "name", context.getAuthentication().getName()));
    }

    @GetMapping("/reports")
    Mono<Map<String, String>> reports() {
        return Mono.just(Map.of("report", "visible"));
    }

    @PostMapping("/reports")
    Mono<Map<String, String>> create() {
        return Mono.just(Map.of("result", "saved"));
    }
}
```

`Mono.just(...)` in the two report methods is placeholder data; `SecurityWebFilterChain` enforces access control. In real apps, you may also need fine-grained service-layer checks with `@PreAuthorize` and reactive method security.

An appropriate slice test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.reactive.server.WebTestClient;

@WebFluxTest(controllers = ReactiveApiController.class)
@Import(ReactiveApiSecurity.class)
class ReactiveApiSecurityTest {

    @Autowired WebTestClient webTestClient;

    // Test methods in the following sections.
}
```

The example assumes Spring Boot WebFlux, Spring Security, Spring Security Test, and JUnit 5 dependencies; imports for `SimpleGrantedAuthority`/static configurers are added in each section. If another decoder/manager bean is needed to start the context, provide the matching test configuration bean.

When building the client manually instead of letting Spring Boot create it:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

WebTestClient client = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(springSecurity())
        .configureClient()
        .build();
```

`springSecurity()` here is the **Reactive WebTestClient configurer**; it is not the Servlet import meant for `MockMvcBuilders`. If the client binds directly to a controller without security web filters, a 200 response only proves the controller ran, not that permissions were enforced.

## 5. Comparing MockMvc's user() and Reactive's mockUser()

### Servlet

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;

mockMvc.perform(get("/api/me")
        .with(user("alice").roles("READER")))
    .andExpect(status().isOk());
```

### Reactive

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

webTestClient
    .mutateWith(mockUser("alice").roles("READER"))
    .get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.name").isEqualTo("alice");
```

In this fixture, `roles("READER")` creates authority `ROLE_READER` per standard role-prefix conventions. Against `hasAuthority("SCOPE_reports.read")`, `ROLE_READER` is **insufficient** to read `/api/reports`. Test roles and scopes accurately against the policy chain.

Control case:

```java
webTestClient
    .mutateWith(mockUser("alice").roles("READER"))
    .get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isForbidden();
```

This is an **authenticated request lacking the specific authority**, so 403 carries a different meaning than an anonymous request. Without a principal or under a different entry point, the status may vary by configuration.

## 6. Comparing MockMvc's jwt() and Reactive's mockJwt()

Both helpers configure JWTs and authorities in nearly identical ways, while how they attach to requests differs:

```java
// Servlet
mockMvc.perform(get("/api/reports")
        .with(jwt()
            .jwt(token -> token.subject("alice")
                .claim("scope", "reports.read"))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

```java
// Reactive
webTestClient
    .mutateWith(mockJwt()
        .jwt(token -> token.subject("alice")
            .claim("scope", "reports.read"))
        .authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read")))
    .get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.report").isEqualTo("visible");
```

In this example:

1. `subject("alice")` supplies an identifying claim.
2. `claim("scope", "reports.read")` sets a JWT claim for controllers/services to read.
3. `authorities(new SimpleGrantedAuthority(...))` specifies authorities **attached directly to the mock Authentication**.
4. The WebFlux authorization rule requires `SCOPE_reports.read`, so the request is allowed.

**Do not confuse step 2 with step 3.** When a test supplies authorities directly, it does not verify that the application's JWT converter actually transforms the `scope` claim into `SCOPE_...` per production rules. To test the converter, test the converter separately or go through real Bearer/token decoder authentication per setup.

Denied case:

```java
webTestClient
    .mutateWith(mockJwt().authorities(
        new SimpleGrantedAuthority("SCOPE_reports.write")))
    .get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isForbidden();
```

This is evidence of HTTP authorization checking the right authority, **not** proof of JWT signature or JWKS validation. A mock JWT can be injected into the context by Spring Security Test even if the app could never verify a real JWT with identical claims.

### When You Need to Test Real Bearer JWTs

For tests running against a live HTTP server, send the header:

```java
webTestClient.get()
    .uri("/api/reports")
    .headers(headers -> headers.setBearerAuth(signedJwt))
    .exchange()
    .expectStatus().isOk();
```

Here, `signedJwt` must be signed with a test key matching `ReactiveJwtDecoder` configuration, and the app must enable real Resource Server JWT support. Tests need a local JWKS/issuer or a controlled test identity provider; mock JWTs do not test that path.

**Important boundary:** `WebTestClient` can bind to an **application context** or to a **live HTTP server**. `mockJwt()` hooks into test filters when the client is bound to a WebFlux application context; it cannot inject an Authentication into a remote server JVM through an HTTP request alone. With `RANDOM_PORT` or out-of-process servers, use HTTP Authorization headers and a real decoder to test over-the-wire authentication.

## 7. oauth2Login() and mockOAuth2Login() Do Not Start a Real Login

In Servlet:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Login;

mockMvc.perform(get("/api/me")
        .with(oauth2Login()))
    .andExpect(status().isOk());
```

In WebFlux:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOAuth2Login;

webTestClient
    .mutateWith(mockOAuth2Login())
    .get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isOk();
```

Both tests simulate a logged-in OAuth2 principal. They do not send a browser to the Authorization Server and do not execute:

- `GET /oauth2/authorization/{registrationId}` to create state.
- The `/login/oauth2/code/{registrationId}` callback.
- The HTTP POST to the token endpoint to exchange the code.
- Fetching UserInfo from a real IdP.
- Verifying session, cookies, and authorization request state across redirects.

To test the **real** OAuth2 Login flow, test the filter chain with a mock IdP exposing authorization/token/UserInfo endpoints, preserve the session between redirect and callback, and assert the HTTP POST/token response. `mockOAuth2Login()` is a **post-login** authorization test tool, not a replacement for that integration test.

### When User Attributes Are Needed

For an endpoint reading `OAuth2User` attributes, create a clear mock user using the API supported by your version:

```java
webTestClient
    .mutateWith(mockOAuth2Login()
        .attributes(attributes -> attributes.put("department", "sales")))
    .get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isOk();
```

The fixture above illustrates adding an attribute to the principal for controllers/services to read; the `/api/me` controller here only returns the user's name, so `department` is not asserted yet. To verify attribute values, add an endpoint or service that actually reads `OAuth2User.getAttributes()` and assert the response.

Never assume a user holds `ROLE_ADMIN` just because the IdP returned a field in attributes. Test the mapper or explicitly configured test authorities.

## 8. oidcLogin() and mockOidcLogin() for OIDC Principals

OpenID Connect extends OAuth2 to supply an **ID token** describing user identity. In MockMvc:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oidcLogin;

mockMvc.perform(get("/api/me")
        .with(oidcLogin()
            .idToken(token -> token
                .subject("alice")
                .claim("email", "alice@example.test"))))
    .andExpect(status().isOk());
```

In WebFlux:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOidcLogin;

webTestClient
    .mutateWith(mockOidcLogin()
        .idToken(token -> token
            .subject("alice")
            .claim("email", "alice@example.test")))
    .get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.name").isEqualTo("alice");
```

The OIDC test helper supplies a mock `OidcUser` to test code reading `sub`, `email`, user authorities, or registration IDs per fixture configuration. **It does not check ID token signatures**, `nonce`, `iss`, `aud`, or real interactions with token/JWKS endpoints.

Do not substitute `mockJwt()` for `mockOidcLogin()` merely because both involve JWTs:

- **Resource Server Bearer JWT**: typically produces `JwtAuthenticationToken`; use `mockJwt()`.
- **OIDC Login**: principal is typically `OidcUser` inside `OAuth2AuthenticationToken`; use `mockOidcLogin()`.

If a controller declares `@AuthenticationPrincipal OidcUser user`, requests from `mockJwt()` will not supply the type the controller expects. Conversely, a controller taking `@AuthenticationPrincipal Jwt jwt` will not automatically receive a `Jwt` from `mockOidcLogin()`.

## 9. opaqueToken() and mockOpaqueToken(): Do Not Confuse with Introspection

For an OAuth2 Resource Server using opaque bearer tokens, the authorization server can expose an **introspection** endpoint to validate tokens. Test helpers construct a mock Authentication without calling introspection:

```java
// Servlet: SecurityMockMvcRequestPostProcessors.opaqueToken
mockMvc.perform(get("/api/reports")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

```java
// Reactive: SecurityMockServerConfigurers.mockOpaqueToken
webTestClient
    .mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_reports.read")))
    .get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isOk();
```

These cases fit when policies evaluate authorities after introspection. If you need to test that tokens are actually introspected, configure `ReactiveOpaqueTokenIntrospector`/an HTTP test server and send an HTTP Bearer token through the real authentication path.

Never put real access tokens in test logs or write credentials into code. Mock token fixtures illustrate permissions, while end-to-end tests must use test tokens and an isolated mock introspection server.

## 10. csrf(): Same Name, Different Application Point

A frequent error when porting Servlet tests to WebFlux is omitting CSRF or importing the helper from the wrong package. With MockMvc:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;

mockMvc.perform(post("/api/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.write")))
        .with(csrf()))
    .andExpect(status().isOk());
```

With WebTestClient:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;

webTestClient
    .mutateWith(mockJwt().authorities(
        new SimpleGrantedAuthority("SCOPE_reports.write")))
    .mutateWith(csrf())
    .post()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isOk();
```

With the sample configuration keeping default CSRF protection, `csrf()` lets POST requests proceed to the controller. Missing CSRF can return 403 even when Authentication holds the required scope:

```java
webTestClient
    .mutateWith(mockJwt().authorities(
        new SimpleGrantedAuthority("SCOPE_reports.write")))
    .post()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isForbidden();
```

This illustrates **a configuration that requires CSRF on POST**. Stateless Bearer JWT APIs may intentionally disable CSRF or adopt another policy per threat model. When testing validation/controller logic behind security, include CSRF if required by policy; when testing CSRF protection itself, include both missing-token and valid-token cases.

## 11. Testing Both Sides: Anonymous, Insufficient Permission, Sufficient Permission

A single `mockJwt()` test returning 200 does not prove an endpoint is secure. A minimal matrix should cover:

| Request | Test Authentication | Check Target | Expected Under Sample Config |
|---|---|---|---|
| `GET /api/me` | None | Requires login | 401 |
| `GET /api/me` | `mockUser("alice")` | Has identity | 200, body name `alice` |
| `GET /api/reports` | None | Blocks anonymous | 401 |
| `GET /api/reports` | `mockJwt()` with `SCOPE_reports.write` | Lacks read permission | 403 |
| `GET /api/reports` | `mockJwt()` with `SCOPE_reports.read` | Has read permission | 200 |
| `POST /api/reports` | `SCOPE_reports.write`, missing CSRF | Blocks request without CSRF | 403 |
| `POST /api/reports` | `SCOPE_reports.write`, with CSRF | Has write permission | 200 |

Example allowed/denied tests in the same class:

```java
@Test
void anonymousCannotReadReports() {
    webTestClient.get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isUnauthorized();
}

@Test
void wrongJwtScopeIsForbidden() {
    webTestClient
        .mutateWith(mockJwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.write")))
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void rightJwtScopeIsAllowed() {
    webTestClient
        .mutateWith(mockJwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read")))
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
}
```

The 401/403 statuses depend on the actual entry point, security chain, and exception handlers. The examples above rely on `httpBasic()` and the rules in section 4. If an application enables `formLogin()` or OIDC login for browsers, anonymous requests may redirect instead of returning 401. Write expectations to match the configuration under test rather than applying one universal code to every system.

## 12. Spotting Mismatched Imports and Return Types

| Symptom in IDE/Test | Likely Cause | Resolution |
|---|---|---|
| `Cannot resolve method with(...)` on WebTestClient | Using MockMvc syntax | Use `webTestClient.mutateWith(...)` |
| `Required WebTestClientConfigurer, provided RequestPostProcessor` | Imported `SecurityMockMvcRequestPostProcessors.jwt()` | Import `SecurityMockServerConfigurers.mockJwt()` |
| `mockJwt()` unusable in `MockMvc.perform(...)` | Imported reactive helper in Servlet test | Use `jwt()` inside `.with(...)` |
| `csrf()` ambiguous or wrong type | Static-imported both `csrf` methods | Keep only the import matching the framework |
| WebFlux test `getContext()` is empty | Client lacks security filters, or publisher runs outside request context | Check `springSecurity()` and subscription scope |
| WebFlux test returns 200 despite broken security config | Client bound directly to controller, skipping web filters | Bind application context containing `SecurityWebFilterChain` |
| `@AuthenticationPrincipal OidcUser` receives null under mock JWT | Wrong principal type | Use `mockOidcLogin()` |
| `mockJwt()` passes yet real Bearer header returns 401 | Mock bypasses decoder/signature/JWKS | Add HTTP tests with real signed tokens |
| `mockOAuth2Login()` passes yet real callback fails | Mock skips authorization redirect/token endpoint | Test OAuth2 Code flow with mock IdP |
| Test has right permission yet POST returns 403 | CSRF is enabled | Add `csrf()` when testing logic behind security |
| `mockJwt()` has no effect on `RANDOM_PORT` live server | Configurer only works on test-bound WebFlux clients | Send Bearer header and use a real decoder |

When hitting compile errors, inspect the full package in your imports first. When tests compile and run with wrong behavior, verify whether `WebTestClient` actually invoked the security web filters and placed `Authentication` into the **request's Reactor Context**.

## 13. Similarly Named APIs in Security Configuration

Distinguishing test helpers should go hand-in-hand with distinguishing security setups:

```java
// Servlet
@EnableWebSecurity
class ServletSecurity {
    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        return http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .anyRequest().authenticated())
            .build();
    }
}
```

```java
// Reactive
@EnableWebFluxSecurity
class WebFluxSecurity {
    @Bean
    SecurityWebFilterChain chain(ServerHttpSecurity http) {
        return http.authorizeExchange(ex -> ex
                .pathMatchers("/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .anyExchange().authenticated())
            .build();
    }
}
```

These two snippets are **configuration examples for two different application types**; do not place both in the same application context expecting Spring to guess the right one. Servlet uses `HttpSecurity` and `SecurityFilterChain`; Reactive uses `ServerHttpSecurity` and `SecurityWebFilterChain`.

For method security, Servlet uses `@EnableMethodSecurity` and Reactive uses `@EnableReactiveMethodSecurity`. For methods returning `Mono`/`Flux`, Spring Security may need to read `Authentication` from Reactor Context **at subscription time**, so direct reactive service tests must supply the right context or go through a security-enabled `WebTestClient`.

## 14. Testing Mono/Flux Directly Without mutateWith()

`mockJwt()`/`mockOidcLogin()` are helpers for **WebTestClient HTTP exchanges**. When testing a service returning `Mono` independently of HTTP, there is no `WebTestClient` to call `mutateWith()`.

One way to supply a `SecurityContext` to a direct publisher:

```java
Authentication alice = new UsernamePasswordAuthenticationToken(
        "alice", "n/a", List.of(
            new SimpleGrantedAuthority("SCOPE_reports.read")));

Mono<String> currentName =
        ReactiveSecurityContextHolder.getContext()
            .map(context -> context.getAuthentication().getName());

StepVerifier.create(currentName.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(alice)))
    .expectNext("alice")
    .verifyComplete();
```

Here, the context is attached to the **Reactor subscription**, not passed via a mock HTTP request. If using `@WithMockUser` in a direct-service test, verify that the project's test execution listeners and Reactor Context test support are active; otherwise `Mono` may not see the annotation's identity.

Never replace `ReactiveSecurityContextHolder` with `SecurityContextHolder.getContext()` as a quick fix in WebFlux: a pipeline can switch threads or be subscribed later. Prefer Reactor Context or make `Authentication` an explicit service parameter by design.

## 15. Distinguishing Mock Authentication from Real Token and Login Verification

When reading test reports, attach accurate scope labels:

| Test Used | Verified | Not Verified |
|---|---|---|
| `mockJwt()` + context-bound WebTestClient | Reactive authorization with mock `JwtAuthenticationToken` | Decoder, signature, issuer, audience, JWKS |
| `mockOpaqueToken()` | Permissions with mock opaque principal | Real HTTP introspection |
| `mockOAuth2Login()` | Permissions/logic with mock `OAuth2User` | Authorization Code callback/token exchange |
| `mockOidcLogin()` | Permissions/logic with mock `OidcUser` | ID token validation, nonce, issuer, discovery |
| `mockUser()` | Permissions with mock username/roles | Password/Bearer/OIDC authentication mechanism |
| `csrf()` | Test CSRF token passes filter when required | Real browser CSRF behavior end-to-end |
| Real signed HTTP Bearer token + test decoder/JWKS | JWT authentication path over HTTP | OAuth2/OIDC browser login if bypassing callback |
| Mock IdP + real callback | Authorization Code flow, state, token request/response | Production IdP operational conditions |

To test real authentication mechanisms, send real inputs to the corresponding filter and observe the result. To test authorization, mock helpers are efficient because each test precisely controls principal, authorities, and claims.

A solid test suite includes **controls**:

```text
No authentication             -> 401/302 per entry point
mockJwt with wrong authority  -> 403
mockJwt with right authority  -> 200
Real Bearer JWT, valid        -> authenticated if decoder/JWKS is valid
Real Bearer JWT, invalid      -> rejected at authentication layer
```

Never use results from the first three lines to conclude the last two lines have been verified.

## 16. Hands-On Exercise: Migrating a MockMvc Test Suite to WebFlux

Suppose an application has three endpoints:

1. `GET /api/me` requires an authenticated user and returns the principal name.
2. `GET /api/reports` requires `SCOPE_reports.read`.
3. `POST /api/reports` requires `SCOPE_reports.write`; the project also enables CSRF protection.

Follow these steps in order:

1. Write a mapping table from MockMvc's `user()/jwt()/oauth2Login()/oidcLogin()/opaqueToken()/csrf()` to WebTestClient's `mockUser()/mockJwt()/mockOAuth2Login()/mockOidcLogin()/mockOpaqueToken()/csrf()` and record both import packages accurately.
2. Create a `SecurityWebFilterChain` with `authorizeExchange` and `pathMatchers`; test with `WebTestClient` bound to a security-enabled application context.
3. Write tests where anonymous is denied, a JWT with only write scope cannot read, and a JWT with read scope can read.
4. Use `mockUser("alice")` to call `/api/me` and assert body name `alice`; explain why this is a mock principal rather than password login verification.
5. Write a `POST` test with write permission but missing CSRF expecting denial; add `mutateWith(csrf())` so the request succeeds.
6. For an endpoint reading `OidcUser`, use `mockOidcLogin()` setting subject/email explicitly. Try `mockJwt()` and explain the principal-type difference.
7. Write a test with `OAuth2User` via `mockOAuth2Login()`. Propose a separate integration test if the goal is testing the real token endpoint or callback.
8. Test a direct service returning `Mono<String>` that reads `ReactiveSecurityContextHolder` using `StepVerifier` and `contextWrite(withAuthentication(...))`, without `mutateWith()`.
9. With `WebTestClient` connected to a server running on a real port, send a Bearer JWT signed with a test key and use `ReactiveJwtDecoder` with a mock JWKS server to verify signature/issuer independently from `mockJwt()`.
10. Show a test with the wrong import (Servlet `RequestPostProcessor` passed to Reactive `WebTestClient`) failing type-checking, then fix it with the right Reactive configurer.

**Completion Criteria:** Learners clearly state **which environment each helper belongs to**, **how principals attach to requests or subscriptions**, **the exact authentication/authorization scope verified**, and always cover both allowed and denied cases. A WebFlux test returning 200 with `mockJwt()` or `mockOidcLogin()` must never be cited as proof that real JWT/OIDC was verified over the network.
